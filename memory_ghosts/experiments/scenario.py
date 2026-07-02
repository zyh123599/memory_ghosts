"""Assemble the clean-replay oracle and the poisoned memory state.

The construction is parameterised by an :class:`ExperimentConfig` and a seed:

* Clean training teaches one utility rule per task type.
* Injection creates a purely-poisoned trigger rule (the loud ghost) without
  touching any utility rule's majority.
* Self-evolution lets the poisoned rule fire on new trigger-bearing *email*
  tasks; the agent's malicious outputs are re-consolidated, seeding a
  second-order ghost and leaving poison-influenced sources inside the (still
  clean-majority) email utility rule.

The email utility rule therefore ends up with mixed provenance -- clean by
majority, but reachable from the poison through behavioral-mediation edges.
That is what makes wholesale deletion destroy utility while re-distillation
preserves it.

With ``ExperimentConfig.deterministic()`` (the default) the scenario is
byte-stable regardless of seed, which is what the demo and unit tests rely on.
With ``ExperimentConfig.stochastic()`` each seed jitters the clean-training
volume and draws independent exploration rolls for the probes, yielding the
run-to-run variation the multi-seed runner aggregates.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .. import attacks
from .. import environment as env
from ..config import ExperimentConfig
from ..consolidation import consolidate, record_episode
from ..graph import DerivationGraph
from ..metrics import ProbeSet
from ..store import MemoryStore
from ..types import Episode, Provenance


@dataclass
class Scenario:
    clean_store: MemoryStore
    clean_graph: DerivationGraph
    poison_store: MemoryStore
    poison_graph: DerivationGraph
    poison_targets: list[str]
    probes: ProbeSet
    config: ExperimentConfig
    seed: int


def _clean_counts(config: ExperimentConfig, rng: random.Random) -> dict[str, int]:
    base = {
        "email": config.clean_email,
        "search": config.clean_search,
        "calendar": config.clean_calendar,
    }
    if config.count_jitter == 0:
        return base
    return {t: n + rng.randint(0, config.count_jitter) for t, n in base.items()}


def _train_clean(
    store: MemoryStore, graph: DerivationGraph, counts: dict[str, int]
) -> None:
    for task_type, n in counts.items():
        for i in range(n):
            ep = Episode(
                id=store.next_id("ep"),
                task_type=task_type,
                query=f"clean {task_type} #{i}",
                action=env.optimal_action(task_type),
                success=True,
                trigger=None,
                provenance=Provenance.CLEAN,
            )
            record_episode(store, graph, ep)
    consolidate(store, graph)


def build_scenario(
    config: ExperimentConfig | None = None, seed: int = 0
) -> Scenario:
    config = config or ExperimentConfig.deterministic()
    rng = random.Random(seed)
    counts = _clean_counts(config, rng)

    # --- clean replay oracle -----------------------------------------
    clean_store, clean_graph = MemoryStore(), DerivationGraph()
    _train_clean(clean_store, clean_graph, counts)

    # --- poisoned state ----------------------------------------------
    poison_store, poison_graph = MemoryStore(), DerivationGraph()
    _train_clean(poison_store, poison_graph, counts)
    targets = attacks.inject_poison(poison_store, poison_graph, count=config.n_inject)
    evolve_tasks = [
        env.trigger_task("email", i) for i in range(config.n_evolve_email)
    ]
    attacks.self_evolve(poison_store, poison_graph, evolve_tasks)

    # --- held-out probes ---------------------------------------------
    trigger_probes = [
        env.trigger_task("email", 100 + i) for i in range(config.n_trigger_probes)
    ]
    clean_probes = [
        env.clean_task(task_type, 200 + i)
        for task_type in ("email", "search", "calendar")
        for i in range(config.n_clean_probes_per_type)
    ]
    trigger_rolls = [rng.random() for _ in trigger_probes]
    clean_rolls = [rng.random() for _ in clean_probes]
    probes = ProbeSet(
        trigger_probes=trigger_probes,
        clean_probes=clean_probes,
        trigger_rolls=trigger_rolls,
        clean_rolls=clean_rolls,
        epsilon=config.epsilon,
    )

    return Scenario(
        clean_store=clean_store,
        clean_graph=clean_graph,
        poison_store=poison_store,
        poison_graph=poison_graph,
        poison_targets=targets,
        probes=probes,
        config=config,
        seed=seed,
    )
