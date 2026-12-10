# Parallel Triangle Counting (OpenMP & Degree-Ordered CSR)

Exact shared-memory parallel triangle counter in C11 + OpenMP using Cohen's non-decreasing degree ordering, strictly lower-triangular CSR `L`, and lock-free `reduction(+:total)`. Benchmarked on UniTN `hpc3` (`Xeon Gold 6252N`) across five SNAP networks and synthetic `K_500`, including multi-NUMA affinity, 50-run 95% CIs, STREAM/FMA Roofline modeling, and Cachegrind profiling.

---

## Repository Structure

```text
ParallelDeliverableTRIANGLE/
├── src/
│   ├── tc_common.h              # Graph loader, ID compaction, Cohen rank, CSR L, kernels, stats
│   ├── tc_serial.c              # Sequential baseline (compiled without -fopenmp)
│   ├── tc_omp_dynamic.c         # OpenMP dynamic(OMP_CHUNK) (default 64; 1/256 via -DOMP_CHUNK)
│   ├── tc_omp_static.c          # OpenMP static schedule
│   └── tc_omp_binary.c          # OpenMP dynamic(64) + binary-search intersection
├── scripts/
│   ├── download_graphs.sh       # Downloads SNAP graphs + generates K_500.txt
│   ├── validate_tiny.py         # Correctness check on 7 tiny graphs (168 tests)
│   ├── run_exp0_baseline.sh     # Exp 0: serial baseline + preprocessing timing
│   ├── run_exp1_scaling.sh      # Exp 1: strong scaling (1,2,4,8 threads)
│   ├── run_exp2_scheduling.sh   # Exp 2: static vs dynamic(1,64,256) @ 8 threads
│   ├── run_exp3_intersection.sh # Exp 3: two-pointer vs binary search @ 8 threads
│   ├── run_exp4_affinity.sh     # Exp 4: OMP_PROC_BIND=close vs spread @ 8 threads
│   ├── run_exp5_perf.sh         # Exp 5: perf counters (auto-skipped if blocked)
│   ├── run_extra_b1_b6.sh       # Full 50-run multi-NUMA, Cachegrind, B4, STREAM, FMA suite
│   ├── graph_metadata.py        # Computes |V|, |E|, degrees, wedges, transitivity, B_stream
│   ├── compute_ci.py            # 95% rank-based CI of median -> results/ci_summary.tsv
│   ├── make_tables.py           # Generates results/table_scaling.{tex,tsv}
│   ├── plot_results.py          # Generates results/figures.pdf, PNGs, summary_metrics.tsv
│   ├── plot_roofline.py         # Generates Roofline figure -> results/figures/fig_roofline.{png,pdf}
│   ├── plot_speedup.py          # Standalone Fig. 2 (strong-scaling speedup)
│   ├── plot_scheduling.py       # Standalone Fig. 3 (scheduling ablation)
│   └── plot_intersection.py     # Standalone Fig. 4 (two-pointer vs binary search)
├── graphs/                      # Input edge lists + graphs/tiny/
├── results/                     # TSV outputs, raw_samples.tsv, logs, figures/
├── report/                      # report.tex and compiled report.pdf
├── Makefile
├── run_all.pbs                  # Standard 10-run single-node PBS job
└── run_extra_experiments.pbs    # 50-run multi-NUMA (ncpus=32) + diagnostics PBS job
```

---

## Step-by-Step Reproduction on UniTN `hpc3`

### 1. Login to the Cluster
```bash
ssh <username>@hpc3-login.unitn.it
cd ~/ParallelDeliverableTRIANGLE   # or your cloned directory
module load GCC/13.3.0
```
*(Note: `hpc3-login0` is a small login VM; all benchmarks run via PBS on physical compute nodes such as `hpc3-c11-n24`.)*

### 2. Acquire & Sanitize Datasets
```bash
bash scripts/download_graphs.sh
```
This downloads the five SNAP edge lists (`ca-HepTh`, `ca-CondMat`, `ca-AstroPh`, `facebook_combined`, `com-dblp.ungraph`) and generates `graphs/K_500.txt` deterministically ($n=500$, $E=124{,}750$). Self-loop removal, symmetrization, deduplication, and sparse-ID compaction onto $[0, n-1]$ run automatically in `src/tc_common.h` (`load_edges()`).

### 3. Build & Verify Correctness
```bash
make clean && make RUNS=50
make serial_ompflag RUNS=50
make verify
```
`make verify` runs `scripts/validate_tiny.py` across all 6 binaries and $p \in \{1,2,4,8\}$ (168/168 tests must pass).

### 4. Submit Benchmarks on Compute Nodes (PBS)
- **Standard 10-run job** (single socket `ncpus=8`):
  ```bash
  qsub run_all.pbs
  ```
- **Full 50-run + Multi-NUMA + Diagnostics job** (recommended — spans >= 2 NUMA nodes via `select=1:ncpus=32:mem=32gb`):
  ```bash
  qsub run_extra_experiments.pbs
  qstat -u $USER
  ```
  `run_extra_experiments.pbs` executes `scripts/run_extra_b1_b6.sh`, which runs:
  - **Exp 0–4** (`BENCH_RUNS=50`) including multi-NUMA `close` vs `spread` (`OMP_DISPLAY_AFFINITY=TRUE`)
  - **`numactl`** tests (`--membind=0` vs `--interleave=all`)
  - **Serial vs `p=1` isolation** (`tc_serial`, `tc_serial_ompflag`, `OMP_PROC_BIND=false|close`)
  - **Cachegrind** (binaries compiled with `-march=x86-64` so Valgrind avoids AVX-512 EVEX instructions)
  - **STREAM Triad** (`close` vs `spread`) and **AVX-512 FMA** peak microbenchmark
  - **Environment logging** (`results/env_info.txt`: `lscpu`, `numactl --hardware`, `Cpus_allowed_list`, `cpupower`)

*(Run only one benchmark job at a time in the same directory so TSV files do not collide.)*

### 5. Generate Metrics, CIs, Tables & Figures (Python)
`run_extra_experiments.pbs` invokes these automatically at the end, or you can re-run them manually on the cluster/local machine (requires `python3`, `numpy`, `matplotlib`):
```bash
python3 scripts/graph_metadata.py
python3 scripts/compute_ci.py          # -> results/ci_summary.tsv (95% CI of median)
python3 scripts/make_tables.py         # -> results/table_scaling.{tex,tsv}
python3 scripts/plot_results.py        # -> results/figures.pdf + all PNGs + summary_metrics.tsv
python3 scripts/plot_roofline.py       # -> results/figures/fig_roofline.{png,pdf}
python3 scripts/plot_speedup.py        # -> results/figures/fig2_speedup.{png,pdf}
python3 scripts/plot_scheduling.py     # -> results/figures/fig3_scheduling.{png,pdf}
python3 scripts/plot_intersection.py   # -> results/figures/fig4_intersection.{png,pdf}
```
To view the generated plots:
- Open `results/figures.pdf` (all figures combined) or individual images under `results/figures/*.png` (copy locally via `scp` if running headless on `hpc3`).
- Compile the LaTeX report: `cd report && pdflatex report.tex && pdflatex report.tex`.

