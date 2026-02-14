"""Nova Livnium layer tests.

Validates that GrowthMind:
- can integrate thoughts (merge/branch)
- produces a non-empty tree
- preserves conservation (ΣSW) for every node's lattice

Run:
  cd <repo_root>
  python3 tests/test_growth.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind
from core import verify_conservation


def walk(node):
    yield node
    for c in node.children:
        yield from walk(c)


def main() -> None:
    mind = GrowthMind(seed_text="geometry is the seed of thought")

    # Mix of similar and different thoughts. With v2 decision logic, these should
    # create at least one merge and one branch/counter.
    inputs = [
        "geometry is the seed of thought",
        "geometry is the seed of thought",  # identical -> merge
        "completely unrelated noise string xyz 123",  # likely branch
        "aaaaaaaaaaaaaaaaaaaaaaaaaaa",  # extreme predictable lattice
    ]

    for t in inputs:
        mind.think(t)

    # Verify tree is non-empty
    nodes = list(walk(mind.root))
    assert len(nodes) >= 1

    # Verify conservation for every node lattice
    bad = []
    for n in nodes:
        ok = verify_conservation(n.lattice)
        if not ok:
            bad.append(n.text_summary)

    assert not bad, f"Conservation failed for nodes: {bad[:3]}"

    # Basic sanity: expect BOTH a branch and a merge.
    has_child = any(len(n.children) > 0 for n in nodes)
    has_merge = any(len(n.text_log) > 1 for n in nodes)
    assert has_child, "Expected at least one branch (child node)"
    assert has_merge, "Expected at least one merge (text_log length > 1)"

    print(f"OK test_growth nodes={len(nodes)} has_child={has_child} has_merge={has_merge}")


if __name__ == "__main__":
    main()
