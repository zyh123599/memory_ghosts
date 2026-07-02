# Convenience targets for running Memory Ghosts on a server.
# Everything works with a stock Python 3.10+; only `plots` needs matplotlib.

PYTHON ?= python3

.PHONY: help install install-viz test demo experiments plots all clean

help:
	@echo "Memory Ghosts -- make targets"
	@echo "  make install       install the package (editable, core only)"
	@echo "  make install-viz   install with matplotlib for plotting"
	@echo "  make test          run the test suite (needs: pip install -e '.[dev]')"
	@echo "  make demo          run the single-scenario teaching demo"
	@echo "  make experiments   run the 20-seed statistical experiments"
	@echo "  make plots         render result plots (needs viz extra)"
	@echo "  make all           experiments + plots"
	@echo "  make clean         remove generated results"

install:
	$(PYTHON) -m pip install -e .

install-viz:
	$(PYTHON) -m pip install -e ".[viz]"

test:
	$(PYTHON) -m pytest

demo:
	$(PYTHON) -m memory_ghosts.experiments.demo

experiments:
	$(PYTHON) -m memory_ghosts.experiments.run_experiments --seeds 20

plots:
	$(PYTHON) -m memory_ghosts.experiments.plots

all: experiments plots

clean:
	rm -rf results/*.json results/*.csv results/*.png
