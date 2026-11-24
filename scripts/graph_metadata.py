#!/usr/bin/env python3
"""
scripts/graph_metadata.py
Per ogni grafo in graphs/*.txt calcola:
  |V|, |E|, max_deg, avg_deg, density_pct, triangles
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
            nodes.add(u); nodes.add(v)
    return edges, nodes

def triangle_count(path):
    res = subprocess.run([BIN, path], capture_output=True, text=True)
    for line in res.stdout.splitlines():
        if "triangles =" in line:
            return line.split("=")[-1].strip()
    return "?"

rows = []
for fname in sorted(os.listdir(GRAPH_DIR)):
    if not fname.endswith(".txt"):
        continue
    name = fname[:-4]
    path = os.path.join(GRAPH_DIR, fname)
    edges, nodes = read_edges(path)
    n = len(nodes); m = len(edges)
    deg = Counter()
    for u, v in edges:
        deg[u] += 1
        deg[v] += 1
    maxd = max(deg.values()) if deg else 0
    avgd = 2 * m / n if n > 0 else 0
    dens = 100.0 * (2 * m) / (n * (n - 1)) if n > 1 else 0
    tri = triangle_count(path)
    rows.append((name, n, m, maxd, f"{avgd:.2f}", f"{dens:.4f}", tri))

with open(OUT, "w") as f:
    f.write("graph\tV\tE\tmax_deg\tavg_deg\tdensity_pct\ttriangles\n")
    for r in rows:
        f.write("\t".join(str(x) for x in r) + "\n")

print(f"Done → {OUT}")
print(open(OUT).read())
