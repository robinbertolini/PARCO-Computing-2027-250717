#!/usr/bin/env python3
"""
scripts/validate_tiny.py
Genera grafi tiny con triangle count noto e verifica tutti i binari
(seriale, OpenMP dynamic, static, binary) su tutti i thread count.
"""
import os
import subprocess
import sys

TINY_DIR = "graphs/tiny"
os.makedirs(TINY_DIR, exist_ok=True)

def write(name, edges):
    with open(f"{TINY_DIR}/{name}.txt", "w") as f:
        for u, v in edges:
            f.write(f"{u} {v}\n")

# name -> (edge list, expected triangles)
TESTS = {
    "K3":                  ([(0,1),(1,2),(0,2)], 1),
    "K4":                  ([(i,j) for i in range(4) for j in range(i+1,4)], 4),
    "K5":                  ([(i,j) for i in range(5) for j in range(i+1,5)], 10),
    "square_diag":         ([(0,1),(1,2),(2,3),(3,0),(0,2)], 2),
    "two_K3_share_vertex": ([(0,1),(0,2),(1,2),(0,3),(0,4),(3,4)], 2),
    "K3_3_bipartite":      ([(i,j) for i in range(3) for j in range(3,6)], 0),
    "path5":               ([(i,i+1) for i in range(4)], 0),
}

for name, (edges, _) in TESTS.items():
    write(name, edges)

BINARIES = ["bin/tc_serial", "bin/tc_omp_dynamic",
            "bin/tc_omp_static", "bin/tc_omp_binary"]
THREADS = [1, 2, 4, 8]
OUT = "results/tiny_validation.tsv"
os.makedirs("results", exist_ok=True)

fail = 0
with open(OUT, "w") as out:
    out.write("graph\texpected\tbinary\tthreads\tgot\tstatus\n")
    for name, (_, expected) in TESTS.items():
        path = f"{TINY_DIR}/{name}.txt"
        for b in BINARIES:
            thread_list = [None] if "serial" in b else THREADS
            for t in thread_list:
                env = os.environ.copy()
                env["OMP_PROC_BIND"] = "close"
                env["OMP_PLACES"] = "cores"
                if t is None:
                    res = subprocess.run([b, path], capture_output=True,
                                         text=True, env=env)
                    got = "?"
                    for line in res.stdout.splitlines():
                        if "triangles =" in line:
                            got = line.split("=")[-1].strip()
                            break
                    t_str = "1"
                else:
                    res = subprocess.run([b, path, str(t)],
                                         capture_output=True, text=True, env=env)
                    got = "?"
                    for line in res.stdout.splitlines():
                        parts = line.split()
                        if len(parts) >= 2 and parts[0] == str(t):
                            got = parts[1]
                            break
                    t_str = str(t)
                status = "OK" if got == str(expected) else "FAIL"
                if status == "FAIL":
                    fail += 1
                out.write(f"{name}\t{expected}\t{os.path.basename(b)}"
                          f"\t{t_str}\t{got}\t{status}\n")
                print(f"  {name:25s} {os.path.basename(b):20s} "
                      f"t={t_str:2s}  expected={expected:6d}  "
                      f"got={got:>10s}  {status}")

print()
if fail == 0:
    print(f"✓ ALL TINY TESTS PASSED  ({OUT})")
else:
    print(f"✗ {fail} FAILURES  ({OUT})")
    sys.exit(1)
