/*
 * tc_omp_static.c — VERSION 3: OpenMP parallel, static scheduling
 * ─────────────────────────────────────────────────────────────────────────────
 * Algorithm  : Cohen ordering + two-pointer intersection
 * Parallelism: OpenMP, outer loop over rows of L
 * Schedule   : static — deterministic, zero runtime overhead
 *
 * WHY have a static version?
 *   Static is the cheapest possible schedule: row i goes to thread (i/chunk) mod P
 *   with no queue, no lock, no atomic. It is the right choice when:
 *     - Work per row is uniform (all rows have similar length)
 *     - The graph has a regular structure (grids, lattices, random Erdős–Rényi)
 *   It is the WRONG choice for power-law graphs (social networks, citation graphs)
 *   because hub rows (high degree) cost 100x more than leaf rows.
 *
 *   This version exists to DEMONSTRATE the scheduling hypothesis:
 *   "dynamic beats static on skewed-degree graphs, parity on uniform graphs."
 *
 * DATA SHARING: identical to tc_omp_dynamic.c (see that file for full notes).
 *
 * Build:
 *   gcc -O3 -std=c11 -fopenmp tc_omp_static.c -o tc_omp_static
 *
 * Run:
 *   OMP_PROC_BIND=close OMP_PLACES=cores ./tc_omp_static <graph.txt> [threads]
 * ─────────────────────────────────────────────────────────────────────────────
 */

#include "tc_common.h"
#include <omp.h>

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

static int64_t count_triangles_omp_static(const CSRGraph *L, int nthreads)
{
    int64_t total = 0;
    int n = L->n;

    /*
     * schedule(static): divides n rows into P contiguous blocks of size n/P,
     * assigned at compile-open time with no runtime queue.
     * Thread t gets rows [t*(n/P), (t+1)*(n/P)).
     * With remainder: first (n % P) threads get one extra row.
     * Zero overhead — but no load balancing.
     */
    #pragma omp parallel num_threads(nthreads) reduction(+:total)
    {
        #pragma omp for schedule(static)
        for (int i = 0; i < n; i++) {
            int  i_start = L->row_ptr[i];
            int  i_end   = L->row_ptr[i + 1];
            int  i_len   = i_end - i_start;
            if (i_len == 0) continue;
            const int *i_row = &L->col_ind[i_start];

            for (int idx = i_start; idx < i_end; idx++) {
                int k     = L->col_ind[idx];
                int k_len = L->row_ptr[k+1] - L->row_ptr[k];
                if (k_len == 0) continue;
                const int *k_row = &L->col_ind[L->row_ptr[k]];
                total += intersect_sorted(i_row, i_len, k_row, k_len);
            }
        }
    }
    return total;
}

#define BENCH_RUNS 7

int main(int argc, char **argv)
{
    if (argc < 2) {
        fprintf(stderr, "Usage: %s <graph.txt> [max_threads]\n", argv[0]);
        return EXIT_FAILURE;
    }
    int max_threads = omp_get_max_threads();
    if (argc >= 3) max_threads = atoi(argv[2]);

    printf("══════════════════════════════════════════════════\n");
    printf("  Triangle Counting  —  OpenMP STATIC scheduling\n");
    printf("  Graph: %s   max_threads: %d\n", argv[1], max_threads);
    printf("══════════════════════════════════════════════════\n");

    double t_load, t_rank, t_build;
    CSRGraph *L = preprocess(argv[1], &t_load, &t_rank, &t_build);

    printf("\n%-8s  %-12s  %-10s  %-10s  %-10s\n",
           "Threads", "Triangles", "Min(s)", "Median(s)", "Speedup");
    printf("%-8s  %-12s  %-10s  %-10s  %-10s\n",
           "──────","──────────","──────","────────","───────");

    double t_serial_min = -1.0;
    int64_t ref_count = 0;

    for (int t = 1; t <= max_threads; t *= 2) {
        (void)count_triangles_omp_static(L, t);

        double times[BENCH_RUNS];
        int64_t cnt = 0;
        for (int r = 0; r < BENCH_RUNS; r++) {
            double t0 = omp_get_wtime();
            cnt = count_triangles_omp_static(L, t);
            times[r] = omp_get_wtime() - t0;
        }
        for (int i = 0; i < BENCH_RUNS-1; i++)
            for (int j = i+1; j < BENCH_RUNS; j++)
                if (times[j] < times[i]) { double tmp=times[i]; times[i]=times[j]; times[j]=tmp; }

        if (t == 1) { t_serial_min = times[0]; ref_count = cnt; }
        if (cnt != ref_count)
            fprintf(stderr, "ERROR thread=%d: %lld ≠ %lld\n",
                    t, (long long)cnt, (long long)ref_count);

        double speedup = t_serial_min / times[0];
        double eff     = speedup / t * 100.0;
        printf("%-8d  %-12lld  %-10.4f  %-10.4f  %.3fx (eff %.1f%%)\n",
               t, (long long)cnt, times[0], times[BENCH_RUNS/2], speedup, eff);
    }
    free_csr(L);
    return EXIT_SUCCESS;
}
