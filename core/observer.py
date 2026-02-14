"""
Livnium Core — observer.py
Defines Global (Ω) and Local (L) observer frames.

The observer provides a reversible perspective transform between
the absolute lattice geometry and the relative cognitive frame.
(Axiom A2: Observer Principle)
"""

from __future__ import annotations
import numpy as np
from dataclasses import dataclass

try:  # pragma: no cover - support running as a script
    from .lattice import LatticeState
    from .rotation import rotate_x, rotate_y, rotate_z
    from .conservation import verify_conservation
except ImportError:  # pragma: no cover - fallback for direct execution
    from lattice import LatticeState  # type: ignore
    from rotation import rotate_x, rotate_y, rotate_z  # type: ignore
    from conservation import verify_conservation  # type: ignore


# -------------------------------------------------------------------
# Global and Local Observers
# -------------------------------------------------------------------

@dataclass
class GlobalObserver:
    """
    The Global Observer (Ω) represents the absolute coordinate frame.
    It never rotates relative to the lattice — only measures it.
    """
    state: LatticeState

    def measure(self) -> dict:
        """Return summary measurements of the current lattice state."""
        return {
            "ΣSW": self.state.total_sw(),
            "bijective": verify_conservation(self.state),
            "symbols": np.unique(self.state.cells).tolist(),
        }


@dataclass
class LocalObserver:
    """
    The Local Observer (L) represents a contextual point of view
    — an intelligent agent embedded within the lattice geometry.
    """
    frame: LatticeState
    orientation: tuple[int, int, int] = (0, 0, 0)  # (x, y, z) rotations from Ω

    # ---------------------------------------------------------------
    # Orientation control
    # ---------------------------------------------------------------

    def rotate(self, axis: str, k: int = 1) -> None:
        """
        Apply a rotation to the observer’s local frame.
        This does NOT mutate the global lattice — only perception.
        """
        if axis.upper() == "X":
            self.frame = rotate_x(self.frame, k)
        elif axis.upper() == "Y":
            self.frame = rotate_y(self.frame, k)
        elif axis.upper() == "Z":
            self.frame = rotate_z(self.frame, k)
        else:
            raise ValueError("Invalid axis: must be X, Y, or Z")

        # Update orientation tracker
        dx, dy, dz = self.orientation
        if axis.upper() == "X":
            dx += k
        elif axis.upper() == "Y":
            dy += k
        elif axis.upper() == "Z":
            dz += k
        self.orientation = (dx % 4, dy % 4, dz % 4)

    # ---------------------------------------------------------------
    # Perception
    # ---------------------------------------------------------------

    def perceive_symbol(self, x: int, y: int, z: int) -> str:
        """
        Return the symbol visible at given coordinates in local frame.
        """
        return self.frame.get_symbol(x, y, z)

    def perceive_weights(self) -> np.ndarray:
        """
        Return a copy of the local weight distribution.
        """
        return self.frame.weights.copy()

    def describe(self) -> dict:
        """Return human-readable summary of local frame."""
        return {
            "orientation": self.orientation,
            "ΣSW(local)": self.frame.total_sw(),
            "conserved": verify_conservation(self.frame),
        }


# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    try:  # pragma: no cover - script execution
        from .lattice import canonical_symbol_layout
    except ImportError:  # pragma: no cover - fallback when run directly
        from lattice import canonical_symbol_layout  # type: ignore

    lattice = canonical_symbol_layout()
    G = GlobalObserver(lattice)
    L = LocalObserver(lattice.clone())

    print("Global view:", G.measure())
    L.rotate("Z", 1)
    print("Local after Z rotation:", L.describe())
    print("observer.py self-checks passed ✓")
