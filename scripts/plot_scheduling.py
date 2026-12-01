#!/usr/bin/env python3
"""
scripts/plot_scheduling.py
Reproduce Figure 3 — Scheduling comparison @ 8 threads.

Reads:  results/exp2_scheduling.tsv
        results/exp0_baseline.tsv
Writes: results/figures/fig3_scheduling.png
        results/figures/fig3_scheduling.pdf
"""

import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import LogLocator, NullFormatter, FuncFormatter
import math

RESULTS = "results"
FIGDIR  = "results/figures"
os.makedirs(FIGDIR, exist_ok=True)

COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]

plt.rcParams.update({
    "font.family": "serif", "font.size": 10, "axes.labelsize": 10,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "figure.dpi": 150, "savefig.dpi": 300, "savefig.bbox": "tight",
    "axes.grid": True, "grid.linestyle": ":", "grid.linewidth": 0.5,
    "grid.alpha": 0.55, "axes.axisbelow": True,
})


def load(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def ordered_graphs(rows):
    seen = []
    for r in rows:
        g = r["graph"]
        if g not in seen:
            seen.append(g)
    return seen


def fmt_log_axis(ax):
    ax.set_yscale("log", base=10)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())


def main():
    rows = load(f"{RESULTS}/exp2_scheduling.tsv")
    base_rows = {r["graph"]: float(r["median_s"]) * 1e3
                 for r in load(f"{RESULTS}/exp0_baseline.tsv")}
    if not rows:
        print("No data in exp2_scheduling.tsv"); return

    graphs = ordered_graphs(rows)
    scheds = ["static", "dyn1", "dyn64", "dyn256"]

    med_l = {(r["graph"], r["schedule"]): float(r["median_s"]) * 1e3 for r in rows}
    min_l = {(r["graph"], r["schedule"]): float(r["min_s"])    * 1e3 for r in rows}
    p90_l = {(r["graph"], r["schedule"]): float(r["p90_s"])    * 1e3 for r in rows}

    x = np.arange(len(graphs))
    width = 0.19
    all_vals = [v for v in med_l.values() if v > 0] + list(base_rows.values())

    fig, ax = plt.subplots(figsize=(10.5, 4.3), constrained_layout=True)
    for j, s in enumerate(scheds):
        meds = [med_l.get((g, s), np.nan) for g in graphs]
        mins = [min_l.get((g, s), np.nan) for g in graphs]
        p90s = [p90_l.get((g, s), np.nan) for g in graphs]
        lo = [max(0.0, md - mn) if not (math.isnan(md) or math.isnan(mn)) else np.nan
              for md, mn in zip(meds, mins)]
        hi = [max(0.0, p9 - md) if not (math.isnan(md) or math.isnan(p9)) else np.nan
              for md, p9 in zip(meds, p90s)]
        ax.bar(x + (j - 1.5) * width, meds, width, yerr=[lo, hi], capsize=2,
               label=s, color=COLORS[j], edgecolor="black", linewidth=0.4)

    for i, g in enumerate(graphs):
        if g in base_rows:
            ax.plot([x[i] - 2.1 * width, x[i] + 2.1 * width],
                    [base_rows[g], base_rows[g]],
                    linestyle="--", color="black", linewidth=1.1,
                    label="tc_serial (median)" if i == 0 else None)

    ax.set_xticks(x)
    ax.set_xticklabels(graphs, rotation=15, ha="right")
    ax.set_ylabel("Median runtime (ms, log scale)")
    ax.set_title("Figure 3 — Scheduling comparison @ 8 threads (median, bars: min–P90; dashed: tc_serial)")
    fmt_log_axis(ax)
    ax.legend(loc="upper right", ncol=5, frameon=True, fontsize=8)
    ax.grid(True, axis="y", which="both")

    fig.savefig(f"{FIGDIR}/fig3_scheduling.png", bbox_inches="tight")
    with PdfPages(f"{FIGDIR}/fig3_scheduling.pdf") as pdf:
        pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {FIGDIR}/fig3_scheduling.png  and  {FIGDIR}/fig3_scheduling.pdf")


if __name__ == "__main__":
    main()
