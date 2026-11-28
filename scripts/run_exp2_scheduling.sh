#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp2_scheduling.sh — Experiment 2: Scheduling comparison
#
# Compares static vs dynamic(1, 64, 256) at fixed T threads on all graphs.
# Records min, median, p90, max so plots and tables show robust statistics.
# Output: results/exp2_scheduling.tsv (+ appends to results/raw_samples.tsv)
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
T="${T:-8}"
OUT="results/exp2_scheduling.tsv"
RAW="results/raw_samples.tsv"

for b in bin/tc_omp_static bin/tc_omp_dyn1 bin/tc_omp_dynamic bin/tc_omp_dyn256; do
    [ -x "$b" ] || { echo "ERR: $b not found. Run 'make' first."; exit 1; }
done
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

echo -e "graph\tschedule\tthreads\ttriangles\tmin_s\tmedian_s\tp90_s\tmax_s" > "$OUT"
if [ ! -f "$RAW" ]; then
    echo -e "experiment\tvariant\tgraph\tthreads\tpolicy\trun_idx\ttime_s" > "$RAW"
fi

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)
    echo "=== $name ==="

    for sched_bin in "static:bin/tc_omp_static" "dyn1:bin/tc_omp_dyn1" \
                     "dyn64:bin/tc_omp_dynamic" "dyn256:bin/tc_omp_dyn256"; do
        label="${sched_bin%%:*}"
        binary="${sched_bin##*:}"

        output=$(OMP_PROC_BIND=close OMP_PLACES=cores \
                 "$binary" "$g" "$T" --single 2>/dev/null)
        line=$(echo "$output" | awk -v T="$T" '$1==T {print $2, $3, $4, $5, $6; exit}')
        read tri min_s med_s p90_s max_s <<< "${line:-}"

        raw_csv=$(echo "$output" | awk -v T="t=$T" '/^\[raw\]/ && $2==T {for(i=1;i<=NF;i++) if($i ~ /^runs=/){sub(/^runs=/,"",$i); print $i; exit}}')
        if [ -n "${raw_csv:-}" ]; then
            IFS=',' read -ra vals <<< "$raw_csv"
            for idx in "${!vals[@]}"; do
                echo -e "exp2\t$label\t$name\t$T\tclose\t$((idx+1))\t${vals[$idx]}" >> "$RAW"
            done
        fi

        printf "  %-8s  tri=%-10s  min=%-8s  med=%-8s  p90=%-8s\n" \
               "$label" "${tri:-?}" "${min_s:-?}" "${med_s:-?}" "${p90_s:-?}"
        echo -e "$name\t$label\t$T\t${tri:-?}\t${min_s:-?}\t${med_s:-?}\t${p90_s:-?}\t${max_s:-?}" >> "$OUT"
    done
    echo ""
done
echo "Done -> $OUT"
