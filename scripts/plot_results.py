#!/usr/bin/env python3
"""
scripts/plot_results.py
Paper-quality figures and derived summary metrics for Deliverable 1.

Reads:
    results/exp0_baseline.tsv
    results/exp1_scaling.tsv
    results/exp2_scheduling.tsv
    results/exp3_intersection.tsv
    results/exp4_affinity.tsv
    results/graph_metadata.tsv

Writes:
    results/figures.pdf
    results/figures/fig1_runtime_scaling.png
    results/figures/fig2_speedup.png
    results/figures/fig3_scheduling.png
    results/figures/fig4_intersection.png
    results/figures/fig5_affinity.png
    results/figures/fig6_preprocessing.png
    results/summary_metrics.tsv
"""

import csv
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter

plt.rcParams.update({
    "font.family":       "serif",
    "font.serif":        ["DejaVu Serif", "Times New Roman", "Liberation Serif"],
    "mathtext.fontset":  "dejavuserif",
    "font.size":         10,
    "axes.titlesize":    10,
    "axes.labelsize":    10,
    "xtick.labelsize":   8.5,
    "ytick.labelsize":   8.5,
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
    "lines.markersize":  5.0,
})

# Colorblind-safe Okabe-Ito palette
COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]

RESULTS = "results"
FIGDIR  = "results/figures"
os.makedirs(FIGDIR, exist_ok=True)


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


def fmt_log_axis(ax, axis="y", base=10, ymin=None, ymax=None):
    if axis == "y":
        ax.set_yscale("log", base=base)
        if ymin is not None and ymax is not None and ymax > 0 and ymin > 0:
            decades = math.log10(ymax) - math.log10(ymin)
        else:
            decades = 2.0
        if decades < 1.3:
            # Ensure tick labels appear even when data spans < 1 decade
            ax.yaxis.set_major_locator(LogLocator(base=base, subs=(1.0, 2.0, 3.0, 5.0, 7.0)))
            ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:g}"))
            ax.yaxis.set_minor_formatter(NullFormatter())
        else:
            ax.yaxis.set_major_locator(LogLocator(base=base))
            ax.yaxis.set_minor_locator(LogLocator(base=base, subs=np.arange(2, 10) * 0.1))
            ax.yaxis.set_minor_formatter(NullFormatter())
    else:
        ax.set_xscale("log", base=base)


def grid_dims(n):
    ncols = 3
    nrows = math.ceil(max(n, 1) / ncols)
    if n <= 5 and nrows * ncols == n:
        pass
    return nrows, ncols


def save(pdf, fig, name):
    pdf.savefig(fig, bbox_inches="tight")
    fig.savefig(f"{FIGDIR}/{name}.png", bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {FIGDIR}/{name}.png")


def err_bars_from_stats(meds, mins, p90s):
    """Return [lower, upper] asymmetric error bars for median -> [min, p90]."""
    lo = [max(0.0, md - mn) for md, mn in zip(meds, mins)]
    hi = [max(0.0, p9 - md) for md, p9 in zip(meds, p90s)]
    return [lo, hi]


# ── FIG 1: runtime scaling (min / median / P90) ───────────────────────────
def fig_runtime(pdf):
    rows = load(f"{RESULTS}/exp1_scaling.tsv")
    base_rows = {r["graph"]: r for r in load(f"{RESULTS}/exp0_baseline.tsv")}
    graphs = ordered_graphs(rows)
    nrows, ncols = grid_dims(len(graphs) + 1)

    fig, axes = plt.subplots(nrows, ncols, figsize=(10.5, 3.1 * nrows), constrained_layout=True)
    axes = np.atleast_1d(axes).flatten()

    for k, g in enumerate(graphs):
        ax = axes[k]
        rs = sorted([r for r in rows if r["graph"] == g], key=lambda r: int(r["threads"]))
        t   = [int(r["threads"]) for r in rs]
        mn  = [float(r["min_s"])    * 1e3 for r in rs]
        md  = [float(r["median_s"]) * 1e3 for r in rs]
        p90 = [float(r["p90_s"])    * 1e3 for r in rs]

        ax.plot(t, mn,  "o-",  color=COLORS[0], label="min")
        ax.plot(t, md,  "s--", color=COLORS[1], label="median")
        ax.plot(t, p90, "^:",  color=COLORS[2], label="P90")

        if g in base_rows:
            tser = float(base_rows[g]["median_s"]) * 1e3
            ax.axhline(tser, color="black", linestyle="-.", linewidth=0.9,
                       alpha=0.75, label="tc_serial (med)")

        fmt_log_axis(ax, "x", base=2)
        fmt_log_axis(ax, "y", base=10, ymin=min(mn), ymax=max(p90))
        ax.set_xticks(t)
        ax.set_xticklabels([str(x) for x in t])
        ax.xaxis.set_minor_locator(LogLocator(base=2, subs=[]))
        ax.set_xlabel("Threads $p$")
        ax.set_ylabel("Runtime (ms, log scale)")
        ax.set_title(f"({chr(97+k)}) {g}")

    for idx in range(len(graphs), len(axes)):
        ax = axes[idx]
        if idx == len(graphs):
            h, l = axes[0].get_legend_handles_labels()
            ax.legend(h, l, loc="center", frameon=True, fontsize=9.5,
                      title="Statistic (10 runs)")
        ax.axis("off")

    fig.suptitle("Figure 1 — Strong-scaling counting runtime: min / median / P90 (log-log)", fontsize=11)
    save(pdf, fig, "fig1_runtime_scaling")


# ── FIG 2: speedup vs ideal (with min–P90 variability) ────────────────────
def fig_speedup(pdf):
    rows = load(f"{RESULTS}/exp1_scaling.tsv")
    graphs = ordered_graphs(rows)
    nrows, ncols = grid_dims(len(graphs) + 1)

    fig, axes = plt.subplots(nrows, ncols, figsize=(10.5, 3.1 * nrows), constrained_layout=True)
    axes = np.atleast_1d(axes).flatten()

    for k, g in enumerate(graphs):
        ax = axes[k]
        rs = sorted([r for r in rows if r["graph"] == g], key=lambda r: int(r["threads"]))
        t      = [int(r["threads"]) for r in rs]
        sp_p1  = [float(r["speedup_p1"]) for r in rs]
        sp_ser = [float(r["speedup_serial"]) for r in rs]

        # Variability bounds relative to T1_med: [T1_med / Tp_p90, T1_med / Tp_min]
        t1_med = float(rs[0]["median_s"])
        sp_lo  = [t1_med / float(r["p90_s"]) for r in rs]
        sp_hi  = [t1_med / float(r["min_s"]) for r in rs]
        yerr   = err_bars_from_stats(sp_p1, sp_lo, sp_hi)

        ax.plot(t, t, ":", color="black", label="ideal (linear)")
        ax.errorbar(t, sp_p1, yerr=yerr, fmt="o-", color=COLORS[0], capsize=3,
                    label="vs $p=1$ (median, min–P90)")
        ax.plot(t, sp_ser, "s--", color=COLORS[1], alpha=0.85,
                label="vs tc_serial (median)")

        ax.set_xscale("log", base=2)
        ax.set_xticks(t)
        ax.set_xticklabels([str(x) for x in t])
        ax.xaxis.set_minor_locator(LogLocator(base=2, subs=[]))
        ax.set_xlabel("Threads $p$")
        ax.set_ylabel("Speedup $S(p)$ ($\\times$)")
        ax.set_title(f"({chr(97+k)}) {g}")
        ax.set_ylim(bottom=0.5)

    for idx in range(len(graphs), len(axes)):
        ax = axes[idx]
        if idx == len(graphs):
            h, l = axes[0].get_legend_handles_labels()
            ax.legend(h, l, loc="center", frameon=True, fontsize=9)
        ax.axis("off")

    fig.suptitle("Figure 2 — Strong-scaling speedup (median; bars: min–P90 over 10 runs)", fontsize=11)
    save(pdf, fig, "fig2_speedup")


# ── FIG 3: scheduling comparison (median + min–P90 + serial ref) ──────────
def fig_scheduling(pdf):
    rows = load(f"{RESULTS}/exp2_scheduling.tsv")
    base_rows = {r["graph"]: float(r["median_s"]) * 1e3
                 for r in load(f"{RESULTS}/exp0_baseline.tsv")}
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
        yerr = err_bars_from_stats(meds, mins, p90s)
        ax.bar(x + (j - 1.5) * width, meds, width, yerr=yerr, capsize=2,
               label=s, color=COLORS[j], edgecolor="black", linewidth=0.4)

    # Mark serial baseline per graph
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
    fmt_log_axis(ax, "y", base=10, ymin=min(all_vals), ymax=max(all_vals))
    ax.legend(loc="upper right", ncol=5, frameon=True, fontsize=8)
    ax.grid(True, axis="y", which="both")

    save(pdf, fig, "fig3_scheduling")


# ── FIG 4: intersection kernel ────────────────────────────────────────────
def fig_intersection(pdf):
    rows = load(f"{RESULTS}/exp3_intersection.tsv")
    graphs = ordered_graphs(rows)
    t_ptr     = [float(r["ptr_median_s"]) * 1e3 for r in rows]
    t_ptr_min = [float(r["ptr_min_s"])    * 1e3 for r in rows]
    t_ptr_p90 = [float(r["ptr_p90_s"])    * 1e3 for r in rows]
    t_bin     = [float(r["bin_median_s"]) * 1e3 for r in rows]
    t_bin_min = [float(r["bin_min_s"])    * 1e3 for r in rows]
    t_bin_p90 = [float(r["bin_p90_s"])    * 1e3 for r in rows]
    ratio     = [float(r["ratio_med_bin_over_ptr"]) for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2),
                                   constrained_layout=True,
                                   gridspec_kw={"width_ratios": [1.4, 1]})

    x = np.arange(len(graphs))
    w = 0.36
    ax1.bar(x - w / 2, t_ptr, w, yerr=err_bars_from_stats(t_ptr, t_ptr_min, t_ptr_p90),
            capsize=2.5, label="two-pointer", color=COLORS[0], edgecolor="black", linewidth=0.4)
    ax1.bar(x + w / 2, t_bin, w, yerr=err_bars_from_stats(t_bin, t_bin_min, t_bin_p90),
            capsize=2.5, label="binary search", color=COLORS[1], edgecolor="black", linewidth=0.4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(graphs, rotation=15, ha="right")
    ax1.set_ylabel("Median runtime (ms, log scale)")
    ax1.set_title("(a) Runtime @ 8 threads (bars: min–P90)")
    fmt_log_axis(ax1, "y", base=10, ymin=min(t_ptr_min), ymax=max(t_bin_p90))
    ax1.legend(loc="upper left", frameon=True)

    ax2.bar(x, ratio, 0.58, color=COLORS[1], edgecolor="black", linewidth=0.4)
    ax2.axhline(1.0, color="black", linestyle="--", linewidth=0.9, label="parity (1×)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(graphs, rotation=15, ha="right")
    ax2.set_ylabel(r"Slowdown $t_{\mathrm{bin}} / t_{\mathrm{ptr}}$ ($\times$, log scale)")
    ax2.set_title("(b) Median slowdown of binary search")
    fmt_log_axis(ax2, "y", base=10, ymin=min(ratio), ymax=max(ratio))
    ax2.set_ylim(top=max(ratio) * 1.45)
    ax2.legend(loc="upper left", frameon=True)

    for xi, r in zip(x, ratio):
        ax2.annotate(f"{r:.2f}×", (xi, r), textcoords="offset points",
                     xytext=(0, 5), ha="center", fontsize=8.5)

    fig.suptitle("Figure 4 — Two-pointer vs. binary-search intersection at p=8 (dynamic, chunk=64)",
                 fontsize=10.5)
    save(pdf, fig, "fig4_intersection")


# ── FIG 5: affinity ───────────────────────────────────────────────────────
def fig_affinity(pdf):
    rows = load(f"{RESULTS}/exp4_affinity.tsv")
    by = {}
    for r in rows:
        by.setdefault(r["graph"], {})[r["policy"]] = (
            float(r["median_s"]) * 1e3,
            float(r["min_s"]) * 1e3,
            float(r["p90_s"]) * 1e3,
        )
    graphs = list(by.keys())
    c_med = [by[g]["close"][0]  for g in graphs]
    c_min = [by[g]["close"][1]  for g in graphs]
    c_p90 = [by[g]["close"][2]  for g in graphs]
    s_med = [by[g]["spread"][0] for g in graphs]
    s_min = [by[g]["spread"][1] for g in graphs]
    s_p90 = [by[g]["spread"][2] for g in graphs]
    ratio = [s / c if c > 0 else np.nan for c, s in zip(c_med, s_med)]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2),
                                   constrained_layout=True,
                                   gridspec_kw={"width_ratios": [1.4, 1]})

    x = np.arange(len(graphs))
    w = 0.36
    ax1.bar(x - w / 2, c_med, w, yerr=err_bars_from_stats(c_med, c_min, c_p90),
            capsize=2.5, label="close", color=COLORS[0], edgecolor="black", linewidth=0.4)
    ax1.bar(x + w / 2, s_med, w, yerr=err_bars_from_stats(s_med, s_min, s_p90),
            capsize=2.5, label="spread", color=COLORS[1], edgecolor="black", linewidth=0.4)
    ax1.set_xticks(x)
    ax1.set_xticklabels(graphs, rotation=15, ha="right")
    ax1.set_ylabel("Median runtime (ms, log scale)")
    ax1.set_title("(a) Runtime @ 8 threads (bars: min–P90)")
    fmt_log_axis(ax1, "y", base=10, ymin=min(c_min + s_min), ymax=max(c_p90 + s_p90))
    ax1.legend(loc="upper left", frameon=True)

    ax2.bar(x, ratio, 0.58, color=COLORS[2], edgecolor="black", linewidth=0.4)
    ax2.axhline(1.0, color="black", linestyle="--", linewidth=0.9, label="parity (1×)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(graphs, rotation=15, ha="right")
    ax2.set_ylabel(r"Ratio $t_{\mathrm{spread}} / t_{\mathrm{close}}$ ($\times$)")
    ax2.set_title("(b) Relative difference")
    ax2.set_ylim(0, max(1.35, float(np.nanmax(ratio)) * 1.18))
    ax2.legend(loc="upper right", frameon=True)

    for xi, r in zip(x, ratio):
        ax2.annotate(f"{r:.3f}×", (xi, r), textcoords="offset points",
                     xytext=(0, 5), ha="center", fontsize=8.5)

    fig.suptitle("Figure 5 — Thread affinity (OMP_PROC_BIND=close vs spread) @ 8 threads", fontsize=11)
    save(pdf, fig, "fig5_affinity")


# ── FIG 6: preprocessing vs counting cost ─────────────────────────────────
def fig_preprocessing(pdf):
    base = load(f"{RESULTS}/exp0_baseline.tsv")
    exp1 = load(f"{RESULTS}/exp1_scaling.tsv")
    if not base:
        return

    par8 = {r["graph"]: float(r["median_s"]) * 1e3
            for r in exp1 if int(r["threads"]) == 8}
    graphs = [r["graph"] for r in base]
    t_load  = np.array([float(r["t_load_s"])  * 1e3 for r in base])
    t_rank  = np.array([float(r["t_rank_s"])  * 1e3 for r in base])
    t_build = np.array([float(r["t_build_s"]) * 1e3 for r in base])
    t_ser   = np.array([float(r["median_s"])  * 1e3 for r in base])
    t_par8  = np.array([par8.get(g, np.nan) for g in graphs])

    x = np.arange(len(graphs))
    w = 0.25

    fig, ax = plt.subplots(figsize=(10.5, 4.2), constrained_layout=True)
    ax.bar(x - w, t_load, w, label="I/O + dedup + compact", color=COLORS[4],
           edgecolor="black", linewidth=0.4)
    ax.bar(x - w, t_rank + t_build, w, bottom=t_load,
           label="degree rank + build CSR L", color=COLORS[3],
           edgecolor="black", linewidth=0.4)
    ax.bar(x, t_ser, w, label="counting: tc_serial (med)", color=COLORS[0],
           edgecolor="black", linewidth=0.4)
    ax.bar(x + w, t_par8, w, label="counting: OpenMP 8t (med)", color=COLORS[2],
           edgecolor="black", linewidth=0.4)

    ax.set_xticks(x)
    ax.set_xticklabels(graphs, rotation=15, ha="right")
    ax.set_ylabel("Time (ms, log scale)")
    ax.set_title("Figure 6 — Preprocessing breakdown (load, degree-order + CSR) vs counting runtime")
    all_pos = [v for v in np.concatenate([t_load + t_rank + t_build, t_ser, t_par8]) if v > 0]
    fmt_log_axis(ax, "y", base=10, ymin=min(all_pos), ymax=max(all_pos))
    ax.legend(loc="upper left", ncol=2, frameon=True)
    save(pdf, fig, "fig6_preprocessing")


# ── FIG 7: Quantitative Roofline Model (Xeon Gold 6252N) ──────────────────
def fig_roofline(pdf):
    summary = load(f"{RESULTS}/summary_metrics.tsv")
    if not summary:
        return
    peak_avx512 = 1766.4
    peak_avx2   = 883.2
    peak_bw     = 140.8
    ai = np.logspace(-2, 2, 300)

    fig, ax = plt.subplots(figsize=(7.2, 4.2), constrained_layout=True)
    ax.loglog(ai, np.minimum(peak_avx512, peak_bw * ai), "-", color="black", lw=2.0,
              label=f"AVX-512 Roof ({peak_avx512:.1f} GFLOP/s, {peak_bw:.1f} GB/s)")
    ax.loglog(ai, np.minimum(peak_avx2, peak_bw * ai), "--", color="gray", lw=1.3,
              label=f"AVX2 Roof ({peak_avx2:.1f} GFLOP/s)")
    ax.axvline(peak_avx512 / peak_bw, color="black", ls=":", lw=0.9, alpha=0.6)
    ax.axvspan(0.25, 0.50, color="#E69F00", alpha=0.14, label="Kernel AI (0.25–0.50 int ops/B)")

    ai_mid = 0.35
    xs = np.linspace(0.27, 0.46, len(summary))
    for k, r in enumerate(summary):
        bw8 = float(r["bw_eff_8t_GBs"])
        gname = r["graph"].replace(".ungraph", "")
        ax.loglog(xs[k], ai_mid * bw8, "o", color=COLORS[k % len(COLORS)], ms=6,
                  mec="black", mew=0.5, label=f"{gname} ({bw8:.2f} GB/s)")

    ax.set_xlim(0.01, 100)
    ax.set_ylim(0.2, 4000)
    ax.set_xlabel(r"Operational Intensity (ops/byte, $1\,\mathrm{GB}=10^9\,\mathrm{B}$)")
    ax.set_ylabel("Rate (GOps/s or GFLOP/s)")
    ax.set_title("Figure 7 — Roofline Model (Intel Xeon Gold 6252N, 1 socket, p=8)")
    ax.legend(loc="lower right", fontsize=7.5, frameon=True)
    save(pdf, fig, "fig_roofline")


# ── Derived summary metrics table (COST, effective BW, speedups) ──────────
def write_summary_metrics():
    base = {r["graph"]: r for r in load(f"{RESULTS}/exp0_baseline.tsv")}
    exp1 = load(f"{RESULTS}/exp1_scaling.tsv")
    meta = {r["graph"]: r for r in load(f"{RESULTS}/graph_metadata.tsv")}
    if not base or not exp1 or not meta:
        return

    out = f"{RESULTS}/summary_metrics.tsv"
    with open(out, "w") as f:
        f.write("graph\tV\tE\ttriangles\ttransitivity\tpreproc_s\tserial_med_s\tomp1_med_s\tomp8_med_s\tspeedup_p1_8t\tspeedup_serial_8t\tCOST_threads\tbw_eff_1t_GBs\tbw_eff_8t_GBs\n")
        for g in sorted(meta.keys()):
            if g not in base:
                continue
            m = meta[g]
            b = base[g]
            rs = sorted([r for r in exp1 if r["graph"] == g], key=lambda r: int(r["threads"]))
            if not rs:
                continue
            ser_med = float(b["median_s"])
            omp1_med = float(rs[0]["median_s"])
            r_last = rs[-1]
            omp_last = float(r_last["median_s"])
            sp_p1 = float(r_last["speedup_p1"])
            sp_ser = float(r_last["speedup_serial"])

            # COST = smallest p beating pure serial median
            cost = "never"
            for r in rs:
                if float(r["median_s"]) < ser_med:
                    cost = r["threads"]
                    break

            sbytes = float(m["est_streamed_bytes"])
            bw1 = (sbytes / 1e9 / omp1_med) if omp1_med > 0 else 0.0
            bw8 = (sbytes / 1e9 / omp_last) if omp_last > 0 else 0.0

            f.write(
                f"{g}\t{m['V']}\t{m['E']}\t{m['triangles']}\t{m['transitivity']}\t"
                f"{b['t_preproc_s']}\t{b['median_s']}\t{omp1_med:.6f}\t{omp_last:.6f}\t"
                f"{sp_p1:.4f}\t{sp_ser:.4f}\t{cost}\t{bw1:.3f}\t{bw8:.3f}\n"
            )
    print(f"  wrote {out}")


def main():
    out = f"{RESULTS}/figures.pdf"
    write_summary_metrics()
    with PdfPages(out) as pdf:
        fig_runtime(pdf)
        fig_speedup(pdf)
        fig_scheduling(pdf)
        fig_intersection(pdf)
        fig_affinity(pdf)
        fig_preprocessing(pdf)
        fig_roofline(pdf)

        d = pdf.infodict()
        d["Title"]   = "Deliverable 1 — Parallel Triangle Counting: results"
        d["Author"]  = "Robin Bertolini"
        d["Subject"] = "Baseline, strong scaling, scheduling, intersection, affinity, preprocessing, roofline"

    print(f"\nAll figures written to {out} and {FIGDIR}/")


if __name__ == "__main__":
    main()
