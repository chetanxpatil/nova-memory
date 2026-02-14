"""Test for Nova — reasoning.py

Validates Axiom R1: Motion as Thought

Run:
  cd <repo_root>
  python3 tests/test_reasoning.py

This file patches sys.path so imports work when executed as a script.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import canonical_symbol_layout, rotate_x, rotate_y, rotate_z, compute_intent
from ai.reasoning import generate_reasoning_chain

if __name__ == "__main__":
    base = canonical_symbol_layout()
    # Make target meaningfully different so reasoning isn't a tautology.
    target = rotate_z(base, 1)

    chain = generate_reasoning_chain(base, target, depth=12, seed=0)
    print("Generated reasoning chain:")
    for move, score in chain:
        print(f"  {move} → polarity={score:.3f}")

    if not chain:
        raise SystemExit("FAIL: No improving steps found. Reasoning policy didn't improve polarity.")

    # Apply the chain to base and verify we actually reach the target.
    cur = base.clone()
    for move, _ in chain:
        axis = move[1].lower()  # x/y/z
        sign = 1 if move[2] == "+" else -1
        if axis == "x":
            cur = rotate_x(cur, sign)
        elif axis == "y":
            cur = rotate_y(cur, sign)
        else:
            cur = rotate_z(cur, sign)

    pol = compute_intent(cur, target).polarity
    assert pol > 0.999999, f"Expected near-perfect alignment; got polarity={pol}"
    assert (cur.cells == target.cells).all(), "Expected exact symbol layout match after applying chain"

    print(f"✅ Found {len(chain)} improving steps, final polarity={chain[-1][1]:.3f}")
    print("reasoning.py self-check passed ✓")
