/*
 * tc_serial.c — VERSION 1: Pure sequential baseline (no OpenMP)
 * ─────────────────────────────────────────────────────────────────────────────
 * Algorithm : Cohen degree ordering + two-pointer sorted-list intersection
 * Parallelism: NONE — single-thread reference compiled without -fopenmp
 *
 * Purpose   : Establish the exact triangle count and the pure sequential T_serial
 *             baseline (without any OpenMP fork/schedule overhead) for absolute
 *             speedup and COST evaluation.
 * ─────────────────────────────────────────────────────────────────────────────
 */

#include "tc_common.h"

static int64_t count_triangles_serial(const CSRGraph *L)
{
    int64_t total = 0;
    int n = L->n;

    for (int i = 0; i < n; i++) {
        int i_start = L->row_ptr[i];
        int i_end   = L->row_ptr[i + 1];
        int i_len   = i_end - i_start;
        if (i_len == 0) continue;
        const int *i_row = &L->col_ind[i_start];

        for (int idx = i_start; idx < i_end; idx++) {
            int k     = L->col_ind[idx];
            int k_len = L->row_ptr[k + 1] - L->row_ptr[k];
            if (k_len == 0) continue;
            const int *k_row = &L->col_ind[L->row_ptr[k]];

            total += intersect_sorted(i_row, i_len, k_row, k_len);
        }
    }
    return total;
}

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <graph.txt>\n", argv[0]);
        return EXIT_FAILURE;
    }

    printf("==================================================\n");
    printf("  Triangle Counting  -  Serial (two-pointer)\n");
    printf("  Graph: %s   runs: %d (+1 warmup)\n", argv[1], BENCH_RUNS);
    printf("==================================================\n");

    double t_load, t_rank, t_build;
    CSRGraph *L = preprocess(argv[1], &t_load, &t_rank, &t_build);

    /* Warm-up (not timed) */
    int64_t ref_count = count_triangles_serial(L);

    double times[BENCH_RUNS];
    int64_t triangles = 0;

    for (int r = 0; r < BENCH_RUNS; r++) {
        double t0 = wall_time_monotonic();
        triangles = count_triangles_serial(L);
        times[r] = wall_time_monotonic() - t0;
        if (triangles != ref_count) {
            fprintf(stderr, "ERROR: run=%d -> %lld != ref %lld\n",
                    r, (long long)triangles, (long long)ref_count);
        }
    }

    BenchStats st = compute_stats(times, BENCH_RUNS);

    printf("\n[result]  triangles = %lld\n", (long long)triangles);
    printf("[timing]  runs=%d  min=%.6fs  median=%.6fs  p90=%.6fs  max=%.6fs\n",
           BENCH_RUNS, st.min_s, st.median_s, st.p90_s, st.max_s);
    print_raw_samples(1, times, BENCH_RUNS);

    free_csr(L);
    return EXIT_SUCCESS;
}
