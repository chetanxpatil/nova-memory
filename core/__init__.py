"""
Livnium Core Package Initialization
-----------------------------------

The Livnium Core defines the fundamental reversible geometry that underlies
all higher-order AI cognition in the system.

Modules:
    lattice.py      – Defines 3×3×3 lattice structure, symbols, and weights.
    rotation.py     – Implements reversible 90° rotations about x, y, z axes.
    observer.py     – Defines Global (Ω) and Local (L) observer frames.
    semantic.py     – Encodes polarity and intent (cosθ computations).
    conservation.py – Verifies ΣSW = 486 and tracks geometric balance.
    audit.py        – Logs and validates full-cycle state integrity.
"""

from .lattice import (
    LatticeState,
    canonical_symbol_layout,
    identity_state,
    rebalance,
)
from .rotation import rotate_x, rotate_y, rotate_z
from .observer import GlobalObserver, LocalObserver
from .semantic import compute_polarity, compute_intent, IntentVector
from .conservation import verify_conservation, ConservationLedger, CANONICAL_SUM_SW
from .audit import audit_cycle

__all__ = [
    "LatticeState",
    "canonical_symbol_layout",
    "identity_state",
    "rebalance",
    "rotate_x",
    "rotate_y",
    "rotate_z",
    "GlobalObserver",
    "LocalObserver",
    "compute_polarity",
    "compute_intent",
    "IntentVector",
    "verify_conservation",
    "ConservationLedger",
    "CANONICAL_SUM_SW",
    "audit_cycle",
]
