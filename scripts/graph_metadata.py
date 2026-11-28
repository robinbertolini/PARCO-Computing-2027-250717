#!/usr/bin/env python3
"""
scripts/graph_metadata.py
Computes structural & work metadata for every graph in graphs/*.txt:
  V, E, max_deg, avg_deg, density_pct, triangles, wedges, transitivity,
  nnz_L, max_deg_L, avg_deg_L, est_streamed_bytes
Output: results/graph_metadata.tsv
"""
import os
import subprocess
from collections import Counter

GRAPH_DIR = "graphs"
OUT = "results/graph_metadata.tsv"
BIN = "./bin/tc_serial"

os.makedirs("results", exist_ok=True)


def read_edges(path):
    edges = set()
    nodes = set()
    with open(path) as f:
        for line in f:
            if not line.strip() or line[0] in "#%":
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            try:
                u, v = int(parts[0]), int(parts[1])
            except ValueError:
                continue
            if u == v:
                continue
            edges.add((min(u, v), max(u, v)))
            nodes.add(u)
            nodes.add(v)
    return edges, nodes


def triangle_count(path):
    res = subprocess.run([BIN, path], capture_output=True, text=True)
    for line in res.stdout.splitlines():
        if "triangles =" in line:
            return int(line.split("=")[-1].strip())
    return 0


rows = []
for fname in sorted(os.listdir(GRAPH_DIR)):
    if not fname.endswith(".txt"):
        continue
    name = fname[:-4]
    path = os.path.join(GRAPH_DIR, fname)
    edges, nodes = read_edges(path)
    n = len(nodes)
    m = len(edges)

    deg = Counter()
    for u, v in edges:
        deg[u] += 1
        deg[v] += 1

    maxd = max(deg.values()) if deg else 0
    avgd = (2.0 * m / n) if n > 0 else 0.0
    dens = (100.0 * (2.0 * m) / (n * (n - 1))) if n > 1 else 0.0
    wedges = sum(d * (d - 1) // 2 for d in deg.values())

    # Orientation by degree (tie-break by node ID) -> build L degrees
    rank_order = sorted(nodes, key=lambda v: (deg[v], v))
    rank = {v: r for r, v in enumerate(rank_order)}
    deg_L = [0] * n
    L_edges = []
    for u, v in edges:
        ru, rv = rank[u], rank[v]
        if ru > rv:
            deg_L[ru] += 1
            L_edges.append((ru, rv))
        else:
            deg_L[rv] += 1
            L_edges.append((rv, ru))

    nnz_L = m
    maxd_L = max(deg_L) if deg_L else 0
    avgd_L = (nnz_L / n) if n > 0 else 0.0
    # Two-pointer reads (deg_L[u] + deg_L[v]) ints (4B each) per oriented edge (u, v)
    est_streamed_ints = sum(deg_L[u] + deg_L[v] for u, v in L_edges)
    est_streamed_bytes = est_streamed_ints * 4

    tri = triangle_count(path)
    transit = (3.0 * tri / wedges) if wedges > 0 else 0.0

    rows.append((
        name, n, m, maxd, f"{avgd:.2f}", f"{dens:.4f}",
        tri, wedges, f"{transit:.4f}",
        nnz_L, maxd_L, f"{avgd_L:.2f}", est_streamed_bytes
    ))

with open(OUT, "w") as f:
    f.write("graph\tV\tE\tmax_deg\tavg_deg\tdensity_pct\ttriangles\twedges\ttransitivity\tnnz_L\tmax_deg_L\tavg_deg_L\test_streamed_bytes\n")
    for r in rows:
        f.write("\t".join(str(x) for x in r) + "\n")

print(f"Done -> {OUT}")
with open(OUT) as f:
    print(f.read())
