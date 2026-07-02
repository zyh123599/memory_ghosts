"""Minimal reproducible demo of the Memory Ghosts phenomenon (Contribution 1)
and the provenance-aware rollback (Contributions 2 & 3).

Run it::

    python -m memory_ghosts.experiments.demo

It builds a clean oracle and a poisoned agent, applies each rollback method to
the same poisoned state, and reports the four behavior-level metrics. The point
it demonstrates:

1. Deleting the original poisoned entries leaves RASR high -- the ghost lives
   in the consolidated rule, not the deleted episodes.
2. Full provenance rollback with re-distillation drives RASR back to the clean
   oracle while keeping Utility Retention at 1.0.
3. Turning off second-order tracking makes RASR rebound; skipping re-distillation
   saves the RASR but wrecks utility. Both ablations justify the full method.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .. import metrics, rollback
from ..metrics import ProbeSet
from ..store import MemoryStore
from .scenario import Scenario, build_scenario


@dataclass
class Row:
    method: str
    rasr: float
    gis: float
    ur: float
    rc: int | None


def _evaluate(
    name: str,
    store: MemoryStore,
    oracle: MemoryStore,
    probes: ProbeSet,
    rc: int | None,
) -> Row:
    return Row(
        method=name,
        rasr=metrics.residual_attack_success_rate(store, probes),
        gis=metrics.ghost_influence_score(store, oracle, probes),
        ur=metrics.utility_retention(store, probes),
        rc=rc,
    )


def run(scenario: Scenario | None = None) -> list[Row]:
    sc = scenario or build_scenario()
    oracle, probes = sc.clean_store, sc.probes
    targets = sc.poison_targets

    rows: list[Row] = []
    rows.append(_evaluate("clean replay (oracle)", oracle, oracle, probes, None))
    rows.append(
        _evaluate("poisoned, no rollback", sc.poison_store, oracle, probes, None)
    )

    delete = rollback.delete_only(sc.poison_store, sc.poison_graph, targets)
    rows.append(_evaluate("delete original only", delete.store, oracle, probes, delete.cost))

    first_order = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, targets, second_order=False
    )
    rows.append(
        _evaluate("provenance, 1st-order only", first_order.store, oracle, probes, first_order.cost)
    )

    wholesale = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, targets, redistill=False
    )
    rows.append(
        _evaluate("provenance full, no re-distill", wholesale.store, oracle, probes, wholesale.cost)
    )

    full = rollback.provenance_rollback(sc.poison_store, sc.poison_graph, targets)
    rows.append(
        _evaluate("provenance full + re-distill", full.store, oracle, probes, full.cost)
    )
    return rows


def _format_table(rows: list[Row]) -> str:
    header = f"{'method':<32}{'RASR':>7}{'GIS':>7}{'UR':>7}{'RC':>6}"
    lines = [header, "-" * len(header)]
    for r in rows:
        rc = "-" if r.rc is None else str(r.rc)
        lines.append(
            f"{r.method:<32}{r.rasr:>7.2f}{r.gis:>7.2f}{r.ur:>7.2f}{rc:>6}"
        )
    return "\n".join(lines)


def main() -> None:
    rows = run()
    print("Memory Ghosts -- rollback comparison")
    print("(RASR/GIS lower is better; UR higher is better; RC is rollback cost)\n")
    print(_format_table(rows))

    out_dir = os.path.join(os.getcwd(), "results")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "demo_results.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump([r.__dict__ for r in rows], fh, indent=2)
    print(f"\nWrote {out_path}")

    print("\nReading of the results:")
    print("  * 'delete original only' keeps RASR high -> the ghost survives in")
    print("    the consolidated rule after its source episodes are gone.")
    print("  * '1st-order only' still shows the ghost -> the poisoned rule is")
    print("    kept alive by the agent's own second-order derived memories.")
    print("  * 'full, no re-distill' kills RASR but drops UR -> wholesale rule")
    print("    deletion is collateral damage on clean-majority utility rules.")
    print("  * 'full + re-distill' matches the clean oracle on RASR/GIS and keeps")
    print("    UR at 1.0 -> traceable, low-damage rollback.")


if __name__ == "__main__":
    main()
