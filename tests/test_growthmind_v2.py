"""Proof tests for GrowthMind v2 decision logic.

We inject a polarity_fn so tests are deterministic and do not depend on encoder quirks.

We verify:
- merge when affinity high (polarity positive, tension low)
- branch when novelty high but conflict low
- counter-branch when conflict high

Run:
  cd <repo_root>
  python3 tests/test_growthmind_v2.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind


def main() -> None:
    # Polarity function that returns a forced sequence per call.
    # Order of calls:
    # - _best_node: called for each node scanned. We keep tree tiny so predictable.
    # We'll just return a constant for simplicity in each subtest by creating a fresh mind.

    # 1) MERGE: polarity +0.9 -> affinity=0.9, novelty=0.1, conflict=0 -> tension=0.1 < 0.35
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)
    r, node = mind.think("same")
    assert r.mode == "merge"
    assert node.id == mind.root.id
    assert len(mind.root.text_log) == 2

    # 2) BRANCH: polarity +0.1 -> affinity=0.1 novelty=0.9 conflict=0 -> tension=0.9 => branch
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.1)
    r, node = mind.think("novel")
    assert r.mode == "branch"
    assert r.created_node_id is not None
    assert len(mind.root.children) == 1
    assert mind.root.children[0].kind == "hypothesis"

    # 3) COUNTER: polarity -0.9 -> conflict=0.9 >= 0.65 => counter
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: -0.9)
    r, node = mind.think("contradict")
    assert r.mode == "counter"
    assert len(mind.root.children) == 1
    assert mind.root.children[0].kind == "counter"

    print("OK test_growthmind_v2")


if __name__ == "__main__":
    main()
