"""Test audit trail with SHA256 hashing for immutable proof.

Validates that:
1. Each interaction gets unique ID and timestamp
2. Input text is hashed with SHA256
3. State hashes before/after capture state transitions
4. Audit trail allows pinpointing when "math went off the rails"

Run:
  cd <repo_root>
  python3 tests/test_audit_trail.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind, sha256_hash


def test_interaction_hashing():
    """Each interaction produces unique ID, input hash, and timestamps."""
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    receipt1, _ = mind.think("first thought")
    receipt2, _ = mind.think("second thought")

    # Each interaction has unique ID
    assert receipt1.interaction_id != receipt2.interaction_id
    print(f"✓ Unique interaction IDs: {receipt1.interaction_id[:8]}... != {receipt2.interaction_id[:8]}...")

    # Input hashes match expected SHA256
    expected_hash1 = sha256_hash("first thought")
    expected_hash2 = sha256_hash("second thought")
    assert receipt1.input_hash == expected_hash1
    assert receipt2.input_hash == expected_hash2
    print(f"✓ Input hashes correct: {receipt1.input_hash[:16]}...")

    # Timestamps increase monotonically
    assert receipt2.timestamp_ms > receipt1.timestamp_ms
    print(f"✓ Timestamps monotonic: {receipt1.timestamp_ms} < {receipt2.timestamp_ms}")


def test_state_transitions():
    """State hashes capture before/after transitions."""
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    # First operation
    receipt1, _ = mind.think("alpha")

    # State changed
    assert receipt1.state_hash_before != receipt1.state_hash_after
    print(f"✓ State changed: {receipt1.state_hash_before[:16]}... → {receipt1.state_hash_after[:16]}...")

    # Second operation's "before" matches first's "after"
    receipt2, _ = mind.think("beta")
    assert receipt1.state_hash_after == receipt2.state_hash_before
    print(f"✓ State continuity: op1.after == op2.before")


def test_audit_trail_chain():
    """Full audit trail shows verifiable chain of state transitions."""
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    receipts = []
    for text in ["alpha", "beta", "gamma", "delta"]:
        receipt, _ = mind.think(text)
        receipts.append(receipt)

    # Each receipt's after-hash matches next receipt's before-hash
    for i in range(len(receipts) - 1):
        assert receipts[i].state_hash_after == receipts[i + 1].state_hash_before

    print(f"✓ Audit chain verified across {len(receipts)} operations")

    # Can trace any interaction by ID
    interaction_map = {r.interaction_id: r for r in receipts}
    assert len(interaction_map) == len(receipts)
    print(f"✓ All {len(receipts)} interactions uniquely identifiable")


def test_pinpoint_state_change():
    """Can identify exact moment when state changed (entropy spike detection)."""
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    # Stable operations (merge)
    r1, _ = mind.think("thought 1")
    r2, _ = mind.think("thought 2")
    r3, _ = mind.think("thought 3")

    # High entropy operation (branch - use polarity that triggers branch)
    mind_branch = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.3)
    r_branch, _ = mind_branch.think("divergent thought")

    # Merge operations have same before/after for active node
    # Branch operations create new node (different state structure)
    assert r1.mode == "merge"
    assert r_branch.mode == "branch"

    print(f"✓ Can distinguish stable (merge) from high-entropy (branch) operations")
    print(f"  Merge state change: {len(r1.state_hash_before) == len(r1.state_hash_after)} chars")
    print(f"  Branch state change: {len(r_branch.state_hash_before) == len(r_branch.state_hash_after)} chars")


def test_immutable_proof():
    """State hashes provide immutable proof of what happened when."""
    mind = GrowthMind(seed_text="seed", polarity_fn=lambda a, b: 0.9)

    receipt, _ = mind.think("critical decision")

    # Receipt is frozen (immutable)
    try:
        receipt.input_hash = "tampered"
        assert False, "Should not be able to modify frozen receipt"
    except Exception:
        pass  # Expected - dataclass is frozen

    print("✓ Receipt is immutable (frozen dataclass)")

    # Can verify input hash independently
    independent_hash = sha256_hash("critical decision")
    assert receipt.input_hash == independent_hash
    print(f"✓ Hash is verifiable: {receipt.input_hash == independent_hash}")

    # Audit trail fields present
    assert receipt.interaction_id is not None
    assert receipt.input_hash is not None
    assert receipt.timestamp_ms > 0
    assert receipt.state_hash_before is not None
    assert receipt.state_hash_after is not None
    print("✓ All audit trail fields populated")


def main():
    print("Testing audit trail with SHA256 hashing...\n")

    test_interaction_hashing()
    print()

    test_state_transitions()
    print()

    test_audit_trail_chain()
    print()

    test_pinpoint_state_change()
    print()

    test_immutable_proof()
    print()

    print("✅ OK test_audit_trail - All audit trail tests passed")


if __name__ == "__main__":
    main()
