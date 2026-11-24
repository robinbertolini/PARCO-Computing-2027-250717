/*
 * tc_omp_binary.c — VERSION 4: OpenMP + binary search intersection
 * ─────────────────────────────────────────────────────────────────────────────
 * Algorithm  : Cohen ordering + binary search intersection (ALTERNATIVE)
 * Parallelism: OpenMP dynamic scheduling (chunk=64)
 *
 * PURPOSE — Justified alternative (deliverable point 4):
 *   The deliverable slide says binary search is «useful as a comparison example
 *   for strongly imbalanced lengths». This version implements that alternative
 *   to test the hypothesis:
 *
 *   HYPOTHESIS: binary search is faster than two-pointer on graphs with
 *   power-law degree distributions because it only iterates over the shorter
 *   list (O(la·log lb) where la << lb), while two-pointer scans both lists
 *   (O(la + lb)).
 *
 * HOW IT DIFFERS from tc_omp_dynamic.c:
 *   ONLY intersect_binary() replaces intersect_sorted().
 *   Everything else (Cohen ordering, CSR, OpenMP parallel region, reduction,
 *   schedule) is IDENTICAL. This isolates the intersection kernel as the
 *   sole independent variable.
 *
 * EXPECTED RESULT (spoiler — see report §5):
 *   The hypothesis is REFUTED. Two-pointer is faster on ALL tested graphs,
 *   up to 5.76x on ca-AstroPh. Reason: sequential unit-stride access in
 *   two-pointer exploits the hardware prefetcher; binary search causes
 *   irregular cache misses in the longer list.
 *
 * Build:
 *   gcc -O3 -std=c11 -fopenmp tc_omp_binary.c -o tc_omp_binary
 *
 * Run:
 *   OMP_PROC_BIND=close OMP_PLACES=cores ./tc_omp_binary <graph.txt> [threads]
 * ─────────────────────────────────────────────────────────────────────────────
 */

#include "tc_common.h"
#include <omp.h>

#define OMP_CHUNK 64

/* ─── ALTERNATIVE KERNEL: binary search ─────────────────────────────────── */

/*
 * intersect_binary()
 *   Counts |A ∩ B| where |A| ≤ |B| (swap enforced by the if below).
 *   For each element in the shorter list A, binary-searches in B.
 *   O(la · log lb) time.
 *
 *   Cache behaviour: sequential in A (good), random jumps in B (bad).
 *   Each binary search on B touches O(log lb) distinct cache lines,
 *   none of which are likely to be in cache from the previous search
 *   (unless B is very short and fits entirely in L1).
 */
static inline int64_t intersect_binary(const int *a, int la,
                                        const int *b, int lb)
{
    /* Ensure a is the shorter list */
    if (la > lb) {
        const int *tmp = a; int ltmp = la;
        a = b; la = lb; b = tmp; lb = ltmp;
    }
    int64_t count = 0;
    for (int i = 0; i < la; i++) {
        int lo = 0, hi = lb;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if      (b[mid] < a[i]) lo = mid + 1;
            else if (b[mid] > a[i]) hi = mid;
            else { count++; break; }
        }
    }
    return count;
}

/* ─── PARALLEL COUNTING KERNEL (identical structure to tc_omp_dynamic) ───── */

static int64_t count_triangles_omp_binary(const CSRGraph *L, int nthreads)
{
    int64_t total = 0;
    int n = L->n;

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
                /* ← only difference from tc_omp_dynamic: binary instead of sorted */
                total += intersect_binary(i_row, i_len, k_row, k_len);
            }
        }
    }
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

    printf("══════════════════════════════════════════════════════════\n");
    printf("  Triangle Counting  —  OpenMP + BINARY SEARCH (alternative)\n");
    printf("  Graph: %s   max_threads: %d\n", argv[1], max_threads);
    printf("══════════════════════════════════════════════════════════\n");

    double t_load, t_rank, t_build;
    CSRGraph *L = preprocess(argv[1], &t_load, &t_rank, &t_build);

    printf("\n%-8s  %-12s  %-10s  %-10s  %-10s\n",
           "Threads", "Triangles", "Min(s)", "Median(s)", "Speedup");
    printf("%-8s  %-12s  %-10s  %-10s  %-10s\n",
           "──────","──────────","──────","────────","───────");

    double t_serial_min = -1.0;
    int64_t ref_count = 0;

    for (int t = 1; t <= max_threads; t *= 2) {
        (void)count_triangles_omp_binary(L, t);

        double times[BENCH_RUNS];
        int64_t cnt = 0;
        for (int r = 0; r < BENCH_RUNS; r++) {
            double t0 = omp_get_wtime();
            cnt = count_triangles_omp_binary(L, t);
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
