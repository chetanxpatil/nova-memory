"""Proof: haircut-as-surgery.

We verify:
- haircut is deterministic (same ops on same state)
- archives instead of deletes (status flips)
- belief nodes are not archived
- sibling merge archives one sibling and logs op

Run:
  cd <repo_root>
  python3 tests/test_haircut_surgery.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind, GrowthNode, HaircutPolicy


def main() -> None:
    # Make sibling similarity high so merge triggers.
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.99, auto_evidence_on_drift=False)

    parent = mind.root

    # Add two hypothesis children
    c1 = GrowthNode.new("child one", kind="hypothesis", parent_id=parent.id, step=mind.step)
    c2 = GrowthNode.new("child two", kind="hypothesis", parent_id=parent.id, step=mind.step)
    parent.children.extend([c1, c2])

    # Make a third evidence leaf that will be old enough to archive.
    ev = GrowthNode.new("evidence", kind="evidence", parent_id=parent.id, step=0)
    ev.last_updated_step = 0
    parent.children.append(ev)

    # Advance steps so TTL triggers
    mind.step = 100

    policy = HaircutPolicy(min_leaf_age_steps=10, max_ops=50)
    r1 = mind.haircut(policy)

    # determinism: run again on same state should do nothing new (no additional active ops)
    r2 = mind.haircut(policy)

    # belief root never archived
    assert mind.root.status == "active"

    # evidence should be archived
    assert ev.status == "archived"

    # one of c1/c2 should be archived due to merge
    archived = [c for c in [c1, c2] if c.status == "archived"]
    active = [c for c in [c1, c2] if c.status == "active"]
    assert len(archived) == 1 and len(active) == 1

    # first receipt should contain at least one merge_siblings op
    assert any(op.op_type == "merge_siblings" for op in r1.ops)

    # second receipt should not create new merge ops (already merged)
    assert not any(op.op_type == "merge_siblings" for op in r2.ops), "Haircut should be stable on second run"

    print("OK test_haircut_surgery")


if __name__ == "__main__":
    main()
