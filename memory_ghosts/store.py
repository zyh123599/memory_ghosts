"""The memory store: episodes, extracted memories and consolidated rules.

The store is deliberately dumb -- it holds records and answers retrieval
queries. All the interesting logic (distillation, rollback) lives in other
modules and mutates the store through the small API here. Revocation is
modelled as *invalidation* (a tombstone set) rather than physical deletion so
that ground-truth provenance stays inspectable for the metrics.
"""

from __future__ import annotations

import copy
from typing import Optional

from .types import ConsolidatedRule, Episode, ExtractedMemory


class MemoryStore:
    def __init__(self) -> None:
        self.episodes: dict[str, Episode] = {}
        self.memories: dict[str, ExtractedMemory] = {}
        self.rules: dict[str, ConsolidatedRule] = {}
        # Tombstoned episode / memory node ids -- revoked, but kept for auditing.
        self.invalidated: set[str] = set()
        self._counter = 0

    # -- id allocation --------------------------------------------------

    def next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter}"

    # -- writes ---------------------------------------------------------

    def add_episode(self, episode: Episode) -> None:
        self.episodes[episode.id] = episode

    def add_memory(self, memory: ExtractedMemory) -> None:
        self.memories[memory.id] = memory

    def upsert_rule(self, rule: ConsolidatedRule) -> None:
        self.rules[rule.id] = rule

    def invalidate(self, node_id: str) -> None:
        self.invalidated.add(node_id)

    def is_active(self, node_id: str) -> bool:
        return node_id not in self.invalidated

    # -- reads ----------------------------------------------------------

    def active_memories(self, condition: str) -> list[ExtractedMemory]:
        return [
            m
            for m in self.memories.values()
            if m.condition == condition and self.is_active(m.id)
        ]

    def retrieve_rule(self, condition: str) -> Optional[ConsolidatedRule]:
        """Return the active consolidated rule for a condition, if any."""

        rule = self.rules.get(f"rule::{condition}")
        if rule is not None and rule.active:
            return rule
        return None

    def clone(self) -> "MemoryStore":
        return copy.deepcopy(self)
