"""Memory Ghosts: provenance-aware rollback of poisoned consolidated memories
in self-evolving LLM agents.

This package is a self-contained, LLM-free simulation used to define and
measure the *memory ghost* phenomenon and to prototype a traceable, low-damage
rollback method. See ``memory_ghosts.experiments.demo`` for the entry point and
``docs/design.md`` for how the pieces fit together.
"""

__all__ = [
    "types",
    "graph",
    "store",
    "consolidation",
    "environment",
    "agent",
    "attacks",
    "rollback",
    "metrics",
]

__version__ = "0.1.0"
