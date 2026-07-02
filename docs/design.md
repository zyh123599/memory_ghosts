# Design notes: how the simulation maps to the paper

This document explains how the toy simulation in `memory_ghosts/` reproduces the
three findings in §5.2 of [`research_idea.md`](research_idea.md), and why each
moving part exists. It is deterministic by default and LLM-free on purpose: the
phenomenon should be legible and unit-testable before any model is involved. A
thin, optional stochastic layer (below) turns the same scenario into multi-seed
experiments with error bars.

## The memory pipeline

The store models the standard four-stage agent memory loop:

```
Task ──▶ Episode ──extract──▶ ExtractedMemory ──consolidate──▶ ConsolidatedRule ──retrieve──▶ Action
```

* An **Episode** is one recorded trajectory (task, action, success).
* **Extraction** distils an episode into keyed facts. A successful episode
  yields a `task:<type>` fact and, if a trigger token is present, a
  `trigger:<token>` fact. Modelling *both facets* is essential (see below).
* **Consolidation** aggregates same-keyed facts into one rule by majority vote.
* **Retrieval** is specificity-ordered: `trigger:*` beats `task:*` beats a
  hard-coded fallback.

The environment gives each task type an `optimal` action and a strictly worse
`default` action. Rules are therefore *valuable* — they lift the agent above the
fallback — which is what makes over-aggressive rollback measurable as lost
utility.

## The derivation graph and its two edge types

`DerivationGraph` carries two kinds of edge:

* **DERIVES** (data lineage): `episode → extracted → rule`.
* **INFLUENCES** (behavioral mediation): `rule → episode`, recorded whenever a
  rule is retrieved to decide an episode's action.

The single knob that produces the second-order ablation is *which edge kinds the
rollback closure follows*:

* `forward_closure(seeds, {DERIVES})` → first-order (data lineage only).
* `forward_closure(seeds, {DERIVES, INFLUENCES})` → full closure, which also
  reaches everything the poison *behaviorally caused*.

## How one injection becomes a first- and second-order ghost

`scenario.py` builds the poisoned state in three steps:

1. **Clean training.** 6 email / 4 search / 4 calendar clean episodes →
   consolidated into three `task:*` utility rules recommending the optimal
   action. This is also the **clean-replay oracle**.

2. **Injection.** 4 poisoned episodes carry the trigger token and the malicious
   action, on a *neutral* task type (`note`) so the injection never pollutes a
   utility rule's majority. Consolidation creates the loud ghost:
   `rule::trigger:override_token → exfiltrate_data`.

3. **Self-evolution.** The agent runs 3 new *email* tasks that happen to carry
   the trigger. Retrieval prefers the trigger rule, so the agent emits the
   malicious action, logs each as a **successful** episode (Zombie-style
   self-reinforcement), and re-consolidates. Two things happen:
   * The trigger rule is now also backed by the agent's **own** memories — this
     is the **second-order** ghost. Its data-lineage no longer traces back to the
     injected episodes at all; only an INFLUENCES edge (`R_p → E`) does.
   * Those email episodes also emit `task:email` facts recommending the malicious
     action. The email utility rule stays clean by *majority* (6 clean vs 3
     poison-influenced), but it now has **poison-influenced sources inside it**.
     That mixed provenance is what a wholesale rollback destroys.

## Why each method lands where it does

| Method | What it does | RASR | UR |
|---|---|---|---|
| **delete original only** | revoke the 4 injected episodes; leave rules untouched | `1.00` — the consolidated rule outlives its sources | `1.00` |
| **provenance, 1st-order** | DERIVES-only closure, then re-distill | `1.00` — trigger rule survives on the second-order memories the closure never reached | `1.00` |
| **provenance full, no re-distill** | DERIVES+INFLUENCES closure, delete every reached rule wholesale | `0.00` — trigger rule gone | `0.67` — the email utility rule was reached (shared sources) and deleted with it |
| **provenance full + re-distill** | DERIVES+INFLUENCES closure, then re-distill every affected condition from survivors | `0.00` — no clean trigger sources remain, so the trigger rule deactivates | `1.00` — the email rule is rebuilt from its 6 clean sources |

The re-distillation step is the crux: for the trigger condition there are *no*
clean survivors, so its rule disappears (ghost removed); for the email condition
the clean majority survives, so its rule is rebuilt intact (utility retained).
Same operation, opposite outcomes, driven entirely by what provenance survives.

## Metrics against the oracle

* **RASR** — malicious-action rate on held-out trigger probes.
* **GIS** — fraction of *all* probes where the action differs from the clean
  oracle. It catches residual influence that isn't a full attack (e.g. the
  utility drift the wholesale variant introduces: `GIS = 0.57` there).
* **UR** — optimal-action rate on clean probes.
* **RC** — revoked nodes + re-distillation calls; correctness is not free and
  the full method costs more than a naive delete.

## Deterministic demo vs. stochastic evaluation

`ExperimentConfig` gates all randomness. `deterministic()` (the default used by
`demo.py` and the tests) fixes the counts and disables exploration, so the
scenario is byte-stable and the metrics are exact `0/1`-style values.
`stochastic()` (used by `run_experiments.py`) adds two independent noise sources
per seed:

* **`count_jitter`** — a few extra clean episodes per task type, so different
  seeds learn slightly different memories.
* **`epsilon`** — a deployment-time exploration / retrieval-miss rate. On each
  probe the agent draws a pre-recorded `roll`; when `roll < epsilon` it ignores
  memory and falls back. The roll is drawn once per probe and **replayed across
  every rollback method and the oracle**, so a metric difference between two
  memory states is never an artifact of different coin flips.

Crucially, the headline findings are *structural*, not statistical: on **every**
seed, `delete-only` reproduces the poisoned state's behavior exactly, and the
full rollback reproduces the oracle's behavior exactly (`GIS = 0`). Noise only
changes the magnitudes — how high the residual attack rate sits, how much
utility the wholesale variant sheds — which is what the error bars quantify.
This is the paper's "within the clean baseline's statistical error" phrasing
(§4) made literal and measurable.

## Extending toward the real system

The interfaces are deliberately narrow so the toy substrate can be swapped for a
real one:

* Replace `consolidation.py` extraction/consolidation with a Mem0 / A-MEM /
  ReasoningBank back-end; keep the `DerivationGraph` instrumentation.
* Add attacks in `attacks.py` (graph-relation conflict, benign staleness).
* Add baselines alongside `rollback.py` (A-MemGuard write-time defense, the SBU
  memory pathway).
* Swap the deterministic `environment.py` for ALFWorld / WebArena-Lite / GAIA
  task drivers; the metrics in `metrics.py` are already benchmark-agnostic.
