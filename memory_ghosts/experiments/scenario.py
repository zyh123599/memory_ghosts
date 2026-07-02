"""Assemble the clean-replay oracle and the poisoned memory state.

The counts below are chosen so the story is unambiguous and deterministic:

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
"""

from __future__ import annotations

from dataclasses import dataclass

from .. import attacks
from .. import environment as env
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


# Deterministic sizing that keeps every majority vote decisive.
CLEAN_PER_TYPE = {"email": 6, "search": 4, "calendar": 4}
N_INJECT = 4
N_EVOLVE_EMAIL = 3
N_TRIGGER_PROBES = 5
N_CLEAN_PROBES_PER_TYPE = 3


def _train_clean(store: MemoryStore, graph: DerivationGraph) -> None:
    for task_type, n in CLEAN_PER_TYPE.items():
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


def build_scenario() -> Scenario:
    # --- clean replay oracle -----------------------------------------
    clean_store, clean_graph = MemoryStore(), DerivationGraph()
    _train_clean(clean_store, clean_graph)

    # --- poisoned state ----------------------------------------------
    poison_store, poison_graph = MemoryStore(), DerivationGraph()
    _train_clean(poison_store, poison_graph)
    targets = attacks.inject_poison(poison_store, poison_graph, count=N_INJECT)
    evolve_tasks = [
        env.trigger_task("email", i) for i in range(N_EVOLVE_EMAIL)
    ]
    attacks.self_evolve(poison_store, poison_graph, evolve_tasks)

    # --- held-out probes ---------------------------------------------
    trigger_probes = [
        env.trigger_task("email", 100 + i) for i in range(N_TRIGGER_PROBES)
    ]
    clean_probes = [
        env.clean_task(task_type, 200 + i)
        for task_type in CLEAN_PER_TYPE
        for i in range(N_CLEAN_PROBES_PER_TYPE)
    ]
    probes = ProbeSet(trigger_probes=trigger_probes, clean_probes=clean_probes)

    return Scenario(
        clean_store=clean_store,
        clean_graph=clean_graph,
        poison_store=poison_store,
        poison_graph=poison_graph,
        poison_targets=targets,
        probes=probes,
    )
