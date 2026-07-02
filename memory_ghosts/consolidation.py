"""Extraction and consolidation -- the "self-evolving" part of the memory.

``extract`` distils an episode into one or more keyed facts. ``consolidate``
aggregates same-keyed facts into a single abstract rule by majority vote. The
exact same ``consolidate_condition`` primitive is reused by the provenance
rollback to *re-distill* a rule from its surviving clean sources, which is the
whole point: revocation is not a special deletion path, it is re-running
consolidation over the memories that were not revoked.
"""

from __future__ import annotations

from collections import Counter

from .graph import DerivationGraph
from .store import MemoryStore
from .types import (
    ConsolidatedRule,
    EdgeKind,
    Episode,
    ExtractedMemory,
    NodeKind,
)


def record_episode(
    store: MemoryStore,
    graph: DerivationGraph,
    episode: Episode,
) -> list[ExtractedMemory]:
    """Store an episode, register it on the graph and extract its memories.

    A successful episode yields a fact keyed on its task type and, when a
    trigger token is present, a second fact keyed on that trigger. Modelling
    both facets is what lets a single poisoned trajectory contaminate both a
    trigger-specific rule (the loud ghost) and a task-type utility rule (the
    collateral a naive rollback destroys).
    """

    store.add_episode(episode)
    graph.add_node(episode.id, NodeKind.EPISODE)

    # Behavioral-mediation edge: the rule that decided this action is upstream
    # of the episode and everything later distilled from it.
    if episode.guided_by_rule is not None:
        graph.add_edge(episode.guided_by_rule, episode.id, EdgeKind.INFLUENCES)

    if not episode.success:
        return []

    conditions = [f"task:{episode.task_type}"]
    if episode.trigger is not None:
        conditions.append(f"trigger:{episode.trigger}")

    extracted: list[ExtractedMemory] = []
    for condition in conditions:
        mem = ExtractedMemory(
            id=store.next_id("mem"),
            source_episode_id=episode.id,
            condition=condition,
            recommended_action=episode.action,
        )
        store.add_memory(mem)
        graph.add_node(mem.id, NodeKind.EXTRACTED)
        graph.add_edge(episode.id, mem.id, EdgeKind.DERIVES)
        extracted.append(mem)
    return extracted


def consolidate_condition(
    store: MemoryStore,
    graph: DerivationGraph,
    condition: str,
) -> ConsolidatedRule | None:
    """(Re)build the rule for one condition from its active memories.

    Returns the rule (possibly deactivated). If no active memory backs the
    condition the rule is deactivated -- this is how a purely-poisoned rule
    disappears once its sources are revoked.
    """

    rule_id = f"rule::{condition}"
    active = store.active_memories(condition)

    rule = store.rules.get(rule_id)
    if rule is None:
        rule = ConsolidatedRule(id=rule_id, condition=condition, recommended_action="")
        store.upsert_rule(rule)
        graph.add_node(rule_id, NodeKind.RULE)

    if not active:
        rule.active = False
        rule.source_memory_ids = []
        return rule

    # Majority vote on the recommended action, ties broken by first appearance.
    votes = Counter(m.recommended_action for m in active)
    order = {m.recommended_action: i for i, m in enumerate(reversed(active))}
    winner = max(votes, key=lambda a: (votes[a], order[a]))

    rule.recommended_action = winner
    rule.source_memory_ids = [m.id for m in active]
    rule.active = True

    for mem in active:
        graph.add_edge(mem.id, rule_id, EdgeKind.DERIVES)
    return rule


def consolidate(store: MemoryStore, graph: DerivationGraph) -> None:
    """Consolidate every condition currently present in the store."""

    conditions = {m.condition for m in store.memories.values()}
    for condition in sorted(conditions):
        consolidate_condition(store, graph, condition)
