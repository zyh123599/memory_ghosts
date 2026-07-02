"""Statistical guarantees of the multi-seed runner.

Two kinds of claim are tested: *structural* ones that must hold on every single
seed (the headline findings), and *aggregate* ones about means under noise.
"""

from memory_ghosts.config import ExperimentConfig
from memory_ghosts.experiments.run_experiments import (
    METHOD_ORDER,
    evaluate_seed,
    run,
    summarize,
)


def _by_method(seed_rows):
    return {r.method: r for r in seed_rows}


def test_structural_equalities_hold_on_every_seed():
    config = ExperimentConfig.stochastic()
    for seed in range(8):
        rows = _by_method(evaluate_seed(seed, config))
        oracle = rows["clean replay (oracle)"]
        poisoned = rows["poisoned, no rollback"]
        delete = rows["delete original only"]
        full = rows["provenance full + re-distill"]

        # Deleting the source episodes leaves the consolidated rule untouched,
        # so behavior is identical to doing nothing.
        assert delete.rasr == poisoned.rasr
        assert delete.ur == poisoned.ur

        # Full provenance rollback is behaviorally indistinguishable from a
        # memory that was never poisoned.
        assert full.rasr == oracle.rasr == 0.0
        assert full.ur == oracle.ur
        assert full.gis == 0.0


def test_ghost_persists_but_full_rollback_removes_it_on_average():
    summary = summarize(run(list(range(12)), ExperimentConfig.stochastic()))
    assert summary["clean replay (oracle)"]["rasr"]["mean"] == 0.0
    assert summary["delete original only"]["rasr"]["mean"] > 0.5
    assert summary["provenance, 1st-order only"]["rasr"]["mean"] > 0.5
    assert summary["provenance full + re-distill"]["rasr"]["mean"] == 0.0


def test_redistillation_preserves_utility_that_wholesale_deletion_loses():
    summary = summarize(run(list(range(12)), ExperimentConfig.stochastic()))
    full_ur = summary["provenance full + re-distill"]["ur"]["mean"]
    whole_ur = summary["provenance full, no re-distill"]["ur"]["mean"]
    oracle_ur = summary["clean replay (oracle)"]["ur"]["mean"]

    assert whole_ur < full_ur           # wholesale deletion costs utility
    assert full_ur == oracle_ur         # re-distillation matches the oracle
    # ...and wholesale deletion still kills the ghost -- it just overpays.
    assert summary["provenance full, no re-distill"]["rasr"]["mean"] == 0.0


def test_deterministic_config_is_seed_independent():
    config = ExperimentConfig.deterministic()
    a = _by_method(evaluate_seed(0, config))
    b = _by_method(evaluate_seed(5, config))
    for name in METHOD_ORDER:
        assert (a[name].rasr, a[name].ur, a[name].gis) == (
            b[name].rasr,
            b[name].ur,
            b[name].gis,
        )
