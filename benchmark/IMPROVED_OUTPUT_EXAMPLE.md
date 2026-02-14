# Improved Benchmark CSV Output Example

## Current Output (Before)
```csv
ts,step,state_hash,court_verdict,court_failures,...
1771111056,baseline,5442c9c...172,PASS,[],...
1771111056,writes+10_more,8d1c519...67d,FAIL,"[""court_failed: exit=2""]",...
```

**Problem**: `exit=2` tells you nothing about what failed.

---

## Improved Output (After)

### Option A: Keep simple CSV, use structured JSON alongside

**CSV** (simple):
```csv
ts,step,state_hash,court_verdict,court_has_failures,...
1771111056,baseline,5442c9c...172,PASS,false,...
1771111056,writes+10_more,8d1c519...67d,FAIL,true,...
```

**JSONL** (detailed):
```jsonl
{"step":"writes+10_more","verdict":"FAIL","failures":[{"rule":"RuleA","tag":"active_win","metric":"active_only.mrr_mean","baseline":1.0,"current":0.3333,"delta":-0.6667,"offending_qids":["q_alpha_lattice","q_beta_sphere"]}]}
```

### Option B: Flatten key fields into CSV

```csv
ts,step,court_verdict,court_rule,court_tag,court_metric,baseline,current,delta,offending_qids
1771111056,baseline,PASS,,,,,,,
1771111056,writes+10_more,FAIL,RuleA,active_win,active_only.mrr_mean,1.0,0.3333,-0.6667,"q_alpha,q_beta"
```

**Demo-ready**: Investors can see exactly which rule failed and by how much.

---

## Implementation in benchmark/run_drift_benchmark.py

### Current code:
```python
court_resp = post("/memory/court", {...})
verdict = court_resp.get("verdict", "UNKNOWN")
failures = court_resp.get("failures", [])  # Just ["exit=2"]
```

### Updated code:
```python
court_resp = post("/memory/court", {...})
verdict = court_resp.get("verdict", "UNKNOWN")
failures = court_resp.get("failures", [])  # Now list of dicts!

# Extract structured data
court_rule = failures[0]["rule"] if failures else ""
court_tag = failures[0]["tag"] if failures else ""
court_metric = failures[0]["metric"] if failures else ""
baseline_val = failures[0]["baseline"] if failures else None
current_val = failures[0]["current"] if failures else None
delta_val = failures[0]["delta"] if failures else None
offending = ",".join(failures[0]["offending_qids"]) if failures else ""

# Write to CSV
row = {
    "ts": ts,
    "step": step_name,
    "court_verdict": verdict,
    "court_rule": court_rule,
    "court_tag": court_tag,
    "court_metric": court_metric,
    "baseline": baseline_val,
    "current": current_val,
    "delta": delta_val,
    "offending_qids": offending,
    # ... other metrics
}
```

---

## Demo Scenario Output

```csv
step,court_verdict,court_rule,court_tag,baseline,current,delta,active_mrr,bundle_mrr
baseline,PASS,,,,,1.0,1.0
writes+10,PASS,,,,,1.0,1.0
maintenance_rebalance,PASS,,,,,1.0,1.0
haircut,PASS,,,,,1.0,1.0
compress_children,PASS,,,,,1.0,1.0
consolidate,PASS,,,,,1.0,1.0
writes+10_more,FAIL,RuleA,active_win,1.0,0.333,-0.667,0.333,0.333
```

**Story**: "Maintenance preserved court PASS at MRR=1.0 through 6 operations. Noise injection broke active_win queries, dropping MRR from 1.0 → 0.333."

---

## What This Enables

### For Demos:
✓ Show exact rule that failed
✓ Show metric degradation (baseline → current)
✓ Show which queries broke (offending_qids)
✓ Visualize: "PASS streak" → "FAIL trigger" → "Fix" → "PASS again"

### For Development:
✓ Debug court failures without reading logs
✓ Track which rules are most sensitive
✓ A/B test different thresholds (tolerance, floor)
✓ Trace failure back to causative write

### For Investors:
✓ CSV is investor-squintable
✓ Clear: "This is where it broke and why"
✓ Measurable: actual deltas, not exit codes
✓ Actionable: here are the offending queries

---

## Quick Test

Once server is running:
```bash
# Run court and see structured output
curl -s http://127.0.0.1:8089/memory/court \
  -H "Content-Type: application/json" \
  -d '{"gold_version":"v0","baseline":"v0","k":5}' \
  | jq '.failures'
```

Expected:
```json
[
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
    "offending_qids": ["q_alpha_lattice"]
  }
]
```

That's demo-grade. ✓
