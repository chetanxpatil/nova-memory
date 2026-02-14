"""Proof: maintenance_rebalance is explicit + logged.

We induce drift, then call maintenance_rebalance and verify:
- maintenance log entry created with pre/post sigma
- health resets to ok

Run:
  cd <repo_root>
  python3 tests/test_maintenance_rebalance_logging.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind


def main() -> None:
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9, auto_evidence_on_drift=False)

    # induce drift
    mind.root.lattice.weights *= 1.25
    r, _ = mind.think("x")
    assert r.conservation_ok is False
    assert mind.root.health == "drifting"

    entry = mind.maintenance_rebalance(mind.root.id, reason="test")
    assert entry["projection_applied"] is True
    assert entry["projection"] == "rebalance"
    assert abs(entry["post_sigma"] - 486.0) < 1e-6
    assert mind.root.health == "ok"
    assert len(mind.root.maintenance_log) >= 1

    print("OK test_maintenance_rebalance_logging")


if __name__ == "__main__":
    main()
