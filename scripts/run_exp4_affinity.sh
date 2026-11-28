#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp4_affinity.sh — Experiment 4: Thread Affinity (close vs spread)
#
# Compares OMP_PROC_BIND=close vs spread at fixed T threads.
# Records min, median, p90, max and logs hardware/cpuset topology.
# Output: results/exp4_affinity.tsv (+ appends to results/raw_samples.tsv)
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
BIN="${BIN:-./bin/tc_omp_dynamic}"
T="${T:-8}"
OUT="results/exp4_affinity.tsv"
RAW="results/raw_samples.tsv"

[ -x "$BIN" ]       || { echo "ERR: $BIN not found. Run 'make' first."; exit 1; }
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

{
    echo "# lscpu output:"
    lscpu | grep -E "Socket|NUMA|Thread|Core|CPU\(s\)|Model name" | sed 's/^/# /'
    if [ -f /proc/self/status ]; then
        grep -E "Cpus_allowed_list|Mems_allowed_list" /proc/self/status | sed 's/^/# /'
    fi
    echo ""
    echo -e "graph\tpolicy\tthreads\ttriangles\tmin_s\tmedian_s\tp90_s\tmax_s"
} > "$OUT"

if [ ! -f "$RAW" ]; then
    echo -e "experiment\tvariant\tgraph\tthreads\tpolicy\trun_idx\ttime_s" > "$RAW"
fi

printf '%-22s  %10s  %10s  %8s  %10s\n' "graph" "close_med" "spread_med" "ratio" "triangles"
printf '%-22s  %10s  %10s  %8s  %10s\n' "----------------------" "----------" "----------" "--------" "----------"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)

    out_c=$(OMP_PROC_BIND=close OMP_PLACES=cores \
            "$BIN" "$g" "$T" --single 2>/dev/null)
    line_c=$(echo "$out_c" | awk -v T="$T" '$1==T {print $2, $3, $4, $5, $6; exit}')
    read tri c_min c_med c_p90 c_max <<< "${line_c:-}"

    out_s=$(OMP_PROC_BIND=spread OMP_PLACES=cores \
            "$BIN" "$g" "$T" --single 2>/dev/null)
    line_s=$(echo "$out_s" | awk -v T="$T" '$1==T {print $2, $3, $4, $5, $6; exit}')
    read tri_s s_min s_med s_p90 s_max <<< "${line_s:-}"

    ratio=$(awk -v s="${s_med:-0}" -v c="${c_med:-1}" \
            'BEGIN{ if (c>0) printf "%.3f", s/c; else print "?"}')

    for pair in "close:$out_c" "spread:$out_s"; do
        pname="${pair%%:*}"
        pout="${pair#*:}"
        raw_csv=$(echo "$pout" | awk -v T="t=$T" '/^\[raw\]/ && $2==T {for(i=1;i<=NF;i++) if($i ~ /^runs=/){sub(/^runs=/,"",$i); print $i; exit}}')
        if [ -n "${raw_csv:-}" ]; then
            IFS=',' read -ra vals <<< "$raw_csv"
            for idx in "${!vals[@]}"; do
                echo -e "exp4\ttc_omp_dynamic\t$name\t$T\t$pname\t$((idx+1))\t${vals[$idx]}" >> "$RAW"
            done
        fi
    done

    printf '%-22s  %10s  %10s  %8s  %10s\n' \
           "$name" "${c_med:-?}" "${s_med:-?}" "$ratio" "${tri:-?}"
    echo -e "$name\tclose\t$T\t${tri:-?}\t${c_min:-?}\t${c_med:-?}\t${c_p90:-?}\t${c_max:-?}"  >> "$OUT"
    echo -e "$name\tspread\t$T\t${tri_s:-?}\t${s_min:-?}\t${s_med:-?}\t${s_p90:-?}\t${s_max:-?}" >> "$OUT"
done
echo ""
echo "Done -> $OUT"
