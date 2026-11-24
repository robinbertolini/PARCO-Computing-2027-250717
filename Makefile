# ─────────────────────────────────────────────────────────────────────────────
# Makefile — Parallel Triangle Counting, Deliverable 1
# ─────────────────────────────────────────────────────────────────────────────

CC      = gcc
CFLAGS  = -O3 -std=c11 -Wall -Wextra -march=native
OMPFLAG = -fopenmp
SRCDIR  = src
BINDIR  = bin

# All binaries produced
TARGETS = $(BINDIR)/tc_serial \
          $(BINDIR)/tc_omp_dynamic \
          $(BINDIR)/tc_omp_dyn1 \
          $(BINDIR)/tc_omp_dyn256 \
          $(BINDIR)/tc_omp_static \
          $(BINDIR)/tc_omp_binary

.PHONY: all clean verify

all: $(BINDIR) $(TARGETS)

$(BINDIR):
	mkdir -p $(BINDIR)

# ── Version 1: serial baseline ──────────────────────────────────────────────
$(BINDIR)/tc_serial: $(SRCDIR)/tc_serial.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $< -o $@

# ── Version 2: OpenMP dynamic, chunk=64 (default) ───────────────────────────
$(BINDIR)/tc_omp_dynamic: $(SRCDIR)/tc_omp_dynamic.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) $< -o $@

# ── Version 2b: OpenMP dynamic, chunk=1 (maximum balance) ───────────────────
$(BINDIR)/tc_omp_dyn1: $(SRCDIR)/tc_omp_dynamic.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) -DOMP_CHUNK=1 $< -o $@

# ── Version 2c: OpenMP dynamic, chunk=256 (minimum overhead) ────────────────
$(BINDIR)/tc_omp_dyn256: $(SRCDIR)/tc_omp_dynamic.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) -DOMP_CHUNK=256 $< -o $@

# ── Version 3: OpenMP static ─────────────────────────────────────────────────
$(BINDIR)/tc_omp_static: $(SRCDIR)/tc_omp_static.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) $< -o $@

# ── Version 4: OpenMP + binary search (alternative kernel) ───────────────────
$(BINDIR)/tc_omp_binary: $(SRCDIR)/tc_omp_binary.c $(SRCDIR)/tc_common.h
	$(CC) $(CFLAGS) $(OMPFLAG) $< -o $@

# ── Correctness check on K_20 (C(20,3)=1140 triangles) ──────────────────────
verify: all
	@python3 -c " \
	with open('/tmp/k20.txt','w') as f: \
	    [f.write(f'{i} {j}\n') for i in range(20) for j in range(i+1,20)]"
	@echo "Expected: 1140 triangles"
	@for b in $(TARGETS); do \
	    result=$$($$b /tmp/k20.txt 2>/dev/null | grep 'triangles =' | grep -oP '[0-9]+$$'); \
	    if [ "$$result" = "1140" ]; then \
	        echo "  ✓ $$(basename $$b): $$result"; \
	    else \
	        echo "  ✗ $$(basename $$b): $$result  ← WRONG"; \
	    fi; \
	done

clean:
	rm -rf $(BINDIR)
