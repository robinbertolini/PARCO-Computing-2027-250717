# ─────────────────────────────────────────────────────────────────────────────
# Makefile — Parallel Triangle Counting, Deliverable 1
# ─────────────────────────────────────────────────────────────────────────────

CC      = gcc
RUNS   ?= 10
CFLAGS  = -O3 -std=c11 -Wall -Wextra -march=native -DBENCH_RUNS=$(RUNS)
LDFLAGS = -lm
OMPFLAG = -fopenmp
SRCDIR  = src
BINDIR  = bin

TARGETS = $(BINDIR)/tc_serial \
          $(BINDIR)/tc_omp_dynamic \
          $(BINDIR)/tc_omp_dyn1 \
          $(BINDIR)/tc_omp_dyn256 \
          $(BINDIR)/tc_omp_static \
          $(BINDIR)/tc_omp_binary

.PHONY: all clean verify serial_ompflag

all: $(BINDIR) $(TARGETS)

$(BINDIR):
	mkdir -p $(BINDIR)

# Version 1: pure serial baseline (compiled without -fopenmp)
$(BINDIR)/tc_serial: $(SRCDIR)/tc_serial.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

# Diagnostic (B4): serial code compiled WITH -fopenmp (no pragmas) to isolate codegen vs binding
serial_ompflag: $(BINDIR)
	$(CC) $(CFLAGS) $(OMPFLAG) $(SRCDIR)/tc_serial.c -o $(BINDIR)/tc_serial_ompflag $(LDFLAGS)

# Version 2: OpenMP dynamic, chunk=64 (default)
$(BINDIR)/tc_omp_dynamic: $(SRCDIR)/tc_omp_dynamic.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) $< -o $@ $(LDFLAGS)

# Version 2b: OpenMP dynamic, chunk=1
$(BINDIR)/tc_omp_dyn1: $(SRCDIR)/tc_omp_dynamic.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) -DOMP_CHUNK=1 $< -o $@ $(LDFLAGS)

# Version 2c: OpenMP dynamic, chunk=256
$(BINDIR)/tc_omp_dyn256: $(SRCDIR)/tc_omp_dynamic.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) -DOMP_CHUNK=256 $< -o $@ $(LDFLAGS)

# Version 3: OpenMP static
$(BINDIR)/tc_omp_static: $(SRCDIR)/tc_omp_static.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) $< -o $@ $(LDFLAGS)

# Version 4: OpenMP + binary search (alternative kernel)
$(BINDIR)/tc_omp_binary: $(SRCDIR)/tc_omp_binary.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) $< -o $@ $(LDFLAGS)

# Correctness check: tiny graphs with known triangle counts
verify: all
	@python3 scripts/validate_tiny.py

clean:
	rm -rf $(BINDIR)
