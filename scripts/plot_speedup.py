#!/usr/bin/env python3
"""
scripts/plot_speedup.py
Reproduce Figure 2 — Strong-scaling speedup (median; bars: min–P90).

Reads:  results/exp1_scaling.tsv
Writes: results/figures/fig2_speedup.png
        results/figures/fig2_speedup.pdf
"""

import csv
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import LogLocator, NullFormatter

RESULTS = "results"
FIGDIR  = "results/figures"
os.makedirs(FIGDIR, exist_ok=True)

COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10, "axes.labelsize": 10,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    "legend.fontsize": 8.5, "figure.dpi": 150, "savefig.dpi": 300,
    "savefig.bbox": "tight", "axes.grid": True,
    "grid.linestyle": ":", "grid.linewidth": 0.5, "grid.alpha": 0.55,
    "axes.axisbelow": True, "lines.linewidth": 1.6, "lines.markersize": 5.0,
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


def err_bars(meds, sp_lo, sp_hi):
    lo = [max(0.0, md - mn) for md, mn in zip(meds, sp_lo)]
    hi = [max(0.0, hi - md) for md, hi in zip(meds, sp_hi)]
    return [lo, hi]


def main():
    rows = load(f"{RESULTS}/exp1_scaling.tsv")
    if not rows:
        print("No data in exp1_scaling.tsv"); return
    graphs = ordered_graphs(rows)
    ncols = 3
    nrows = math.ceil(max(len(graphs) + 1, 1) / ncols)

    fig, axes = plt.subplots(nrows, ncols, figsize=(10.5, 3.1 * nrows),
                              constrained_layout=True)
    axes = np.atleast_1d(axes).flatten()

    for k, g in enumerate(graphs):
        ax = axes[k]
        rs = sorted([r for r in rows if r["graph"] == g],
                    key=lambda r: int(r["threads"]))
        t      = [int(r["threads"]) for r in rs]
        sp_p1  = [float(r["speedup_p1"]) for r in rs]
        sp_ser = [float(r["speedup_serial"]) for r in rs]
        t1_med = float(rs[0]["median_s"])
        sp_lo  = [t1_med / float(r["p90_s"]) for r in rs]
        sp_hi  = [t1_med / float(r["min_s"]) for r in rs]
        yerr   = err_bars(sp_p1, sp_lo, sp_hi)

        ax.plot(t, t, ":", color="black", label="ideal (linear)")
        ax.errorbar(t, sp_p1, yerr=yerr, fmt="o-", color=COLORS[0], capsize=3,
                    label=r"vs $p=1$ (median, min–P90)")
        ax.plot(t, sp_ser, "s--", color=COLORS[1], alpha=0.85,
                label="vs tc_serial (median)")

        ax.set_xscale("log", base=2)
        ax.set_xticks(t)
        ax.set_xticklabels([str(x) for x in t])
        ax.xaxis.set_minor_locator(LogLocator(base=2, subs=[]))
        ax.set_xlabel("Threads $p$")
        ax.set_ylabel(r"Speedup $S(p)$ ($\times$)")
        ax.set_title(f"({chr(97+k)}) {g}")
        ax.set_ylim(bottom=0.5)

    for idx in range(len(graphs), len(axes)):
        ax = axes[idx]
        if idx == len(graphs):
            h, l = axes[0].get_legend_handles_labels()
            ax.legend(h, l, loc="center", frameon=True, fontsize=9)
        ax.axis("off")

    fig.suptitle("Figure 2 — Strong-scaling speedup (median; bars: min–P90 over 10 runs)", fontsize=11)

    fig.savefig(f"{FIGDIR}/fig2_speedup.png", bbox_inches="tight")
    with PdfPages(f"{FIGDIR}/fig2_speedup.pdf") as pdf:
        pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {FIGDIR}/fig2_speedup.png  and  {FIGDIR}/fig2_speedup.pdf")


if __name__ == "__main__":
    main()
