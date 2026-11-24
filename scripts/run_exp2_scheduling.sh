#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp2_scheduling.sh — Experiment 2: Scheduling comparison
#
# Compares static vs dynamic(1,64,256) at fixed 8 threads on all graphs.
# Output: results/exp2_scheduling.tsv
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
T="${T:-8}"
OUT="results/exp2_scheduling.tsv"

for b in bin/tc_omp_static bin/tc_omp_dyn1 bin/tc_omp_dynamic bin/tc_omp_dyn256; do
    [ -x "$b" ] || { echo "ERR: $b not found. Run 'make' first."; exit 1; }
done
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

echo -e "graph\tschedule\tthreads\ttriangles\tmin_s" > "$OUT"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)
    echo "=== $name ==="

    for sched_bin in "static:bin/tc_omp_static" "dyn1:bin/tc_omp_dyn1" \
                     "dyn64:bin/tc_omp_dynamic" "dyn256:bin/tc_omp_dyn256"; do
        label="${sched_bin%%:*}"
        binary="${sched_bin##*:}"
        line=$(OMP_PROC_BIND=close OMP_PLACES=cores \
               "$binary" "$g" "$T" 2>/dev/null \
               | awk -v T="$T" '$1==T {print $2, $3}')
        read tri min_s <<< "$line"
        printf "  %-10s  tri=%-10s  min=%-10s\n" "$label" "$tri" "$min_s"
        echo -e "$name\t$label\t$T\t$tri\t$min_s" >> "$OUT"
    done
    echo ""
done
echo "Done → $OUT"
