"""Guardrail: counter-branch integrity.

Ensures counter nodes:
- have kind='counter'
- are attached as a child
- do not mutate parent's log/summary (no poisoning)

Run:
  cd <repo_root>
  python3 tests/test_counter_branch_integrity.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind


def main() -> None:
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: -0.9)

    parent_log_before = list(mind.root.text_log)
    parent_summary_before = mind.root.text_summary

    r, node = mind.think("contradiction")
    assert r.mode == "counter"

    assert len(mind.root.children) == 1
    child = mind.root.children[0]
    assert child.kind == "counter"

    # parent unchanged
    assert mind.root.text_log == parent_log_before
    assert mind.root.text_summary == parent_summary_before

    print("OK test_counter_branch_integrity")


if __name__ == "__main__":
    main()
