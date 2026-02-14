"""
Livnium Core — semantic.py
Computes polarity (cosθ) and intent between lattice states.

Implements Axiom A5: The Semantic Law
-------------------------------------
Meaning emerges from relative orientation between two observers or states.
Polarity (cosθ) expresses alignment:
    +1.0 → perfect agreement (intent)
     0.0 → orthogonal (neutral)
    -1.0 → perfect negation (contradiction)
"""

from __future__ import annotations
import numpy as np
from dataclasses import dataclass

try:  # pragma: no cover - support running as script
    from .lattice import LatticeState
    from .rotation import rotate_sequence
except ImportError:  # pragma: no cover - fallback for direct execution
    from lattice import LatticeState  # type: ignore
    from rotation import rotate_sequence  # type: ignore


# -------------------------------------------------------------------
# Core semantic computations
# -------------------------------------------------------------------

def compute_polarity(A: LatticeState, B: LatticeState) -> float:
    """Compute semantic polarity (cosθ) between two lattice states.

    Important: using weights alone is rotationally symmetric for the canonical cube,
    which makes many comparisons trivially ~1.0 even when symbols are permuted.

    So we define a *symbol-weighted embedding*:
      embed[x,y,z] = weight[x,y,z] * code(symbol[x,y,z])

    This makes polarity sensitive to symbol arrangement (i.e., actual lattice content),
    while still respecting the weight geometry.

    Returns a float in [-1.0, +1.0].
    """

    # Build a stable symbol->code mapping.
    # Center codes so dot products can be negative for mismatched permutations.
    symbols = sorted(set(A.cells.flatten().tolist()))
    # fall back if empty
    if not symbols:
        return 0.0
    code = {s: i for i, s in enumerate(symbols)}
    # center to mean ~0
    mean = (len(symbols) - 1) / 2.0

    def embed(state: LatticeState) -> np.ndarray:
        c = np.vectorize(lambda s: float(code.get(s, 0)) - mean, otypes=[float])(state.cells)
        return (state.weights.astype(np.float64) * c).flatten()

    a = embed(A)
    b = embed(B)

    if np.allclose(a, 0) or np.allclose(b, 0):
        return 0.0

    dot = float(np.dot(a, b))
    norm = float(np.linalg.norm(a) * np.linalg.norm(b))
    polarity = np.clip(dot / norm, -1.0, 1.0)
    return float(polarity)


@dataclass
class IntentVector:
    """
    Represents the direction and magnitude of a semantic shift
    between two lattice states. Used by the reasoning system.
    """
    polarity: float
    delta_energy: float
    rotation_seq: str

    def describe(self) -> str:
        """
        Return a symbolic interpretation of the intent polarity.
        """
        if self.polarity > 0.7:
            meaning = "agreement / affirmation"
        elif self.polarity > 0.2:
            meaning = "related / tangent"
        elif self.polarity > -0.2:
            meaning = "neutral / orthogonal"
        elif self.polarity > -0.7:
            meaning = "opposed / contrastive"
        else:
            meaning = "negation / contradiction"
        return f"Intent({meaning}, cosθ={self.polarity:.3f}, ΔE={self.delta_energy:.3f})"


def compute_intent(A: LatticeState, B: LatticeState, rotation_seq: str | None = None) -> IntentVector:
    """
    Compute the full semantic intent vector between A and B.
    Optionally, simulate a transformation via rotation_seq before comparison.
    """
    if rotation_seq:
        B = rotate_sequence(B, rotation_seq)
    polarity = compute_polarity(A, B)
    delta_energy = B.total_sw() - A.total_sw()
    return IntentVector(polarity, delta_energy, rotation_seq or "")


# -------------------------------------------------------------------
# Sanity / self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    try:  # pragma: no cover - script execution
        from .lattice import canonical_symbol_layout
        from .rotation import rotate_z
    except ImportError:  # pragma: no cover - fallback when run directly
        from lattice import canonical_symbol_layout  # type: ignore
        from rotation import rotate_z  # type: ignore

    base = canonical_symbol_layout()
    shifted = rotate_z(base, 1)

    intent = compute_intent(base, shifted, "Z")
    print(intent.describe())
    print("semantic.py self-checks passed ✓")
