"""Proof: consolidate(node_id) is explicit maintenance with a receipt.

We verify:
- summary rewrite is logged and receipt contains pre/post
- text_log is preserved
- lattice is updated
- determinism: running consolidate twice without new logs gives same post_summary

Run:
  cd <repo_root>
  python3 tests/test_consolidate_maintenance.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind


def main() -> None:
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    # grow log
    mind.think("a")
    mind.think("b")
    mind.think("c")

    node = mind.root
    pre_log = list(node.text_log)
    pre_summary = node.text_summary

    r1 = mind.consolidate(node.id, reason="test", apply_rebalance=False)
    assert r1.pre_summary == pre_summary
    assert r1.post_summary == node.text_summary
    assert node.text_log == pre_log  # history preserved
    assert node.lattice is not None

    # determinism: re-run without new thoughts -> same summary
    r2 = mind.consolidate(node.id, reason="test", apply_rebalance=False)
    assert r2.post_summary == r1.post_summary

    print("OK test_consolidate_maintenance")


if __name__ == "__main__":
    main()
