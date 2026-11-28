#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_exp5_perf.sh — Experiment 5: Hardware Performance Counters (perf stat)
#
# Collects cycles, instructions, IPC, cache-references, cache-misses, and
# L1-dcache-load-misses to provide empirical hardware evidence for:
#   (a) Two-pointer vs binary-search cache behaviour @ T threads
#   (b) Scaling across 1,2,4,T threads on the largest graph
#
# Gracefully skips if `perf` is unavailable or blocked by perf_event_paranoid.
# Output: results/exp5_perf.tsv
# ─────────────────────────────────────────────────────────────────────────────
set -uo pipefail

GRAPH_DIR="${GRAPH_DIR:-graphs}"
T="${T:-8}"
OUT="results/exp5_perf.tsv"

mkdir -p results
echo -e "experiment\tgraph\tvariant\tthreads\tcycles\tinstructions\tipc\tcache_refs\tcache_misses\tcache_miss_pct\tl1d_load_misses\twall_s" > "$OUT"

if ! command -v perf >/dev/null 2>&1; then
    echo "[WARN] 'perf' not found; skipping hardware counter collection."
    exit 0
fi

# Probe whether perf stat works on this node
if ! perf stat -x, -e cycles,instructions -- true >/dev/null 2>&1; then
    echo "[WARN] 'perf stat' not permitted (perf_event_paranoid); skipping."
    exit 0
fi

run_perf() {
    local exp="$1"
    local gpath="$2"
    local gname="$3"
    local variant="$4"
    local bin="$5"
    local threads="$6"

    local pcsv
    pcsv=$(OMP_PROC_BIND=close OMP_PLACES=cores \
           perf stat -x, -e task-clock,cycles,instructions,cache-references,cache-misses,L1-dcache-load-misses \
           "$bin" "$gpath" "$threads" --single 2>&1 >/dev/null)

    # Parse perf CSV lines (val,unit,event,...)
    local cyc ins cref cmiss l1m ipc cm_pct wall
    cyc=$(echo "$pcsv"   | awk -F',' '$3 ~ /^cycles/{print $1; exit}')
    ins=$(echo "$pcsv"   | awk -F',' '$3 ~ /^instructions/{print $1; exit}')
    cref=$(echo "$pcsv"  | awk -F',' '$3 ~ /^cache-references/{print $1; exit}')
    cmiss=$(echo "$pcsv" | awk -F',' '$3 ~ /^cache-misses/{print $1; exit}')
    l1m=$(echo "$pcsv"   | awk -F',' '$3 ~ /^L1-dcache-load-misses/{print $1; exit}')
    wall=$(echo "$pcsv"  | awk -F',' '$3 ~ /^task-clock/{printf "%.4f", $1/1000.0; exit}')

    [[ "${cyc:-}"   =~ ^[0-9]+$ ]] || cyc="NA"
    [[ "${ins:-}"   =~ ^[0-9]+$ ]] || ins="NA"
    [[ "${cref:-}"  =~ ^[0-9]+$ ]] || cref="NA"
    [[ "${cmiss:-}" =~ ^[0-9]+$ ]] || cmiss="NA"
    [[ "${l1m:-}"   =~ ^[0-9]+$ ]] || l1m="NA"
    [ -z "${wall:-}" ] && wall="NA"

    ipc=$(awk -v i="$ins" -v c="$cyc" 'BEGIN{if(i != "NA" && c != "NA" && c+0>0) printf "%.3f", i/c; else print "NA"}')
    cm_pct=$(awk -v m="$cmiss" -v r="$cref" 'BEGIN{if(m != "NA" && r != "NA" && r+0>0) printf "%.2f", 100.0*m/r; else print "NA"}')

    printf "  %-10s %-20s %-10s t=%-2d IPC=%-6s cache_miss=%s%% (%s / %s)\n" \
           "$exp" "$gname" "$variant" "$threads" "$ipc" "$cm_pct" "$cmiss" "$cref"
    echo -e "$exp\t$gname\t$variant\t$threads\t$cyc\t$ins\t$ipc\t$cref\t$cmiss\t$cm_pct\t$l1m\t$wall" >> "$OUT"
}

echo "=== Perf (a): Two-pointer vs Binary search @ t=$T ==="
for g in "$GRAPH_DIR"/*.txt; do
    name=$(basename "$g" .txt)
    run_perf "kernel" "$g" "$name" "two_pointer" "bin/tc_omp_dynamic" "$T"
    run_perf "kernel" "$g" "$name" "binary_search" "bin/tc_omp_binary" "$T"
done

# Pick largest graph by file size for scaling perf sweep
largest=$(ls -S "$GRAPH_DIR"/*.txt | head -n 1)
if [ -n "${largest:-}" ]; then
    lname=$(basename "$largest" .txt)
    echo "=== Perf (b): Scaling counters on largest graph ($lname) ==="
    t=1
    while [ "$t" -le "$T" ]; do
        run_perf "scaling" "$largest" "$lname" "two_pointer" "bin/tc_omp_dynamic" "$t"
        t=$((t * 2))
    done
fi

echo "Done -> $OUT"
