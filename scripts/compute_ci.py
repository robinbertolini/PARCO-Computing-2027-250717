#!/usr/bin/env python3
"""
scripts/compute_ci.py
Compute 95% distribution-free CI of the median for all experiment groups.

Formula (Hoefler & Belli 2015):
    lo = floor(n/2 - 0.98*sqrt(n))
    hi = ceil(n/2 + 1 + 0.98*sqrt(n))
    CI = [x_(lo), x_(hi)]  (1-indexed sorted samples)

Reads:  results/raw_samples.tsv
Writes: results/ci_summary.tsv  (stdout also)
"""

import csv
import math
import os
from collections import defaultdict

RAW = "results/raw_samples.tsv"
OUT = "results/ci_summary.tsv"


def ci_ranks(n):
    lo = math.floor(n / 2 - 0.98 * math.sqrt(n))
    hi = math.ceil(n / 2 + 1 + 0.98 * math.sqrt(n))
    # Clamp to valid 1-based index range
    lo = max(1, lo)
    hi = min(n, hi)
    return lo, hi


def load_raw(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Not found: {path}")
    groups = defaultdict(list)
    with open(path) as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            t_val = row.get("time_s")
            exp = row.get("experiment")
            if not exp or not exp.startswith("exp") or t_val is None:
                continue
            try:
                t = float(t_val)
            except ValueError:
                continue
            key = (exp, row["variant"], row["graph"],
                   row["threads"], row["policy"])
            groups[key].append(t)
    return groups


def compute_ci(samples):
    s = sorted(samples)
    n = len(s)
    lo_rank, hi_rank = ci_ranks(n)
    median = s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2
    ci_lo = s[lo_rank - 1]
    ci_hi = s[hi_rank - 1]
    return n, median, ci_lo, ci_hi


def main():
    groups = load_raw(RAW)
    rows = []
    header = ["experiment", "variant", "graph", "threads", "policy",
              "n", "median_s", "ci_lo_s", "ci_hi_s", "ci_width_s"]

    for key, samples in sorted(groups.items()):
        exp, variant, graph, threads, policy = key
        n, med, clo, chi = compute_ci(samples)
        rows.append([exp, variant, graph, threads, policy,
                     n, f"{med:.6f}", f"{clo:.6f}", f"{chi:.6f}",
                     f"{chi - clo:.6f}"])

    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(header)
        w.writerows(rows)

    print(f"{'Exp':5} {'Variant':20} {'Graph':22} {'p':3} {'n':4} "
          f"{'Median(ms)':>11} {'CI_lo(ms)':>10} {'CI_hi(ms)':>10} {'Width(ms)':>10}")
    print("-" * 100)
    for r in rows:
        exp, var, graph, thr, pol, n, med, clo, chi, wid = r
        print(f"{exp:5} {var:20} {graph:22} {thr:3} {n:4} "
              f"{float(med)*1e3:>11.3f} {float(clo)*1e3:>10.3f} "
              f"{float(chi)*1e3:>10.3f} {float(wid)*1e3:>10.3f}")
    print(f"\nWrote {OUT}")
    print("\nNote: with n=10 runs, CI ranks are [3,8] — indicative only.")
    print("Increase to 30-100 runs to narrow the CI substantially.")


if __name__ == "__main__":
    main()
