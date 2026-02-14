from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8089"

PUBLIC_DIR = Path(__file__).resolve().parents[1]
STATE_PATH = PUBLIC_DIR / "state" / "mind.json"

RESET_STATE = os.environ.get("RESET_STATE", "0") == "1"
SEED_ONLY = os.environ.get("SEED_ONLY", "0") == "1"
EXPECT_COURT_PASS = os.environ.get("EXPECT_COURT_PASS", "0") == "1"


def post(path: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = Request(
        BASE + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def get(path: str) -> dict:
    with urlopen(BASE + path, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def reset_state_file() -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text('{"version":1,"mind_snapshot":{},"ledger":[]}\n', encoding="utf-8")


def seed_memories() -> None:
    # Deterministic seed set (keep stable!)
    post("/memory/write", {"seed_text": "seed", "text": "alpha memory", "meta": {"kind": "belief"}})
    post("/memory/write", {"text": "beta memory", "meta": {"kind": "belief"}})
    post("/memory/write", {"text": "gamma memory", "meta": {"kind": "belief"}})


def main() -> None:
    if RESET_STATE:
        reset_state_file()
        print("state reset:", str(STATE_PATH))

    h0 = get("/health")
    assert h0.get("ok") is True
    print("health:", h0["state_hash"])

    seed_memories()
    print("seeded memories")

    if SEED_ONLY:
        print("\nSEED_ONLY=1 set — stopping after seeding.")
        return

    r = post("/memory/retrieve", {"query": "alpha", "k": 5, "expand_bundles": False})
    assert r.get("ok") is True and isinstance(r.get("hits"), list)
    print("retrieve hits:", len(r["hits"]))

    m = post("/memory/maintenance", {"op": "consolidate", "params": {}, "dry_run": False})
    assert m.get("ok") is True
    print("maintenance:", m["state_hash"])

    e = post("/memory/eval", {"gold_version": "v0", "k": 5})
    assert e.get("ok") is True and "summary" in e
    print("eval ok")

    c = post("/memory/court", {"gold_version": "v0", "baseline": "v0", "k": 5})
    assert "verdict" in c
    print("court verdict:", c["verdict"])

    if EXPECT_COURT_PASS:
        assert c["verdict"] == "PASS", f"Expected PASS but got {c['verdict']}"

    if c["verdict"] == "FAIL" and not EXPECT_COURT_PASS:
        print("court note: FAIL is expected until baseline exists and gold is curated.")

    print("\nSELF-TEST PASS")


if __name__ == "__main__":
    main()
