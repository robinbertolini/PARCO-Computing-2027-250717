#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp1_scaling.sh — Experiment 1: Strong Scaling (FIXED)
#
# Tests tc_omp_dynamic across thread counts 1,2,4,8 on all graphs.
# Output: results/exp1_scaling.tsv
#
# Columns: graph, threads, triangles, min_s, median_s, p90_s, speedup, efficiency_pct
#   speedup    = T1_min / Tp_min
#   efficiency = speedup / p * 100
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
BIN="${BIN:-./bin/tc_omp_dynamic}"
MAX_T="${MAX_T:-8}"
OUT="results/exp1_scaling.tsv"

[ -x "$BIN" ]       || { echo "ERR: $BIN not found. Run 'make' first."; exit 1; }
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

echo -e "graph\tthreads\ttriangles\tmin_s\tmedian_s\tp90_s\tspeedup\tefficiency_pct" > "$OUT"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)
    echo "=== $name ==="

    # Run binary once at max_threads; it prints a row for each t = 1,2,4,8
    output=$(OMP_PROC_BIND=close OMP_PLACES=cores "$BIN" "$g" "$MAX_T" 2>/dev/null)

    t1_min=""

    for t in 1 2 4 "$MAX_T"; do
        # binary columns:  $1=t  $2=tri  $3=min  $4=median  $5=p90  $6=speedup_x  ...
        line=$(echo "$output" | awk -v T="$t" '$1==T {print $2, $3, $4, $5; exit}')
        read tri min_s med_s p90_s <<< "${line:-}"

        if [ -z "${tri:-}" ]; then
            echo "  [WARN] t=$t returned no data for $name"
            continue
        fi

        if [ "$t" -eq 1 ]; then
            t1_min="$min_s"
        fi

        speedup=$(awk -v t1="$t1_min" -v tp="$min_s" \
                  'BEGIN{ if (tp > 0) printf "%.4f", t1/tp; else print "0" }')
        eff=$(awk -v s="$speedup" -v t="$t" \
              'BEGIN{ printf "%.1f", s/t*100 }')

        printf "  t=%-2d tri=%-10s min=%-9s med=%-9s p90=%-9s speedup=%sx eff=%s%%\n" \
               "$t" "$tri" "$min_s" "$med_s" "$p90_s" "$speedup" "$eff"

        echo -e "$name\t$t\t$tri\t$min_s\t$med_s\t$p90_s\t$speedup\t$eff" >> "$OUT"
    done
    echo ""
done
echo "Done → $OUT"
