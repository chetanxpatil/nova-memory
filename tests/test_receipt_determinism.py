"""Guardrail: receipt determinism snapshot.

With a fixed polarity_fn and identical inputs, receipt should match exactly.
(Except for any random ids; so we compare only stable fields.)

Run:
  cd <repo_root>
  python3 tests/test_receipt_determinism.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind


def stable(receipt):
    d = receipt.__dict__.copy()
    # ids are allowed to differ if branch creates nodes; here we force merge so stable.
    return d


def main() -> None:
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    r1, _ = mind.think("x")
    r2, _ = mind.think("x")

    # Same mode, same thresholds, same polarity-derived signals
    assert stable(r1)["mode"] == stable(r2)["mode"] == "merge"
    for k in [
        "polarity",
        "affinity",
        "conflict",
        "novelty",
        "tension",
        "merge_threshold",
        "counter_threshold",
        "om_bias",
        "lo_bias",
    ]:
        assert abs(stable(r1)[k] - stable(r2)[k]) < 1e-12, f"Field {k} drifted"

    print("OK test_receipt_determinism")


if __name__ == "__main__":
    main()
