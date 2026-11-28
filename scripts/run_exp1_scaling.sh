#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp1_scaling.sh — Experiment 1: Strong Scaling
#
# Tests tc_omp_dynamic (chunk=64) across thread counts 1,2,4,...,MAX_T.
# Uses MEDIAN runtime for speedup & parallel efficiency (robust statistic).
# Reports both:
#   - relative speedup vs tc_omp_dynamic(p=1)
#   - absolute speedup vs pure sequential tc_serial (if exp0_baseline.tsv exists)
# Output: results/exp1_scaling.tsv (+ appends to results/raw_samples.tsv)
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
BIN="${BIN:-./bin/tc_omp_dynamic}"
MAX_T="${MAX_T:-8}"
OUT="results/exp1_scaling.tsv"
BASE="results/exp0_baseline.tsv"
RAW="results/raw_samples.tsv"

[ -x "$BIN" ]       || { echo "ERR: $BIN not found. Run 'make' first."; exit 1; }
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

echo -e "graph\tthreads\ttriangles\tmin_s\tmedian_s\tp90_s\tmax_s\tspeedup_p1\tefficiency_p1_pct\tspeedup_serial\tefficiency_serial_pct" > "$OUT"
if [ ! -f "$RAW" ]; then
    echo -e "experiment\tvariant\tgraph\tthreads\tpolicy\trun_idx\ttime_s" > "$RAW"
fi

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)
    echo "=== $name ==="

    t_serial_med=""
    if [ -f "$BASE" ]; then
        t_serial_med=$(awk -F'\t' -v G="$name" '$1==G {print $8; exit}' "$BASE")
    fi

    output=$(OMP_PROC_BIND=close OMP_PLACES=cores "$BIN" "$g" "$MAX_T" 2>/dev/null)

    t1_med=""
    t=1
    while [ "$t" -le "$MAX_T" ]; do
        line=$(echo "$output" | awk -v T="$t" '$1==T {print $2, $3, $4, $5, $6; exit}')
        read tri min_s med_s p90_s max_s <<< "${line:-}"

        if [ -z "${tri:-}" ]; then
            echo "  [WARN] t=$t returned no data for $name"
            t=$((t * 2))
            continue
        fi

        if [ "$t" -eq 1 ]; then
            t1_med="$med_s"
            [ -z "${t_serial_med:-}" ] && t_serial_med="$med_s"
        fi

        sp_p1=$(awk -v t1="$t1_med" -v tp="$med_s" \
                'BEGIN{ if (tp > 0) printf "%.4f", t1/tp; else print "0" }')
        eff_p1=$(awk -v s="$sp_p1" -v p="$t" \
                 'BEGIN{ printf "%.1f", s/p*100 }')

        sp_ser=$(awk -v ts="$t_serial_med" -v tp="$med_s" \
                 'BEGIN{ if (tp > 0) printf "%.4f", ts/tp; else print "0" }')
        eff_ser=$(awk -v s="$sp_ser" -v p="$t" \
                  'BEGIN{ printf "%.1f", s/p*100 }')

        raw_csv=$(echo "$output" | awk -v T="t=$t" '/^\[raw\]/ && $2==T {for(i=1;i<=NF;i++) if($i ~ /^runs=/){sub(/^runs=/,"",$i); print $i; exit}}')
        if [ -n "${raw_csv:-}" ]; then
            IFS=',' read -ra vals <<< "$raw_csv"
            for idx in "${!vals[@]}"; do
                echo -e "exp1\ttc_omp_dynamic\t$name\t$t\tclose\t$((idx+1))\t${vals[$idx]}" >> "$RAW"
            done
        fi

        printf "  t=%-2d tri=%-10s min=%-8s med=%-8s p90=%-8s S_p1=%sx (%.1f%%) S_ser=%sx\n" \
               "$t" "$tri" "$min_s" "$med_s" "$p90_s" "$sp_p1" "$eff_p1" "$sp_ser"

        echo -e "$name\t$t\t$tri\t$min_s\t$med_s\t$p90_s\t$max_s\t$sp_p1\t$eff_p1\t$sp_ser\t$eff_ser" >> "$OUT"
        t=$((t * 2))
    done
    echo ""
done
echo "Done -> $OUT"
