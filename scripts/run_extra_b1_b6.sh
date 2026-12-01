#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# scripts/run_extra_b1_b6.sh
# Runs ALL remaining cluster experiments (B1-B10) in ONE clean, isolated run:
#   - Resets results/*.tsv so no previous/concurrent job data mixes in
#   - B1: Multi-NUMA close vs spread (cpuset + OMP_DISPLAY_AFFINITY verification)
#   - B2: High-sample CI runs (BENCH_RUNS=50) on all 6 graphs
#   - B3/B5: perf (if permitted) or Valgrind cachegrind compiled with -march=x86-64
#            (avoids AVX-512 SIGILL inside Valgrind)
#   - B4: Serial vs OpenMP p=1 isolation (tc_serial, tc_serial_ompflag, OMP_PROC_BIND=false)
#   - B6/B7: STREAM memory bandwidth + SIMD FMA peak FLOP/s microbenchmark
#   - B8/B9/B10: Frequency/turbo, numactl --membind=0, full env_info_extra.txt
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail
mkdir -p results results/figures

# IMPORTANT: Ensure no other benchmark job is writing into results/ concurrently!
rm -f results/exp*.tsv results/raw_samples.tsv results/ci_summary.tsv \
      results/table_scaling.tsv results/table_scaling.tex results/summary_metrics.tsv

echo "=================================================================="
echo "B8/B9/B10: ENVIRONMENT, NUMA, FREQUENCY, OMP VARS"
echo "=================================================================="
{
    echo "=== HOSTNAME & DATE ==="
    hostname; date -Iseconds
    echo ""
    echo "=== CPU & NUMA TOPOLOGY ==="
    lscpu | grep -E "Model name|Socket|NUMA|CPU\(s\)|Thread|Core|MHz" || true
    numactl --hardware 2>/dev/null || echo "numactl unavailable"
    grep -E "Cpus_allowed_list|Mems_allowed_list" /proc/self/status 2>/dev/null || true
    for nd in /sys/devices/system/node/node*/cpulist; do
        [ -f "$nd" ] && echo "$(dirname "$nd" | xargs basename): $(cat "$nd")"
    done
    echo ""
    echo "=== COMPILER & FLAGS ==="
    gcc --version | head -n 1
    echo "CFLAGS=-O3 -std=c11 -Wall -Wextra -march=native -fopenmp -lm"
    echo ""
    echo "=== OMP ENV ==="
    env | grep -E "^OMP_" || echo "(no OMP_* exported at start)"
    echo ""
    echo "=== CPU FREQUENCY / TURBO (B8) ==="
    cpupower frequency-info 2>/dev/null || echo "cpupower unavailable (unprivileged job)"
    cat /sys/devices/system/cpu/cpufreq/policy*/scaling_governor 2>/dev/null | sort -u || true
    cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || true
    grep -m 8 "cpu MHz" /proc/cpuinfo 2>/dev/null || true
    echo ""
    echo "=== GIT REVISION ==="
    git rev-parse HEAD 2>/dev/null || echo "not a git repo"
} | tee results/env_info_extra.txt
cp results/env_info_extra.txt results/env_info.txt

echo ""
echo "=================================================================="
echo "B2: REBUILD WITH BENCH_RUNS=50 FOR NARROW 95% CI"
echo "=================================================================="
make clean && make RUNS=50 && make serial_ompflag RUNS=50
# Keep explicit verify check
make verify

echo "--- B2: Exp0/Exp1/Exp2/Exp3 with 50 runs ---"
bash scripts/run_exp0_baseline.sh
bash scripts/run_exp1_scaling.sh
bash scripts/run_exp2_scheduling.sh
bash scripts/run_exp3_intersection.sh

echo ""
echo "=================================================================="
echo "B1: MULTI-NUMA AFFINITY (OMP_PROC_BIND=close vs spread, 50 runs)"
echo "=================================================================="
{
    echo "=== Allocation cpuset check ==="
    grep -E "Cpus_allowed_list|Mems_allowed_list" /proc/self/status 2>/dev/null || true
    echo "=== Thread placement verification (OMP_DISPLAY_AFFINITY=TRUE, p=8) ==="
    echo "--- close ---"
    OMP_DISPLAY_AFFINITY=TRUE OMP_PROC_BIND=close OMP_PLACES=cores \
        ./bin/tc_omp_dynamic graphs/ca-HepTh.txt 8 --single 2>&1 | grep -E "affinity|OMP" || true
    echo "--- spread ---"
    OMP_DISPLAY_AFFINITY=TRUE OMP_PROC_BIND=spread OMP_PLACES=cores \
        ./bin/tc_omp_dynamic graphs/ca-HepTh.txt 8 --single 2>&1 | grep -E "affinity|OMP" || true
} | tee results/b1_affinity_placement.txt

bash scripts/run_exp4_affinity.sh
cp results/exp4_affinity.tsv results/exp4_affinity_multinuma.tsv

echo ""
echo "=================================================================="
echo "B9: NUMACTL --MEMBIND=0 vs INTERLEAVE vs DEFAULT (com-dblp, p=8)"
echo "=================================================================="
if command -v numactl >/dev/null 2>&1; then
    {
        echo "# numactl --membind test on com-dblp.ungraph (p=8, dynamic 64, 50 runs)"
        echo "--- default first-touch (close) ---"
        OMP_PROC_BIND=close OMP_PLACES=cores ./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8 --single
        echo "--- numactl --membind=0 (close) ---"
        OMP_PROC_BIND=close OMP_PLACES=cores numactl --membind=0 ./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8 --single
        echo "--- numactl --membind=0 (spread) ---"
        OMP_PROC_BIND=spread OMP_PLACES=cores numactl --membind=0 ./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8 --single
        echo "--- numactl --interleave=all (spread) ---"
        OMP_PROC_BIND=spread OMP_PLACES=cores numactl --interleave=all ./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8 --single
    } | tee results/b9_numactl.txt
else
    echo "numactl not installed" | tee results/b9_numactl.txt
fi

echo ""
echo "=================================================================="
echo "B4: INVESTIGATE SERIAL vs OPENMP p=1 ANOMALY (K_500 & com-dblp)"
echo "=================================================================="
{
    echo "# B4 Serial vs OpenMP p=1 isolation test (all 50 runs)"
    for G in graphs/K_500.txt graphs/com-dblp.ungraph.txt graphs/ca-AstroPh.txt; do
        echo "=== $G ==="
        echo "[1] tc_serial (no -fopenmp):"
        ./bin/tc_serial "$G" | grep -E "\[timing\]|\[result\]"
        echo "[2] tc_serial_ompflag (-fopenmp, NO pragmas):"
        ./bin/tc_serial_ompflag "$G" | grep -E "\[timing\]|\[result\]"
        echo "[3] tc_omp_dynamic p=1 OMP_PROC_BIND=false:"
        OMP_PROC_BIND=false ./bin/tc_omp_dynamic "$G" 1 --single | grep -E "^[[:space:]]*1[[:space:]]|\[result\]"
        echo "[4] tc_omp_dynamic p=1 OMP_PROC_BIND=close:"
        OMP_PROC_BIND=close OMP_PLACES=cores ./bin/tc_omp_dynamic "$G" 1 --single | grep -E "^[[:space:]]*1[[:space:]]|\[result\]"
    done
} | tee results/b4_serial_vs_omp1.txt

echo ""
echo "=================================================================="
echo "B3 & B5: PERF OR VALGRIND CACHEGRIND (compiled with -march=x86-64)"
echo "=================================================================="
: > results/b3_b5_counters.txt
if command -v perf >/dev/null 2>&1 && perf stat -x, -e cycles,instructions -- true >/dev/null 2>&1; then
    echo "perf is available! Running exp5 + branch-misses..."
    bash scripts/run_exp5_perf.sh
    for G in graphs/K_500.txt graphs/com-dblp.ungraph.txt; do
        echo "=== perf branch+LLC: $G ===" | tee -a results/b3_b5_counters.txt
        OMP_PROC_BIND=close OMP_PLACES=cores perf stat -e cycles,instructions,branches,branch-misses,cache-references,cache-misses,L1-dcache-load-misses ./bin/tc_omp_dynamic "$G" 8 --single 2>&1 | tee -a results/b3_b5_counters.txt
        OMP_PROC_BIND=close OMP_PLACES=cores perf stat -e cycles,instructions,branches,branch-misses,cache-references,cache-misses,L1-dcache-load-misses ./bin/tc_omp_binary  "$G" 8 --single 2>&1 | tee -a results/b3_b5_counters.txt
    done
elif command -v valgrind >/dev/null 2>&1; then
    echo "perf blocked; running valgrind --tool=cachegrind with -march=x86-64 (no AVX-512)..."
    gcc -O3 -std=c11 -march=x86-64 -DBENCH_RUNS=1 -fopenmp src/tc_omp_dynamic.c -o bin/tc_omp_dynamic_cg -lm
    gcc -O3 -std=c11 -march=x86-64 -DBENCH_RUNS=1 -fopenmp src/tc_omp_binary.c  -o bin/tc_omp_binary_cg  -lm
    {
        for G in graphs/K_500.txt graphs/ca-CondMat.txt graphs/com-dblp.ungraph.txt; do
            bname=$(basename "$G" .txt)
            echo "=== Cachegrind two-pointer ($G, p=8, 1 run) ==="
            OMP_PROC_BIND=close OMP_PLACES=cores valgrind --tool=cachegrind --cache-sim=yes --branch-sim=yes \
                --cachegrind-out-file="results/cg_ptr_${bname}.out" ./bin/tc_omp_dynamic_cg "$G" 8 --single 2>&1
            echo "=== Cachegrind binary-search ($G, p=8, 1 run) ==="
            OMP_PROC_BIND=close OMP_PLACES=cores valgrind --tool=cachegrind --cache-sim=yes --branch-sim=yes \
                --cachegrind-out-file="results/cg_bin_${bname}.out" ./bin/tc_omp_binary_cg  "$G" 8 --single 2>&1
        done
    } | tee results/b3_b5_counters.txt
else
    echo "Neither perf nor valgrind is available on this compute node." | tee results/b3_b5_counters.txt
fi

echo ""
echo "=================================================================="
echo "B6: STREAM MEMORY BANDWIDTH BENCHMARK (p=8, close vs spread)"
echo "=================================================================="
cat > /tmp/stream_triad.c << 'EOF'
#include <stdio.h>
#include <stdlib.h>
#include <omp.h>
#define N (40000000L) /* 40M doubles = 320 MB/array -> 960 MB total >> 35.75 MB L3 */
#define NTIMES 15
int main(void) {
    double *a = aligned_alloc(64, N * sizeof(double));
    double *b = aligned_alloc(64, N * sizeof(double));
    double *c = aligned_alloc(64, N * sizeof(double));
    double scalar = 3.0;
    #pragma omp parallel for schedule(static)
    for (long i = 0; i < N; i++) { a[i] = 1.0; b[i] = 2.0; c[i] = 0.0; }
    double best = 1e9;
    for (int k = 0; k < NTIMES; k++) {
        double t0 = omp_get_wtime();
        #pragma omp parallel for schedule(static)
        for (long i = 0; i < N; i++) a[i] = b[i] + scalar * c[i];
        double dt = omp_get_wtime() - t0;
        if (k > 0 && dt < best) best = dt;
    }
    double bytes = 3.0 * (double)N * sizeof(double);
    double bw_gbs = (bytes / 1e9) / best;
    printf("STREAM Triad best_s=%.6f  BW=%.3f GB/s (1 GB=1e9 B)\n", best, bw_gbs);
    free(a); free(b); free(c);
    return 0;
}
EOF
gcc -O3 -march=native -fopenmp /tmp/stream_triad.c -o /tmp/stream_triad
{
    echo "--- STREAM p=8 OMP_PROC_BIND=close ---"
    OMP_NUM_THREADS=8 OMP_PROC_BIND=close OMP_PLACES=cores /tmp/stream_triad
    echo "--- STREAM p=8 OMP_PROC_BIND=spread ---"
    OMP_NUM_THREADS=8 OMP_PROC_BIND=spread OMP_PLACES=cores /tmp/stream_triad
} | tee results/stream_bw.txt

echo ""
echo "=================================================================="
echo "B7: SIMD AVX-512 PEAK FLOP/s MICROBENCHMARK (FMA, p=8)"
echo "=================================================================="
cat > /tmp/peak_flops.c << 'EOF'
#include <stdio.h>
#include <omp.h>
#define VLEN 64
#define ITERS 20000000L
int main(void) {
    double sink = 0.0;
    double t0 = omp_get_wtime();
    #pragma omp parallel reduction(+:sink)
    {
        double a[VLEN], b[VLEN], c[VLEN];
        for (int j = 0; j < VLEN; j++) { a[j] = 1.0 + 1e-4*j; b[j] = 1.0000001; c[j] = 0.9999999; }
        for (long i = 0; i < ITERS; i++) {
            #pragma omp simd
            for (int j = 0; j < VLEN; j++) a[j] = a[j] * b[j] + c[j];
        }
        double s = 0.0;
        for (int j = 0; j < VLEN; j++) s += a[j];
        sink += s;
    }
    double dt = omp_get_wtime() - t0;
    int nt = 1;
    #pragma omp parallel
    {
        #pragma omp single
        nt = omp_get_num_threads();
    }
    double flops = (double)nt * (double)ITERS * (double)VLEN * 2.0;
    printf("threads=%d  time=%.4fs  measured=%.2f GFLOP/s  (sink=%.1f)\n",
           nt, dt, (flops / 1e9) / dt, sink);
    return 0;
}
EOF
gcc -O3 -march=native -ffast-math -fopenmp /tmp/peak_flops.c -o /tmp/peak_flops
OMP_NUM_THREADS=8 OMP_PROC_BIND=close OMP_PLACES=cores /tmp/peak_flops | tee results/peak_flops.txt

echo ""
echo "=================================================================="
echo "RECOMPUTE METRICS, 95% CI, TABLES, AND FIGURES"
echo "=================================================================="
python3 scripts/graph_metadata.py
python3 scripts/compute_ci.py
python3 scripts/make_tables.py
python3 scripts/plot_results.py
python3 scripts/plot_roofline.py
python3 scripts/plot_speedup.py
python3 scripts/plot_scheduling.py
python3 scripts/plot_intersection.py

echo "ALL EXTRA EXPERIMENTS COMPLETED!"
