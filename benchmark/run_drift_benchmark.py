#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

BASE = os.environ.get("NOVA_BASE_URL", "http://127.0.0.1:8089")
PUBLIC_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = PUBLIC_DIR / "benchmark" / "out"
OUT_DIR.mkdir(parents=True, exist_ok=True)

GOLD = os.environ.get("NOVA_GOLD", "v0")
K = int(os.environ.get("NOVA_K", "5"))
AUTO_BASELINE = os.environ.get("AUTO_BASELINE", "0") == "1"


def post(path: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = Request(
        BASE + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def get(path: str) -> dict:
    with urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def reset_state_seed_only() -> None:
    """Reset mind.json and seed alpha/beta/gamma using server.self_test.

    This keeps benchmark seeding consistent with the official self-test script.
    """

    env = os.environ.copy()
    env["RESET_STATE"] = "1"
    env["SEED_ONLY"] = "1"
    subprocess.check_call(["python3", "-m", "server.self_test"], cwd=str(PUBLIC_DIR), env=env)


    subprocess.check_call(["python3", "eval/run_eval.py", "--run", "--gold", GOLD, "--k", str(K)], cwd=str(PUBLIC_DIR))


def maybe_gen_gold() -> None:
    if os.environ.get("GEN_GOLD", "0") == "1":
        print("Generating gold set from seeded state...")
        # Copy server state to snapshot for run_eval
        state_path = PUBLIC_DIR / "state" / "mind.json"
        snap_path = PUBLIC_DIR / "eval" / "snapshot.json"
        if state_path.exists():
            import json
            state = json.loads(state_path.read_text())
            snap = state.get("mind_snapshot") or {}
            snap_path.write_text(json.dumps(snap, indent=2))
            print(f"Extracted snapshot from {state_path} -> {snap_path}")
        
        subprocess.check_call(["python3", "eval/run_eval.py", "--gen-gold", "--gold", GOLD], cwd=str(PUBLIC_DIR))


def maybe_make_baseline() -> None:
    if not AUTO_BASELINE:
        return
    subprocess.check_call(["python3", "eval/run_eval.py", "--set-latest", GOLD], cwd=str(PUBLIC_DIR))
    subprocess.check_call(["python3", "eval/run_eval.py", "--run", "--gold", GOLD, "--k", str(K)], cwd=str(PUBLIC_DIR))


def extract_metrics(summary: dict) -> dict:
    """Extract stable scalar metrics from eval summary.

    Our eval summary shape is:
      summary['modes'][mode]['overall']['mrr_mean'|'precision@k_mean'|'recall@k_mean']
    """

    out: dict[str, float] = {}
    try:
        for mode in ("active_only", "bundle_expansion"):
            overall = summary.get("modes", {}).get(mode, {}).get("overall", {})
            out[f"{mode}.mrr"] = float(overall.get("mrr_mean", 0.0))
            out[f"{mode}.p_at_k"] = float(overall.get("precision@k_mean", 0.0))
            out[f"{mode}.r_at_k"] = float(overall.get("recall@k_mean", 0.0))
    except Exception:
        pass
    return out


@dataclass
class Step:
    name: str
    action: callable


def snapshot(step_name: str) -> dict:
    health = get("/health")
    evalr = post("/memory/eval", {"gold_version": GOLD, "k": K})
    courtr = post(
        "/memory/court",
        {
            "gold_version": GOLD,
            "baseline": GOLD,
            "k": K,
            "tolerance_active_mrr": 0.05,
            "precision_floor": 0.05,
        },
    )

    summary = evalr.get("summary", {})
    metrics = extract_metrics(summary)

    failures = courtr.get("failures", []) or []
    f0 = failures[0] if failures else {}

    row = {
        "ts": int(time.time()),
        "step": step_name,
        "state_hash": health.get("state_hash", ""),
        "court_verdict": courtr.get("verdict", "FAIL"),
        # raw failures (JSON) retained for audit
        "court_failures": json.dumps(failures, ensure_ascii=False),
        # demo-grade first failure flattening
        "court_rule": f0.get("rule", ""),
        "court_tag": f0.get("tag", ""),
        "court_mode": f0.get("mode", ""),
        "court_metric": f0.get("metric", ""),
        "court_baseline": f0.get("baseline", ""),
        "court_current": f0.get("current", ""),
        "court_delta": f0.get("delta", ""),
        "court_threshold": f0.get("threshold", ""),
        "court_offending_qids": ",".join(f0.get("offending_qids", []) or []),
        "eval_snapshot_hash": summary.get("snapshot_hash", ""),
        "gold_version": summary.get("gold_version", ""),
        "k": summary.get("k", K),
        **metrics,
    }
    return row


def write_memory(text: str, kind: str = "belief") -> None:
    post("/memory/write", {"text": text, "meta": {"kind": kind}})


def maintenance(op: str, params: dict | None = None) -> None:
    post("/memory/maintenance", {"op": op, "params": params or {}, "dry_run": False})


def main() -> None:
    # 1) Reset + deterministic seed (alpha/beta/gamma)
    reset_state_seed_only()

    # Optional: add extra seed set for more realistic baseline
    extra_seed = int(os.environ.get("EXTRA_SEED", "20"))
    for i in range(extra_seed):
        write_memory(f"seed_fact_{i}: this is stable memory item {i}", kind="belief")

    # 1.5) Generate gold set from seeded state (optional)
    maybe_gen_gold()

    # 2) Baseline creation (optional automation)
    maybe_make_baseline()

    # 3) Drift steps
    steps = [
        Step("baseline", lambda: None),
        Step("writes+10", lambda: [write_memory(f"new_fact_{i}: update {i}") for i in range(10)]),
        Step("maintenance_rebalance", lambda: maintenance("maintenance_rebalance")),
        Step("haircut", lambda: maintenance("haircut")),
        Step("compress_children", lambda: maintenance("compress_children")),
        Step("consolidate", lambda: maintenance("consolidate")),
        Step("writes+10_more", lambda: [write_memory(f"more_fact_{i}: update2 {i}") for i in range(10)]),
    ]

    jsonl_path = OUT_DIR / "drift.jsonl"
    csv_path = OUT_DIR / "drift.csv"

    if jsonl_path.exists():
        jsonl_path.unlink()

    rows: list[dict] = []
    for s in steps:
        s.action()
        row = snapshot(s.name)
        rows.append(row)
        with jsonl_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(row)

    fieldnames = list(rows[0].keys()) if rows else []
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    print("\nWrote:")
    print(" -", jsonl_path)
    print(" -", csv_path)


if __name__ == "__main__":
    main()
