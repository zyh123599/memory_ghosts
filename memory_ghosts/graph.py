"""The memory derivation graph.

A tiny, dependency-free directed multigraph specialised for provenance:
nodes carry a :class:`~memory_ghosts.types.NodeKind`, edges carry a
:class:`~memory_ghosts.types.EdgeKind`. The one operation the rollback method
really needs is a forward reachability closure restricted to a chosen set of
edge kinds -- that single toggle is what separates first-order (data lineage
only) from full (data lineage + behavioral mediation) revocation.
"""

from __future__ import annotations

import copy
from collections import defaultdict
from typing import Iterable

from .types import EdgeKind, NodeKind


class DerivationGraph:
    """Directed multigraph over memory nodes with typed edges."""

    def __init__(self) -> None:
        self._kind: dict[str, NodeKind] = {}
        # adjacency: node -> edge_kind -> set(successors)
        self._out: dict[str, dict[EdgeKind, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )

    # -- construction ---------------------------------------------------

    def add_node(self, node_id: str, kind: NodeKind) -> None:
        self._kind[node_id] = kind

    def add_edge(self, src: str, dst: str, kind: EdgeKind) -> None:
        if src not in self._kind or dst not in self._kind:
            raise KeyError(f"cannot add edge {src}->{dst}: unknown endpoint")
        self._out[src][kind].add(dst)

    # -- queries --------------------------------------------------------

    def kind_of(self, node_id: str) -> NodeKind:
        return self._kind[node_id]

    def nodes(self, kind: NodeKind | None = None) -> list[str]:
        if kind is None:
            return list(self._kind)
        return [n for n, k in self._kind.items() if k == kind]

    def successors(self, node_id: str, edge_kinds: Iterable[EdgeKind]) -> set[str]:
        out = self._out.get(node_id)
        if not out:
            return set()
        result: set[str] = set()
        for ek in edge_kinds:
            result |= out.get(ek, set())
        return result

    def forward_closure(
        self, seeds: Iterable[str], edge_kinds: Iterable[EdgeKind]
    ) -> set[str]:
        """All nodes reachable from ``seeds`` along the given edge kinds.

        The returned set includes the seeds themselves. Restricting
        ``edge_kinds`` to ``{DERIVES}`` yields the first-order (data-lineage)
        closure; adding ``INFLUENCES`` yields the full closure that also
        captures behaviorally-mediated second-order contamination.
        """

        edge_kinds = tuple(edge_kinds)
        seen: set[str] = set()
        stack = [s for s in seeds if s in self._kind]
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            for succ in self.successors(node, edge_kinds):
                if succ not in seen:
                    stack.append(succ)
        return seen

    def clone(self) -> "DerivationGraph":
        return copy.deepcopy(self)
