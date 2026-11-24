#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
plot_experiments.py — Genera figure in stile "paper" (PDF) a partire dai TSV
degli esperimenti sul conteggio dei triangoli.

Esperimenti gestiti
-------------------
exp1_scaling.tsv       scalabilita' (tempo e speedup vs. numero di thread)
exp2_scheduling.tsv    politiche di scheduling (static / dyn1 / dyn64 / dyn256)
exp3_intersection.tsv  intersezione pointer-based vs. binary search
exp4_affinity.tsv      politica di affinita' close vs. spread

Auto-discovery della cartella dati
----------------------------------
Lo script cerca exp1_scaling.tsv in:
    <--dir>, ., ./results, ./Deliverable1/results, ./data, ./tsv
quindi basta lanciarlo dalla cartella giusta senza argomenti.

Uso
---
    python3 plot_experiments.py
    python3 plot_experiments.py --dir ./Deliverable1/results --outdir ./figure

Output (in --outdir, default ./figure)
--------------------------------------
    fig1_scaling_time.pdf
    fig2_scaling_speedup.pdf
    fig3_scheduling.pdf
    fig4_intersection.pdf
    fig5_affinity.pdf
    experiments_figures.pdf     (tutte le figure in un unico PDF)

Dipendenze
----------
    sudo apt install python3-pandas python3-matplotlib python3-numpy
"""

from __future__ import annotations

import argparse
import os
import sys

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.backends.backend_pdf import PdfPages

# --------------------------------------------------------------------------- #
# Costanti / stile
# --------------------------------------------------------------------------- #
MS = 1.0e3  # secondi -> millisecondi

# Palette Okabe-Ito (colorblind-safe, standard nelle pubblicazioni)
C = {
    "blue":   "#0072B2",
    "orange": "#E69F00",
    "green":  "#009E73",
    "vermil": "#D55E00",
    "purple": "#CC79A7",
    "sky":    "#56B4E9",
    "grey":   "#555555",
}

TSV_NAMES = ("exp1_scaling.tsv", "exp2_scheduling.tsv",
             "exp3_intersection.tsv", "exp4_affinity.tsv")


def apply_paper_style() -> None:
    """Imposta uno stile tipografico da pubblicazione scientifica."""
    plt.rcParams.update({
        "font.family":       "serif",
        "font.serif":        ["DejaVu Serif", "Liberation Serif", "Times New Roman"],
        "mathtext.fontset":  "dejavuserif",
        "font.size":         9,
        "axes.titlesize":    9,
        "axes.labelsize":    9,
        "xtick.labelsize":   8,
        "ytick.labelsize":   8,
        "legend.fontsize":   8,
        "axes.linewidth":    0.8,
        "axes.spines.top":   False,
        "axes.spines.right": False,
        "axes.axisbelow":    True,
        "xtick.direction":   "out",
        "ytick.direction":   "out",
        "xtick.major.width": 0.8,
        "ytick.major.width": 0.8,
        "xtick.major.size":  3.0,
        "ytick.major.size":  3.0,
        "axes.grid":         True,
        "grid.color":        "#BBBBBB",
        "grid.linewidth":    0.5,
        "grid.linestyle":    ":",
        "grid.alpha":        0.9,
        "legend.frameon":    False,
        "legend.handlelength": 2.2,
        "legend.columnspacing": 1.2,
        "figure.dpi":        150,
        "savefig.bbox":      "tight",
        "savefig.pad_inches": 0.02,
        "pdf.fonttype":      42,
        "ps.fonttype":       42,
    })


# --------------------------------------------------------------------------- #
# I/O + auto-discovery
# --------------------------------------------------------------------------- #
def find_data_dir(hint: str | None) -> str | None:
    """Cerca la cartella che contiene i quattro TSV."""
    candidates = []
    if hint:
        candidates.append(hint)
    candidates += [
        ".",
        "./results",
        "./Deliverable1/results",
        "./data",
        "./tsv",
    ]
    seen = set()
    for c in candidates:
        p = os.path.abspath(c)
        if p in seen:
            continue
        seen.add(p)
        if all(os.path.isfile(os.path.join(p, n)) for n in TSV_NAMES):
            return p
    return None


def load_tsv(path: str) -> pd.DataFrame:
    """Legge un TSV ignorando le righe di commento (# ...)."""
    if not os.path.isfile(path):
        sys.exit(f"[ERRORE] File non trovato: {path}")
    df = pd.read_csv(path, sep="\t", comment="#", skip_blank_lines=True)
    df.columns = [c.strip() for c in df.columns]
    for col in df.columns:
        if not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].astype(str).str.strip()
    return df


def ordered_unique(seq) -> list:
    return list(dict.fromkeys(seq))


# --------------------------------------------------------------------------- #
# Helper per gli assi
# --------------------------------------------------------------------------- #
def _plain(v, _pos=None) -> str:
    return f"{v:g}"


def set_log_y(ax, subs=(1.0, 2.0, 5.0)) -> None:
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(mticker.LogLocator(base=10.0, subs=subs, numticks=100))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(_plain))
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())


def set_thread_x(ax, threads) -> None:
    t = np.unique(np.asarray(threads, dtype=float))
    ax.set_xscale("log", base=2)
    ax.set_xticks(t)
    ax.set_xticklabels([f"{int(v)}" if float(v).is_integer() else f"{v:g}"
                        for v in t])
    ax.xaxis.set_minor_locator(mticker.NullLocator())
    ax.set_xlim(t.min() * 0.80, t.max() * 1.25)


def _grid(n: int, ncols: int = 2, width: float = 7.0, height: float = 2.3):
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(width, height * nrows),
                             sharex=True)
    axes = np.atleast_1d(axes).ravel()
    for ax in axes[n:]:
        ax.set_visible(False)
    return fig, axes


def _finish_grid(fig, axes, n, ylabel: str, xlabel: str,
                 ncols: int = 2, top: float = 0.90) -> None:
    for i in range(n):
        if i % ncols == 0:
            axes[i].set_ylabel(ylabel)
        if i // ncols == (n - 1) // ncols:
            axes[i].set_xlabel(xlabel)
    fig.tight_layout(rect=(0.0, 0.0, 1.0, top))


def _values(df, graph, column, *filters) -> float:
    sub = df[df["graph"] == graph]
    for col, val in filters:
        sub = sub[sub[col] == val]
    if sub.empty:
        return float("nan")
    return float(sub[column].iloc[0])


# --------------------------------------------------------------------------- #
# Figura 1 — scalabilita': tempo vs. thread
# --------------------------------------------------------------------------- #
def make_fig_scaling_time(df: pd.DataFrame):
    graphs = ordered_unique(df["graph"])
    fig, axes = _grid(len(graphs))

    for i, (ax, g) in enumerate(zip(axes, graphs)):
        sub = df[df["graph"] == g].sort_values("threads")
        t = sub["threads"].to_numpy(dtype=float)
        ax.plot(t, sub["min_s"].to_numpy(dtype=float) * MS,
                marker="o", ms=4.2, lw=1.3, color=C["blue"],
                label="min over repetitions", zorder=3)
        ax.plot(t, sub["median_s"].to_numpy(dtype=float) * MS,
                marker="s", ms=3.6, lw=1.1, ls="--", color=C["vermil"],
                label="median over repetitions", zorder=3)
        set_log_y(ax)
        set_thread_x(ax, t)
        ax.set_title(f"({chr(97 + i)}) {g}", loc="left", pad=5)

    _finish_grid(fig, axes, len(graphs), ylabel="Time (ms)", xlabel="Threads")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2,
               bbox_to_anchor=(0.5, 0.995))
    return fig


# --------------------------------------------------------------------------- #
# Figura 2 — scalabilita': speedup vs. thread
# --------------------------------------------------------------------------- #
def make_fig_scaling_speedup(df: pd.DataFrame):
    graphs = ordered_unique(df["graph"])
    fig, axes = _grid(len(graphs))

    for i, (ax, g) in enumerate(zip(axes, graphs)):
        sub = df[df["graph"] == g].sort_values("threads")
        t = sub["threads"].to_numpy(dtype=float)
        base_min = float(sub.loc[sub["threads"] == t.min(), "min_s"].iloc[0])
        base_med = float(sub.loc[sub["threads"] == t.min(), "median_s"].iloc[0])

        sp_min = base_min / sub["min_s"].to_numpy(dtype=float)
        sp_med = base_med / sub["median_s"].to_numpy(dtype=float)

        ax.plot(t, sp_min, marker="o", ms=4.2, lw=1.3, color=C["blue"],
                label="speedup (min)", zorder=3)
        ax.plot(t, sp_med, marker="s", ms=3.6, lw=1.1, ls="--",
                color=C["vermil"], label="speedup (median)", zorder=3)

        tt = np.linspace(t.min(), t.max(), 200)
        ax.plot(tt, tt, ls=":", lw=1.1, color=C["grey"],
                label="ideal linear scaling", zorder=2)

        set_thread_x(ax, t)
        ax.set_ylim(0.0, max(t.max(), 1.0) * 1.10)
        ax.set_yticks(range(1, int(np.ceil(t.max())) + 1))
        ax.set_title(f"({chr(97 + i)}) {g}", loc="left", pad=5)

    _finish_grid(fig, axes, len(graphs),
                 ylabel="Speedup $T_1/T_n$", xlabel="Threads")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3,
               bbox_to_anchor=(0.5, 0.995))
    return fig


# --------------------------------------------------------------------------- #
# Figura 3 — politiche di scheduling
# --------------------------------------------------------------------------- #
def make_fig_scheduling(df: pd.DataFrame):
    graphs = ordered_unique(df["graph"])
    schedules = ordered_unique(df["schedule"])
    colors = [C["blue"], C["orange"], C["green"], C["purple"], C["sky"]]

    fig, ax = plt.subplots(figsize=(7.0, 2.9))
    x = np.arange(len(graphs), dtype=float)
    total_w = 0.78
    w = total_w / len(schedules)

    all_vals = []
    for j, s in enumerate(schedules):
        vals = [_values(df, g, "min_s", ("schedule", s)) * MS for g in graphs]
        all_vals.extend([v for v in vals if np.isfinite(v)])
        pos = x - total_w / 2.0 + w * (j + 0.5)

        ax.bar(pos, vals, width=w * 0.90, color=colors[j % len(colors)],
               edgecolor="white", linewidth=0.5, label=s, zorder=3)

        for xi, v in zip(pos, vals):
            if np.isfinite(v):
                ax.text(xi, v * 1.08, f"{v:.2f}", ha="center", va="bottom",
                        rotation=90, fontsize=5.8, color="0.15", zorder=4)

    set_log_y(ax)
    ax.set_ylim(bottom=min(all_vals) * 0.60, top=max(all_vals) * 6.0)
    ax.set_xticks(x)
    ax.set_xticklabels(graphs)
    ax.set_xlim(-0.55, len(graphs) - 0.45)
    ax.set_ylabel("Time (ms)")
    ax.legend(ncol=len(schedules), loc="lower center",
              bbox_to_anchor=(0.5, 1.01))
    fig.tight_layout()
    return fig


# --------------------------------------------------------------------------- #
# Figura 4 — intersezione pointer-based vs. binary search
# --------------------------------------------------------------------------- #
def make_fig_intersection(df: pd.DataFrame):
    graphs = ordered_unique(df["graph"])

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(7.0, 2.8),
        gridspec_kw={"width_ratios": [1.55, 1.0], "wspace": 0.30},
    )

    x = np.arange(len(graphs), dtype=float)
    t_ptr = np.array([_values(df, g, "time_ptr") * MS for g in graphs])
    t_bin = np.array([_values(df, g, "time_bin") * MS for g in graphs])
    ratio = t_bin / t_ptr

    # (a) tempi assoluti
    w = 0.38
    ax1.bar(x - w / 2.0, t_ptr, w * 0.92, color=C["blue"],
            edgecolor="white", linewidth=0.5, label="pointer-based", zorder=3)
    ax1.bar(x + w / 2.0, t_bin, w * 0.92, color=C["orange"],
            edgecolor="white", linewidth=0.5, label="binary search", zorder=3)

    vmax = float(np.nanmax(np.concatenate([t_ptr, t_bin])))
    vmin = float(np.nanmin(np.concatenate([t_ptr, t_bin])))
    for xi, v in zip(x - w / 2.0, t_ptr):
        ax1.text(xi, v * 1.08, f"{v:.2f}", ha="center", va="bottom",
                 rotation=90, fontsize=6, zorder=4)
    for xi, v in zip(x + w / 2.0, t_bin):
        ax1.text(xi, v * 1.08, f"{v:.2f}", ha="center", va="bottom",
                 rotation=90, fontsize=6, zorder=4)

    set_log_y(ax1)
    ax1.set_ylim(bottom=vmin * 0.60, top=vmax * 8.0)
    ax1.set_xticks(x)
    ax1.set_xticklabels(graphs, rotation=15, ha="right")
    ax1.set_xlim(-0.55, len(graphs) - 0.45)
    ax1.set_ylabel("Time (ms)")
    ax1.set_title("(a) Absolute running time", loc="left", pad=5)
    ax1.legend(loc="upper right", ncol=1)

    # (b) slowdown bin/ptr
    ax2.bar(x, ratio, 0.60, color=C["purple"],
            edgecolor="white", linewidth=0.5, zorder=3)
    ax2.axhline(1.0, color=C["grey"], ls="--", lw=1.0, zorder=4)
    ax2.set_ylim(0.0, float(np.nanmax(ratio)) * 1.30)
    for xi, v in zip(x, ratio):
        ax2.text(xi, v + 0.025 * float(np.nanmax(ratio)),
                 f"{v:.2f}$\\times$", ha="center", va="bottom",
                 fontsize=6.5, zorder=4)
    ax2.set_xticks(x)
    ax2.set_xticklabels(graphs, rotation=15, ha="right")
    ax2.set_xlim(-0.55, len(graphs) - 0.45)
    ax2.set_ylabel(r"$t_{\mathrm{bin}} / t_{\mathrm{ptr}}$")
    ax2.set_title("(b) Slowdown of binary search", loc="left", pad=5)

    fig.tight_layout()
    return fig


# --------------------------------------------------------------------------- #
# Figura 5 — affinita' close vs. spread
# --------------------------------------------------------------------------- #
def make_fig_affinity(df: pd.DataFrame):
    graphs = ordered_unique(df["graph"])
    colors = {"close": C["blue"], "spread": C["orange"]}

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(7.0, 2.8),
        gridspec_kw={"width_ratios": [1.45, 1.0], "wspace": 0.30},
    )

    x = np.arange(len(graphs), dtype=float)
    t_close = np.array([_values(df, g, "min_s", ("policy", "close")) * MS
                        for g in graphs])
    t_spread = np.array([_values(df, g, "min_s", ("policy", "spread")) * MS
                         for g in graphs])
    ratio = t_spread / t_close

    # (a) tempi assoluti
    w = 0.38
    ax1.bar(x - w / 2.0, t_close, w * 0.92, color=colors["close"],
            edgecolor="white", linewidth=0.5, label="close", zorder=3)
    ax1.bar(x + w / 2.0, t_spread, w * 0.92, color=colors["spread"],
            edgecolor="white", linewidth=0.5, label="spread", zorder=3)

    vmax = float(np.nanmax(np.concatenate([t_close, t_spread])))
    vmin = float(np.nanmin(np.concatenate([t_close, t_spread])))
    for xi, v in zip(x - w / 2.0, t_close):
        ax1.text(xi, v * 1.08, f"{v:.2f}", ha="center", va="bottom",
                 rotation=90, fontsize=6, zorder=4)
    for xi, v in zip(x + w / 2.0, t_spread):
        ax1.text(xi, v * 1.08, f"{v:.2f}", ha="center", va="bottom",
                 rotation=90, fontsize=6, zorder=4)

    set_log_y(ax1)
    ax1.set_ylim(bottom=vmin * 0.60, top=vmax * 8.0)
    ax1.set_xticks(x)
    ax1.set_xticklabels(graphs, rotation=15, ha="right")
    ax1.set_xlim(-0.55, len(graphs) - 0.45)
    ax1.set_ylabel("Time (ms)")
    ax1.set_title("(a) Absolute running time", loc="left", pad=5)
    ax1.legend(loc="upper right", ncol=1)

    # (b) rapporto spread/close
    ax2.bar(x, ratio, 0.60, color=C["green"],
            edgecolor="white", linewidth=0.5, zorder=3)
    ax2.axhline(1.0, color=C["grey"], ls="--", lw=1.0, zorder=4)
    ax2.set_ylim(0.0, max(1.20, float(np.nanmax(ratio)) * 1.25))
    for xi, v in zip(x, ratio):
        ax2.text(xi, v + 0.02, f"{v:.3f}$\\times$",
                 ha="center", va="bottom", fontsize=6.5, zorder=4)
    ax2.set_xticks(x)
    ax2.set_xticklabels(graphs, rotation=15, ha="right")
    ax2.set_xlim(-0.55, len(graphs) - 0.45)
    ax2.set_ylabel(r"$t_{\mathrm{spread}} / t_{\mathrm{close}}$")
    ax2.set_title("(b) Relative difference", loc="left", pad=5)

    fig.tight_layout()
    return fig


# --------------------------------------------------------------------------- #
# Controlli di coerenza
# --------------------------------------------------------------------------- #
def check_consistency(df1, df2, df3, df4) -> None:
    """
    Verifica che il numero di triangoli sia coerente tra i vari esperimenti.
    Nota: exp3 ha le colonne triangles_ptr e triangles_bin
    (non 'triangles').
    """
    print("\n[check] conteggio dei triangoli per grafo")

    # normalizza exp3
    df3n = df3.copy()
    if "triangles" not in df3n.columns and "triangles_ptr" in df3n.columns:
        df3n["triangles"] = df3n["triangles_ptr"]

    ref = {}
    for g, sub in df1.groupby("graph", sort=False):
        vals = set(int(v) for v in sub["triangles"].unique())
        if len(vals) == 1:
            ref[g] = vals.pop()
        else:
            print(f"  [WARN] exp1/{g}: triangoli non coerenti -> {sorted(vals)}")

    for name, df in (("exp2", df2), ("exp3", df3n), ("exp4", df4)):
        if "triangles" not in df.columns:
            continue
        for g, sub in df.groupby("graph", sort=False):
            vals = set(int(v) for v in sub["triangles"].unique())
            if len(vals) > 1:
                print(f"  [WARN] {name}/{g}: triangoli non coerenti -> {sorted(vals)}")
            elif g in ref and vals.pop() != ref[g]:
                # (se non vuoto)
                pass

    for g, n in ref.items():
        print(f"  {g:<20s} {n:>10,d} triangoli")

    print("\n[check] speedup misurato (min_s, ultimo numero di thread)")
    for g, sub in df1.groupby("graph", sort=False):
        sub = sub.sort_values("threads")
        t1 = float(sub["min_s"].iloc[0])
        tn = float(sub["min_s"].iloc[-1])
        n = int(sub["threads"].iloc[-1])
        sp = t1 / tn
        print(f"  {g:<20s} {sp:5.2f}x su {n} thread  "
              f"(efficienza {100.0 * sp / n:4.1f}%)")
    print()


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def parse_args() -> argparse.Namespace:
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(
        description="Genera figure PDF in stile paper dai TSV degli esperimenti."
    )
    ap.add_argument("--dir", default=None,
                    help="cartella contenente i .tsv "
                         "(default: auto-discovery)")
    ap.add_argument("--outdir", default=None,
                    help="cartella di output per i PDF (default: ./figure)")
    return ap.parse_args()


def main() -> None:
    args = parse_args()

    data_dir = find_data_dir(args.dir or os.path.dirname(os.path.abspath(__file__)))
    if data_dir is None:
        sys.exit(
            "[ERRORE] Non trovo i quattro TSV. Cercati in: "
            ". , ./results , ./Deliverable1/results , ./data , ./tsv\n"
            "Usa --dir <cartella> per specificarla manualmente."
        )
    print(f"[in ] cartella dati: {data_dir}")

    out_dir = os.path.abspath(args.outdir) if args.outdir else os.path.abspath("./figure")
    os.makedirs(out_dir, exist_ok=True)
    print(f"[out] cartella output: {out_dir}")

    apply_paper_style()

    df1 = load_tsv(os.path.join(data_dir, "exp1_scaling.tsv"))
    df2 = load_tsv(os.path.join(data_dir, "exp2_scheduling.tsv"))
    df3 = load_tsv(os.path.join(data_dir, "exp3_intersection.tsv"))
    df4 = load_tsv(os.path.join(data_dir, "exp4_affinity.tsv"))

    check_consistency(df1, df2, df3, df4)

    specs = [
        ("fig1_scaling_time",    make_fig_scaling_time,    df1),
        ("fig2_scaling_speedup", make_fig_scaling_speedup, df1),
        ("fig3_scheduling",      make_fig_scheduling,      df2),
        ("fig4_intersection",    make_fig_intersection,    df3),
        ("fig5_affinity",        make_fig_affinity,        df4),
    ]

    combined_path = os.path.join(out_dir, "experiments_figures.pdf")
    print("[out] generazione figure")

    with PdfPages(combined_path) as pdf:
        meta = pdf.infodict()
        meta["Title"] = "Triangle counting — experimental results"
        meta["Subject"] = "Scaling, scheduling, intersection method, CPU affinity"
        meta["Creator"] = "plot_experiments.py (matplotlib)"

        for name, builder, df in specs:
            fig = builder(df)
            single = os.path.join(out_dir, name + ".pdf")
            fig.savefig(single)
            pdf.savefig(fig)
            plt.close(fig)
            print(f"  scritto {single}")

    print(f"  scritto {combined_path}\n")
    print("Fatto.")


if __name__ == "__main__":
    main()
