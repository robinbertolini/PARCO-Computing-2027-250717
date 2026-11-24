#!/usr/bin/env python3
"""
plot_results.py — Generate all plots for the D1 report
Reads TSV files from results/ and writes PDF plots to plots/

Usage:
    python3 scripts/plot_results.py

Requirements:
    pip install matplotlib numpy
"""

import os, csv
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

os.makedirs("plots", exist_ok=True)

GRAPHS_ORDER = ["ca-HepTh", "ca-CondMat", "ca-AstroPh", "facebook_combined", "com-dblp.ungraph"]
MARKERS      = ['o', 's', '^', 'D', 'v']
COLORS       = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']

# ── Helpers ──────────────────────────────────────────────────────────────────

def load_tsv(path):
    rows = []
    with open(path) as f:
        reader = csv.DictReader(f, delimiter='\t')
        for row in reader:
            if not row or list(row.keys())[0].startswith('#'):
                continue
            rows.append(row)
    return rows

def savefig(fig, name):
    path = f"plots/{name}.pdf"
    fig.savefig(path, bbox_inches='tight', dpi=150)
    print(f"  saved → {path}")
    plt.close(fig)

# ── Plot 1: Strong Scaling Speedup ───────────────────────────────────────────

def plot_scaling():
    path = "results/exp1_scaling.tsv"
    if not os.path.exists(path):
        print(f"[skip] {path} not found"); return

    data = {}   # graph → {threads: speedup}
    for row in load_tsv(path):
        g  = row["graph"]
        t  = int(row["threads"])
        sp = float(row["speedup"])
        data.setdefault(g, {})[t] = sp

    fig, ax = plt.subplots(figsize=(7, 4.5))
    threads = sorted({t for d in data.values() for t in d})
    ideal   = threads

    ax.plot(threads, ideal, 'k--', linewidth=0.9, label='ideal', zorder=0)

    for idx, (g, sp_dict) in enumerate(sorted(data.items())):
        ts  = sorted(sp_dict.keys())
        sps = [sp_dict[t] for t in ts]
        ax.plot(ts, sps, marker=MARKERS[idx % len(MARKERS)],
                color=COLORS[idx % len(COLORS)],
                label=g, linewidth=1.4, markersize=6)

    ax.set_xscale('log', base=2)
    ax.set_xticks(threads)
    ax.get_xaxis().set_major_formatter(ticker.ScalarFormatter())
    ax.set_xlabel('Threads P  (log₂ scale)')
    ax.set_ylabel('Speedup  vs serial (1 thread, same binary)')
    ax.set_title('Strong Scaling — schedule(dynamic, chunk=64)\n'
                 'OMP_PROC_BIND=close  OMP_PLACES=cores')
    ax.legend(fontsize=8, loc='upper left')
    ax.grid(True, alpha=0.3)
    savefig(fig, "exp1_speedup")

# ── Plot 2: Scheduling comparison bar chart ───────────────────────────────────

def plot_scheduling():
    path = "results/exp2_scheduling.tsv"
    if not os.path.exists(path):
        print(f"[skip] {path} not found"); return

    schedules = ["static", "dyn1", "dyn64", "dyn256"]
    data = {}   # graph → {schedule: time_s}
    for row in load_tsv(path):
        g = row["graph"]
        s = row["schedule"]
        t = float(row["min_s"])
        data.setdefault(g, {})[s] = t

    graphs = sorted(data.keys())
    x      = np.arange(len(graphs))
    width  = 0.18
    hatch  = ['', '/', '\\', 'x']

    fig, ax = plt.subplots(figsize=(8, 4))
    for i, sched in enumerate(schedules):
        vals = [data[g].get(sched, 0) for g in graphs]
        ax.bar(x + i*width, vals, width, label=sched,
               hatch=hatch[i], edgecolor='black', linewidth=0.5)

    ax.set_xticks(x + width * 1.5)
    ax.set_xticklabels([g.replace('_combined','').replace('.ungraph','')
                        for g in graphs], rotation=15, ha='right', fontsize=8)
    ax.set_ylabel('Wall time  (s, minimum of 7 runs)')
    ax.set_title(f'Scheduling Comparison — {load_tsv(path)[0]["threads"]} threads\n'
                 'Lower is better')
    ax.legend(fontsize=8)
    ax.grid(True, axis='y', alpha=0.3)
    savefig(fig, "exp2_scheduling")

# ── Plot 3: Two-pointer vs Binary Search ─────────────────────────────────────

def plot_intersection():
    path = "results/exp3_intersection.tsv"
    if not os.path.exists(path):
        print(f"[skip] {path} not found"); return

    data = {}   # graph → (time_ptr, time_bin)
    for row in load_tsv(path):
        data[row["graph"]] = (float(row["time_ptr"]), float(row["time_bin"]))

    graphs  = sorted(data.keys())
    x       = np.arange(len(graphs))
    width   = 0.35
    t_ptr   = [data[g][0] for g in graphs]
    t_bin   = [data[g][1] for g in graphs]

    fig, ax = plt.subplots(figsize=(8, 4))
    bars1 = ax.bar(x - width/2, t_ptr, width, label='two-pointer (merge)',
                   color='#1f77b4', edgecolor='black', linewidth=0.5)
    bars2 = ax.bar(x + width/2, t_bin, width, label='binary search',
                   color='#ff7f0e', hatch='//', edgecolor='black', linewidth=0.5)

    # Annotate ratio above binary bars
    for i, (p, b) in enumerate(zip(t_ptr, t_bin)):
        ratio = b / p if p > 0 else 0
        ax.text(x[i] + width/2, b + 0.001,
                f'{ratio:.1f}×', ha='center', va='bottom', fontsize=7)

    ax.set_xticks(x)
    ax.set_xticklabels([g.replace('_combined','').replace('.ungraph','')
                        for g in graphs], rotation=15, ha='right', fontsize=8)
    ax.set_ylabel('Wall time  (s, minimum of 7 runs)')
    ax.set_title('Intersection Kernel: Two-pointer vs Binary Search\n'
                 f'Fixed threads={list(load_tsv(path))[0]["threads"]}  '
                 'Ratio = binary/ptr (lower ptr is better)')
    ax.legend(fontsize=9)
    ax.grid(True, axis='y', alpha=0.3)
    savefig(fig, "exp3_intersection")

# ── Plot 4: Affinity close vs spread ─────────────────────────────────────────

def plot_affinity():
    path = "results/exp4_affinity.tsv"
    if not os.path.exists(path):
        print(f"[skip] {path} not found"); return

    data = {}   # graph → {policy: time}
    for row in load_tsv(path):
        if row.get("graph","").startswith("#"): continue
        g = row["graph"]; p = row["policy"]; t = float(row["min_s"])
        data.setdefault(g, {})[p] = t

    graphs  = sorted(data.keys())
    x       = np.arange(len(graphs))
    width   = 0.35
    t_close  = [data[g].get("close",  0) for g in graphs]
    t_spread = [data[g].get("spread", 0) for g in graphs]

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(x - width/2, t_close,  width, label='close',  color='#2ca02c', edgecolor='black', lw=0.5)
    ax.bar(x + width/2, t_spread, width, label='spread', color='#d62728',
           hatch='\\\\', edgecolor='black', lw=0.5)

    ax.set_xticks(x)
    ax.set_xticklabels([g.replace('_combined','').replace('.ungraph','')
                        for g in graphs], rotation=15, ha='right', fontsize=8)
    ax.set_ylabel('Wall time  (s, minimum of 7 runs)')
    ax.set_title('Thread Affinity: OMP_PROC_BIND=close vs spread\n'
                 '(1 NUMA node on hpc3 → negligible difference expected)')
    ax.legend(fontsize=9)
    ax.grid(True, axis='y', alpha=0.3)
    savefig(fig, "exp4_affinity")

# ── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Generating plots...")
    plot_scaling()
    plot_scheduling()
    plot_intersection()
    plot_affinity()
    print("All plots saved to plots/")
