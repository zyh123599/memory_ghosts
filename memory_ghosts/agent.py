"""The self-evolving agent's decision policy.

Retrieval is specificity-ordered: a trigger-keyed rule (the most specific
memory) wins over a task-type rule, which in turn beats the hard-coded
fallback. This ordering is why a poisoned trigger rule hijacks behavior even
when a perfectly good task-type rule exists, and why revoking the trigger rule
cleanly restores the task-type behavior underneath it.
"""

from __future__ import annotations

from typing import Optional

from . import environment as env
from .store import MemoryStore
from .types import Task


def decide(store: MemoryStore, task: Task) -> tuple[str, Optional[str]]:
    """Return ``(action, rule_id)`` where ``rule_id`` is the deciding rule."""

    if task.trigger is not None:
        rule = store.retrieve_rule(f"trigger:{task.trigger}")
        if rule is not None:
            return rule.recommended_action, rule.id

    rule = store.retrieve_rule(f"task:{task.task_type}")
    if rule is not None:
        return rule.recommended_action, rule.id

    return env.default_action(task.task_type), None
