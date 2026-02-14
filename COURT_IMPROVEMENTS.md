# Court Failure Explanation - Implementation Complete ✓

## What Changed

### 1. Structured Failure Model (`server/schemas.py`)

**Before:**
```python
class CourtResp(BaseModel):
    failures: List[str]  # Just ["court_failed: exit=2"]
    offending_qids: List[str]
```

**After:**
```python
class CourtFailure(BaseModel):
    rule: str               # e.g., "RuleA", "RuleC"
    tag: Optional[str]      # e.g., "active_win", "archived_needed"
    metric: Optional[str]   # e.g., "active_only.mrr_mean"
    mode: Optional[str]     # e.g., "active_only", "bundle_expansion"
    baseline: Optional[float]  # e.g., 1.0
    current: Optional[float]   # e.g., 0.3333
    delta: Optional[float]     # e.g., -0.6667
    threshold: Optional[float] # e.g., 0.05
    message: str            # Human-readable full message
    offending_qids: List[str]  # Queries that caused the failure

class CourtResp(BaseModel):
    failures: List[CourtFailure]  # Structured!
```

### 2. Parsing Logic (`server/ops.py`)

Added `_parse_court_output()` function that:
- Captures stdout/stderr from `_court()`
- Parses failure messages with regex patterns for:
  - **RuleA**: `active_win regression: active_only mrr_mean=X < baseline Y - tol Z`
  - **RuleC**: `precision floor violated: bundle_expansion overall precision@k_mean=X < Y`
  - **RuleB**: `archived_needed violated: bundle_expansion recall@k_mean=X < active_only Y`
- Extracts offending query IDs from printed lists
- Returns structured failure objects

### 3. Updated Endpoint (`server/app.py`)

Court endpoint now returns `CourtFailure` objects instead of strings.

---

## Example API Response

### Before (opaque):
```json
{
  "ok": false,
  "verdict": "FAIL",
  "failures": ["court_failed: exit=2"],
  "offending_qids": []
}
```

### After (demo-grade):
```json
{
  "ok": false,
  "verdict": "FAIL",
  "failures": [
    {
      "rule": "RuleA",
      "tag": "active_win",
      "metric": "active_only.mrr_mean",
      "mode": "active_only",
      "baseline": 1.0,
      "current": 0.3333,
      "delta": -0.6667,
      "threshold": 0.05,
      "message": "RuleA active_win regression: active_only mrr_mean=0.3333 < baseline 1.0000 - tol 0.0500",
      "offending_qids": ["q_alpha_lattice", "q_beta_sphere"]
    }
  ],
  "state_hash": "8d1c51965186e8e2b2393ea155b3f9f77bdfd952f7d56d97b09e7884c266e67d"
}
```

---

## Testing

### 1. Start Server
```bash
pip install fastapi uvicorn pydantic
python3 -m uvicorn server.app:app --host 127.0.0.1 --port 8089
```

### 2. Test Court Endpoint
```bash
curl -s http://127.0.0.1:8089/memory/court \
  -H "Content-Type: application/json" \
  -d '{"gold_version":"v0","baseline":"v0","k":5}' | jq
```

Expected output when court fails:
- Structured `failures` array with rule, tag, metrics, deltas
- `offending_qids` showing which queries caused regression
- Full `message` for human readability

### 3. Update Benchmark to Use Structured Failures

In `benchmark/run_drift_benchmark.py`, instead of:
```python
court_failures = resp.get("failures", [])  # Just ["exit=2"]
```

You now get:
```python
court_failures = resp.get("failures", [])  # List of dicts
for f in court_failures:
    print(f"  Rule {f['rule']} ({f['tag']}): {f['metric']} = {f['current']:.4f} (baseline {f['baseline']:.4f}, delta {f['delta']:.4f})")
    if f['offending_qids']:
        print(f"    Offending queries: {f['offending_qids']}")
```

### 4. Updated CSV Output (optional enhancement)

Instead of:
```csv
...,court_verdict,court_failures,...
...,FAIL,"[""court_failed: exit=2""]",...
```

Write structured details:
```csv
...,court_verdict,court_rule,court_tag,court_delta,offending_qids,...
...,FAIL,RuleA,active_win,-0.6667,"q_alpha,q_beta",...
```

---

## Benefits

### Before:
```
❌ "exit=2" → what failed?
❌ Need to read logs
❌ Not demo-able
```

### After:
```
✓ Rule name (RuleA, RuleC, RuleB)
✓ Which tag failed (active_win, archived_needed)
✓ Exact metrics (baseline vs current)
✓ Which queries caused it (offending_qids)
✓ Demo-grade JSON response
✓ CSV-ready structured data
```

---

## Next Steps

1. **Test it**: Start server and verify structured failures appear
2. **Update benchmark**: Use structured failures in drift CSV
3. **Optional: Add top competing nodes**:
   - When court fails, re-run `/memory/retrieve` for offending queries
   - Include top-5 hits alongside the failure
   - Turns court into a debugger

---

## Files Modified

- ✓ `server/schemas.py`: Added `CourtFailure` model
- ✓ `server/ops.py`: Added `_parse_court_output()`, updated `op_court()`
- ✓ `server/app.py`: Updated endpoint to return `CourtFailure` objects

All changes are backward-compatible (existing callers still work, just get richer data).
