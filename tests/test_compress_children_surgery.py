"""Proof: compress_children surgery.

We create a parent with many evidence children and verify:
- compress_children archives the oldest evidence nodes until active count <= cap
- a bundle node is created
- determinism: second haircut run does not create new compress ops
- belief/counter nodes are never compressed

Run:
  cd <repo_root>
  python3 tests/test_compress_children_surgery.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind, GrowthNode, HaircutPolicy


def main() -> None:
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.0, auto_evidence_on_drift=False)
    parent = mind.root

    # Add a counter child (must never be compressed)
    counter = GrowthNode.new("ctr", kind="counter", parent_id=parent.id, step=mind.step)
    parent.children.append(counter)

    # Add 20 evidence children with increasing timestamps
    evs = []
    for i in range(20):
        c = GrowthNode.new(f"ev{i}", kind="evidence", parent_id=parent.id, step=i)
        c.created_step = i
        c.last_updated_step = i
        parent.children.append(c)
        evs.append(c)

    mind.step = 100

    # Disable TTL pruning so compress_children is the active mechanism.
    policy = HaircutPolicy(max_children_per_node=12, min_leaf_age_steps=10_000, max_ops=200)

    r1 = mind.haircut(policy)

    # Count active children
    active = [c for c in parent.children if c.status == "active"]
    assert len(active) <= policy.max_children_per_node

    # Counter remains active
    assert counter.status == "active"

    # Bundle node created
    bundles = [c for c in active if c.kind == "evidence" and c.face == "B" and c.text_summary.startswith("BUNDLE[")]
    assert len(bundles) >= 1

    assert any(op.op_type == "compress_children" for op in r1.ops)

    # Determinism: second run should not compress again
    r2 = mind.haircut(policy)
    assert not any(op.op_type == "compress_children" for op in r2.ops)

    print("OK test_compress_children_surgery")


if __name__ == "__main__":
    main()
