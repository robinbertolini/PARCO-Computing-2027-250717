#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp3_intersection.sh — Experiment 3: Two-pointer vs Binary search
#
# Tests tc_omp_dynamic (two-pointer) vs tc_omp_binary at fixed threads.
# Output: results/exp3_intersection.tsv
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
T="${T:-8}"
OUT="results/exp3_intersection.tsv"

[ -x "bin/tc_omp_dynamic" ] || { echo "ERR: run 'make' first"; exit 1; }
[ -x "bin/tc_omp_binary"  ] || { echo "ERR: run 'make' first"; exit 1; }
[ -d "$GRAPH_DIR" ]         || { echo "ERR: $GRAPH_DIR not found"; exit 1; }
mkdir -p results

echo -e "graph\tthreads\ttriangles_ptr\ttime_ptr\ttriangles_bin\ttime_bin\tratio_bin_over_ptr" > "$OUT"

printf '%-24s  %10s  %10s  %8s\n' "graph" "ptr(s)" "bin(s)" "ratio"
printf '%-24s  %10s  %10s  %8s\n' "──────────────────────" "──────────" "──────────" "────────"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)

    line_ptr=$(OMP_PROC_BIND=close OMP_PLACES=cores \
               bin/tc_omp_dynamic "$g" "$T" 2>/dev/null \
               | awk -v T="$T" '$1==T {print $2, $3}')
    read tri_ptr time_ptr <<< "$line_ptr"

    line_bin=$(OMP_PROC_BIND=close OMP_PLACES=cores \
               bin/tc_omp_binary "$g" "$T" 2>/dev/null \
               | awk -v T="$T" '$1==T {print $2, $3}')
    read tri_bin time_bin <<< "$line_bin"

    ratio=$(awk -v b="${time_bin:-0}" -v p="${time_ptr:-1}" \
            'BEGIN{ if (p>0) printf "%.2f", b/p; else print "?"}')

    if [ "${tri_ptr:-?}" != "${tri_bin:-?}" ]; then
        echo "  ⚠ MISMATCH on $name: ptr=$tri_ptr bin=$tri_bin" >&2
    fi

    printf '%-24s  %10s  %10s  %8s\n' "$name" "${time_ptr:-?}" "${time_bin:-?}" "$ratio"
    echo -e "$name\t$T\t$tri_ptr\t$time_ptr\t$tri_bin\t$time_bin\t$ratio" >> "$OUT"
done
echo ""
echo "Done → $OUT"
