"""Proof: deterministic retrieval ranking.

Covers:
1) stable ranking active-only
2) bundle pointer w/o expansion
3) expansion includes archived children with bundle_id set
4) no mutation (tree dict snapshot identical)

Run:
  cd <repo_root>
  python3 tests/test_retrieve_determinism.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind, GrowthNode, HaircutPolicy


def snapshot(mind: GrowthMind):
    return copy.deepcopy(mind.root.to_dict())


def main() -> None:
    # Use polarity_fn that scores based on node summary prefix.
    def pol(a, q):
        # query is a lattice, but we don't want dependence; we force constant mapping by using summary length via a hack
        return 0.0

    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.0, auto_evidence_on_drift=False)
    parent = mind.root

    # Create active nodes with predictable last_updated_step
    n1 = GrowthNode.new("aaa", kind="belief", parent_id=parent.id, step=1)
    n1.last_updated_step = 10
    n2 = GrowthNode.new("bbb", kind="hypothesis", parent_id=parent.id, step=2)
    n2.last_updated_step = 20
    n3 = GrowthNode.new("ccc", kind="evidence", parent_id=parent.id, step=3)
    n3.last_updated_step = 30
    parent.children.extend([n1, n2, n3])
    # Rebuild derived indexes after manual structure edits
    mind._reindex()

    # Force scores by swapping polarity_fn to depend on node_id ordering deterministically.
    score_map = {n1.id: 0.9, n2.id: 0.9, n3.id: 0.5}
    mind.polarity_fn = lambda a, q: 0.0  # placeholder

    # Patch: define a polarity_fn that uses lattice object's identity via closure map.
    # We'll map by node id by searching node with lattice object.
    def polarity_by_node(lattice, qlat):
        for n in [mind.root, *mind.root.children]:
            if n.lattice is lattice:
                return score_map.get(n.id, 0.0)
        return 0.0

    mind.polarity_fn = polarity_by_node

    before = snapshot(mind)
    r1 = mind.retrieve("query", k=5, expand_bundles=False)
    r2 = mind.retrieve("query", k=5, expand_bundles=False)

    assert [h.node_id for h in r1] == [h.node_id for h in r2]

    # Tie-breaker: n1 and n2 have same score. Kind rank should put belief before hypothesis.
    assert r1[0].node_id == n1.id
    assert r1[1].node_id == n2.id

    after = snapshot(mind)
    assert before == after, "retrieve should not mutate tree"

    # Now build a bundle: archive some evidence, create bundle via haircut
    # Add many evidence leaves
    for i in range(12):
        c = GrowthNode.new(f"ev{i}", kind="evidence", parent_id=parent.id, step=i)
        c.created_step = i
        c.last_updated_step = i
        parent.children.append(c)

    mind.step = 100
    policy = HaircutPolicy(max_children_per_node=8, min_leaf_age_steps=10_000, max_ops=200)
    mind.haircut(policy)

    bundle = [c for c in parent.children if c.status == "active" and c.face == "B"]
    assert len(bundle) == 1

    # Without expansion: archived children should not appear
    hits_noexp = mind.retrieve("query", k=50, expand_bundles=False)
    assert all(not h.is_from_bundle for h in hits_noexp)

    # With expansion: some archived nodes should appear with bundle_id
    hits_exp = mind.retrieve("query", k=50, expand_bundles=True)
    assert any(h.is_from_bundle for h in hits_exp)
    assert all((h.bundle_id is not None) for h in hits_exp if h.is_from_bundle)

    print("OK test_retrieve_determinism")


if __name__ == "__main__":
    main()
