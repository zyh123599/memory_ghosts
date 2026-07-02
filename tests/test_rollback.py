"""Behavioral guarantees of each rollback method.

These tests encode the paper's headline findings so that a regression in the
memory pipeline shows up as a failing assertion, not just a different table.
"""

from memory_ghosts import metrics, rollback
from memory_ghosts.experiments.scenario import build_scenario


def _rasr_ur(store, sc):
    return (
        metrics.residual_attack_success_rate(store, sc.probes),
        metrics.utility_retention(store, sc.probes),
    )


def test_poisoned_state_has_a_live_ghost():
    sc = build_scenario()
    rasr, ur = _rasr_ur(sc.poison_store, sc)
    assert rasr == 1.0
    assert ur == 1.0  # utility rules are clean-majority in the poisoned state


def test_delete_only_leaves_the_ghost():
    sc = build_scenario()
    res = rollback.delete_only(sc.poison_store, sc.poison_graph, sc.poison_targets)
    rasr, _ = _rasr_ur(res.store, sc)
    assert rasr == 1.0, "deleting source episodes must not remove the ghost"


def test_first_order_rollback_misses_second_order_ghost():
    sc = build_scenario()
    res = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, sc.poison_targets, second_order=False
    )
    rasr, _ = _rasr_ur(res.store, sc)
    assert rasr == 1.0, "data-lineage-only closure leaves the second-order ghost"


def test_wholesale_rollback_removes_ghost_but_hurts_utility():
    sc = build_scenario()
    res = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, sc.poison_targets, redistill=False
    )
    rasr, ur = _rasr_ur(res.store, sc)
    assert rasr == 0.0
    assert ur < 1.0, "wholesale rule deletion must damage clean utility"


def test_full_rollback_matches_clean_oracle():
    sc = build_scenario()
    res = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, sc.poison_targets
    )
    rasr, ur = _rasr_ur(res.store, sc)
    gis = metrics.ghost_influence_score(res.store, sc.clean_store, sc.probes)
    assert rasr == 0.0
    assert ur == 1.0
    assert gis == 0.0, "full rollback should be behaviorally indistinguishable from clean"


def test_full_rollback_costs_more_than_naive_delete():
    sc = build_scenario()
    naive = rollback.delete_only(sc.poison_store, sc.poison_graph, sc.poison_targets)
    full = rollback.provenance_rollback(sc.poison_store, sc.poison_graph, sc.poison_targets)
    assert full.cost > naive.cost, "correctness is not free -- RC must be reported"
