#!/usr/bin/env python3
"""
scripts/plot_intersection.py
Reproduce Figure 4 — Two-pointer vs binary-search intersection @ p=8.

Reads:  results/exp3_intersection.tsv
Writes: results/figures/fig4_intersection.png
        results/figures/fig4_intersection.pdf
"""

import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FuncFormatter, NullFormatter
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


def fmt_log(ax, axis="y"):
    if axis == "y":
        ax.set_yscale("log", base=10)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}"))
        ax.yaxis.set_minor_formatter(NullFormatter())


def main():
    rows = load(f"{RESULTS}/exp3_intersection.tsv")
    if not rows:
        print("No data in exp3_intersection.tsv"); return
    graphs = ordered_graphs(rows)

    t_ptr     = [float(r["ptr_median_s"]) * 1e3 for r in rows]
    t_ptr_min = [float(r["ptr_min_s"])    * 1e3 for r in rows]
    t_ptr_p90 = [float(r["ptr_p90_s"])    * 1e3 for r in rows]
    t_bin     = [float(r["bin_median_s"]) * 1e3 for r in rows]
    t_bin_min = [float(r["bin_min_s"])    * 1e3 for r in rows]
    t_bin_p90 = [float(r["bin_p90_s"])    * 1e3 for r in rows]
    ratio     = [float(r["ratio_med_bin_over_ptr"]) for r in rows]

    def errbars(meds, mins, p90s):
        lo = [max(0.0, md - mn) for md, mn in zip(meds, mins)]
        hi = [max(0.0, p9 - md) for md, p9 in zip(meds, p90s)]
        return [lo, hi]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2),
                                   constrained_layout=True,
                                   gridspec_kw={"width_ratios": [1.4, 1]})

    x = np.arange(len(graphs))
    w = 0.36
    ax1.bar(x - w / 2, t_ptr, w, yerr=errbars(t_ptr, t_ptr_min, t_ptr_p90),
            capsize=2.5, label="two-pointer", color=COLORS[0],
            edgecolor="black", linewidth=0.4)
    ax1.bar(x + w / 2, t_bin, w, yerr=errbars(t_bin, t_bin_min, t_bin_p90),
            capsize=2.5, label="binary search", color=COLORS[1],
            edgecolor="black", linewidth=0.4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(graphs, rotation=15, ha="right")
    ax1.set_ylabel("Median runtime (ms, log scale)")
    ax1.set_title("(a) Runtime @ p=8 threads (bars: min–P90)")
    fmt_log(ax1)
    ax1.legend(loc="upper left", frameon=True)

    ax2.bar(x, ratio, 0.58, color=COLORS[1], edgecolor="black", linewidth=0.4)
    ax2.axhline(1.0, color="black", linestyle="--", linewidth=0.9, label="parity (1×)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(graphs, rotation=15, ha="right")
    ax2.set_ylabel(r"Slowdown $t_{\mathrm{bin}} / t_{\mathrm{ptr}}$ ($\times$, log scale)")
    ax2.set_title("(b) Median slowdown of binary search")
    fmt_log(ax2)
    ax2.set_ylim(top=max(ratio) * 1.45)
    ax2.legend(loc="upper left", frameon=True)
    for xi, r in zip(x, ratio):
        ax2.annotate(f"{r:.2f}×", (xi, r), textcoords="offset points",
                     xytext=(0, 5), ha="center", fontsize=8.5)

    fig.suptitle(
        "Figure 4 — Two-pointer vs. binary-search intersection at $p=8$"
        " (dynamic, chunk=64), median and min–P90 over 10 runs,"
        r" and relative slowdown $t_{\mathrm{bin}}/t_{\mathrm{ptr}}$",
        fontsize=10.5)

    fig.savefig(f"{FIGDIR}/fig4_intersection.png", bbox_inches="tight")
    with PdfPages(f"{FIGDIR}/fig4_intersection.pdf") as pdf:
        pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {FIGDIR}/fig4_intersection.png  and  {FIGDIR}/fig4_intersection.pdf")


if __name__ == "__main__":
    main()
