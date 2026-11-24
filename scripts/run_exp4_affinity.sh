#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp4_affinity.sh — Experiment 4: Thread Affinity (close vs spread)
#
# Compares OMP_PROC_BIND=close vs spread at fixed thread count.
# Only meaningful on multi-socket NUMA nodes. On hpc3 (1 NUMA node)
# differences will be negligible — this is documented as a negative result.
# Output: results/exp4_affinity.tsv
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
BIN="${BIN:-./bin/tc_omp_dynamic}"
T="${T:-8}"
OUT="results/exp4_affinity.tsv"

[ -x "$BIN" ]       || { echo "ERR: $BIN not found. Run 'make' first."; exit 1; }
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

# Record hardware topology
echo "# lscpu output:" >> "$OUT"
lscpu | grep -E "Socket|NUMA|Thread|Core|CPU\(s\)|Model name" | sed 's/^/# /' >> "$OUT"
echo "" >> "$OUT"
echo -e "graph\tpolicy\tthreads\ttriangles\tmin_s" >> "$OUT"

printf '%-24s  %10s  %10s  %8s  %10s\n' "graph" "close(s)" "spread(s)" "ratio" "triangles"
printf '%-24s  %10s  %10s  %8s  %10s\n' "────────────────────────" "──────────" "──────────" "────────" "──────────"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)

    t_close=$(OMP_PROC_BIND=close OMP_PLACES=cores \
              "$BIN" "$g" "$T" 2>/dev/null \
              | awk -v T="$T" '$1==T {print $3}')
    tri=$(OMP_PROC_BIND=close OMP_PLACES=cores \
          "$BIN" "$g" "$T" 2>/dev/null \
          | awk -v T="$T" '$1==T {print $2}')

    t_spread=$(OMP_PROC_BIND=spread OMP_PLACES=cores \
               "$BIN" "$g" "$T" 2>/dev/null \
               | awk -v T="$T" '$1==T {print $3}')

    ratio=$(awk -v s="${t_spread:-0}" -v c="${t_close:-1}" \
            'BEGIN{ if (c>0) printf "%.2f", s/c; else print "?"}')

    printf '%-24s  %10s  %10s  %8s  %10s\n' \
           "$name" "${t_close:-?}" "${t_spread:-?}" "$ratio" "${tri:-?}"
    echo -e "$name\tclose\t$T\t$tri\t${t_close:-?}"  >> "$OUT"
    echo -e "$name\tspread\t$T\t$tri\t${t_spread:-?}" >> "$OUT"
done
echo ""
echo "Done → $OUT"
