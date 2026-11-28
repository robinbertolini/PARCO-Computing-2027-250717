/*
 * tc_common.h
 * ─────────────────────────────────────────────────────────────────────────────
 * Shared types, preprocessing routines, intersection kernels, and timing
 * helpers included by ALL triangle counting variants.
 *
 * Compile with: -std=c11
 * ─────────────────────────────────────────────────────────────────────────────
 */

#ifndef TC_COMMON_H
#define TC_COMMON_H

/* Required for clock_gettime / CLOCK_MONOTONIC on glibc */
#define _POSIX_C_SOURCE 200809L

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifndef BENCH_RUNS
#define BENCH_RUNS 10
#endif

/* ═══════════════════════════════════════════════════════════════════════════
 * DATA STRUCTURES
 * ═══════════════════════════════════════════════════════════════════════════ */

/*
 * CSRGraph — Compressed Sparse Row graph.
 *
 *   row_ptr[i] .. row_ptr[i+1]-1  -> column indices of row i in col_ind[]
 *   col_ind[row_ptr[i] .. ]       -> sorted ascending (required for intersection)
 *
 * After build_L() this represents the strictly lower-triangular part of A
 * under Cohen's degree ordering.
 */
typedef struct {
    int     n;        /* number of active vertices              */
    int64_t nnz;      /* number of stored edges (nnz(L) = |E|)  */
    int    *row_ptr;  /* size n+1, prefix-sum of row degrees    */
    int    *col_ind;  /* size nnz, sorted column indices        */
} CSRGraph;

typedef struct { int u, v; } Edge;

/* ═══════════════════════════════════════════════════════════════════════════
 * COMPARATORS & INTERSECTION KERNELS
 * ═══════════════════════════════════════════════════════════════════════════ */

static int _cmp_int(const void *a, const void *b) {
    int ia = *(const int *)a;
    int ib = *(const int *)b;
    return (ia > ib) - (ia < ib);
}

static int _cmp_edge(const void *a, const void *b) {
    const Edge *ea = (const Edge *)a, *eb = (const Edge *)b;
    if (ea->u != eb->u) return (ea->u > eb->u) - (ea->u < eb->u);
    return (ea->v > eb->v) - (ea->v < eb->v);
}

static inline int _bsearch_int(const int *arr, int n, int key) {
    int lo = 0, hi = n;
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (arr[mid] < key) lo = mid + 1;
        else                hi = mid;
    }
    return lo;
}

/*
 * intersect_sorted() — Two-pointer sorted-list intersection.
 *   O(la + lb) time, O(1) extra space, sequential unit-stride access.
 */
static inline int64_t intersect_sorted(const int *a, int la,
                                        const int *b, int lb)
{
    int64_t count = 0;
    int i = 0, j = 0;
    while (i < la && j < lb) {
        if      (a[i] < b[j]) i++;
        else if (a[i] > b[j]) j++;
        else { count++; i++; j++; }
    }
    return count;
}

/*
 * intersect_binary() — Binary-search intersection (alternative kernel).
 *   Swaps so |a| <= |b|, then binary-searches each element of a in b.
 *   O(la * log lb) time, random memory accesses in b.
 */
static inline int64_t intersect_binary(const int *a, int la,
                                        const int *b, int lb)
{
    if (la > lb) {
        const int *tmp = a; int ltmp = la;
        a = b; la = lb; b = tmp; lb = ltmp;
    }
    int64_t count = 0;
    for (int i = 0; i < la; i++) {
        int lo = 0, hi = lb;
        int target = a[i];
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if      (b[mid] < target) lo = mid + 1;
            else if (b[mid] > target) hi = mid;
            else { count++; break; }
        }
    }
    return count;
}

/* ═══════════════════════════════════════════════════════════════════════════
 * TIMING & SUMMARY STATISTICS HELPERS
 * ═══════════════════════════════════════════════════════════════════════════ */

static inline double wall_time_monotonic(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
}

static void sort_doubles(double *arr, int n) {
    for (int i = 0; i < n - 1; i++) {
        for (int j = i + 1; j < n; j++) {
            if (arr[j] < arr[i]) {
                double tmp = arr[i];
                arr[i] = arr[j];
                arr[j] = tmp;
            }
        }
    }
}

typedef struct {
    double min_s;
    double median_s;
    double p90_s;
    double max_s;
} BenchStats;

static BenchStats compute_stats(const double *raw_times, int n) {
    double sorted[256];
    int m = (n < 256) ? n : 256;
    for (int i = 0; i < m; i++) sorted[i] = raw_times[i];
    sort_doubles(sorted, m);

    BenchStats st;
    st.min_s = sorted[0];
    st.max_s = sorted[m - 1];
    if (m % 2 == 1) {
        st.median_s = sorted[m / 2];
    } else {
        st.median_s = 0.5 * (sorted[m / 2 - 1] + sorted[m / 2]);
    }
    int p90_idx = (int)ceil(0.90 * m) - 1;
    if (p90_idx < 0) p90_idx = 0;
    if (p90_idx >= m) p90_idx = m - 1;
    st.p90_s = sorted[p90_idx];
    return st;
}

static void print_raw_samples(int threads, const double *raw_times, int n) {
    printf("[raw]  t=%d  runs=", threads);
    for (int i = 0; i < n; i++) {
        printf("%s%.6f", (i > 0 ? "," : ""), raw_times[i]);
    }
    printf("\n");
}

/* ═══════════════════════════════════════════════════════════════════════════
 * STEP 1 — LOAD EDGE LIST (SNAP format) & COMPACT VERTEX IDs
 *
 *   - Skips comment lines (prefix '#' or '%')
 *   - Treats graph as undirected: stores (u,v) and (v,u)
 *   - Removes self-loops and duplicate edges
 *   - Compacts sparse vertex IDs to dense [0, n_active - 1] while preserving
 *     relative vertex order (avoids empty rows from non-contiguous SNAP IDs)
 * ═══════════════════════════════════════════════════════════════════════════ */
static Edge *load_edges(const char *filename, int *out_n, int64_t *out_m)
{
    FILE *fp = fopen(filename, "r");
    if (!fp) { perror("fopen"); exit(EXIT_FAILURE); }

    int64_t cap = 1 << 20;
    Edge   *edges = (Edge *)malloc((size_t)cap * sizeof(Edge));
    if (!edges) { fputs("OOM\n", stderr); exit(EXIT_FAILURE); }

    int64_t cnt = 0;
    char    line[512];

    while (fgets(line, sizeof(line), fp)) {
        if (line[0] == '#' || line[0] == '%' || line[0] == '\n' || line[0] == '\r')
            continue;
        int u, v;
        if (sscanf(line, "%d %d", &u, &v) != 2) continue;
        if (u == v) continue; /* remove self-loops early */
        if (cnt + 2 > cap) {
            cap *= 2;
            edges = (Edge *)realloc(edges, (size_t)cap * sizeof(Edge));
            if (!edges) { fputs("OOM\n", stderr); exit(EXIT_FAILURE); }
        }
        edges[cnt++] = (Edge){u, v};
        edges[cnt++] = (Edge){v, u};
    }
    fclose(fp);

    if (cnt == 0) {
        *out_n = 0;
        *out_m = 0;
        return edges;
    }

    /* Sort and deduplicate symmetric directed edges */
    qsort(edges, (size_t)cnt, sizeof(Edge), _cmp_edge);
    int64_t out = 0;
    for (int64_t i = 0; i < cnt; i++) {
        if (i == 0 || edges[i].u != edges[i - 1].u || edges[i].v != edges[i - 1].v)
            edges[out++] = edges[i];
    }
    cnt = out;

    /* Extract sorted unique active vertex IDs in O(m) */
    int *uniq_ids = (int *)malloc((size_t)cnt * sizeof(int));
    if (!uniq_ids) { fputs("OOM\n", stderr); exit(EXIT_FAILURE); }
    int n_active = 0;
    for (int64_t i = 0; i < cnt; i++) {
        if (n_active == 0 || edges[i].u != uniq_ids[n_active - 1]) {
            uniq_ids[n_active++] = edges[i].u;
        }
    }

    /* Order-preserving compaction: original ID -> dense [0, n_active - 1] */
    int ui = 0;
    for (int64_t i = 0; i < cnt; i++) {
        while (uniq_ids[ui] < edges[i].u) ui++;
        edges[i].u = ui;
        edges[i].v = _bsearch_int(uniq_ids, n_active, edges[i].v);
    }

    free(uniq_ids);
    *out_n = n_active;
    *out_m = cnt;
    return edges;
}

/* ═══════════════════════════════════════════════════════════════════════════
 * STEP 2 — COHEN DEGREE ORDERING
 *
 *   Assigns each vertex a rank in [0,n) in non-decreasing degree order.
 *   Under this ordering, every triangle {a,b,c} with rank_a < rank_b < rank_c
 *   is counted exactly once: when i=rank_c, k=rank_b, common=rank_a.
 *
 *   Uses counting sort O(n + max_deg).
 * ═══════════════════════════════════════════════════════════════════════════ */
static void build_degree_rank(const Edge *edges, int64_t m, int n,
                              int *rank_of, int *perm)
{
    int *deg = (int *)calloc((size_t)n, sizeof(int));
    for (int64_t i = 0; i < m; i++) deg[edges[i].u]++;

    int max_deg = 0;
    for (int v = 0; v < n; v++) if (deg[v] > max_deg) max_deg = deg[v];

    int *bucket = (int *)calloc((size_t)(max_deg + 1), sizeof(int));
    for (int v = 0; v < n; v++) bucket[deg[v]]++;
    for (int d = 1; d <= max_deg; d++) bucket[d] += bucket[d - 1];
    int *sorted = (int *)malloc((size_t)n * sizeof(int));
    /* Reverse scan -> stable sort (tie-break by compacted vertex ID) */
    for (int v = n - 1; v >= 0; v--) sorted[--bucket[deg[v]]] = v;

    for (int r = 0; r < n; r++) {
        perm[r] = sorted[r];
        rank_of[sorted[r]] = r;
    }
    free(sorted);
    free(bucket);
    free(deg);
}

/* ═══════════════════════════════════════════════════════════════════════════
 * STEP 3 — BUILD L (strictly lower-triangular CSR under degree ordering)
 *
 *   Edge (u,v) -> L entry (rank_of[u], rank_of[v]) if rank_of[u] > rank_of[v]
 *   Each row of L is sorted ascending (required for intersection).
 * ═══════════════════════════════════════════════════════════════════════════ */
static CSRGraph *build_L(const Edge *edges, int64_t m, int n, const int *rank_of)
{
    CSRGraph *L = (CSRGraph *)malloc(sizeof(CSRGraph));
    L->n        = n;
    L->row_ptr  = (int *)calloc((size_t)(n + 1), sizeof(int));

    for (int64_t i = 0; i < m; i++) {
        int ru = rank_of[edges[i].u], rv = rank_of[edges[i].v];
        if (ru > rv) L->row_ptr[ru + 1]++;
    }
    for (int r = 1; r <= n; r++) L->row_ptr[r] += L->row_ptr[r - 1];
    L->nnz     = L->row_ptr[n];
    L->col_ind = (int *)malloc((size_t)(L->nnz > 0 ? L->nnz : 1) * sizeof(int));

    int *cur = (int *)malloc((size_t)(n > 0 ? n : 1) * sizeof(int));
    memcpy(cur, L->row_ptr, (size_t)n * sizeof(int));
    for (int64_t i = 0; i < m; i++) {
        int ru = rank_of[edges[i].u], rv = rank_of[edges[i].v];
        if (ru > rv) L->col_ind[cur[ru]++] = rv;
    }
    free(cur);

    for (int r = 0; r < n; r++) {
        int len = L->row_ptr[r + 1] - L->row_ptr[r];
        if (len > 1) qsort(&L->col_ind[L->row_ptr[r]], (size_t)len, sizeof(int), _cmp_int);
    }
    return L;
}

static void free_csr(CSRGraph *L) {
    if (!L) return;
    free(L->row_ptr);
    free(L->col_ind);
    free(L);
}

/* ═══════════════════════════════════════════════════════════════════════════
 * PREPROCESSING WRAPPER — called from main() of each variant
 * ═══════════════════════════════════════════════════════════════════════════ */
static CSRGraph *preprocess(const char *filename,
                            double *t_load, double *t_rank, double *t_build)
{
    double t0 = wall_time_monotonic();
    int n; int64_t m;
    Edge *edges = load_edges(filename, &n, &m);
    *t_load = wall_time_monotonic() - t0;

    t0 = wall_time_monotonic();
    int *rank_of = (int *)malloc((size_t)(n > 0 ? n : 1) * sizeof(int));
    int *perm    = (int *)malloc((size_t)(n > 0 ? n : 1) * sizeof(int));
    if (n > 0) build_degree_rank(edges, m, n, rank_of, perm);
    *t_rank = wall_time_monotonic() - t0;

    t0 = wall_time_monotonic();
    CSRGraph *L = build_L(edges, m, n, rank_of);
    *t_build = wall_time_monotonic() - t0;

    printf("[preprocess]  n=%-8d  m=%-10lld  nnz(L)=%-10lld\n",
           n, (long long)m, (long long)L->nnz);
    printf("[preprocess]  load=%.6fs  rank=%.6fs  build=%.6fs\n",
           *t_load, *t_rank, *t_build);

    free(edges);
    free(rank_of);
    free(perm);
    return L;
}

#endif /* TC_COMMON_H */
