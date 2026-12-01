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
│   ├── download_graphs.sh       # Downloads SNAP graphs (+ optional com-dblp) & builds K_500
│   ├── validate_tiny.py         # Correctness check on 7 tiny graphs across all binaries/threads
│   ├── run_exp0_baseline.sh     # Exp 0: tc_serial timing + preprocessing breakdown
│   ├── run_exp1_scaling.sh      # Exp 1: Strong scaling (1,2,4,8 threads) using median & P90
│   ├── run_exp2_scheduling.sh   # Exp 2: static vs dynamic(1,64,256) @ 8 threads
│   ├── run_exp3_intersection.sh # Exp 3: two-pointer vs binary-search @ 8 threads
│   ├── run_exp4_affinity.sh     # Exp 4: OMP_PROC_BIND=close vs spread @ 8 threads
│   ├── run_exp5_perf.sh         # Exp 5: perf hardware counters (IPC, cache-misses)
│   ├── graph_metadata.py        # |V|, |E|, degrees, wedges, transitivity, streamed bytes
│   ├── plot_results.py          # All-in-one: generates results/figures.pdf + all PNGs
│   ├── plot_roofline.py         # Roofline model plot (Xeon Gold 6252N)
│   ├── plot_speedup.py          # Fig. 2 only: strong-scaling speedup
│   ├── plot_scheduling.py       # Fig. 3 only: scheduling comparison
│   ├── plot_intersection.py     # Fig. 4 only: two-pointer vs binary-search
│   ├── make_tables.py           # Table III (tab:scaling) with 95% CI bounds → LaTeX + TSV
│   ├── compute_ci.py            # 95% CI of median for every experiment group
│   └── run_extra_b1_b6.sh       # Multi-NUMA, 50-run CI, B3/B4/B5/B6/B7/B8/B9 suite
├── graphs/                    # Input edge lists + graphs/tiny/
├── results/                   # Generated TSVs, raw_samples.tsv, env_info.txt, figures/
├── Makefile
├── run_all.pbs                # End-to-end PBS job script for UniTN hpc3
└── run_extra_experiments.pbs  # Multi-NUMA (B1), 50-run CI (B2), cachegrind/STREAM (B3-B9)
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

Preprocessing (`src/tc_common.h`, `load_edges()` + `build_degree_rank()` + `build_L()`):
1. Skips comment/blank lines (`#`, `%`) and discards self-loops (`u == v`).
2. Symmetrizes undirected edges by inserting both `(u,v)` and `(v,u)`, sorts, and deduplicates parallel edges.
3. Compacts sparse/non-contiguous SNAP vertex IDs onto `[0, n-1]` while preserving relative order.
4. Applies Cohen non-decreasing degree ordering (`O(n + d_max)` counting sort) and builds the strictly lower-triangular sorted CSR matrix `L`.
5. `K_500.txt` is generated deterministically in `scripts/download_graphs.sh` via Python (`0 <= i < j < 500`, `124,750` edges).

---

## 3. Running All Experiments on the Cluster (PBS)

```bash
# Optional: download com-dblp.ungraph.txt on the cluster login node before submitting
bash scripts/download_graphs.sh

# Submit standard end-to-end benchmark + profiling + plotting job
qsub run_all.pbs

# Submit extended cluster suite (multi-NUMA B1, 50-run CI B2, cachegrind B3/B5,
# serial-vs-OMP isolation B4, STREAM B6, peak FLOP/s B7, numactl B9)
qsub run_extra_experiments.pbs
```

Every benchmark runs **1 warm-up + `BENCH_RUNS` timed iterations** (default `BENCH_RUNS=10`; build with `make RUNS=50` for narrower 95% CI) over the counting kernel only (`omp_get_wtime()` / `CLOCK_MONOTONIC`), reporting **min, median, P90, max**, and saving all individual run times to `results/raw_samples.tsv`.

---

## 4. Regenerating Figures, Tables & Confidence Intervals

```bash
python3 scripts/compute_ci.py        # -> results/ci_summary.tsv (95% CI of median)
python3 scripts/make_tables.py       # -> results/table_scaling.tex + .tsv
python3 scripts/plot_results.py      # -> results/figures.pdf + all PNGs + summary_metrics.tsv
python3 scripts/plot_roofline.py     # -> results/figures/fig_roofline.{png,pdf}
python3 scripts/plot_speedup.py      # -> results/figures/fig2_speedup.{png,pdf}
python3 scripts/plot_scheduling.py   # -> results/figures/fig3_scheduling.{png,pdf}
python3 scripts/plot_intersection.py # -> results/figures/fig4_intersection.{png,pdf}
```

---

## 5. Independent Reproduction (Colleague Verification)

To verify reproducibility independently on another machine/account:
```bash
git clone https://github.com/robinbertolini/ParallelDeliverableTRIANGLE---Bertolini-Robin.git
cd ParallelDeliverableTRIANGLE---Bertolini-Robin
make clean && make && make verify
bash scripts/download_graphs.sh
./bin/tc_omp_dynamic graphs/ca-HepTh.txt 8 --single
./bin/tc_omp_dynamic graphs/com-dblp.ungraph.txt 8 --single
./bin/tc_omp_dynamic graphs/K_500.txt 8 --single
```
Verify that the printed `[result]` exact triangle counts match Section 2 (`ca-HepTh`: 28,339; `ca-CondMat`: 173,361; `ca-AstroPh`: 1,351,441; `facebook_combined`: 1,612,010; `com-dblp.ungraph`: 2,224,385; `K_500`: 20,708,500).

- **Verification status**: _Pending colleague run — record name, machine, exact count match, and timing deviation % here once completed._
