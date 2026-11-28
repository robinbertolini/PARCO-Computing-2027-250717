#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp3_intersection.sh — Experiment 3: Two-pointer vs Binary search
#
# Tests tc_omp_dynamic (two-pointer) vs tc_omp_binary at fixed T threads.
# Reports min, median, p90 for both kernels and median slowdown ratio.
# Output: results/exp3_intersection.tsv (+ appends to results/raw_samples.tsv)
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
T="${T:-8}"
OUT="results/exp3_intersection.tsv"
RAW="results/raw_samples.tsv"

[ -x "bin/tc_omp_dynamic" ] || { echo "ERR: run 'make' first"; exit 1; }
[ -x "bin/tc_omp_binary"  ] || { echo "ERR: run 'make' first"; exit 1; }
[ -d "$GRAPH_DIR" ]         || { echo "ERR: $GRAPH_DIR not found"; exit 1; }
mkdir -p results

echo -e "graph\tthreads\ttriangles_ptr\tptr_min_s\tptr_median_s\tptr_p90_s\ttriangles_bin\tbin_min_s\tbin_median_s\tbin_p90_s\tratio_med_bin_over_ptr" > "$OUT"
if [ ! -f "$RAW" ]; then
    echo -e "experiment\tvariant\tgraph\tthreads\tpolicy\trun_idx\ttime_s" > "$RAW"
fi

printf '%-22s  %10s  %10s  %8s\n' "graph" "ptr_med(s)" "bin_med(s)" "ratio"
printf '%-22s  %10s  %10s  %8s\n' "----------------------" "----------" "----------" "--------"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)

    out_ptr=$(OMP_PROC_BIND=close OMP_PLACES=cores \
              bin/tc_omp_dynamic "$g" "$T" --single 2>/dev/null)
    line_ptr=$(echo "$out_ptr" | awk -v T="$T" '$1==T {print $2, $3, $4, $5; exit}')
    read tri_ptr ptr_min ptr_med ptr_p90 <<< "${line_ptr:-}"

    out_bin=$(OMP_PROC_BIND=close OMP_PLACES=cores \
              bin/tc_omp_binary "$g" "$T" --single 2>/dev/null)
    line_bin=$(echo "$out_bin" | awk -v T="$T" '$1==T {print $2, $3, $4, $5; exit}')
    read tri_bin bin_min bin_med bin_p90 <<< "${line_bin:-}"

    ratio=$(awk -v b="${bin_med:-0}" -v p="${ptr_med:-1}" \
            'BEGIN{ if (p>0) printf "%.3f", b/p; else print "?"}')

    if [ "${tri_ptr:-?}" != "${tri_bin:-?}" ]; then
        echo "  [WARN] MISMATCH on $name: ptr=$tri_ptr bin=$tri_bin" >&2
    fi

    for pair in "two_pointer:$out_ptr" "binary_search:$out_bin"; do
        vname="${pair%%:*}"
        vout="${pair#*:}"
        raw_csv=$(echo "$vout" | awk -v T="t=$T" '/^\[raw\]/ && $2==T {for(i=1;i<=NF;i++) if($i ~ /^runs=/){sub(/^runs=/,"",$i); print $i; exit}}')
        if [ -n "${raw_csv:-}" ]; then
            IFS=',' read -ra vals <<< "$raw_csv"
            for idx in "${!vals[@]}"; do
                echo -e "exp3\t$vname\t$name\t$T\tclose\t$((idx+1))\t${vals[$idx]}" >> "$RAW"
            done
        fi
    done

    printf '%-22s  %10s  %10s  %8s\n' "$name" "${ptr_med:-?}" "${bin_med:-?}" "$ratio"
    echo -e "$name\t$T\t${tri_ptr:-?}\t${ptr_min:-?}\t${ptr_med:-?}\t${ptr_p90:-?}\t${tri_bin:-?}\t${bin_min:-?}\t${bin_med:-?}\t${bin_p90:-?}\t$ratio" >> "$OUT"
done
echo ""
echo "Done -> $OUT"
