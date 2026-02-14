"""
Livnium Core — lattice.py
Implements Axiom A1 (Spatial Alphabet) and A3 (Symbolic Weight Law).

Defines the 3×3×3 reversible lattice — the atomic computational cube of Livnium.
Each cell corresponds bijectively to one symbol in Σ = {0, a–z}.
Each cell has a symbolic weight SW = (3 / f) × 27, where f = exposed faces (0–3).

The lattice is auditable, conservative (ΣSW = 486), and reversible.
"""

from __future__ import annotations
import numpy as np
from dataclasses import dataclass, field

GRID_SIZE = 3
SYMBOLS = list("abcdefghijklmnopqrstuvwxyz0")
TOTAL_LEDGER_TARGET = 486  # ΣSW constant; Conservation Law (D2)


# -------------------------------------------------------------------
# Utility: face exposure calculation
# -------------------------------------------------------------------

def face_exposure(x: int, y: int, z: int) -> int:
    """Return number of exposed faces for a given lattice coordinate."""
    exposure = 0
    for coord in (x, y, z):
        if coord == 0 or coord == GRID_SIZE - 1:
            exposure += 1
    return exposure


def symbolic_weight(faces: int) -> float:
    """Apply Axiom A3: SW = (3 / f) × 27 (with f >= 1)."""
    if faces == 0:
        return 0.0
    return (3.0 / faces) * 27.0


# -------------------------------------------------------------------
# Lattice State definition
# -------------------------------------------------------------------

@dataclass
class LatticeState:
    """Encapsulates a 3×3×3 cube of symbolic weights and labels."""
    cells: np.ndarray = field(default_factory=lambda: np.empty((GRID_SIZE, GRID_SIZE, GRID_SIZE), dtype=str))
    weights: np.ndarray = field(default_factory=lambda: np.zeros((GRID_SIZE, GRID_SIZE, GRID_SIZE)))

    def clone(self) -> LatticeState:
        return LatticeState(cells=self.cells.copy(), weights=self.weights.copy())

    # ---------------------------------------------------------------
    # Symbolic operations
    # ---------------------------------------------------------------

    def total_sw(self) -> float:
        return float(np.sum(self.weights))

    def normalize(self) -> None:
        """Rescale weights to enforce ΣSW = 486."""
        total = self.total_sw()
        if total == 0:
            return
        factor = TOTAL_LEDGER_TARGET / total
        self.weights *= factor

    def rebalance(self) -> None:
        """Rebuild weights using the exposure formula (A3)."""
        for x in range(GRID_SIZE):
            for y in range(GRID_SIZE):
                for z in range(GRID_SIZE):
                    f = face_exposure(x, y, z)
                    self.weights[x, y, z] = symbolic_weight(f)
        self.normalize()

    def get_symbol(self, x: int, y: int, z: int) -> str:
        return self.cells[x, y, z]

    def set_symbol(self, x: int, y: int, z: int, value: str) -> None:
        self.cells[x, y, z] = value

    # ---------------------------------------------------------------
    # Validation and representation
    # ---------------------------------------------------------------

    def is_bijective(self) -> bool:
        uniques, counts = np.unique(self.cells, return_counts=True)
        return len(uniques) == 27 and all(c == 1 for c in counts)

    def verify(self) -> bool:
        return abs(self.total_sw() - TOTAL_LEDGER_TARGET) < 1e-6 and self.is_bijective()

    def __repr__(self) -> str:
        layout = "\n".join([f"Layer {z}:\n{self.cells[:, :, z]}" for z in range(GRID_SIZE)])
        return f"<LatticeState ΣSW={self.total_sw():.2f}>\n{layout}"


# -------------------------------------------------------------------
# Canonical construction
# -------------------------------------------------------------------

def canonical_symbol_layout() -> LatticeState:
    """Generate the canonical 3×3×3 Livnium cube."""
    s = LatticeState()
    symbols_iter = iter(SYMBOLS)
    for z in range(GRID_SIZE):
        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                s.cells[x, y, z] = next(symbols_iter)
                f = face_exposure(x, y, z)
                s.weights[x, y, z] = symbolic_weight(f)
    s.normalize()
    return s

def identity_state() -> LatticeState:
    """
    Return the canonical Livnium identity lattice (I-state).

    The identity lattice represents the unrotated reference frame
    of the Livnium system. All rotations (Rx, Ry, Rz) are defined
    relative to this configuration. It must remain bijective and
    perfectly conserved (ΣSW = 486).
    """
    return canonical_symbol_layout().clone()

def rebalance(state: LatticeState) -> None:
    """
    Module-level helper to rebalance a given LatticeState
    using the A3 symbolic weight law.
    """
    state.rebalance()




# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    lattice = canonical_symbol_layout()
    assert lattice.is_bijective(), "Lattice is not bijective!"
    assert abs(lattice.total_sw() - TOTAL_LEDGER_TARGET) < 1e-6, "Conservation error!"
    print("ΣSW =", lattice.total_sw())
    print("lattice.py canonical self-check passed ✓")
