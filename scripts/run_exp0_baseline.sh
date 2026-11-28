#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp0_baseline.sh — Experiment 0: Pure Sequential Baseline & Preprocessing
#
# Runs bin/tc_serial (compiled WITHOUT -fopenmp) on all graphs in graphs/*.txt.
# Records preprocessing breakdown (load, rank, build_L) and counting statistics
# (min, median, p90, max over BENCH_RUNS after 1 warm-up).
# Also initializes results/raw_samples.tsv.
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
BIN="${BIN:-./bin/tc_serial}"
OUT="results/exp0_baseline.tsv"
RAW="results/raw_samples.tsv"

[ -x "$BIN" ]       || { echo "ERR: $BIN not found. Run 'make' first."; exit 1; }
[ -d "$GRAPH_DIR" ] || { echo "ERR: $GRAPH_DIR not found."; exit 1; }
mkdir -p results

echo -e "graph\tt_load_s\tt_rank_s\tt_build_s\tt_preproc_s\ttriangles\tmin_s\tmedian_s\tp90_s\tmax_s" > "$OUT"
echo -e "experiment\tvariant\tgraph\tthreads\tpolicy\trun_idx\ttime_s" > "$RAW"

for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)
    echo "=== $name (serial) ==="

    output=$("$BIN" "$g" 2>/dev/null)

    # [preprocess] load=0.012345s  rank=0.000123s  build=0.004567s
    pre_line=$(echo "$output" | awk '/^\[preprocess\]  load=/{print}')
    t_load=$(echo "$pre_line" | sed -n 's/.*load=\([0-9.]*\)s.*/\1/p')
    t_rank=$(echo "$pre_line" | sed -n 's/.*rank=\([0-9.]*\)s.*/\1/p')
    t_build=$(echo "$pre_line" | sed -n 's/.*build=\([0-9.]*\)s.*/\1/p')
    t_preproc=$(awk -v a="${t_load:-0}" -v b="${t_rank:-0}" -v c="${t_build:-0}" \
                'BEGIN{printf "%.6f", a+b+c}')

    tri=$(echo "$output" | awk -F'=' '/^\[result\]/{gsub(/ /,"",$2); print $2}')
    tim_line=$(echo "$output" | awk '/^\[timing\]/{print}')
    min_s=$(echo "$tim_line" | sed -n 's/.*min=\([0-9.]*\)s.*/\1/p')
    med_s=$(echo "$tim_line" | sed -n 's/.*median=\([0-9.]*\)s.*/\1/p')
    p90_s=$(echo "$tim_line" | sed -n 's/.*p90=\([0-9.]*\)s.*/\1/p')
    max_s=$(echo "$tim_line" | sed -n 's/.*max=\([0-9.]*\)s.*/\1/p')

    raw_csv=$(echo "$output" | awk '/^\[raw\]/{for(i=1;i<=NF;i++) if($i ~ /^runs=/){sub(/^runs=/,"",$i); print $i}}')
    if [ -n "${raw_csv:-}" ]; then
        IFS=',' read -ra vals <<< "$raw_csv"
        for idx in "${!vals[@]}"; do
            echo -e "exp0\ttc_serial\t$name\t1\tnone\t$((idx+1))\t${vals[$idx]}" >> "$RAW"
        done
    fi

    printf "  preproc=%.6fs (load=%.6f rank=%.6f build=%.6f) | tri=%s | med=%.6fs p90=%.6fs\n" \
           "$t_preproc" "${t_load:-0}" "${t_rank:-0}" "${t_build:-0}" "${tri:-?}" "${med_s:-?}" "${p90_s:-?}"
    echo -e "$name\t${t_load:-0}\t${t_rank:-0}\t${t_build:-0}\t$t_preproc\t${tri:-?}\t${min_s:-?}\t${med_s:-?}\t${p90_s:-?}\t${max_s:-?}" >> "$OUT"
done
echo "Done -> $OUT"
