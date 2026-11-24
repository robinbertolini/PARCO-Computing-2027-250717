#!/usr/bin/env python3
"""
scripts/plot_results.py
Paper-quality figures for Deliverable 1 (Parallel Triangle Counting).

Reads:
    results/exp1_scaling.tsv
    results/exp2_scheduling.tsv
    results/exp3_intersection.tsv
    results/exp4_affinity.tsv

Writes:
    results/figures.pdf            (multi-page, one figure per page)
    results/figures/figN_*.png     (individual PNGs, 300 dpi)

Run from the Deliverable1/ root:
    python3 scripts/plot_results.py
"""

import csv
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import LogLocator, NullFormatter

# ── Paper style ────────────────────────────────────────────────────────────
plt.rcParams.update({
    "font.family":       "serif",
    "font.serif":        ["DejaVu Serif", "Times New Roman", "Liberation Serif"],
    "mathtext.fontset":  "dejavuserif",
    "font.size":         10,
    "axes.titlesize":    10,
    "axes.labelsize":    10,
    "xtick.labelsize":   9,
    "ytick.labelsize":   9,
    "legend.fontsize":   8.5,
    "figure.dpi":        150,
    "savefig.dpi":       300,
    "savefig.bbox":      "tight",
    "axes.grid":         True,
    "grid.linestyle":    ":",
    "grid.linewidth":    0.5,
    "grid.alpha":        0.55,
    "axes.axisbelow":    True,
    "lines.linewidth":   1.6,
    "lines.markersize":  5.5,
})

# Tol bright palette
COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#F0E442",
          "#56B4E9", "#E69F00", "#8B4513"]

RESULTS = "results"
FIGDIR  = "results/figures"
os.makedirs(FIGDIR, exist_ok=True)


# ── helpers ────────────────────────────────────────────────────────────────
def load(path):
    with open(path) as f:
        # Salta righe vuote e righe di commento (es. # lscpu output: ...)
        lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))

def ordered_graphs(rows):
    seen = []
    for r in rows:
        g = r["graph"]
        if g not in seen:
            seen.append(g)
    return seen


def fmt_log_axis(ax, axis="y", base=10):
    if axis == "y":
        ax.set_yscale("log", base=base)
        ax.yaxis.set_major_locator(LogLocator(base=base))
        ax.yaxis.set_minor_locator(LogLocator(base=base,
                                              subs=np.arange(2, 10) * 0.1))
        ax.yaxis.set_minor_formatter(NullFormatter())
    else:
        ax.set_xscale("log", base=base)


def save(pdf, fig, name):
    pdf.savefig(fig, bbox_inches="tight")
    fig.savefig(f"{FIGDIR}/{name}.png", bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {FIGDIR}/{name}.png")


# ── FIG 1: runtime scaling ────────────────────────────────────────────────
def fig_runtime(pdf):
    rows = load(f"{RESULTS}/exp1_scaling.tsv")
    graphs = ordered_graphs(rows)

    fig, axes = plt.subplots(2, 3, figsize=(10.5, 6),
                             constrained_layout=True)
    axes = axes.flatten()
    for k, g in enumerate(graphs):
        ax = axes[k]
        rs = sorted([r for r in rows if r["graph"] == g],
                    key=lambda r: int(r["threads"]))
        t  = [int(r["threads"]) for r in rs]
        mn = [float(r["min_s"])    * 1e3 for r in rs]
        md = [float(r["median_s"]) * 1e3 for r in rs]
        p90 = [float(r["p90_s"])   * 1e3 for r in rs]

        ax.plot(t, mn,  "o-",  color=COLORS[0], label="min")
        ax.plot(t, md,  "s--", color=COLORS[1], label="median")
        ax.plot(t, p90, "^:",  color=COLORS[2], label="P90")

        fmt_log_axis(ax, "x", base=2)
        fmt_log_axis(ax, "y", base=10)
        ax.set_xticks(t)
        ax.set_xticklabels([str(x) for x in t])
        ax.xaxis.set_minor_locator(LogLocator(base=2, subs=[]))
        ax.set_xlabel("Threads $p$")
        ax.set_ylabel("Runtime (ms, log scale)")
        ax.set_title(f"({chr(97+k)}) {g}")

    # legend panel
    if len(graphs) < len(axes):
        ax = axes[len(graphs)]
        h, l = axes[0].get_legend_handles_labels()
        ax.legend(h, l, loc="center", frameon=True, fontsize=10,
                  title="Statistic (7 runs)")
        ax.axis("off")

    fig.suptitle("Figure 1 — Strong-scaling runtime: min / median / P90 "
                 "over 7 runs (log-log)", fontsize=11)
    save(pdf, fig, "fig1_runtime_scaling")


# ── FIG 2: speedup vs ideal ───────────────────────────────────────────────
def fig_speedup(pdf):
    rows = load(f"{RESULTS}/exp1_scaling.tsv")
    graphs = ordered_graphs(rows)

    fig, axes = plt.subplots(2, 3, figsize=(10.5, 6),
                             constrained_layout=True)
    axes = axes.flatten()
    for k, g in enumerate(graphs):
        ax = axes[k]
        rs = sorted([r for r in rows if r["graph"] == g],
                    key=lambda r: int(r["threads"]))
        t  = [int(r["threads"]) for r in rs]
        sp = [float(r["speedup"]) for r in rs]

        ax.plot(t, t,  ":", color="black", label="ideal (linear)")
        ax.plot(t, sp, "o-", color=COLORS[0], label="measured")

        ax.set_xscale("log", base=2)
        ax.set_xticks(t)
        ax.set_xticklabels([str(x) for x in t])
        ax.xaxis.set_minor_locator(LogLocator(base=2, subs=[]))
        ax.set_xlabel("Threads $p$")
        ax.set_ylabel("Speedup $S_p = T_1/T_p$ (×)")
        ax.set_title(f"({chr(97+k)}) {g}")
        ax.set_ylim(bottom=0.9)

    if len(graphs) < len(axes):
        ax = axes[len(graphs)]
        h, l = axes[0].get_legend_handles_labels()
        ax.legend(h, l, loc="center", frameon=True, fontsize=10)
        ax.axis("off")

    fig.suptitle("Figure 2 — Speedup vs. thread count "
                 "(dotted: ideal linear scaling)", fontsize=11)
    save(pdf, fig, "fig2_speedup")


# ── FIG 3: scheduling comparison (bar chart, log-y) ───────────────────────
def fig_scheduling(pdf):
    rows = load(f"{RESULTS}/exp2_scheduling.tsv")
    graphs = ordered_graphs(rows)
    scheds = ["static", "dyn1", "dyn64", "dyn256"]
    lookup = {(r["graph"], r["schedule"]): float(r["min_s"]) * 1e3
              for r in rows}

    x = np.arange(len(graphs))
    width = 0.2

    fig, ax = plt.subplots(figsize=(10.5, 4.2), constrained_layout=True)
    for j, s in enumerate(scheds):
        vals = [lookup.get((g, s), np.nan) for g in graphs]
        ax.bar(x + (j - 1.5) * width, vals, width,
               label=s, color=COLORS[j],
               edgecolor="black", linewidth=0.4)

    ax.set_xticks(x)
    ax.set_xticklabels(graphs, rotation=15, ha="right")
    ax.set_ylabel("Runtime (ms, log scale)")
    ax.set_title("Figure 3 — Scheduling comparison at 8 threads "
                 "(static vs dynamic chunk = 1, 64, 256)")
    fmt_log_axis(ax, "y", base=10)
    ax.legend(loc="upper right", ncol=4, frameon=True)
    ax.grid(True, axis="y", which="both")

    save(pdf, fig, "fig3_scheduling")


# ── FIG 4: intersection kernel ────────────────────────────────────────────
def fig_intersection(pdf):
    rows = load(f"{RESULTS}/exp3_intersection.tsv")
    graphs = ordered_graphs(rows)
    t_ptr = [float(r["time_ptr"]) * 1e3 for r in rows]
    t_bin = [float(r["time_bin"]) * 1e3 for r in rows]
    ratio = [float(r["ratio_bin_over_ptr"]) for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2),
                                   constrained_layout=True,
                                   gridspec_kw={"width_ratios": [1.4, 1]})

    x = np.arange(len(graphs))
    w = 0.38
    ax1.bar(x - w/2, t_ptr, w, label="two-pointer",
            color=COLORS[0], edgecolor="black", linewidth=0.4)
    ax1.bar(x + w/2, t_bin, w, label="binary search",
            color=COLORS[1], edgecolor="black", linewidth=0.4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(graphs, rotation=15, ha="right")
    ax1.set_ylabel("Runtime (ms, log scale)")
    ax1.set_title("(a) Absolute running time @ 8 threads")
    fmt_log_axis(ax1, "y", base=10)
    ax1.legend(loc="upper left", frameon=True)

    ax2.bar(x, ratio, 0.6, color=COLORS[1],
            edgecolor="black", linewidth=0.4)
    ax2.axhline(1.0, color="black", linestyle="--", linewidth=0.8,
                label="parity (1×)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(graphs, rotation=15, ha="right")
    ax2.set_ylabel(r"Slowdown $t_{\mathrm{bin}} / t_{\mathrm{ptr}}$ (×, log scale)")
    ax2.set_title("(b) Relative slowdown of binary search")
    fmt_log_axis(ax2, "y", base=10)
    ax2.legend(loc="upper left", frameon=True)

    for xi, r in zip(x, ratio):
        ax2.annotate(f"{r:.2f}×",
                     (xi, r),
                     textcoords="offset points", xytext=(0, 6),
                     ha="center", fontsize=9)

    fig.suptitle("Figure 4 — Two-pointer vs binary-search intersection "
                 "(same Cohen ordering, same CSR)", fontsize=11)
    save(pdf, fig, "fig4_intersection")


# ── FIG 5: affinity ───────────────────────────────────────────────────────
def fig_affinity(pdf):
    rows = load(f"{RESULTS}/exp4_affinity.tsv")
    by = {}
    for r in rows:
        by.setdefault(r["graph"], {})[r["policy"]] = float(r["min_s"]) * 1e3
    graphs = list(by.keys())
    t_close  = [by[g].get("close",  np.nan) for g in graphs]
    t_spread = [by[g].get("spread", np.nan) for g in graphs]
    ratio    = [s / c if c and c > 0 else np.nan
                for c, s in zip(t_close, t_spread)]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2),
                                   constrained_layout=True,
                                   gridspec_kw={"width_ratios": [1.4, 1]})

    x = np.arange(len(graphs))
    w = 0.38
    ax1.bar(x - w/2, t_close,  w, label="close",
            color=COLORS[0], edgecolor="black", linewidth=0.4)
    ax1.bar(x + w/2, t_spread, w, label="spread",
            color=COLORS[1], edgecolor="black", linewidth=0.4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(graphs, rotation=15, ha="right")
    ax1.set_ylabel("Runtime (ms, log scale)")
    ax1.set_title("(a) Absolute running time @ 8 threads")
    fmt_log_axis(ax1, "y", base=10)
    ax1.legend(loc="upper left", frameon=True)

    ax2.bar(x, ratio, 0.6, color=COLORS[2],
            edgecolor="black", linewidth=0.4)
    ax2.axhline(1.0, color="black", linestyle="--", linewidth=0.8,
                label="parity (1×)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(graphs, rotation=15, ha="right")
    ax2.set_ylabel(r"Ratio $t_{\mathrm{spread}} / t_{\mathrm{close}}$ (×)")
    ax2.set_title("(b) Relative difference (ratio = 1 means no effect)")
    ax2.set_ylim(0, max(1.4, np.nanmax(ratio) * 1.15))
    ax2.legend(loc="upper right", frameon=True)

    for xi, r in zip(x, ratio):
        ax2.annotate(f"{r:.3f}×",
                     (xi, r),
                     textcoords="offset points", xytext=(0, 6),
                     ha="center", fontsize=9)

    fig.suptitle("Figure 5 — Thread affinity (OMP_PROC_BIND=close vs spread) "
                 "on a single NUMA node — differences are within run-to-run noise",
                 fontsize=10.5)
    save(pdf, fig, "fig5_affinity")


# ── main ──────────────────────────────────────────────────────────────────
def main():
    out = f"{RESULTS}/figures.pdf"
    with PdfPages(out) as pdf:
        fig_runtime(pdf)
        fig_speedup(pdf)
        fig_scheduling(pdf)
        fig_intersection(pdf)
        fig_affinity(pdf)

        # metadata for the PDF
        d = pdf.infodict()
        d["Title"]   = "Deliverable 1 — Parallel Triangle Counting: results"
        d["Author"]  = "Robin Bertolini"
        d["Subject"] = "Strong scaling, scheduling, intersection, affinity"

    print(f"\nAll figures written to {out} and {FIGDIR}/")


if __name__ == "__main__":
    main()
