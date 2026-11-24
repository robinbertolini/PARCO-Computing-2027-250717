#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp1_scaling.sh — Experiment 1: Strong Scaling
#
# Tests tc_omp_dynamic across thread counts 1→8 on all graphs.
# Output: results/exp1_scaling.tsv
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
BIN="${BIN:-./bin/tc_omp_dynamic}"
MAX_T="${MAX_T:-8}"
OUT="results/exp1_scaling.tsv"

[ -x "$BIN" ]       || { echo "ERR: $BIN not found. Run 'make' first."; exit 1; }
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

echo -e "graph\tthreads\ttriangles\tmin_s\tmedian_s\tspeedup\tefficiency_pct" > "$OUT"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)
    echo "=== $name ==="
    for t in 1 2 4 $MAX_T; do
        line=$(OMP_PROC_BIND=close OMP_PLACES=cores "$BIN" "$g" "$t" 2>/dev/null \
               | awk -v T="$t" '$1==T {print $2, $3, $4, $5}')
        read tri min_s med_s speedup_raw <<< "$line"
        speedup=$(echo "$speedup_raw" | tr -d 'x')
        eff=$(awk -v s="$speedup" -v t="$t" 'BEGIN{printf "%.1f", s/t*100}')
        echo -e "$name\t$t\t$tri\t$min_s\t$med_s\t$speedup\t$eff" | tee -a "$OUT"
    done
    echo ""
done
echo "Done → $OUT"
