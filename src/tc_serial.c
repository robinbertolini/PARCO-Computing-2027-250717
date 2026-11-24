/*
 * tc_serial.c — VERSION 1: Serial baseline
 * ─────────────────────────────────────────────────────────────────────────────
 * Algorithm : Cohen degree ordering + two-pointer sorted-list intersection
 * Parallelism: NONE — single thread reference implementation
 *
 * Purpose   : Establish the correct triangle count and the serial T1 baseline
 *             against which all parallel versions are compared.
 *
 * Build:
 *   gcc -O3 -std=c11 -Wall tc_serial.c -o tc_serial
 *
 * Run:
 *   ./tc_serial <graph.txt>
 * ─────────────────────────────────────────────────────────────────────────────
 */

#include "tc_common.h"

/* ─── KERNEL: two-pointer sorted intersection ───────────────────────────── */

/*
 * intersect_sorted()
 *   Counts |A ∩ B| for two sorted integer arrays.
 *   O(la + lb) time, O(1) extra space.
 *   Unit-stride access on both lists → prefetcher-friendly, vectorisable.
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

/* ─── COUNTING KERNEL ───────────────────────────────────────────────────── */

/*
 * count_triangles_serial()
 *   For each row i in L (vertex of highest rank in the triangle):
 *     for each k in row i (vertex of middle rank):
 *       count += |row_i(L) ∩ row_k(L)|
 *   Each element in the intersection is the lowest-rank vertex closing the triangle.
 *   Every triangle {a,b,c} with rank_a < rank_b < rank_c is counted exactly once.
 */
static int64_t count_triangles_serial(const CSRGraph *L)
{
    int64_t total = 0;
    int n = L->n;

    for (int i = 0; i < n; i++) {
        int  i_start = L->row_ptr[i];
        int  i_end   = L->row_ptr[i + 1];
        int  i_len   = i_end - i_start;
        if (i_len == 0) continue;
        const int *i_row = &L->col_ind[i_start];

        for (int idx = i_start; idx < i_end; idx++) {
            int k     = L->col_ind[idx];   /* k < i by construction of L */
            int k_len = L->row_ptr[k+1] - L->row_ptr[k];
            if (k_len == 0) continue;
            const int *k_row = &L->col_ind[L->row_ptr[k]];

            total += intersect_sorted(i_row, i_len, k_row, k_len);
        }
    }
    return total;
}

/* ─── BENCHMARK HARNESS ─────────────────────────────────────────────────── */

#define BENCH_RUNS 7

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <graph.txt>\n", argv[0]);
        return EXIT_FAILURE;
    }

    printf("══════════════════════════════════════════════════\n");
    printf("  Triangle Counting  —  Serial (two-pointer)\n");
    printf("  Graph: %s\n", argv[1]);
    printf("══════════════════════════════════════════════════\n");

    double t_load, t_rank, t_build;
    CSRGraph *L = preprocess(argv[1], &t_load, &t_rank, &t_build);

    /* Warm-up (not timed): pre-populates cache and page table */
    (void)count_triangles_serial(L);

    double times[BENCH_RUNS];
    int64_t triangles = 0;

    for (int r = 0; r < BENCH_RUNS; r++) {
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        triangles = count_triangles_serial(L);
        clock_gettime(CLOCK_MONOTONIC, &t1);
        times[r] = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec)*1e-9;
    }

    /* Sort times to compute min and median */
    for (int i = 0; i < BENCH_RUNS-1; i++)
        for (int j = i+1; j < BENCH_RUNS; j++)
            if (times[j] < times[i]) { double tmp=times[i]; times[i]=times[j]; times[j]=tmp; }

    double t_min    = times[0];
    double t_median = times[BENCH_RUNS / 2];
    double t_p90    = times[(int)(BENCH_RUNS * 0.9)];

    printf("\n[result]  triangles = %lld\n", (long long)triangles);
    printf("[timing]  runs=%d  min=%.4fs  median=%.4fs  p90=%.4fs\n",
           BENCH_RUNS, t_min, t_median, t_p90);

    free_csr(L);
    return EXIT_SUCCESS;
}
