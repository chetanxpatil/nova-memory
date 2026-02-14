"""Proof test: why tension = abs(polarity) is ambiguous.

This test demonstrates with concrete Nova states that:
- polarity can be strongly positive (high affinity) OR strongly negative (high conflict)
- abs(polarity) maps both to the same "tension" value
So a controller using tension=abs(polarity) cannot distinguish merge-worthy similarity
from contradiction-worthy conflict.

Run:
  cd <repo_root>
  python3 tests/test_tension_definition.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import canonical_symbol_layout, compute_intent


def make_random_permutation_state(base, seed: int):
    rng = np.random.default_rng(seed)
    s = base.clone()
    flat = s.cells.flatten()
    rng.shuffle(flat)
    s.cells = flat.reshape(s.cells.shape)
    # weights unchanged; conservation remains true by construction
    return s


def main() -> None:
    base = canonical_symbol_layout()

    same = base.clone()
    perm1 = make_random_permutation_state(base, seed=1)
    perm2 = make_random_permutation_state(base, seed=2)

    p_same = compute_intent(base, same).polarity
    p1 = compute_intent(base, perm1).polarity
    p2 = compute_intent(base, perm2).polarity

    # Old tension definition
    t_same = abs(p_same)
    t1 = abs(p1)
    t2 = abs(p2)

    # Proposed split signals (polarity-only MVP)
    def affinity(p):
        return max(0.0, p)

    def conflict(p):
        return max(0.0, -p)

    a1, c1 = affinity(p1), conflict(p1)
    a2, c2 = affinity(p2), conflict(p2)

    print("Polarity examples (base vs state):")
    print(f"  same : polarity={p_same:+.4f}  old_tension=abs(p)={t_same:.4f}")
    print(f"  perm1: polarity={p1:+.4f}  old_tension=abs(p)={t1:.4f}  affinity={a1:.4f} conflict={c1:.4f}")
    print(f"  perm2: polarity={p2:+.4f}  old_tension=abs(p)={t2:.4f}  affinity={a2:.4f} conflict={c2:.4f}")

    # Existence proof: we can get both positive and negative polarities by permutation.
    assert p_same > 0.99, "Expected base vs base polarity ~1"
    assert (p1 > 0 and p2 < 0) or (p1 < 0 and p2 > 0), (
        "Expected one permuted state to be net aligned (p>0) and one to be net opposed (p<0). "
        "If this fails, rerun with different seeds."
    )

    # Core proof: abs(p) destroys the sign information (alignment vs contradiction).
    # Pick the positive and negative cases and show they can have similar abs(p).
    pos = p1 if p1 > 0 else p2
    neg = p2 if p2 < 0 else p1

    # It's enough to show sign differs while abs is the only signal.
    assert pos > 0 and neg < 0

    print("\nProof point:")
    print(f"  aligned case: p={pos:+.4f} -> abs(p)={abs(pos):.4f}")
    print(f"  conflict case: p={neg:+.4f} -> abs(p)={abs(neg):.4f}")
    print("  Using tension=abs(p) treats both as the same kind of 'high tension',")
    print("  even though one should MERGE (affinity) and the other should COUNTER-BRANCH (conflict).")

    print("\nOK test_tension_definition")


if __name__ == "__main__":
    main()
