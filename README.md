# Parallel Triangle Counting — Deliverable 1
**Course**: Introduction to Parallel Computing (a.y. 2026–2027), UniTN  
**Author**: Robin Bertolini  
**Algorithm**: Cohen degree ordering + sorted-list intersection (two-pointer)  
**Reference**: Azad, Buluç & Gilbert, *Parallel Triangle Counting and Enumeration Using Matrix Algebra*, IEEE IPDPSW 2015

---

## Repository Structure

```
triangle_counting/
├── src/
│   ├── tc_common.h          # Shared types, preprocessing (included by all variants)
│   ├── tc_serial.c          # v1: serial baseline (no OpenMP)
│   ├── tc_omp_dynamic.c     # v2: OpenMP, schedule(dynamic, chunk=64)  ← MAIN
│   ├── tc_omp_static.c      # v3: OpenMP, schedule(static)
│   └── tc_omp_binary.c      # v4: OpenMP, binary search (alternative kernel)
├── scripts/
│   ├── run_exp1_scaling.sh      # Strong scaling experiment
│   ├── run_exp2_scheduling.sh   # Scheduling comparison
│   ├── run_exp3_intersection.sh # Two-pointer vs binary search
│   ├── run_exp4_affinity.sh     # Thread affinity (close vs spread)
│   └── plot_results.py          # Generates PDF plots from TSV results
├── graphs/                  # Put SNAP .txt files here
├── results/                 # Auto-created by scripts (TSV raw data)
├── plots/                   # Auto-created by plot script (PDF figures)
└── Makefile
```

---

## 0. Record the Experimental Setup

Run these commands first and save the output — required for reproducibility.

```bash
# Hardware
hostname; date
lscpu
numactl --hardware 2>/dev/null || echo "numactl not available"

# Software
gcc --version
echo "CFLAGS: -O3 -std=c11 -fopenmp -march=native"
env | grep OMP_

# Code version
git log --oneline -1    # or: git rev-parse HEAD
```

**Expected output on hpc3** (paste into your report §Experimental Setup):
```
Thread(s) per core:  1
Core(s) per socket:  1
Socket(s):           8
NUMA node(s):        1    ← SMP node, NOT NUMA
NUMA node0 CPU(s):   0-7
```

---

## 1. Build

```bash
# Load modules on hpc3
module load gcc/12.2.0     # or whichever GCC is available

# Compile all variants
make all

# Verify every binary gives the correct answer on K_20 (1140 triangles)
make verify
```

Expected verify output:
```
Expected: 1140 triangles
  ✓ tc_serial:       1140
  ✓ tc_omp_dynamic:  1140
  ✓ tc_omp_dyn1:     1140
  ✓ tc_omp_dyn256:   1140
  ✓ tc_omp_static:   1140
  ✓ tc_omp_binary:   1140
```

If any binary shows a wrong count, **stop and fix before running experiments**.

---

## 2. Download Datasets

```bash
mkdir -p graphs && cd graphs

# ca-HepTh (~9k nodes, ~26k edges, physics collaboration)
wget https://snap.stanford.edu/data/ca-HepTh.txt.gz && gunzip ca-HepTh.txt.gz

# ca-CondMat (~23k nodes, ~93k edges)
wget https://snap.stanford.edu/data/ca-CondMat.txt.gz && gunzip ca-CondMat.txt.gz

# ca-AstroPh (~19k nodes, ~198k edges, denser)
wget https://snap.stanford.edu/data/ca-AstroPh.txt.gz && gunzip ca-AstroPh.txt.gz

# facebook_combined (~4k nodes, ~88k edges, dense ego-network)
wget https://snap.stanford.edu/data/facebook_combined.txt.gz && gunzip facebook_combined.txt.gz

# com-dblp (~317k nodes, ~1M edges, large)
wget https://snap.stanford.edu/data/bigdata/communities/com-dblp.ungraph.txt.gz \
     && gunzip com-dblp.ungraph.txt.gz

cd ..
```

**Check** that all files are present:
```bash
ls -lh graphs/
# Expected: 5 .txt files, total ~50 MB
```

---

## 3. Quick Single-Graph Test

Before running full experiments, test on one graph manually.

```bash
# Serial baseline
./bin/tc_serial graphs/ca-HepTh.txt

# OpenMP dynamic, up to 8 threads
OMP_PROC_BIND=close OMP_PLACES=cores \
  ./bin/tc_omp_dynamic graphs/ca-HepTh.txt 8

# Binary search alternative at 8 threads
OMP_PROC_BIND=close OMP_PLACES=cores \
  ./bin/tc_omp_binary graphs/ca-HepTh.txt 8
```

---

## 4. Experiment 1 — Strong Scaling

**Hypothesis**: time decreases as thread count increases (1→2→4→8).  
**Independent variable**: number of threads.  
**Controlled**: graph (fixed), schedule (dynamic chunk=64), affinity (close).

```bash
chmod +x scripts/run_exp1_scaling.sh

# Run with default settings (all graphs in graphs/, max 8 threads)
GRAPH_DIR=graphs MAX_T=8 ./scripts/run_exp1_scaling.sh | tee results/exp1_scaling.log

# Or run per-graph manually:
for g in graphs/*.txt; do
    echo "=== $(basename $g) ==="
    for t in 1 2 4 8; do
        OMP_PROC_BIND=close OMP_PLACES=cores \
          ./bin/tc_omp_dynamic "$g" "$t"
    done
done
```

**Output**: `results/exp1_scaling.tsv` (columns: graph, threads, triangles, min_s, median_s, speedup, efficiency_pct)

**What to look for**:
- Speedup curve shape: does it follow the ideal (y = P)?
- At which thread count does efficiency drop below 50%?
- Which graph scales best / worst and why?

**Note on ca-AstroPh at 8 threads**: expect speedup < 1 (regression). This is a valid negative result — document it with explanation (bandwidth saturation + dynamic queue contention).

---

## 5. Experiment 2 — Scheduling Comparison

**Hypothesis**: `dynamic` scheduling outperforms `static` on power-law graphs.  
**Independent variable**: schedule type (static, dyn-1, dyn-64, dyn-256).  
**Controlled**: graph, 8 threads, affinity (close).

```bash
chmod +x scripts/run_exp2_scheduling.sh

GRAPH_DIR=graphs T=8 ./scripts/run_exp2_scheduling.sh | tee results/exp2_scheduling.log
```

**Output**: `results/exp2_scheduling.tsv`

**Manual variant** (if the script parsing fails):
```bash
for g in graphs/*.txt; do
    echo "=== $(basename $g) ==="
    echo -n "  static:   " && OMP_PROC_BIND=close OMP_PLACES=cores \
        ./bin/tc_omp_static   "$g" 8 2>/dev/null | grep "^8 "
    echo -n "  dyn-1:    " && OMP_PROC_BIND=close OMP_PLACES=cores \
        ./bin/tc_omp_dyn1     "$g" 8 2>/dev/null | grep "^8 "
    echo -n "  dyn-64:   " && OMP_PROC_BIND=close OMP_PLACES=cores \
        ./bin/tc_omp_dynamic  "$g" 8 2>/dev/null | grep "^8 "
    echo -n "  dyn-256:  " && OMP_PROC_BIND=close OMP_PLACES=cores \
        ./bin/tc_omp_dyn256   "$g" 8 2>/dev/null | grep "^8 "
done
```

**What to look for**:
- Are differences > 10%? If not, the bottleneck is bandwidth, not scheduling.
- Does dyn-1 help on the skewed graphs (AstroPh, facebook)?
- Does static perform competitively on the uniform graphs (HepTh)?

---

## 6. Experiment 3 — Intersection Kernel: Two-pointer vs Binary Search

**Hypothesis**: binary search is faster on graphs with strongly imbalanced degree distributions (la << lb → fewer binary search steps).  
**Independent variable**: intersection kernel (two-pointer vs binary search).  
**Controlled**: graph, 8 threads, dynamic schedule (chunk=64), affinity (close).

```bash
chmod +x scripts/run_exp3_intersection.sh

GRAPH_DIR=graphs T=8 ./scripts/run_exp3_intersection.sh | tee results/exp3_intersection.log
```

**Output**: `results/exp3_intersection.tsv`

**Manual variant**:
```bash
for g in graphs/*.txt; do
    name=$(basename "$g" .txt)
    t_ptr=$(OMP_PROC_BIND=close OMP_PLACES=cores ./bin/tc_omp_dynamic "$g" 8 2>/dev/null \
            | awk '$1==8 {print $3}')
    t_bin=$(OMP_PROC_BIND=close OMP_PLACES=cores ./bin/tc_omp_binary  "$g" 8 2>/dev/null \
            | awk '$1==8 {print $3}')
    ratio=$(awk -v b="$t_bin" -v p="$t_ptr" 'BEGIN{printf "%.2f", b/p}')
    echo "$name:  ptr=${t_ptr}s  bin=${t_bin}s  ratio=${ratio}x"
done
```

**Expected result** (confirmed by measurements):
```
ca-HepTh:          ptr=0.0007s  bin=0.0007s  ratio=1.00x  (parity — tiny graph)
ca-CondMat:        ptr=0.0052s  bin=0.0087s  ratio=1.67x  (ptr wins)
ca-AstroPh:        ptr=0.0184s  bin=0.1060s  ratio=5.76x  (ptr wins heavily)
facebook_combined: ptr=0.0167s  bin=0.0811s  ratio=4.86x  (ptr wins heavily)
com-dblp.ungraph:  ptr=0.1074s  bin=0.1179s  ratio=1.10x  (almost parity)
```

**Conclusion**: hypothesis is **refuted**. Two-pointer dominates because of sequential unit-stride memory access (cache-friendly), while binary search generates random jumps in the longer list (cache-unfriendly).

---

## 7. Experiment 4 — Thread Affinity

**Hypothesis**: `spread` policy distributes threads across sockets, increasing aggregate memory bandwidth (NUMA effect).  
**Independent variable**: OMP_PROC_BIND policy (close vs spread).  
**Controlled**: graph, 8 threads, dynamic schedule (chunk=64).

```bash
# First check the hardware topology
lscpu | grep -E "Socket|NUMA|Thread|Core"

chmod +x scripts/run_exp4_affinity.sh
GRAPH_DIR=graphs T=8 ./scripts/run_exp4_affinity.sh | tee results/exp4_affinity.log
```

**Manual test** on com-dblp (the most bandwidth-intensive graph):
```bash
echo "close:"
OMP_PROC_BIND=close  OMP_PLACES=cores ./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8

echo "spread:"
OMP_PROC_BIND=spread OMP_PLACES=cores ./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8
```

**Display affinity binding** (verify which cores are used):
```bash
OMP_DISPLAY_AFFINITY=TRUE OMP_PROC_BIND=close OMP_PLACES=cores \
  ./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8 2>&1 | head -20
```

**Expected result on hpc3** (1 NUMA node): differences < 5%, `close` marginally better. This is a **documented negative result** — the NUMA effect does not apply on a single-socket SMP node.

---

## 8. Generate Plots

```bash
# Install matplotlib if needed
pip install --user matplotlib numpy

python3 scripts/plot_results.py
ls -lh plots/
# exp1_speedup.pdf
# exp2_scheduling.pdf
# exp3_intersection.pdf
# exp4_affinity.pdf
```

---

## 9. Roofline Analysis

Compute Arithmetic Intensity manually from the hardware specs and your timing data.

```bash
# Step 1: get machine parameters
lscpu | grep -E "MHz|GHz|Model"

# Step 2: for each graph, the formula is:
#   flop ≈ 2 × nnz(L) × avg_degree_in_L
#   byte ≈ 4 × nnz(L) × avg_degree_in_L   (4 bytes per int32, reads only)
#   AI   = flop / byte = 0.5 flop/B  (theoretical)
#   perf = flop / T1   [Gflop/s]
#
# Example for com-dblp.ungraph:
#   nnz(L) = 1,049,866
#   avg_deg = nnz(L) / n = 1,049,866 / 425,957 ≈ 2.47
#   flop ≈ 2 × 1,049,866 × 2.47 ≈ 5.2 Mflop
#   T1   = 0.121 s  (from tc_serial output)
#   perf ≈ 43 Mflop/s
#   peak_scalar = 8 cores × 2.0 GHz × 2 flop/cycle = 32 Gflop/s
#   distance from roof = 32,000 / 43 ≈ 744×  → memory-bound

# To get effective bandwidth:
#   byte_total = 4 × nnz(L) × avg_deg × 4 B
#   BW_eff = byte_total / T1  [GB/s]
# Compare with peak_BW (measure with STREAM if available)
```

---

## 10. Checklist Before Submitting

```
✓  make verify  → all binaries give the same triangle count
✓  At least 5 graphs with different degree distributions
✓  Warm-up run before every timed measurement
✓  BENCH_RUNS ≥ 5, reporting minimum AND median
✓  omp_get_wtime() used (not clock())
✓  Timing covers ONLY the counting kernel, not I/O or preprocessing
✓  OMP_PROC_BIND and OMP_PLACES set and documented
✓  Baseline stated: serial (tc_serial) = T1
✓  Strong scaling stated (fixed graph, varying threads)
✓  Schedule experiment covers static and ≥2 dynamic variants
✓  Alternative kernel (binary search) tested with concrete claim
✓  Negative results documented (AstroPh regression, affinity on SMP)
✓  Roofline computed with AI and peak_compute for the node
✓  Git commit hash recorded
✓  lscpu, gcc --version, OMP env vars pasted into the report
✓  Figures have axis labels with units, captions, ideal reference line
```

---

## Compiler Flags Reference

| Flag | Purpose |
|---|---|
| `-O3` | Maximum optimisation (loop unrolling, inlining, auto-vectorisation) |
| `-std=c11` | C11 standard (required for `_Static_assert`, VLAs, `<stdint.h>`) |
| `-fopenmp` | Enable OpenMP directives and link the OpenMP runtime |
| `-march=native` | Generate instructions for the exact CPU on the build machine |
| `-Wall -Wextra` | Enable all useful warnings |
| `-DOMP_CHUNK=N` | Override default chunk size (default: 64) |
| `-DUSE_BINARY` | Switch intersection kernel to binary search (tc_omp_dynamic.c only) |

---

## References

1. Azad, A., Buluç, A., Gilbert, J. R. (2015). *Parallel Triangle Counting and Enumeration Using Matrix Algebra*. IEEE IPDPSW, pp. 804–811.
2. Cohen, J. (2009). *Graph twiddling in a MapReduce world*. Computing in Science & Engineering, 11(4), 29–41.
3. Williams, S., Waterman, A., Patterson, D. (2009). *Roofline: an insightful visual performance model for multicore architectures*. CACM 52(4).
4. McSherry, F., Isard, M., Murray, D. G. (2015). *Scalability! But at what COST?* HotOS 2015.
5. Hoefler, T., Belli, R. (2015). *Scientific benchmarking of parallel computing systems*. SC 2015.
