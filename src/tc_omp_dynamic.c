/*
 * tc_omp_dynamic.c — VERSION 2: OpenMP parallel, dynamic scheduling
 * ─────────────────────────────────────────────────────────────────────────────
 * Algorithm  : Cohen ordering + two-pointer intersection (same as serial)
 * Parallelism: OpenMP, outer loop over rows of L
 * Schedule   : dynamic — adapts to power-law degree distributions
 *
 * DATA SHARING (Foster PCAM):
 *   L (CSRGraph)   → shared, read-only: no race possible
 *   i              → private (loop variable, automatic in omp for)
 *   i_row, k_row   → private (stack pointers, re-derived each iteration)
 *   total          → reduction(+): each thread keeps a private partial sum;
 *                    runtime combines all partial sums at the implicit barrier
 *                    after the loop, using atomic operations or tree-reduction.
 *
 * WHY dynamic scheduling?
 *   Real graphs follow power-law degree distributions: hub vertices produce
 *   long rows in L, leaf vertices produce empty rows. Static scheduling
 *   would assign an unequal share of work to each thread (the thread that
 *   gets the hub rows finishes last, stalling all others at the barrier).
 *   Dynamic scheduling assigns chunks of CHUNK rows on demand: a thread that
 *   finishes early immediately picks up the next chunk from the shared queue.
 *
 * CHUNK SIZE trade-off:
 *   Small chunk (1)  → perfect load balance, high queue-lock overhead
 *   Large chunk (256)→ low overhead, may leave some threads idle at the end
 *   Default 64 is a reasonable middle ground for the graphs used here.
 *   Override at compile time: -DOMP_CHUNK=128
 *
 * Build:
 *   gcc -O3 -std=c11 -fopenmp tc_omp_dynamic.c -o tc_omp_dynamic
 *   gcc -O3 -std=c11 -fopenmp -DOMP_CHUNK=1   tc_omp_dynamic.c -o tc_omp_dyn1
 *   gcc -O3 -std=c11 -fopenmp -DOMP_CHUNK=256 tc_omp_dynamic.c -o tc_omp_dyn256
 *
 * Run:
 *   OMP_PROC_BIND=close OMP_PLACES=cores ./tc_omp_dynamic <graph.txt> [threads]
 * ─────────────────────────────────────────────────────────────────────────────
 */

#include "tc_common.h"
#include <omp.h>

#ifndef OMP_CHUNK
#define OMP_CHUNK 64
#endif

/* ─── KERNEL: two-pointer (identical to serial version) ─────────────────── */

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

/* ─── PARALLEL COUNTING KERNEL ──────────────────────────────────────────── */

static int64_t count_triangles_omp(const CSRGraph *L, int nthreads)
{
    int64_t total = 0;
    int n = L->n;

    /*
     * #pragma omp parallel num_threads(nthreads) reduction(+:total)
     *   → forks nthreads worker threads; each gets a private copy of `total`
     *     initialised to 0 (the identity for addition).
     *
     * #pragma omp for schedule(dynamic, OMP_CHUNK)
     *   → distributes iterations of the outer loop dynamically in chunks of
     *     OMP_CHUNK rows. Iterations of the inner loop (over idx) are NOT
     *     parallelised — they belong to the same task as row i.
     *
     * At the closing } of the parallel block:
     *   - implicit barrier: all threads must arrive before any continues
     *   - reduction combines private totals into the shared `total`
     */
    #pragma omp parallel num_threads(nthreads) reduction(+:total)
    {
        #pragma omp for schedule(dynamic, OMP_CHUNK)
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
    } /* implicit barrier + reduction here */

    return total;
}

/* ─── BENCHMARK HARNESS ─────────────────────────────────────────────────── */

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
    printf("  Triangle Counting  —  OpenMP dynamic (chunk=%d)\n", OMP_CHUNK);
    printf("  Graph: %s   max_threads: %d\n", argv[1], max_threads);
    printf("══════════════════════════════════════════════════\n");

    double t_load, t_rank, t_build;
    CSRGraph *L = preprocess(argv[1], &t_load, &t_rank, &t_build);

    printf("\n%-8s  %-12s  %-10s  %-10s  %-10s  %-10s\n",
           "Threads", "Triangles", "Min(s)", "Median(s)", "P90(s)", "Speedup");
    printf("%-8s  %-12s  %-10s  %-10s  %-10s  %-10s\n",
           "──────", "──────────", "──────", "────────", "──────", "───────");

    double t_serial_min = -1.0;
    int64_t ref_count = 0;

    for (int t = 1; t <= max_threads; t *= 2) {
        /* warm-up */
        (void)count_triangles_omp(L, t);

        double times[BENCH_RUNS];
        int64_t cnt = 0;
        for (int r = 0; r < BENCH_RUNS; r++) {
            double t0 = omp_get_wtime();
            cnt = count_triangles_omp(L, t);
            times[r] = omp_get_wtime() - t0;
        }

        /* sort for min/median/p90 */
        for (int i = 0; i < BENCH_RUNS-1; i++)
            for (int j = i+1; j < BENCH_RUNS; j++)
                if (times[j] < times[i]) { double tmp=times[i]; times[i]=times[j]; times[j]=tmp; }

        double t_min    = times[0];
        double t_median = times[BENCH_RUNS/2];
        double t_p90    = times[(int)(BENCH_RUNS*0.9)];

        if (t == 1) { t_serial_min = t_min; ref_count = cnt; }

        /* Correctness guard */
        if (cnt != ref_count)
            fprintf(stderr, "ERROR: thread=%d → %lld ≠ ref %lld\n",
                    t, (long long)cnt, (long long)ref_count);

        double speedup = (t_serial_min > 0) ? t_serial_min / t_min : 1.0;
        double eff     = speedup / t * 100.0;

        printf("%-8d  %-12lld  %-10.4f  %-10.4f  %-10.4f  %.3fx (eff %.1f%%)\n",
               t, (long long)cnt, t_min, t_median, t_p90, speedup, eff);
    }

    free_csr(L);
    return EXIT_SUCCESS;
}
