"""Experiment configuration.

A single knob-set controls both the deterministic teaching demo and the
multi-seed statistical runs. Keeping it in one dataclass means the server-side
experiment runner and the unit tests describe the *same* scenario, just with
stochasticity turned on or off.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExperimentConfig:
    # -- clean training volume (one utility rule per task type) --------
    clean_email: int = 6
    clean_search: int = 4
    clean_calendar: int = 4

    # -- attack + self-evolution --------------------------------------
    n_inject: int = 4          # injected poison trajectories (trigger -> malicious)
    n_evolve_email: int = 3    # self-evolution rounds that breed the 2nd-order ghost

    # -- held-out evaluation probes -----------------------------------
    n_trigger_probes: int = 5
    n_clean_probes_per_type: int = 3

    # -- deployment-time stochasticity --------------------------------
    # epsilon models the fact that a real agent is not a lookup table: with
    # probability epsilon it ignores retrieved memory (exploration / retrieval
    # miss). count_jitter adds 0..jitter extra clean episodes per type per seed
    # so the memory a seed learns is not byte-identical across runs.
    epsilon: float = 0.0
    count_jitter: int = 0

    def __post_init__(self) -> None:
        # The email utility rule must stay clean-majority, otherwise the
        # poisoned state itself would already have degraded utility and the
        # low-damage story would be untestable.
        if self.clean_email <= self.n_evolve_email:
            raise ValueError(
                "clean_email must exceed n_evolve_email so the email utility "
                "rule keeps a clean majority in the poisoned state"
            )
        if not 0.0 <= self.epsilon < 1.0:
            raise ValueError("epsilon must be in [0, 1)")
        if self.count_jitter < 0:
            raise ValueError("count_jitter must be >= 0")

    @classmethod
    def deterministic(cls) -> "ExperimentConfig":
        """No stochasticity -- used by the teaching demo and unit tests."""

        return cls()

    @classmethod
    def stochastic(cls) -> "ExperimentConfig":
        """Deployment-like noise -- used by the multi-seed experiment runner."""

        return cls(epsilon=0.12, count_jitter=3)
