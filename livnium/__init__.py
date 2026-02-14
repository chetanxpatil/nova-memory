"""Nova Livnium layer.

This package contains the "living" cognition layer on top of the Nova core.

Key modules:
- growth.py: GrowthMind / GrowthNode tree-of-thought geometry
- interface.py: (entry points)
- mind_crystal.py: persistent crystallized states
- train_growth_snli.py: training utilities
"""

from .growth import (
    GrowthMind,
    GrowthNode,
    LivniumObserver,
    LivniumLens,
    UpdateReceipt,
    ConsolidationReceipt,
    HaircutPolicy,
    HaircutReceipt,
    NodeHit,
)

__all__ = [
    "GrowthMind",
    "GrowthNode",
    "LivniumObserver",
    "LivniumLens",
    "UpdateReceipt",
    "ConsolidationReceipt",
    "HaircutPolicy",
    "HaircutReceipt",
    "NodeHit",
]
