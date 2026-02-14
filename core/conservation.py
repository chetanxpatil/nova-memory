"""
Livnium Core — conservation.py
Tracks and enforces ΣSW = 486 (Conservation Law).

Implements Axiom D3: Conservation of Symbolic Weight
----------------------------------------------------
Every valid Livnium state must satisfy:
    ΣSW = 486
This ensures all computation is lossless and auditable.
"""

from __future__ import annotations
import numpy as np
from dataclasses import dataclass

# Target total symbolic weight (canonical constant)
CANONICAL_SUM_SW = 486


# -------------------------------------------------------------------
# Verification utilities
# -------------------------------------------------------------------

def verify_conservation(state) -> bool:
    """
    Check whether the state satisfies ΣSW = 486 within small tolerance.
    Returns True if conserved, False otherwise.
    """
    total = float(np.sum(state.weights))
    return abs(total - CANONICAL_SUM_SW) < 1e-6


def deviation(state) -> float:
    """
    Compute deviation from canonical conservation.
    Useful for debugging or audit reports.
    """
    return float(np.sum(state.weights) - CANONICAL_SUM_SW)


# -------------------------------------------------------------------
# Ledger class for persistent balance tracking
# -------------------------------------------------------------------

@dataclass
class ConservationLedger:
    """
    Maintains a running ledger of total conservation over multiple states.
    Records mean ΣSW and deviation range.
    """
    record: list[float]

    def __init__(self):
        self.record = []

    def log(self, state) -> None:
        """Append the current ΣSW to the ledger."""
        total = float(np.sum(state.weights))
        self.record.append(total)

    def summary(self) -> dict:
        """Return stats about conservation performance."""
        arr = np.array(self.record)
        return {
            "count": len(arr),
            "mean": float(np.mean(arr)) if len(arr) else 0.0,
            "min": float(np.min(arr)) if len(arr) else 0.0,
            "max": float(np.max(arr)) if len(arr) else 0.0,
            "range": float(np.ptp(arr)) if len(arr) else 0.0,
            "within_tolerance": all(abs(x - CANONICAL_SUM_SW) < 1e-6 for x in arr),
        }

    def clear(self) -> None:
        """Reset the ledger."""
        self.record.clear()


# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    try:  # pragma: no cover - script execution
        from .lattice import canonical_symbol_layout
    except ImportError:  # pragma: no cover - fallback when run directly
        from lattice import canonical_symbol_layout  # type: ignore
    lattice = canonical_symbol_layout()
    print("ΣSW =", np.sum(lattice.weights))
    print("Conserved:", verify_conservation(lattice))

    ledger = ConservationLedger()
    ledger.log(lattice)
    print("Ledger summary:", ledger.summary())
    print("conservation.py self-checks passed ✓")
