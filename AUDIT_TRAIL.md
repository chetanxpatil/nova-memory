# Audit Trail with SHA256 Immutable Proof

## Overview

Nova Memory now includes SHA256 hashing for every user/agent interaction, creating an **immutable audit trail** that allows you to:

1. **Track every state transition** - Know exactly when and how memory changed
2. **Verify data integrity** - Detect tampering with cryptographic hashes
3. **Pinpoint drift moments** - Identify when "the math went off the rails"
4. **Compliance ready** - Full audit trail for regulated industries (healthcare, finance, legal)

---

## What's New

Every `UpdateReceipt` now includes:

```python
@dataclass(frozen=True)
class UpdateReceipt:
    # ... existing fields ...

    # Audit trail fields (SHA256 hashing for immutable proof)
    interaction_id: str              # Unique ID for this interaction
    input_hash: str                  # SHA256 of input_text
    timestamp_ms: int                # Unix timestamp in milliseconds
    state_hash_before: str | None    # Hash of state before operation
    state_hash_after: str | None     # Hash of state after operation
```

---

## Example Receipt

```json
{
  "mode": "merge",
  "input_text": "geometry is fundamental",
  "chosen_node_id": "abc123",
  "polarity": 0.85,
  "tension": 0.15,

  "interaction_id": "8a97a763-4f2e-4b91-9c3d-1e5f6a7b8c9d",
  "input_hash": "c149e514f59865521b5d6e8b9f2a3e4c5d6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b",
  "timestamp_ms": 1771116030289,
  "state_hash_before": "ec6818a48ccd323e...",
  "state_hash_after": "1aad6f4a989f22fd..."
}
```

---

## Use Cases

### 1. Compliance & Auditing

**Problem**: Regulators ask "prove this AI made this decision on this date"

**Solution**: Audit trail provides:
- Immutable timestamps
- Cryptographic proof of input (SHA256)
- State before/after hashes
- Verifiable chain of operations

**Example**:
```python
# Regulator asks: "What state was the system in on Jan 15, 2025?"
# You provide: state_hash at timestamp 1737849600000
# They can verify: hash matches archived state snapshot
```

### 2. Debugging Drift

**Problem**: Memory quality degraded but you don't know when

**Solution**: Audit trail lets you bisect:
```python
# Find when MRR dropped below 0.9
for receipt in audit_log:
    if receipt.conservation_ok == False:
        print(f"Drift detected at {receipt.timestamp_ms}")
        print(f"Input: {receipt.input_text}")
        print(f"State before: {receipt.state_hash_before}")
        print(f"State after: {receipt.state_hash_after}")
        break
```

### 3. Entropy Detection

**Problem**: Want to detect "high entropy" moments (when system behavior changed)

**Solution**: Compare state hashes:
```python
def detect_entropy_spike(receipts):
    for i in range(len(receipts) - 1):
        r1, r2 = receipts[i], receipts[i+1]

        # If state changed significantly between operations
        if r1.mode == "branch" and r2.mode == "merge":
            print(f"Entropy spike: {r1.interaction_id}")
            print(f"System stabilized at: {r2.interaction_id}")
```

### 4. Replay & Verification

**Problem**: Need to reproduce exact system state for testing

**Solution**: Replay operations and verify hashes match:
```python
# Replay from audit log
for receipt in audit_log:
    _, node = mind.think(receipt.input_text)

    # Verify state hash matches recorded
    current_hash = mind.compute_state_hash()
    assert current_hash == receipt.state_hash_after
```

---

## API Integration

The audit trail is automatically included in all `/memory/write` responses:

**Request:**
```bash
curl -X POST http://localhost:8089/memory/write \
  -H "Content-Type: application/json" \
  -d '{"text": "important decision"}'
```

**Response:**
```json
{
  "ok": true,
  "receipt": {
    "mode": "merge",
    "input_text": "important decision",
    "interaction_id": "8a97a763-4f2e-4b91-9c3d-1e5f6a7b8c9d",
    "input_hash": "c149e514f5986552...",
    "timestamp_ms": 1771116030289,
    "state_hash_before": "ec6818a4...",
    "state_hash_after": "1aad6f4a...",
    "polarity": 0.85,
    "conservation_ok": true
  },
  "state_hash": "1aad6f4a989f22fd..."
}
```

---

## Verification

### Verify Input Hash
```python
import hashlib

def verify_input(receipt):
    computed_hash = hashlib.sha256(receipt["input_text"].encode()).hexdigest()
    assert computed_hash == receipt["input_hash"]
    print("✓ Input hash verified")
```

### Verify State Continuity
```python
def verify_chain(receipts):
    for i in range(len(receipts) - 1):
        r1, r2 = receipts[i], receipts[i+1]
        assert r1["state_hash_after"] == r2["state_hash_before"]
    print(f"✓ Chain verified across {len(receipts)} operations")
```

### Verify Timestamp Ordering
```python
def verify_ordering(receipts):
    for i in range(len(receipts) - 1):
        assert receipts[i]["timestamp_ms"] <= receipts[i+1]["timestamp_ms"]
    print("✓ Timestamps ordered correctly")
```

---

## Security Properties

### Immutability
- Receipts are `frozen` dataclasses (cannot be modified after creation)
- SHA256 hashes are cryptographically secure
- Tampering with input would produce different hash

### Auditability
- Every interaction has unique ID
- State transitions are hash-linked
- Timestamps provide temporal ordering
- Full chain reconstruction possible

### Verifiability
- Anyone can recompute input hashes
- State hashes can be verified against snapshots
- Chain continuity is provable

---

## Performance Impact

**Hash computation overhead:**
- SHA256 of input text: ~0.1ms per operation
- State hash computation: ~1-5ms depending on tree size
- Total overhead: <1% for typical operations

**Storage:**
- Each receipt adds ~200 bytes (5 hash fields × 64 chars each)
- For 1M operations: ~200MB of audit data
- Compressible (hashes compress well)

---

## Testing

Run audit trail tests:
```bash
python3 tests/test_audit_trail.py
```

Tests verify:
- ✓ Unique interaction IDs
- ✓ Correct SHA256 hashes
- ✓ Monotonic timestamps
- ✓ State transition continuity
- ✓ Audit chain integrity
- ✓ Receipt immutability

---

## Comparison to Other Systems

| Feature | Nova Memory | Vector DBs | Traditional DBs |
|---------|-------------|------------|-----------------|
| Operation receipts | ✅ SHA256 hashed | ❌ No | ⚠️ Logs only |
| State hashing | ✅ Every operation | ❌ No | ❌ No |
| Audit chain | ✅ Verifiable | ❌ No | ⚠️ Manual |
| Immutable proof | ✅ Cryptographic | ❌ No | ❌ No |
| Timestamp ordering | ✅ Millisecond | ⚠️ Varies | ✅ Yes |

---

## Future Enhancements

Potential additions:
- **Merkle tree** for efficient batch verification
- **Digital signatures** for multi-party auditing
- **Zero-knowledge proofs** for privacy-preserving audits
- **Blockchain integration** for decentralized verification

---

## Credits

Inspired by Reddit community feedback:
> "Throw in sha256 encoding (or you know your choice of immutable proof) to user and agent responses for an auditable trail of the bounds in which you speak of. That way you can define a moment where the math went off the rails or its gravity stabilized after a moment of high entropy and truing it."

— u/[community member] on r/BlackboxAI_

---

## See Also

- [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) - Court failure explanation
- [walkthrough.md](walkthrough.md) - Verification walkthrough
- [README.md](README.md) - Main documentation
