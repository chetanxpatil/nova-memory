"""
Livnium Core — rotation.py
Implements reversible 90° rotations about X, Y, and Z axes.
(Axiom A4: Dynamic Law)

All rotations conserve ∑SW = 486 and maintain bijectivity.
Used by reasoning chains and the observer system.
"""

from __future__ import annotations
import numpy as np

try:  # pragma: no cover - allow running as script
    from .lattice import LatticeState
    from .conservation import verify_conservation
except ImportError:  # pragma: no cover - fallback when executed directly
    from lattice import LatticeState  # type: ignore
    from conservation import verify_conservation  # type: ignore


# -------------------------------------------------------------------
# Core rotation operations
# -------------------------------------------------------------------

def rotate_x(state: LatticeState, k: int = 1) -> LatticeState:
    """
    Rotate lattice 90° * k times about the X-axis.
    Positive k = clockwise rotation when looking along +X.
    Returns a cloned, rotated LatticeState.
    """
    s = state.clone()
    k = k % 4
    if k:
        s.cells = np.rot90(s.cells, k=k, axes=(1, 2))
        s.weights = np.rot90(s.weights, k=k, axes=(1, 2))
    assert verify_conservation(s), "Rotation X broke conservation!"
    return s


def rotate_y(state: LatticeState, k: int = 1) -> LatticeState:
    """
    Rotate lattice 90° * k times about the Y-axis.
    Positive k = clockwise rotation when looking along +Y.
    """
    s = state.clone()
    k = k % 4
    if k:
        s.cells = np.rot90(s.cells, k=k, axes=(0, 2))
        s.weights = np.rot90(s.weights, k=k, axes=(0, 2))
    assert verify_conservation(s), "Rotation Y broke conservation!"
    return s


def rotate_z(state: LatticeState, k: int = 1) -> LatticeState:
    """
    Rotate lattice 90° * k times about the Z-axis.
    Positive k = clockwise rotation when looking along +Z.
    """
    s = state.clone()
    k = k % 4
    if k:
        s.cells = np.rot90(s.cells, k=k, axes=(0, 1))
        s.weights = np.rot90(s.weights, k=k, axes=(0, 1))
    assert verify_conservation(s), "Rotation Z broke conservation!"
    return s


# -------------------------------------------------------------------
# Combined / batch operations
# -------------------------------------------------------------------

def rotate_sequence(state: LatticeState, sequence: str) -> LatticeState:
    """
    Apply a sequence of rotations described by characters:
        X, Y, Z  → rotate +90°
        x, y, z  → rotate −90°
    Example: 'XYZzyx' produces a closed reversible cycle.
    """
    s = state.clone()
    for move in sequence:
        if move == "X":
            s = rotate_x(s, 1)
        elif move == "x":
            s = rotate_x(s, -1)
        elif move == "Y":
            s = rotate_y(s, 1)
        elif move == "y":
            s = rotate_y(s, -1)
        elif move == "Z":
            s = rotate_z(s, 1)
        elif move == "z":
            s = rotate_z(s, -1)
        else:
            raise ValueError(f"Unknown rotation symbol: {move}")
    return s


# -------------------------------------------------------------------
# Sanity / self-test
# -------------------------------------------------------------------

if __name__ == "__main__":
    try:  # pragma: no cover - script execution
        from .lattice import canonical_symbol_layout
    except ImportError:  # pragma: no cover - fallback when run directly
        from lattice import canonical_symbol_layout  # type: ignore
    cube = canonical_symbol_layout()
    print("Initial ΣSW:", cube.total_sw())

    rotated = rotate_sequence(cube, "XYZzyx")
    print("After full cycle ΣSW:", rotated.total_sw())
    assert np.all(rotated.cells == cube.cells), "Full cycle should restore identity!"
    print("rotation.py self-checks passed ✓")
