"""Proof: quarantine tagging + evidence child on drift.

We corrupt lattice weights to force conservation_ok=False.
Then verify:
- node.health becomes 'drifting'
- an evidence child is created (kind='evidence')
- update still commits (log grows)

Run:
  cd <repo_root>
  python3 tests/test_quarantine_and_evidence.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind


def main() -> None:
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9, auto_evidence_on_drift=True)

    r1, node1 = mind.think("x")
    assert r1.conservation_ok is True
    assert mind.root.health == "ok"

    # induce drift
    mind.root.lattice.weights *= 1.5

    before_children = len(mind.root.children)
    before_log = len(mind.root.text_log)

    r2, node2 = mind.think("x")
    assert r2.conservation_ok is False
    assert mind.root.health == "drifting"
    assert len(mind.root.text_log) == before_log + 1

    # evidence node exists
    assert len(mind.root.children) == before_children + 1
    ev = mind.root.children[-1]
    assert ev.kind == "evidence"
    assert ev.parent_id == mind.root.id

    print("OK test_quarantine_and_evidence")


if __name__ == "__main__":
    main()
