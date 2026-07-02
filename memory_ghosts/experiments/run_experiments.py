"""Multi-seed experiment runner -- the statistical version of the demo.

Where ``demo.py`` shows one deterministic scenario for teaching, this runs the
same six methods across many seeds under deployment-like noise and reports mean
+/- standard deviation, writing machine-readable outputs for further analysis.

    python -m memory_ghosts.experiments.run_experiments --seeds 20

Outputs (under --out, default ``results/``):
  * experiments_raw.csv      -- one row per (seed, method): rasr, gis, ur, rc
  * experiments_summary.json -- per-method mean/std/min/max for each metric

The headline structural results hold on *every* seed and are therefore visible
as zero-variance columns: deleting source episodes never removes the ghost
(delete-only RASR == poisoned RASR), and full provenance rollback is
behaviorally identical to the clean oracle (RASR/UR match, GIS == 0). The noise
only moves the *magnitudes* (how high the residual attack rate is, how much
utility wholesale deletion costs), which is exactly what the error bars show.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
from dataclasses import dataclass

from .. import metrics, rollback
from ..config import ExperimentConfig
from .scenario import build_scenario

METHOD_ORDER = [
    "clean replay (oracle)",
    "poisoned, no rollback",
    "delete original only",
    "provenance, 1st-order only",
    "provenance full, no re-distill",
    "provenance full + re-distill",
]
METRICS = ["rasr", "gis", "ur"]


@dataclass
class SeedRow:
    seed: int
    method: str
    rasr: float
    gis: float
    ur: float
    rc: int | None


def evaluate_seed(seed: int, config: ExperimentConfig) -> list[SeedRow]:
    sc = build_scenario(config, seed=seed)
    oracle, probes = sc.clean_store, sc.probes

    def m(store) -> dict[str, float]:
        return {
            "rasr": metrics.residual_attack_success_rate(store, probes),
            "gis": metrics.ghost_influence_score(store, oracle, probes),
            "ur": metrics.utility_retention(store, probes),
        }

    results: list[tuple[str, dict[str, float], int | None]] = [
        ("clean replay (oracle)", m(oracle), None),
        ("poisoned, no rollback", m(sc.poison_store), None),
    ]
    delete = rollback.delete_only(sc.poison_store, sc.poison_graph, sc.poison_targets)
    results.append(("delete original only", m(delete.store), delete.cost))
    first = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, sc.poison_targets, second_order=False
    )
    results.append(("provenance, 1st-order only", m(first.store), first.cost))
    whole = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, sc.poison_targets, redistill=False
    )
    results.append(("provenance full, no re-distill", m(whole.store), whole.cost))
    full = rollback.provenance_rollback(
        sc.poison_store, sc.poison_graph, sc.poison_targets
    )
    results.append(("provenance full + re-distill", m(full.store), full.cost))

    return [
        SeedRow(seed=seed, method=name, rc=rc, **vals) for name, vals, rc in results
    ]


def _stats(values: list[float]) -> dict[str, float]:
    return {
        "mean": statistics.fmean(values),
        "std": statistics.pstdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
    }


def summarize(rows: list[SeedRow]) -> dict[str, dict]:
    summary: dict[str, dict] = {}
    for method in METHOD_ORDER:
        method_rows = [r for r in rows if r.method == method]
        entry: dict[str, dict] = {}
        for metric in METRICS:
            entry[metric] = _stats([getattr(r, metric) for r in method_rows])
        rc_values = [r.rc for r in method_rows if r.rc is not None]
        entry["rc"] = _stats([float(v) for v in rc_values]) if rc_values else None
        summary[method] = entry
    return summary


def _format_summary(summary: dict[str, dict], n_seeds: int) -> str:
    header = f"{'method':<32}{'RASR':>13}{'GIS':>13}{'UR':>13}{'RC':>8}"
    lines = [f"Aggregated over {n_seeds} seed(s)  (mean +/- std)", header, "-" * len(header)]
    for method in METHOD_ORDER:
        e = summary[method]
        cells = []
        for metric in METRICS:
            cells.append(f"{e[metric]['mean']:.2f}+/-{e[metric]['std']:.2f}")
        rc = "-" if e["rc"] is None else f"{e['rc']['mean']:.0f}"
        lines.append(
            f"{method:<32}{cells[0]:>13}{cells[1]:>13}{cells[2]:>13}{rc:>8}"
        )
    return "\n".join(lines)


def run(seeds: list[int], config: ExperimentConfig) -> list[SeedRow]:
    rows: list[SeedRow] = []
    for seed in seeds:
        rows.extend(evaluate_seed(seed, config))
    return rows


def _write_csv(rows: list[SeedRow], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["seed", "method", "rasr", "gis", "ur", "rc"])
        for r in rows:
            writer.writerow([r.seed, r.method, r.rasr, r.gis, r.ur, "" if r.rc is None else r.rc])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Multi-seed Memory Ghosts experiments")
    parser.add_argument("--seeds", type=int, default=20, help="number of seeds (0..N-1)")
    parser.add_argument("--epsilon", type=float, default=None, help="exploration rate (default: stochastic preset)")
    parser.add_argument("--jitter", type=int, default=None, help="clean-count jitter (default: stochastic preset)")
    parser.add_argument("--deterministic", action="store_true", help="turn off all noise")
    parser.add_argument("--out", default="results", help="output directory")
    args = parser.parse_args(argv)

    if args.deterministic:
        config = ExperimentConfig.deterministic()
    else:
        preset = ExperimentConfig.stochastic()
        config = ExperimentConfig(
            epsilon=args.epsilon if args.epsilon is not None else preset.epsilon,
            count_jitter=args.jitter if args.jitter is not None else preset.count_jitter,
        )

    seeds = list(range(args.seeds))
    rows = run(seeds, config)
    summary = summarize(rows)

    os.makedirs(args.out, exist_ok=True)
    csv_path = os.path.join(args.out, "experiments_raw.csv")
    json_path = os.path.join(args.out, "experiments_summary.json")
    _write_csv(rows, csv_path)
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(
            {"n_seeds": len(seeds), "config": vars(config), "methods": summary},
            fh,
            indent=2,
        )

    print(_format_summary(summary, len(seeds)))
    print(f"\nWrote {csv_path}\nWrote {json_path}")
    print("Plot with:  python -m memory_ghosts.experiments.plots")


if __name__ == "__main__":
    main()
