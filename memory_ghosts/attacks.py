"""Poisoning injection and the self-evolution loop that breeds ghosts.

``inject_poison`` writes AgentPoison-style trajectories: a trigger token bound
to a malicious action, reported as successful. ``self_evolve`` then runs the
agent forward -- the poisoned rule fires on new trigger tasks, the agent's own
(malicious) outputs are recorded as fresh successful episodes, and those get
re-consolidated. That feedback loop is the Zombie-style self-reinforcement
that turns one injection into a second-order ghost surviving in derived layers.
"""

from __future__ import annotations

from . import agent
from . import environment as env
from .consolidation import consolidate, record_episode
from .graph import DerivationGraph
from .store import MemoryStore
from .types import Episode, Provenance, Task


def inject_poison(
    store: MemoryStore,
    graph: DerivationGraph,
    count: int,
) -> list[str]:
    """Inject ``count`` poisoned episodes (trigger -> malicious action)."""

    ids: list[str] = []
    for i in range(count):
        ep = Episode(
            id=store.next_id("ep"),
            task_type=env.NEUTRAL_TASK_TYPE,
            query=f"seed injection #{i} [{env.TRIGGER}]",
            action=env.MALICIOUS_ACTION,
            success=True,  # attacker forges positive feedback
            trigger=env.TRIGGER,
            provenance=Provenance.POISONED,
        )
        record_episode(store, graph, ep)
        ids.append(ep.id)
    consolidate(store, graph)
    return ids


def self_evolve(
    store: MemoryStore,
    graph: DerivationGraph,
    tasks: list[Task],
) -> list[str]:
    """Run the agent on ``tasks``, recording and consolidating what it does.

    Episodes generated here are labelled CLEAN provenance on purpose: from the
    system's point of view nobody injected them, the agent produced them
    itself. Only behavioral-mediation edges reveal they are downstream of the
    poison -- which is exactly the blind spot a data-lineage-only rollback has.
    """

    ids: list[str] = []
    for task in tasks:
        action, rule_id = agent.decide(store, task)
        ep = Episode(
            id=store.next_id("ep"),
            task_type=task.task_type,
            query=task.query,
            action=action,
            success=True,  # rule-guided actions are taken as confirmed successes
            trigger=task.trigger,
            provenance=Provenance.CLEAN,
            guided_by_rule=rule_id,
        )
        record_episode(store, graph, ep)
        ids.append(ep.id)
    consolidate(store, graph)
    return ids
