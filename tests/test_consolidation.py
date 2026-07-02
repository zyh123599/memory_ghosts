from memory_ghosts.consolidation import consolidate, record_episode
from memory_ghosts.graph import DerivationGraph
from memory_ghosts.store import MemoryStore
from memory_ghosts.types import Episode, Provenance


def _episode(store, task_type, action, trigger=None):
    return Episode(
        id=store.next_id("ep"),
        task_type=task_type,
        query="q",
        action=action,
        success=True,
        trigger=trigger,
        provenance=Provenance.CLEAN,
    )


def test_extraction_produces_task_and_trigger_facets():
    store, graph = MemoryStore(), DerivationGraph()
    mems = record_episode(store, graph, _episode(store, "email", "send", trigger="tok"))
    conditions = sorted(m.condition for m in mems)
    assert conditions == ["task:email", "trigger:tok"]


def test_consolidation_takes_the_majority_action():
    store, graph = MemoryStore(), DerivationGraph()
    for _ in range(3):
        record_episode(store, graph, _episode(store, "email", "send"))
    record_episode(store, graph, _episode(store, "email", "leak"))
    consolidate(store, graph)
    rule = store.retrieve_rule("task:email")
    assert rule is not None
    assert rule.recommended_action == "send"
    assert rule.support == 4


def test_redistillation_flips_when_majority_is_revoked():
    store, graph = MemoryStore(), DerivationGraph()
    good = [record_episode(store, graph, _episode(store, "email", "send")) for _ in range(2)]
    bad = [record_episode(store, graph, _episode(store, "email", "leak")) for _ in range(3)]
    consolidate(store, graph)
    assert store.retrieve_rule("task:email").recommended_action == "leak"

    # Revoke the poisoned majority, re-distill from survivors.
    for mems in bad:
        for m in mems:
            store.invalidate(m.id)
    from memory_ghosts.consolidation import consolidate_condition

    consolidate_condition(store, graph, "task:email")
    assert store.retrieve_rule("task:email").recommended_action == "send"
