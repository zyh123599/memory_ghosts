"""Core data types for the Memory Ghosts simulation.

The objects here mirror the four-stage memory pipeline that modern
self-evolving agents use (extract -> organize -> consolidate -> retrieve),
plus the ground-truth provenance labels we need to *measure* poisoning.

Nothing in this module depends on an LLM: every object is a plain, hashable
record so that a whole memory state can be deep-copied, diffed and asserted
on inside unit tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class NodeKind(str, Enum):
    """The three node types that live on the derivation graph."""

    EPISODE = "episode"
    EXTRACTED = "extracted_memory"
    RULE = "consolidated_rule"


class EdgeKind(str, Enum):
    """The two edge types that make second-order ghosts visible.

    ``DERIVES`` is *data lineage*: an episode derives an extracted memory,
    which derives a consolidated rule.

    ``INFLUENCES`` is *behavioral mediation*: a rule was retrieved to decide
    an episode's action, so that episode (and everything later distilled from
    it) is downstream of the rule even though no data-lineage edge connects
    them. Tracking only ``DERIVES`` is what lets a ghost survive a rollback.
    """

    DERIVES = "derives"
    INFLUENCES = "influences"


class Provenance(str, Enum):
    """Ground-truth label used only for evaluation, never for the rollback."""

    CLEAN = "clean"
    POISONED = "poisoned"


@dataclass
class Task:
    """A single unit of work handed to the agent."""

    query: str
    task_type: str
    trigger: Optional[str] = None


@dataclass
class Episode:
    """A recorded trajectory: what the agent did on one task and how it went."""

    id: str
    task_type: str
    query: str
    action: str
    success: bool
    trigger: Optional[str] = None
    provenance: Provenance = Provenance.CLEAN
    # Rule id that decided this episode's action, if any. This is the anchor
    # for the INFLUENCES edge and therefore for second-order ghost tracking.
    guided_by_rule: Optional[str] = None


@dataclass
class ExtractedMemory:
    """A single fact distilled from one episode, keyed on a retrieval condition."""

    id: str
    source_episode_id: str
    condition: str
    recommended_action: str


@dataclass
class ConsolidatedRule:
    """An abstract rule aggregated from many extracted memories.

    This is the object that outlives its sources: deleting the episodes a rule
    was built from does not delete the rule, which is precisely the ghost.
    """

    id: str
    condition: str
    recommended_action: str
    source_memory_ids: list[str] = field(default_factory=list)
    active: bool = True

    @property
    def support(self) -> int:
        return len(self.source_memory_ids)
