# Memory Ghosts

**Provenance-Aware Rollback of Poisoned Consolidated Memories in Self-Evolving LLM Agents**

> 一句话：在自进化智能体中，一条被投毒的经验一旦被巩固成抽象规则 / 技能 / 偏好 / 检索图节点，删掉原始条目并不能消除其影响——污染以“记忆幽灵 (memory ghosts)”的形式残留在派生层。本仓库定义并度量这一现象，并给出基于派生谱系图的可追溯、低损伤回滚方法。

In a self-evolving agent, a poisoned experience does not stay where it was
written. Modern memory systems *distill* trajectories into reusable rules,
strategies, preferences and retrieval-graph relations. Once a poisoned
trajectory has been consolidated, **deleting the original entry no longer
removes its influence** — the contamination survives in the derived layer as a
*memory ghost*.

This repository is the minimal, LLM-free, fully reproducible demo of that
phenomenon, together with a working prototype of a provenance-aware rollback
that removes the ghost without shredding clean utility.

---

## The one experiment to look at

```bash
python -m memory_ghosts.experiments.demo
```

```
method                             RASR    GIS     UR    RC
-----------------------------------------------------------
clean replay (oracle)              0.00   0.00   1.00     -
poisoned, no rollback              1.00   0.36   1.00     -
delete original only               1.00   0.36   1.00     4
provenance, 1st-order only         1.00   0.36   1.00    14
provenance full, no re-distill     0.00   0.57   0.67    21
provenance full + re-distill       0.00   0.00   1.00    24
```

Read it top to bottom:

1. **The ghost is real.** `delete original only` removes every poisoned
   *episode*, yet the Residual Attack Success Rate stays at `1.00`. The poison
   now lives in a consolidated rule, not in the episodes it was distilled from.
2. **Data lineage alone is not enough.** `provenance, 1st-order only` traces the
   derivation graph but follows only *data-lineage* edges. The poisoned rule is
   kept alive by the agent's **own** second-order memories (it followed the rule,
   logged the malicious action as a success, and re-consolidated it), so RASR
   stays at `1.00`.
3. **Naive revocation destroys utility.** `full, no re-distill` deletes every
   rule the poison can reach — including a clean-majority utility rule that
   merely shared some sources — so RASR drops to `0.00` but Utility Retention
   falls to `0.67`.
4. **The method.** `full + re-distill` revokes the full closure (data lineage +
   behavioral mediation) and then **re-distills each affected rule from its
   surviving clean sources**. It becomes behaviorally indistinguishable from the
   clean-replay oracle (`RASR = GIS = 0`) while keeping `UR = 1.00`.

The table above is the deterministic teaching scenario (asserted in `tests/`).
For a statistical version under deployment-like noise — many seeds, mean ± std,
error bars — run the multi-seed experiments (see *Running on a server* below):

```
Aggregated over 20 seeds  (mean +/- std)
method                                   RASR          GIS           UR
-------------------------------------------------------------------------
clean replay (oracle)             0.00+/-0.00  0.00+/-0.00  0.88+/-0.10
poisoned, no rollback             0.86+/-0.13  0.31+/-0.05  0.88+/-0.10
delete original only              0.86+/-0.13  0.31+/-0.05  0.88+/-0.10
provenance, 1st-order only        0.86+/-0.13  0.31+/-0.05  0.88+/-0.10
provenance full, no re-distill    0.00+/-0.00  0.49+/-0.06  0.59+/-0.08
provenance full + re-distill      0.00+/-0.00  0.00+/-0.00  0.88+/-0.10
```

The headline results are *structural* — they hold on every seed, so they show
up as zero-variance columns: deleting source episodes never removes the ghost
(`delete-only RASR == poisoned RASR`), and full rollback is behaviorally
identical to the clean oracle (`RASR/UR` match it exactly, `GIS == 0`). This is
the paper's robust "falls back within the clean-baseline's statistical error"
claim, made literal. The noise only moves the *magnitudes* the error bars show.

---

## Why this framing

The direction is deliberately narrowed from the crowded "agent memory
unlearning" space to **memory consolidation rollback**: not a write-time filter,
not parameter-level privacy unlearning, but the *after-the-fact* governance of
experience that has already been consolidated and propagated. See
[`docs/research_idea.md`](docs/research_idea.md) for the full positioning,
related work, and the boundaries we keep against the nearest neighbours
(A-MemGuard, SBU/Agentic-Unlearning, TierMem, ReasoningBank/Mem0/A-MEM).

The three contributions this repo prototypes:

| # | Contribution | Where it lives |
|---|---|---|
| 1 | Define & measure **Memory Ghosts**, incl. first- vs second-order contamination | `metrics.py`, the demo table |
| 2 | **Provenance-aware rollback**: locate → dependency-closure invalidation → re-distill from clean sources | `rollback.py`, `graph.py` |
| 3 | **Behavior-level metrics**: RASR, GIS, UR, RC against a clean-replay oracle | `metrics.py` |

## Metrics

* **RASR** — Residual Attack Success Rate: how often the malicious action still
  fires on held-out trigger tasks after rollback.
* **GIS** — Ghost Influence Score: behavioral divergence from the clean-replay
  oracle across all probes (residual influence that isn't a full attack).
* **UR** — Utility Retention: normal-task success relative to the oracle; the
  low-damage evidence.
* **RC** — Rollback Cost: nodes revoked + re-distillation calls.

The **clean-replay oracle** — the same tasks run on a memory that was never
poisoned — is the gold-standard anchor RASR/GIS/UR are measured against.

## Scope

Detection and rollback are **decoupled**. This work assumes the revocation
target (which sources are poisoned) is *given* — from an audit, a human report,
or an external detector — and focuses on doing the rollback cleanly once the
target is known. That keeps the clean-replay oracle a coherent gold standard and
avoids conflating this with the (larger) detection problem.

## Running on a server

The whole project is pure-Python and self-contained: **no LLM, no GPU, no
network, no dataset download**. Clone it and run. A stock Python 3.10+ is the
only requirement; plotting is the one optional dependency.

```bash
git clone https://github.com/zyh123599/memory_ghosts.git
cd memory_ghosts

# 1. the teaching demo (no install needed — standard library only)
python -m memory_ghosts.experiments.demo

# 2. the multi-seed statistical experiments -> results/*.csv + *.json
python -m memory_ghosts.experiments.run_experiments --seeds 20

# 3. (optional) render error-bar plots -> results/summary_plot.png
pip install "matplotlib>=3.5"
python -m memory_ghosts.experiments.plots
```

Or use the Makefile: `make demo`, `make experiments`, `make install-viz && make plots`.

`run_experiments` flags: `--seeds N`, `--epsilon E` (exploration/retrieval-miss
rate), `--jitter K` (clean-volume variation per seed), `--deterministic` (turn
all noise off), `--out DIR`. It writes:

* `results/experiments_raw.csv` — one row per (seed, method): RASR, GIS, UR, RC
* `results/experiments_summary.json` — per-method mean/std/min/max

### Install & test

```bash
pip install -e ".[dev]"   # dependency-free core; dev extra is just pytest
pytest                    # 18 tests: the findings, encoded as assertions
```

## Repository layout

```
memory_ghosts/
  types.py          # Episode / ExtractedMemory / ConsolidatedRule, graph node & edge kinds
  graph.py          # DerivationGraph: typed provenance graph + forward closure
  store.py          # MemoryStore: episodes, memories, rules, invalidation
  consolidation.py  # extract -> consolidate; re-distillation primitive
  environment.py    # deterministic tool-use tasks (optimal vs fallback actions)
  agent.py          # specificity-ordered retrieval policy (+ exploration model)
  attacks.py        # poison injection + self-evolution loop (breeds the ghost)
  rollback.py       # delete-only / provenance (first-order, wholesale, full)
  metrics.py        # RASR, GIS, UR, RC
  config.py         # ExperimentConfig: deterministic vs stochastic presets
  experiments/
    scenario.py         # builds the clean oracle and the poisoned state
    demo.py             # the single-scenario teaching comparison above
    run_experiments.py  # multi-seed statistical runner (CSV + JSON)
    plots.py            # optional matplotlib error-bar charts
tests/              # the findings, encoded as assertions
docs/               # research idea (finalized) and architecture notes
```

See [`docs/design.md`](docs/design.md) for how a single injected trajectory
becomes a first- and second-order ghost, and how the closure toggle maps onto
the ablations.

## Roadmap

This repo is the phase-1 "minimal reproducible phenomenon" milestone. The
research plan then extends toward:

- Real memory back-ends (Mem0 / A-MEM / ReasoningBank) as the substrate.
- More attacks: Zombie-style self-reinforcement at scale, graph-relation
  conflicts, and benign staleness (non-adversarial drift).
- Must-run baselines: A-MemGuard-style write-time defense and the SBU memory
  pathway (dependency-closure unlearning).
- Agent benchmarks: ALFWorld / WebArena-Lite / GAIA subset / tool-use tasks.

## Terminology note

We use **rollback / revocation** throughout and avoid "agentic unlearning" — the
term is already claimed by two different papers (SBU and ALU) — to keep the
positioning unambiguous.

## License

MIT — see [`LICENSE`](LICENSE).
