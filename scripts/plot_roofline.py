#!/usr/bin/env python3
"""
scripts/plot_roofline.py
Generate the quantitative Roofline plot (A1) for Xeon Gold 6252N.

Reads:
    results/summary_metrics.tsv
    results/stream_bw.txt (optional: measured STREAM Triad GB/s)

Writes:
    results/figures/fig_roofline.png
    results/figures/fig_roofline.pdf
"""

import csv
import os
import re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

RESULTS = "results"
FIGDIR  = "results/figures"
os.makedirs(FIGDIR, exist_ok=True)

COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10, "axes.labelsize": 10,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
    "legend.fontsize": 8.0, "figure.dpi": 150, "savefig.dpi": 300,
    "savefig.bbox": "tight", "axes.grid": True,
    "grid.linestyle": ":", "grid.linewidth": 0.5, "grid.alpha": 0.55,
    "axes.axisbelow": True,
})

# Intel Xeon Gold 6252N (1 socket: 24 cores @ 2.30 GHz, DDR4-2933 6-ch)
PEAK_AVX512_GFLOPS = 1766.4   # 24 * 2.3e9 * 32 / 1e9
PEAK_AVX2_GFLOPS   = 883.2    # 24 * 2.3e9 * 16 / 1e9
PEAK_BW_THEOR_GBS  = 140.8    # 2933e6 * 8 * 6 / 1e9


def load_summary():
    path = f"{RESULTS}/summary_metrics.tsv"
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_stream_bw():
    path = f"{RESULTS}/stream_bw.txt"
    if not os.path.exists(path):
        return None
    vals = []
    with open(path) as f:
        for line in f:
            m = re.search(r"BW=([0-9]+(?:\.[0-9]+)?)", line)
            if m:
                vals.append(float(m.group(1)))
    return max(vals) if vals else None


def main():
    rows = load_summary()
    stream_bw = load_stream_bw()

    ai = np.logspace(-2, 2, 400)
    roof_avx512 = np.minimum(PEAK_AVX512_GFLOPS, PEAK_BW_THEOR_GBS * ai)
    roof_avx2   = np.minimum(PEAK_AVX2_GFLOPS,   PEAK_BW_THEOR_GBS * ai)

    fig, ax = plt.subplots(figsize=(6.8, 4.3), constrained_layout=True)

    ax.loglog(ai, roof_avx512, "-", color="black", linewidth=2.0,
              label=f"AVX-512 Roof ({PEAK_AVX512_GFLOPS:.1f} GFLOP/s, BW={PEAK_BW_THEOR_GBS:.1f} GB/s)")
    ax.loglog(ai, roof_avx2, "--", color="gray", linewidth=1.4,
              label=f"AVX2 Roof ({PEAK_AVX2_GFLOPS:.1f} GFLOP/s)")

    if stream_bw is not None:
        roof_stream = np.minimum(PEAK_AVX512_GFLOPS, stream_bw * ai)
        ax.loglog(ai, roof_stream, "-.", color="#0072B2", linewidth=1.3,
                  label=f"Measured STREAM Triad ({stream_bw:.1f} GB/s)")

    # Ridge points
    ridge_512 = PEAK_AVX512_GFLOPS / PEAK_BW_THEOR_GBS
    ax.axvline(ridge_512, color="black", linestyle=":", linewidth=0.9, alpha=0.6)
    ax.annotate(f"Balance\n{ridge_512:.1f} ops/B",
                xy=(ridge_512, PEAK_AVX512_GFLOPS),
                xytext=(ridge_512 * 1.35, PEAK_AVX512_GFLOPS * 0.42),
                fontsize=8, arrowprops=dict(arrowstyle="->", lw=0.7))

    # Plot each graph at kernel AI = 0.35 int ops/byte (band [0.25, 0.50])
    ai_mid = 0.35
    ax.axvspan(0.25, 0.50, color="#E69F00", alpha=0.14,
               label="Kernel AI range (0.25–0.50 int ops/B)")

    # Slight horizontal jitter so all 6 points are clearly readable
    offsets = np.linspace(0.27, 0.46, max(len(rows), 1))
    for k, r in enumerate(rows):
        bw8 = float(r["bw_eff_8t_GBs"])
        gops = ai_mid * bw8
        xi = offsets[k]
        gname = r["graph"].replace(".ungraph", "")
        note = " (L2/L3)" if gname == "K_500" else ""
        ax.loglog(xi, gops, "o", color=COLORS[k % len(COLORS)], markersize=6.5,
                  markeredgecolor="black", markeredgewidth=0.5,
                  label=f"{gname}: {bw8:.2f} GB/s{note}")

    ax.set_xlim(0.01, 100)
    ax.set_ylim(0.2, 4000)
    ax.set_xlabel("Arithmetic / Operational Intensity (ops / byte, 1 GB = $10^9$ B)")
    ax.set_ylabel("Attainable / Observed Rate (GOps/s or GFLOP/s)")
    ax.set_title("Roofline Model — Intel Xeon Gold 6252N (1 socket, DDR4-2933, $p=8$)")
    ax.legend(loc="lower right", fontsize=7.5, frameon=True, ncol=1)

    fig.savefig(f"{FIGDIR}/fig_roofline.png", bbox_inches="tight")
    with PdfPages(f"{FIGDIR}/fig_roofline.pdf") as pdf:
        pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {FIGDIR}/fig_roofline.png and {FIGDIR}/fig_roofline.pdf")


if __name__ == "__main__":
    main()
