# Nova Cognitive Datastore — Verification Walkthrough (Public)

This walkthrough records what was **mechanically verified** in `public/` and what artifacts prove it.

> Canonical truth (public repo):
> - Engine: `livnium/growth.py`
> - Proofs: `tests/*`
> - Court + eval: `eval/run_eval.py` + `eval/gold/*`
> - Product boundary: `server/*` (HTTP API)
> - Drift benchmark client: `benchmark/run_drift_benchmark.py`

---

## Layer 1 — Correctness proofs (determinism + maintenance invariants)

### Commands executed
From `public/`:

```bash
python3 tests/test_receipt_determinism.py
python3 tests/test_retrieve_determinism.py
python3 tests/test_haircut_surgery.py
```

### Results
All passed:

- `OK test_receipt_determinism`
- `OK test_retrieve_determinism`
- `OK test_haircut_surgery`

These cover:
- deterministic receipts
- deterministic retrieval ranking and bundle expansion behavior
- archive-only haircut surgery (no deletes)

---

## Layer 2 — Product-boundary drift & stability (HTTP-only)

### What’s being tested
We test the **product boundary** (HTTP API), not internal python calls.

The drift benchmark drives the system through a mutation sequence:

1. seed state
2. baseline snapshot
3. writes
4. maintenance ops (rebalance / haircut / compress_children / consolidate)
5. more writes

After each step it records:
- `state_hash`
- eval metrics (MRR / Precision@k / Recall@k) for both modes
- court verdict + failures

### Evidence artifacts
Produced in:
- `benchmark/out/drift.csv`
- `benchmark/out/drift.jsonl`

CSV header + first baseline row:

```text
ts,step,state_hash,court_verdict,court_failures,eval_snapshot_hash,gold_version,k,active_only.mrr,active_only.p_at_k,active_only.r_at_k,bundle_expansion.mrr,bundle_expansion.p_at_k,bundle_expansion.r_at_k
1771110368,baseline,137f235245d0113c30106e5e879de72075f07e6ca23550ff0abd6899f1b95393,PASS,[],af8e3342e5abb6aed89e8215328f4f74dd347bac2980355800da04e9ff7dd77f,gold_queries,5,1.0,0.5,1.0,1.0,0.5,1.0
```

Tail excerpt showing the full maintenance sequence completes with `PASS` verdicts:

```text
maintenance_rebalance ... PASS ... active_only.mrr=1.0
haircut               ... PASS ... active_only.mrr=1.0
compress_children      ... PASS ... active_only.mrr=1.0
consolidate            ... PASS ... active_only.mrr=1.0
writes+10_more         ... PASS ... active_only.mrr=0.3333
```

Interpretation:
- Court verdict remaining `PASS` means the court did not detect regressions against the baseline policy.
- Metric drops on later writes are expected if noise is injected; the key is that maintenance doesn’t crash and the judge stays consistent.

---

## Service boundary hardening notes (why the drift run used to fail)

A real boundary bug was fixed:
- `/memory/maintenance` `maintenance_rebalance` path was 500’ing because `asdict()` was called on a dict.
- Fix: store the dict directly as the `rebalance_receipt`.

Locking + self-test were added for operational safety:
- file lock prevents concurrent write corruption of `state/mind.json`
- `server/self_test.py` supports `RESET_STATE`, `SEED_ONLY`, and `EXPECT_COURT_PASS`.

---

## What is *not* proven (scope limits)

- **Semantic retrieval quality in the general sense** is not proven by a small gold set.
  The court/eval becomes meaningful as `eval/gold/v0.jsonl` is curated with human-labeled witnesses.
- Determinism + auditability + regression protection *are* proven by the tests and drift harness.

---

## Repeatable commands (operator cheat sheet)

Start server:
```bash
pip install fastapi uvicorn pydantic
uvicorn server.app:app --host 127.0.0.1 --port 8089
```

Seed-only (for baseline ritual):
```bash
RESET_STATE=1 SEED_ONLY=1 python3 -m server.self_test
```

Generate baseline (creates `eval/gold/v0_baseline_summary.json`):
```bash
python3 eval/run_eval.py --set-latest v0
python3 eval/run_eval.py --run --gold v0 --k 5
```

Run drift benchmark (server must be running):
```bash
AUTO_BASELINE=1 python3 benchmark/run_drift_benchmark.py
```
