# Audit Trail Verification & Troubleshooting

## Issue Found

✅ **Engine has audit fields** (livnium/growth.py)
✅ **Unit tests pass** (test_audit_trail.py)
❌ **HTTP API not exposing fields** (/memory/write)

**Root cause**: Server running old code (needs restart)

---

## Quick Fix (30 seconds)

### Step 1: Stop Current Server
```bash
# Find and kill uvicorn process
pkill -f uvicorn
# Or use Ctrl+C if running in foreground
```

### Step 2: Restart with Fresh Code
```bash
cd /path/to/nova-memory/public
python3 -m uvicorn server.app:app --host 127.0.0.1 --port 8089 --reload
```

**Important**: Use `--reload` flag so server auto-reloads on code changes

### Step 3: Verify It Works
```bash
./verify_audit_trail.sh
```

**Expected output:**
```
✅ Engine has audit fields
✅ Unit test passes
✅ API returns audit fields
✅ Input hash correct
✅ State changed
```

---

## Manual Verification (No Script)

### Test the endpoint:
```bash
curl -s http://127.0.0.1:8089/memory/write \
  -H "Content-Type: application/json" \
  -d '{"text":"test audit trail"}' \
  | jq '.receipt.update_receipt | keys'
```

**Should include:**
```json
[
  "affinity",
  "chosen_node_id",
  "conflict",
  "conservation_delta",
  "conservation_ok",
  "counter_threshold",
  "created_node_id",
  "input_hash",              # ← NEW
  "input_text",
  "interaction_id",          # ← NEW
  "lo_bias",
  "merge_threshold",
  "mode",
  "novelty",
  "om_bias",
  "parent_id",
  "polarity",
  "state_hash_after",        # ← NEW
  "state_hash_before",       # ← NEW
  "tension",
  "timestamp_ms"             # ← NEW
]
```

### Check specific audit field:
```bash
curl -s http://127.0.0.1:8089/memory/write \
  -H "Content-Type: application/json" \
  -d '{"text":"test"}' \
  | jq '.receipt.update_receipt | {interaction_id, input_hash, timestamp_ms}'
```

**Should return:**
```json
{
  "interaction_id": "8a97a763-4f2e-4b91-9c3d-1e5f6a7b8c9d",
  "input_hash": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
  "timestamp_ms": 1771116030289
}
```

---

## Why This Happened

**Problem**: Python imports are cached

When you:
1. Started uvicorn server
2. Made code changes to `livnium/growth.py`
3. Called API endpoint

The server was still using the **old imported module** from memory.

**Solution**: Restart server OR use `--reload` flag

---

## Verify Code is Correct

### Check engine has fields:
```bash
grep -A5 "# Audit trail fields" livnium/growth.py
```

Should show:
```python
# Audit trail fields (SHA256 hashing for immutable proof)
interaction_id: str              # Unique ID for this interaction
input_hash: str                  # SHA256 of input_text
timestamp_ms: int                # Unix timestamp in milliseconds
state_hash_before: str | None    # Hash of state before operation
state_hash_after: str | None     # Hash of state after operation
```

### Check server uses asdict:
```bash
grep "asdict(receipt)" server/ops.py
```

Should show:
```python
r["update_receipt"] = asdict(receipt)  # Line 77 and 84
```

---

## Debugging Deeper Issues

If restart doesn't fix it, check for import shadowing:

### Inside running server, print module path:
Add to `server/ops.py` temporarily:
```python
import livnium.growth
print(f"DEBUG: growth.py loaded from: {livnium.growth.__file__}")
```

Then restart and call endpoint. Output should show:
```
DEBUG: growth.py loaded from: /path/to/nova-memory/public/livnium/growth.py
```

If it shows a different path, you have multiple copies or wrong PYTHONPATH.

---

## Verification Checklist

Before committing:

- [ ] Server restarted with `--reload` flag
- [ ] `./verify_audit_trail.sh` passes all checks
- [ ] `curl` shows audit fields in response
- [ ] Unit test passes: `python3 tests/test_audit_trail.py`
- [ ] All existing tests still pass: `pytest tests/`

---

## Production Deployment Note

When deploying to production:

**Don't use `--reload`** (development only)

Instead:
```bash
# Production
python3 -m uvicorn server.app:app --host 0.0.0.0 --port 8089 --workers 4
```

**Always restart** server after deploying new code:
```bash
# Stop old process
systemctl stop nova-memory
# Deploy new code
git pull origin main
# Start new process
systemctl start nova-memory
```

---

## Files Modified (for reference)

```
Modified:
  livnium/growth.py          # Added audit fields to UpdateReceipt

Added:
  tests/test_audit_trail.py  # Validates audit trail
  AUDIT_TRAIL.md             # Documentation
  verify_audit_trail.sh      # This verification script

No changes needed:
  server/ops.py              # Already uses asdict(receipt)
  server/app.py              # Already returns receipt as-is
```

---

## Expected Timeline

| Step | Time |
|------|------|
| Stop server | 5 sec |
| Restart with --reload | 5 sec |
| Run verification | 10 sec |
| Confirm working | 5 sec |
| **Total** | **~30 sec** |

---

## Success Criteria

You know it's working when:

✅ `verify_audit_trail.sh` passes all checks
✅ API response includes `interaction_id`, `input_hash`, `timestamp_ms`, `state_hash_before`, `state_hash_after`
✅ Hash can be independently verified: `echo -n "text" | sha256sum`
✅ Timestamps are monotonically increasing
✅ State hashes change between operations

---

**TL;DR**: Restart your server with `--reload` flag. Problem solved. ✅
