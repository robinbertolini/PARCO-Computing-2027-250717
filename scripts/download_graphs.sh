#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# download_graphs.sh — Reproducible dataset acquisition & synthetic K_500
#
# Downloads SNAP datasets and generates K_500.txt deterministically.
# Usage:
#   bash scripts/download_graphs.sh             # downloads all incl. com-dblp
#   bash scripts/download_graphs.sh --no-dblp   # skips com-dblp
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

mkdir -p graphs
cd graphs

download_snap() {
    local url="$1"
    local gz="$2"
    local txt="$3"
    if [ -f "$txt" ]; then
        echo "[skip] $txt already exists"
    else
        echo "[get]  $url"
        wget -q --show-progress "$url" -O "$gz"
        gunzip -f "$gz"
    fi
}

download_snap "https://snap.stanford.edu/data/ca-HepTh.txt.gz"          "ca-HepTh.txt.gz"          "ca-HepTh.txt"
download_snap "https://snap.stanford.edu/data/ca-CondMat.txt.gz"        "ca-CondMat.txt.gz"        "ca-CondMat.txt"
download_snap "https://snap.stanford.edu/data/ca-AstroPh.txt.gz"        "ca-AstroPh.txt.gz"        "ca-AstroPh.txt"
download_snap "https://snap.stanford.edu/data/facebook_combined.txt.gz" "facebook_combined.txt.gz" "facebook_combined.txt"

if [ "${1:-}" != "--no-dblp" ]; then
    download_snap "https://snap.stanford.edu/data/bigdata/communities/com-dblp.ungraph.txt.gz" \
                  "com-dblp.ungraph.txt.gz" "com-dblp.ungraph.txt"
fi

if [ ! -f "K_500.txt" ]; then
    echo "[gen]  K_500.txt (complete graph, n=500, E=124750)"
    python3 -c '
with open("K_500.txt", "w") as f:
    for i in range(500):
        for j in range(i + 1, 500):
            f.write(f"{i} {j}\n")
'
else
    echo "[skip] K_500.txt already exists"
fi

cd ..
ls -lh graphs/*.txt
