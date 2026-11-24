/*
 * tc_common.h
 * ─────────────────────────────────────────────────────────────────────────────
 * Shared types, data structures, and preprocessing routines
 * included by ALL triangle counting variants.
 *
 * Compile with: -std=c11  (no other flags needed just for this header)
 * ─────────────────────────────────────────────────────────────────────────────
 */

#ifndef TC_COMMON_H
#define TC_COMMON_H

/* Required for clock_gettime / CLOCK_MONOTONIC on glibc */
#define _POSIX_C_SOURCE 200809L

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

/* ═══════════════════════════════════════════════════════════════════════════
 * DATA STRUCTURES
 * ═══════════════════════════════════════════════════════════════════════════ */

/*
 * CSRGraph — Compressed Sparse Row graph.
 *
 *   row_ptr[i] .. row_ptr[i+1]-1  →  column indices of row i in col_ind[]
 *   col_ind[row_ptr[i] .. ]       →  sorted ascending (required for two-pointer)
 *
 * After build_L() this represents the strictly lower-triangular part of A
 * under Cohen's degree ordering.
 */
typedef struct {
    int     n;        /* number of vertices                     */
    int64_t nnz;      /* number of stored edges  (nnz(L) = m)   */
    int    *row_ptr;  /* size n+1, prefix-sum of row degrees     */
    int    *col_ind;  /* size nnz, sorted column indices per row */
} CSRGraph;

/* Raw undirected edge (used only during I/O and preprocessing) */
typedef struct { int u, v; } Edge;

/* ═══════════════════════════════════════════════════════════════════════════
 * UTILITY
 * ═══════════════════════════════════════════════════════════════════════════ */

static int _cmp_int(const void *a, const void *b) {
    return (*(const int *)a - *(const int *)b);
}
static int _cmp_edge(const void *a, const void *b) {
    const Edge *ea = (const Edge *)a, *eb = (const Edge *)b;
    if (ea->u != eb->u) return ea->u - eb->u;
    return ea->v - eb->v;
}

/* ═══════════════════════════════════════════════════════════════════════════
 * STEP 1 — LOAD EDGE LIST (SNAP format)
 *
 *   - Skips comment lines (prefix '#' or '%')
 *   - Treats graph as undirected: stores (u,v) and (v,u)
 *   - Auto-detects 1-based IDs and converts to 0-based
 *   - Removes self-loops and duplicate edges
 * ═══════════════════════════════════════════════════════════════════════════ */
static Edge *load_edges(const char *filename, int *out_n, int64_t *out_m)
{
    FILE *fp = fopen(filename, "r");
    if (!fp) { perror("fopen"); exit(EXIT_FAILURE); }

    int64_t cap = 1 << 20;
    Edge   *edges = (Edge *)malloc(cap * 2 * sizeof(Edge));
    if (!edges) { fputs("OOM\n", stderr); exit(EXIT_FAILURE); }

    int64_t cnt = 0;
    int     max_id = 0, min_id = INT32_MAX;
    char    line[256];

    while (fgets(line, sizeof(line), fp)) {
        if (line[0] == '#' || line[0] == '%' || line[0] == '\n') continue;
        int u, v;
        if (sscanf(line, "%d %d", &u, &v) != 2) continue;
        if (u < min_id) min_id = u;
        if (v < min_id) min_id = v;
        if (u > max_id) max_id = u;
        if (v > max_id) max_id = v;
        if (cnt + 2 > cap) {
            cap *= 2;
            edges = (Edge *)realloc(edges, cap * sizeof(Edge));
            if (!edges) { fputs("OOM\n", stderr); exit(EXIT_FAILURE); }
        }
        edges[cnt++] = (Edge){u, v};
        edges[cnt++] = (Edge){v, u};  /* undirected: symmetric copy */
    }
    fclose(fp);

    /* 1-based → 0-based */
    if (min_id == 1) {
        for (int64_t i = 0; i < cnt; i++) { edges[i].u--; edges[i].v--; }
        max_id--;
    }

    /* Remove self-loops */
    int64_t out = 0;
    for (int64_t i = 0; i < cnt; i++)
        if (edges[i].u != edges[i].v) edges[out++] = edges[i];
    cnt = out;

    /* Sort and deduplicate */
    qsort(edges, cnt, sizeof(Edge), _cmp_edge);
    out = 0;
    for (int64_t i = 0; i < cnt; i++)
        if (i == 0 || edges[i].u != edges[i-1].u || edges[i].v != edges[i-1].v)
            edges[out++] = edges[i];
    cnt = out;

    *out_n = max_id + 1;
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
 *   Uses counting sort O(n + max_deg) instead of qsort O(n log n).
 * ═══════════════════════════════════════════════════════════════════════════ */
static void build_degree_rank(const Edge *edges, int64_t m, int n,
                               int *rank_of, int *perm)
{
    int *deg = (int *)calloc(n, sizeof(int));
    for (int64_t i = 0; i < m; i++) deg[edges[i].u]++;

    int max_deg = 0;
    for (int v = 0; v < n; v++) if (deg[v] > max_deg) max_deg = deg[v];

    int *bucket = (int *)calloc(max_deg + 1, sizeof(int));
    for (int v = 0; v < n; v++) bucket[deg[v]]++;
    for (int d = 1; d <= max_deg; d++) bucket[d] += bucket[d-1];
    int *sorted = (int *)malloc(n * sizeof(int));
    /* Reverse scan → stable sort (tie-break by original vertex ID) */
    for (int v = n-1; v >= 0; v--) sorted[--bucket[deg[v]]] = v;

    for (int r = 0; r < n; r++) {
        perm[r]          = sorted[r];
        rank_of[sorted[r]] = r;
    }
    free(sorted); free(bucket); free(deg);
}

/* ═══════════════════════════════════════════════════════════════════════════
 * STEP 3 — BUILD L (strictly lower-triangular CSR under degree ordering)
 *
 *   Edge (u,v) → L entry (rank_of[u], rank_of[v])  if rank_of[u] > rank_of[v]
 *   Each row of L is sorted ascending (required for two-pointer intersection).
 * ═══════════════════════════════════════════════════════════════════════════ */
static CSRGraph *build_L(const Edge *edges, int64_t m, int n, const int *rank_of)
{
    CSRGraph *L   = (CSRGraph *)malloc(sizeof(CSRGraph));
    L->n          = n;
    L->row_ptr    = (int *)calloc(n + 1, sizeof(int));

    for (int64_t i = 0; i < m; i++) {
        int ru = rank_of[edges[i].u], rv = rank_of[edges[i].v];
        if (ru > rv) L->row_ptr[ru + 1]++;
    }
    for (int r = 1; r <= n; r++) L->row_ptr[r] += L->row_ptr[r-1];
    L->nnz     = L->row_ptr[n];
    L->col_ind = (int *)malloc(L->nnz * sizeof(int));

    int *cur = (int *)malloc(n * sizeof(int));
    memcpy(cur, L->row_ptr, n * sizeof(int));
    for (int64_t i = 0; i < m; i++) {
        int ru = rank_of[edges[i].u], rv = rank_of[edges[i].v];
        if (ru > rv) L->col_ind[cur[ru]++] = rv;
    }
    free(cur);

    for (int r = 0; r < n; r++) {
        int len = L->row_ptr[r+1] - L->row_ptr[r];
        if (len > 1) qsort(&L->col_ind[L->row_ptr[r]], len, sizeof(int), _cmp_int);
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
    struct timespec t0, t1;

    clock_gettime(CLOCK_MONOTONIC, &t0);
    int n; int64_t m;
    Edge *edges = load_edges(filename, &n, &m);
    clock_gettime(CLOCK_MONOTONIC, &t1);
    *t_load = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec)*1e-9;

    clock_gettime(CLOCK_MONOTONIC, &t0);
    int *rank_of = (int *)malloc(n * sizeof(int));
    int *perm    = (int *)malloc(n * sizeof(int));
    build_degree_rank(edges, m, n, rank_of, perm);
    clock_gettime(CLOCK_MONOTONIC, &t1);
    *t_rank = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec)*1e-9;

    clock_gettime(CLOCK_MONOTONIC, &t0);
    CSRGraph *L = build_L(edges, m, n, rank_of);
    clock_gettime(CLOCK_MONOTONIC, &t1);
    *t_build = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec)*1e-9;

    printf("[preprocess]  n=%-8d  m=%-10lld  nnz(L)=%-10lld\n",
           n, (long long)m, (long long)L->nnz);
    printf("[preprocess]  load=%.3fs  rank=%.3fs  build=%.3fs\n",
           *t_load, *t_rank, *t_build);

    free(edges); free(rank_of); free(perm);
    return L;
}

#endif /* TC_COMMON_H */
