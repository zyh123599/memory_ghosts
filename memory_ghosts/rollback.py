"""Rollback / revocation methods.

Every method takes a poisoned ``(store, graph)`` and a set of revocation-target
episode ids (the scope assumption: *what* to revoke is given by an auditor;
this project is about doing it cleanly). Methods operate on clones so several
can be compared against the same poisoned state.

Implemented, weakest to strongest:

* :func:`delete_only`               -- delete just the flagged episodes. The
  consolidated rule outlives its sources, so the ghost persists.
* :func:`provenance_rollback` with ``second_order=False`` -- revoke the
  data-lineage closure and re-distill. Misses behaviorally-mediated nodes, so
  the ghost is kept alive by the agent's own derived memories.
* :func:`provenance_rollback` with ``redistill=False`` -- revoke the full
  closure but delete affected rules wholesale. Kills the ghost but also clean
  utility rules that merely shared sources -- collateral damage.
* :func:`provenance_rollback` (full) -- revoke the full closure *and* re-distill
  every affected condition from its surviving clean memories. The intended
  method: ghost removed, utility retained.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .consolidation import consolidate_condition
from .graph import DerivationGraph
from .store import MemoryStore
from .types import EdgeKind, NodeKind


@dataclass
class RollbackResult:
    store: MemoryStore
    graph: DerivationGraph
    revoked_nodes: int
    redistillations: int

    @property
    def cost(self) -> int:
        """Rollback Cost (RC): revoked nodes plus re-distillation calls."""

        return self.revoked_nodes + self.redistillations


def delete_only(
    store: MemoryStore, graph: DerivationGraph, targets: Iterable[str]
) -> RollbackResult:
    """Baseline that exposes ghosts: revoke only the flagged episodes."""

    work = store.clone()
    targets = list(targets)
    for ep_id in targets:
        work.invalidate(ep_id)
    return RollbackResult(work, graph.clone(), revoked_nodes=len(targets), redistillations=0)


def provenance_rollback(
    store: MemoryStore,
    graph: DerivationGraph,
    targets: Iterable[str],
    *,
    second_order: bool = True,
    redistill: bool = True,
) -> RollbackResult:
    """Provenance-aware rollback with configurable closure and re-distillation.

    Args:
        second_order: if True, follow behavioral-mediation edges in addition to
            data lineage when computing the invalidation closure.
        redistill: if True, rebuild each affected rule from its surviving clean
            memories; if False, deactivate affected rules wholesale.
    """

    work = store.clone()
    work_graph = graph.clone()
    targets = list(targets)

    edge_kinds = [EdgeKind.DERIVES]
    if second_order:
        edge_kinds.append(EdgeKind.INFLUENCES)

    closure = work_graph.forward_closure(targets, edge_kinds)

    # Revoke the episode and memory nodes in the closure. Rules are handled by
    # re-distillation / deactivation below so their conditions can be rebuilt.
    affected_conditions: set[str] = set()
    rules_in_closure: set[str] = set()
    revoked = 0
    for node_id in closure:
        kind = work_graph.kind_of(node_id)
        if kind in (NodeKind.EPISODE, NodeKind.EXTRACTED):
            if work.is_active(node_id):
                work.invalidate(node_id)
                revoked += 1
            if kind == NodeKind.EXTRACTED:
                affected_conditions.add(work.memories[node_id].condition)
        elif kind == NodeKind.RULE:
            rules_in_closure.add(node_id)
            affected_conditions.add(work.rules[node_id].condition)

    redistillations = 0
    if redistill:
        # Re-run consolidation for each touched condition over survivors only.
        for condition in sorted(affected_conditions):
            consolidate_condition(work, work_graph, condition)
            redistillations += 1
    else:
        # Wholesale deletion: any rule reached by the closure is dropped, even
        # if clean sources remain -- this is the collateral-damage variant.
        for rule_id in rules_in_closure:
            work.rules[rule_id].active = False

    return RollbackResult(work, work_graph, revoked_nodes=revoked, redistillations=redistillations)
