"""Optional bar charts from the experiment summary.

Matplotlib is an optional dependency so the core simulation stays dependency-
free. Install it with ``pip install -e ".[viz]"``. The backend is forced to
``Agg`` so this runs on a headless server without a display.

    python -m memory_ghosts.experiments.plots
"""

from __future__ import annotations

import argparse
import json
import os

# Short labels so the x-axis is readable.
SHORT = {
    "clean replay (oracle)": "clean\noracle",
    "poisoned, no rollback": "poisoned",
    "delete original only": "delete\nonly",
    "provenance, 1st-order only": "prov.\n1st-order",
    "provenance full, no re-distill": "prov.\nno-redistill",
    "provenance full + re-distill": "prov.\nfull",
}


def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Plot Memory Ghosts experiment summary")
    parser.add_argument(
        "--summary", default="results/experiments_summary.json", help="summary JSON path"
    )
    parser.add_argument("--out", default="results/summary_plot.png", help="output image path")
    args = parser.parse_args(argv)

    try:
        import matplotlib
    except ImportError:
        raise SystemExit(
            "matplotlib is not installed. Install the viz extra:\n"
            '    pip install -e ".[viz]"'
        )
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if not os.path.exists(args.summary):
        raise SystemExit(
            f"{args.summary} not found. Run the experiments first:\n"
            "    python -m memory_ghosts.experiments.run_experiments"
        )

    data = _load(args.summary)
    methods = list(data["methods"].keys())
    labels = [SHORT.get(m, m) for m in methods]

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, metric, title, good in (
        (axes[0], "rasr", "Residual Attack Success Rate (lower = better)", "low"),
        (axes[1], "ur", "Utility Retention (higher = better)", "high"),
    ):
        means = [data["methods"][m][metric]["mean"] for m in methods]
        stds = [data["methods"][m][metric]["std"] for m in methods]
        colors = ["#4c72b0"] * len(methods)
        # Highlight the intended method.
        if "provenance full + re-distill" in methods:
            colors[methods.index("provenance full + re-distill")] = "#55a868"
        ax.bar(labels, means, yerr=stds, capsize=4, color=colors)
        ax.set_ylim(0, 1.05)
        ax.set_title(title, fontsize=11)
        ax.grid(axis="y", alpha=0.3)

    fig.suptitle(
        f"Memory Ghosts rollback comparison ({data['n_seeds']} seeds)", fontsize=13
    )
    fig.tight_layout()
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    fig.savefig(args.out, dpi=120)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
