"""Negative-control proof: conservation is a health signal, not a gate.

We force decision logic via polarity_fn so the mode is deterministic.
Then we corrupt a node lattice to break conservation and verify:
- decision mode remains the same
- receipt flips conservation_ok=False and delta becomes non-zero
- update still commits (no gating)

Run:
  cd <repo_root>
  python3 tests/test_conservation_health_signal.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind


def main() -> None:
    # Force a merge decision every time
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    r1, node1 = mind.think("same")
    assert r1.mode == "merge"
    assert r1.conservation_ok is True

    # Corrupt conservation on the active node lattice
    node1.lattice.weights *= 1.123  # breaks ΣSW

    r2, node2 = mind.think("same")
    assert r2.mode == "merge", "Mode should remain merge (polarity_fn forces it)"
    assert node2.id == mind.root.id

    assert r2.conservation_ok is False, "Expected conservation_ok to flip False after corruption"
    assert r2.conservation_delta is not None and r2.conservation_delta > 1e-3

    # Prove update still commits: log length should have grown
    assert len(mind.root.text_log) >= 3

    print("OK test_conservation_health_signal")


if __name__ == "__main__":
    main()
