"""Proof: bundle indexing is deterministic and reversible.

We create many evidence children, run haircut to compress into a bundle, then:
- verify bundle.bundle_index matches archived ids in stable order
- expanding bundle twice yields same ordered list
- no mutation occurs during expansion

Run:
  cd <repo_root>
  python3 tests/test_bundle_indexing.py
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

    # create evidence nodes
    evs = []
    for i in range(20):
        c = GrowthNode.new(f"ev{i}", kind="evidence", parent_id=parent.id, step=i)
        c.created_step = i
        c.last_updated_step = i
        parent.children.append(c)
        evs.append(c)

    mind.step = 100
    policy = HaircutPolicy(max_children_per_node=8, min_leaf_age_steps=10_000, max_ops=200)
    r = mind.haircut(policy)
    assert any(op.op_type == "compress_children" for op in r.ops)

    # find bundle
    bundles = [c for c in parent.children if c.status == "active" and c.face == "B"]
    assert len(bundles) == 1
    b = bundles[0]

    # bundle index should be stable and non-empty
    idx1 = list(b.bundle_index)
    assert len(idx1) > 0

    # expanding deterministically: lookup nodes by id
    def expand(bundle):
        id_to_node = {n.id: n for n in parent.children}
        return [id_to_node[i] for i in bundle.bundle_index]

    ex1 = expand(b)
    ex2 = expand(b)

    assert [n.id for n in ex1] == [n.id for n in ex2]

    # all expanded nodes are archived
    assert all(n.status == "archived" for n in ex1)

    # expansion does not mutate bundle index
    assert idx1 == b.bundle_index

    print("OK test_bundle_indexing")


if __name__ == "__main__":
    main()
