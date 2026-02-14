# NOVA Retrieval Eval Harness

Deterministic retrieval quality gate.

## Files
- `gold_queries.jsonl`: frozen gold query set (version-control this)
- `snapshot.json`: deterministic snapshot of corpus used for eval
- `run_eval.py`: runs retrieval in multiple modes and computes metrics

## Workflow
1) Create a snapshot of the current mind/corpus.
2) Fill `expected_hits` in `gold_queries.jsonl` using node_ids from snapshot.
3) Run evaluation and track regressions.

## Commands
```bash
cd <repo_root>
python3 eval/run_eval.py --make-snapshot
python3 eval/run_eval.py --run --k 5
```

Outputs: `eval/out/results.jsonl`, `eval/out/summary.json`
