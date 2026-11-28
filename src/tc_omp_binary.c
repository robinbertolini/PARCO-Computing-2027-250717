/*
 * tc_omp_binary.c — VERSION 4: OpenMP + binary-search intersection (alternative)
 * ─────────────────────────────────────────────────────────────────────────────
 * Algorithm  : Cohen ordering + binary-search intersection
 * Parallelism: OpenMP dynamic scheduling (chunk=64)
 *
 * Isolates the intersection kernel as the sole independent variable compared
 * with tc_omp_dynamic.c.
 * ─────────────────────────────────────────────────────────────────────────────
 */

#include "tc_common.h"
#include <omp.h>

#ifndef OMP_CHUNK
#define OMP_CHUNK 64
#endif

static int64_t count_triangles_omp_binary(const CSRGraph *L, int nthreads)
{
    int64_t total = 0;
    int n = L->n;

    #pragma omp parallel num_threads(nthreads) reduction(+:total)
    {
        #pragma omp for schedule(dynamic, OMP_CHUNK)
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
                total += intersect_binary(i_row, i_len, k_row, k_len);
            }
        }
    }
    return total;
}

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <graph.txt> [max_threads] [--single]\n", argv[0]);
        return EXIT_FAILURE;
    }
    int max_threads = omp_get_max_threads();
    if (argc >= 3) max_threads = atoi(argv[2]);
    int single_t = (argc >= 4 && strcmp(argv[3], "--single") == 0);

    printf("==========================================================\n");
    printf("  Triangle Counting  -  OpenMP + BINARY SEARCH (chunk=%d)\n", OMP_CHUNK);
    printf("  Graph: %s   max_threads: %d   runs: %d\n", argv[1], max_threads, BENCH_RUNS);
    printf("==========================================================\n");

    double t_load, t_rank, t_build;
    CSRGraph *L = preprocess(argv[1], &t_load, &t_rank, &t_build);

    printf("\n%-8s  %-12s  %-10s  %-10s  %-10s  %-10s  %-10s\n",
           "Threads", "Triangles", "Min(s)", "Median(s)", "P90(s)", "Max(s)", "Speedup(med)");
    printf("%-8s  %-12s  %-10s  %-10s  %-10s  %-10s  %-10s\n",
           "-------", "----------", "------", "---------", "------", "------", "------------");

    double t_p1_med = -1.0;
    int64_t ref_count = 0;

    int start_t = single_t ? max_threads : 1;
    for (int t = start_t; t <= max_threads; t = (single_t ? max_threads + 1 : t * 2)) {
        int64_t wcnt = count_triangles_omp_binary(L, t);
        if (t == start_t) ref_count = wcnt;

        double times[BENCH_RUNS];
        int64_t cnt = 0;
        for (int r = 0; r < BENCH_RUNS; r++) {
            double t0 = omp_get_wtime();
            cnt = count_triangles_omp_binary(L, t);
            times[r] = omp_get_wtime() - t0;
            if (cnt != ref_count) {
                fprintf(stderr, "ERROR thread=%d run=%d: %lld != %lld\n",
                        t, r, (long long)cnt, (long long)ref_count);
            }
        }

        BenchStats st = compute_stats(times, BENCH_RUNS);
        if (t == start_t) t_p1_med = st.median_s;

        double speedup = (t_p1_med > 0.0 && st.median_s > 0.0) ? (t_p1_med / st.median_s) : 1.0;
        double eff     = speedup / t * 100.0;
        printf("%-8d  %-12lld  %-10.6f  %-10.6f  %-10.6f  %-10.6f  %.3fx (eff %.1f%%)\n",
               t, (long long)cnt, st.min_s, st.median_s, st.p90_s, st.max_s, speedup, eff);
        print_raw_samples(t, times, BENCH_RUNS);
    }

    free_csr(L);
    return EXIT_SUCCESS;
}
