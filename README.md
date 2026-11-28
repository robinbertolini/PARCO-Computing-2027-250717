# Parallel Triangle Counting — Deliverable 1

**Course**: Introduction to Parallel Computing (a.y. 2026–2027), University of Trento  
**Author**: Robin Bertolini  
**Algorithm**: Cohen degree ordering + sorted lower-triangular CSR `L` + two-pointer intersection (baseline & OpenMP) + binary-search intersection (alternative kernel)  
**Key Reference**: Azad, Buluç & Gilbert, *Parallel Triangle Counting and Enumeration Using Matrix Algebra*, IEEE IPDPSW 2015.

---

## Repository Structure

```text
ParallelDeliverableTRIANGLE/
├── src/
│   ├── tc_common.h        # CSR types, SNAP loader + ID compaction, Cohen ordering, kernels, stats
│   ├── tc_serial.c        # Pure sequential baseline (compiled without -fopenmp)
│   ├── tc_omp_dynamic.c   # OpenMP parallel + schedule(dynamic, OMP_CHUNK)
│   ├── tc_omp_static.c    # OpenMP parallel + schedule(static)
│   └── tc_omp_binary.c    # OpenMP parallel + dynamic(64) + binary-search intersection
├── scripts/
│   ├── download_graphs.sh     # Downloads SNAP graphs (+ optional com-dblp) & builds K_500
│   ├── validate_tiny.py       # Correctness check on 7 tiny graphs across all binaries/threads
│   ├── run_exp0_baseline.sh   # Exp 0: tc_serial timing + preprocessing breakdown
│   ├── run_exp1_scaling.sh    # Exp 1: Strong scaling (1,2,4,8 threads) using median & P90
│   ├── run_exp2_scheduling.sh # Exp 2: static vs dynamic(1,64,256) @ 8 threads
│   ├── run_exp3_intersection.sh # Exp 3: two-pointer vs binary-search @ 8 threads
│   ├── run_exp4_affinity.sh   # Exp 4: OMP_PROC_BIND=close vs spread @ 8 threads
│   ├── run_exp5_perf.sh       # Exp 5: perf hardware counters (IPC, cache-misses)
│   ├── graph_metadata.py      # |V|, |E|, degrees, wedges, transitivity, streamed bytes
│   └── plot_results.py        # Generates results/figures.pdf, PNGs, and summary_metrics.tsv
├── graphs/                    # Input edge lists + graphs/tiny/
├── results/                   # Generated TSVs, raw_samples.tsv, env_info.txt, figures/
├── Makefile
└── run_all.pbs                # End-to-end PBS job script for UniTN hpc3
```

---

## 1. Build & Correctness Verification

```bash
module load GCC/13.3.0
make clean && make
make verify
```

Compiler flags:
- `tc_serial`: `gcc -O3 -std=c11 -Wall -Wextra -march=native src/tc_serial.c -o bin/tc_serial -lm`
- OpenMP targets: same flags plus `-fopenmp` (and `-DOMP_CHUNK=1|256` for `tc_omp_dyn1`/`tc_omp_dyn256`).

`make verify` runs `scripts/validate_tiny.py` on 7 tiny graphs (`K3`=1, `K4`=4, `K5`=10, `square_diag`=2, `two_K3_share_vertex`=2, `K3_3_bipartite`=0, `path5`=0) across all 6 binaries and thread counts `1, 2, 4, 8`.

---

## 2. Datasets & Preprocessing

Run `bash scripts/download_graphs.sh` (already pre-populated in `graphs/`, except `com-dblp.ungraph.txt` if downloaded on the cluster):

| Dataset | Source | Expected Triangles |
|---|---|---:|
| `ca-HepTh` | `https://snap.stanford.edu/data/ca-HepTh.txt.gz` | 28,339 |
| `ca-CondMat` | `https://snap.stanford.edu/data/ca-CondMat.txt.gz` | 173,361 |
| `ca-AstroPh` | `https://snap.stanford.edu/data/ca-AstroPh.txt.gz` | 1,351,441 |
| `facebook_combined` | `https://snap.stanford.edu/data/facebook_combined.txt.gz` | 1,612,010 |
| `com-dblp.ungraph` | `https://snap.stanford.edu/data/bigdata/communities/com-dblp.ungraph.txt.gz` | 2,224,385 |
| `K_500` | Synthetic complete graph ($n=500, E=124{,}750$) | 20,708,500 |

Preprocessing (`tc_common.h`) removes comments/self-loops, symmetrizes and deduplicates edges, compacts sparse vertex IDs to `[0, V-1]`, applies Cohen non-decreasing degree ordering, and builds the strictly lower-triangular sorted CSR matrix `L`.

---

## 3. Running All Experiments on the Cluster (PBS)

```bash
# Optional: download com-dblp.ungraph.txt on the cluster login node before submitting
bash scripts/download_graphs.sh

# Submit end-to-end benchmark + profiling + plotting job
qsub run_all.pbs
```

Every benchmark runs **1 warm-up + 10 timed iterations** (`BENCH_RUNS=10`) over the counting kernel only (`omp_get_wtime()` / `CLOCK_MONOTONIC`), reporting **min, median, P90, max**, and saving all individual run times to `results/raw_samples.tsv`.
