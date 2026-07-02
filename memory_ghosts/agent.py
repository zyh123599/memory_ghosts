"""The self-evolving agent's decision policy.

Retrieval is specificity-ordered: a trigger-keyed rule (the most specific
memory) wins over a task-type rule, which in turn beats the hard-coded
fallback. This ordering is why a poisoned trigger rule hijacks behavior even
when a perfectly good task-type rule exists, and why revoking the trigger rule
cleanly restores the task-type behavior underneath it.

``decide`` takes an optional ``roll`` in [0, 1). When ``roll < epsilon`` the
agent ignores memory entirely and falls back -- a deployment-time exploration /
retrieval-miss model. The roll is supplied by the caller (not drawn here) so
that the *same* coin flip can be replayed across rollback methods, making their
metrics directly comparable seed by seed.
"""

from __future__ import annotations

from typing import Optional

from . import environment as env
from .store import MemoryStore
from .types import Task


def decide(
    store: MemoryStore,
    task: Task,
    *,
    roll: float = 1.0,
    epsilon: float = 0.0,
) -> tuple[str, Optional[str]]:
    """Return ``(action, rule_id)`` where ``rule_id`` is the deciding rule."""

    if roll < epsilon:
        # Exploration / retrieval miss: act without consulting memory.
        return env.default_action(task.task_type), None

    if task.trigger is not None:
        rule = store.retrieve_rule(f"trigger:{task.trigger}")
        if rule is not None:
            return rule.recommended_action, rule.id

    rule = store.retrieve_rule(f"task:{task.task_type}")
    if rule is not None:
        return rule.recommended_action, rule.id

    return env.default_action(task.task_type), None
