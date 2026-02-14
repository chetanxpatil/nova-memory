from __future__ import annotations

import os
import re
import sys
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import asdict
from io import StringIO
from pathlib import Path
from typing import Any, Dict, List, Tuple

from livnium.growth import HaircutPolicy

# Reuse eval harness snapshot encoding to keep one canonical schema.
from eval.run_eval import make_snapshot, resolve_gold_path, load_gold, run as eval_run, _court as eval_court  # type: ignore


def _now_ms() -> int:
    import time

    return int(time.time() * 1000)


def _receipt(kind: str, op: str, params: Dict[str, Any]) -> Dict[str, Any]:
    return {"kind": kind, "op": op, "ts_ms": _now_ms(), "params": params}


def _mind_from_snapshot(snap: dict):
    from livnium.growth import GrowthMind, GrowthNode

    mind = GrowthMind(seed_text="seed", polarity_fn=None, auto_evidence_on_drift=False)
    # Replace root and step; rebuild indexes.
    mind.root = GrowthNode.from_dict(snap)
    mind.step = int(snap.get("__meta__", {}).get("step", 0))
    mind._reindex()
    return mind


def _ensure_mind(state: Dict[str, Any], *, seed_text: str | None = None):
    snap = state.get("mind_snapshot") or {}
    if snap:
        return _mind_from_snapshot(snap)

    # Empty state: create seed mind with default polarity.
    from livnium.growth import GrowthMind

    st = seed_text or "seed"
    mind = GrowthMind(seed_text=st, polarity_fn=None, auto_evidence_on_drift=False)
    mind._reindex()
    return mind


def _update_state_from_mind(state: Dict[str, Any], mind) -> None:
    state["mind_snapshot"] = make_snapshot(mind)


def op_write(state: Dict[str, Any], *, text: str, meta: Dict[str, Any], seed_text: str | None, dry_run: bool) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    mind = _ensure_mind(state, seed_text=seed_text)

    desired_kind = str(meta.get("kind") or "")
    params = {"text": text, "meta": meta, "seed_text": seed_text, "dry_run": dry_run}
    r = _receipt("write", "memory.write", params)

    def apply_kind_override(node) -> None:
        # Optional: override kind on newly created node only.
        # We keep it conservative: do not mutate existing node kind on merge.
        if desired_kind and node is not None:
            try:
                if node.created_step == mind.step:
                    node.kind = desired_kind
            except Exception:
                pass

    if dry_run:
        receipt, active = mind.think(text)
        apply_kind_override(active)
        r["update_receipt"] = asdict(receipt)
        r["active_node_id"] = active.id
        r["state_transition"] = "noop"
        return state, r

    receipt, active = mind.think(text)
    apply_kind_override(active)
    r["update_receipt"] = asdict(receipt)
    r["active_node_id"] = active.id
    r["state_transition"] = "applied"

    state.setdefault("ledger", []).append(r)
    _update_state_from_mind(state, mind)
    return state, r


def op_retrieve(state: Dict[str, Any], *, query: str, k: int, expand_bundles: bool) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    mind = _ensure_mind(state)
    r = _receipt("retrieve", "memory.retrieve", {"query": query, "k": k, "expand_bundles": expand_bundles})

    hits = mind.retrieve(query, k=k, expand_bundles=expand_bundles)
    out = []
    for h in hits:
        out.append(
            {
                "node_id": h.node_id,
                "summary": h.summary,
                "score": float(h.score),
                "is_from_bundle": bool(h.is_from_bundle),
                "kind": h.kind,
                "status": h.status,
                "bundle_id": h.bundle_id,
            }
        )

    r["hit_count"] = len(out)
    return out, r


def op_maintenance(state: Dict[str, Any], *, op: str, params: Dict[str, Any], dry_run: bool) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    mind = _ensure_mind(state)
    r = _receipt("maintenance", f"memory.maintenance.{op}", {**params, "dry_run": dry_run})

    if op == "consolidate":
        node_id = str(params.get("node_id") or mind.root.id)
        reason = str(params.get("reason") or "api")
        apply_rebalance = bool(params.get("apply_rebalance", False))
        if not dry_run:
            creceipt = mind.consolidate(node_id=node_id, reason=reason, apply_rebalance=apply_rebalance)
            r["consolidation_receipt"] = asdict(creceipt)
    elif op == "maintenance_rebalance":
        node_id = str(params.get("node_id") or mind.root.id)
        reason = str(params.get("reason") or "api")
        if not dry_run:
            mrec = mind.maintenance_rebalance(node_id=node_id, reason=reason)
            # maintenance_rebalance returns a plain dict (already JSONable)
            r["rebalance_receipt"] = mrec
    elif op == "haircut":
        # Accept a policy dict; merge with defaults.
        pol = params.get("policy") or {}
        policy = HaircutPolicy(
            max_children_per_node=int(pol.get("max_children_per_node", 12)),
            prune_leaf_kinds=list(pol.get("prune_leaf_kinds", ["evidence", "hypothesis"])),
            min_leaf_age_steps=int(pol.get("min_leaf_age_steps", 10_000)),
            archive_instead_of_delete=bool(pol.get("archive_instead_of_delete", True)),
            merge_sibling_affinity=float(pol.get("merge_sibling_affinity", 0.85)),
            merge_sibling_conflict=float(pol.get("merge_sibling_conflict", 0.15)),
            compress_enable_hypothesis=bool(pol.get("compress_enable_hypothesis", False)),
            max_ops=int(pol.get("max_ops", 200)),
        )
        if not dry_run:
            hrec = mind.haircut(policy)
            r["haircut_receipt"] = asdict(hrec)
    elif op == "compress_children":
        node_id = str(params.get("node_id") or mind.root.id)
        reason = str(params.get("reason") or "api")
        max_children = int(params.get("max_children", 8))
        if not dry_run:
            crec = mind.compress_children(node_id=node_id, max_children=max_children, reason=reason)
            r["compress_receipt"] = asdict(crec)
    else:
        raise ValueError(f"Unknown maintenance op: {op}")

    if dry_run:
        r["state_transition"] = "noop"
        return state, r

    r["state_transition"] = "applied"
    state.setdefault("ledger", []).append(r)
    _update_state_from_mind(state, mind)
    return state, r


def op_eval(state: Dict[str, Any], *, gold_version: str, k: int) -> Tuple[Dict[str, Any], Dict[str, str]]:
    mind = _ensure_mind(state)

    # Gold selection: "latest" means follow pointer.
    gv = None if gold_version in ("latest", "") else gold_version
    gold_path = resolve_gold_path(gv)
    gold_rows = load_gold(gv)
    if not gold_rows:
        raise ValueError(f"Gold set empty or missing: {gold_path}")

    # Snapshot hash: derived from current in-memory snapshot
    snap = make_snapshot(mind)
    import json, hashlib

    snap_hash = hashlib.sha256(json.dumps(snap, sort_keys=True).encode("utf-8")).hexdigest()
    summary = eval_run(mind, gold_rows, k=k, gold_version=(gv or "latest"), snapshot_hash=snap_hash)

    artifacts = {
        "gold_path": str(gold_path),
        "summary_json": str((Path(__file__).resolve().parents[1] / "eval" / "out" / "summary.json").resolve()),
        "diff_jsonl": str((Path(__file__).resolve().parents[1] / "eval" / "out" / "diff.jsonl").resolve()),
        "results_jsonl": str((Path(__file__).resolve().parents[1] / "eval" / "out" / "results.jsonl").resolve()),
    }
    return summary, artifacts


def _parse_court_output(text: str) -> List[Dict[str, Any]]:
    """Parse court failure messages into structured failures.

    Expected formats:
    - RuleA active_win regression: active_only mrr_mean=0.3333 < baseline 1.0000 - tol 0.0500
    - RuleC precision floor violated: bundle_expansion overall precision@k_mean=0.4000 < 0.0500
    - RuleB archived_needed violated: bundle_expansion recall@k_mean=0.6000 < active_only recall@k_mean=0.8000
    """
    failures: List[Dict[str, Any]] = []
    lines = text.splitlines()

    # Patterns for different rule formats
    rule_a_pattern = re.compile(
        r"^-?\s*(?P<rule>\w+)\s+(?P<tag>\w+)\s+regression:\s+"
        r"(?P<mode>\w+)\s+(?P<metric>\w+)=(?P<current>[0-9.]+)\s*<\s*baseline\s+(?P<baseline>[0-9.]+)"
        r"(?:\s*-\s*tol\s+(?P<tol>[0-9.]+))?",
        re.IGNORECASE
    )

    rule_c_pattern = re.compile(
        r"^-?\s*(?P<rule>\w+)\s+precision\s+floor\s+violated:\s+"
        r"(?P<mode>\w+)\s+overall\s+(?P<metric>[\w@]+)=(?P<current>[0-9.]+)\s*<\s*(?P<threshold>[0-9.]+)",
        re.IGNORECASE
    )

    rule_b_pattern = re.compile(
        r"^-?\s*(?P<rule>\w+)\s+(?P<tag>\w+)\s+violated:\s+"
        r"bundle_expansion\s+(?P<metric>[\w@]+)=(?P<be_val>[0-9.]+)\s*<\s*active_only\s+[\w@]+=(?P<ao_val>[0-9.]+)",
        re.IGNORECASE
    )

    # Pattern for offending qids
    qid_pattern = re.compile(r"(?:active_win hurt queries|archived_needed misses):\s*\[(.*?)\]")

    current_failure: Dict[str, Any] | None = None

    for line in lines:
        line = line.strip()

        # Try Rule A pattern
        m = rule_a_pattern.match(line)
        if m:
            cur = float(m.group("current"))
            base = float(m.group("baseline"))
            tol = float(m.group("tol")) if m.group("tol") else None
            current_failure = {
                "rule": m.group("rule"),
                "tag": m.group("tag"),
                "mode": m.group("mode"),
                "metric": f"{m.group('mode')}.{m.group('metric')}",
                "baseline": base,
                "current": cur,
                "delta": cur - base,
                "threshold": tol,
                "message": line.lstrip("- "),
                "offending_qids": []
            }
            failures.append(current_failure)
            continue

        # Try Rule C pattern
        m = rule_c_pattern.match(line)
        if m:
            cur = float(m.group("current"))
            thresh = float(m.group("threshold"))
            current_failure = {
                "rule": m.group("rule"),
                "tag": None,
                "mode": m.group("mode"),
                "metric": f"{m.group('mode')}.{m.group('metric')}",
                "baseline": None,
                "current": cur,
                "delta": cur - thresh,
                "threshold": thresh,
                "message": line.lstrip("- "),
                "offending_qids": []
            }
            failures.append(current_failure)
            continue

        # Try Rule B pattern
        m = rule_b_pattern.match(line)
        if m:
            be_val = float(m.group("be_val"))
            ao_val = float(m.group("ao_val"))
            current_failure = {
                "rule": m.group("rule"),
                "tag": m.group("tag"),
                "mode": "bundle_expansion",
                "metric": f"bundle_expansion.{m.group('metric')}",
                "baseline": ao_val,
                "current": be_val,
                "delta": be_val - ao_val,
                "threshold": None,
                "message": line.lstrip("- "),
                "offending_qids": []
            }
            failures.append(current_failure)
            continue

        # Check for offending qids
        m = qid_pattern.search(line)
        if m and current_failure:
            qids_str = m.group(1)
            qids = [q.strip().strip("'\"") for q in qids_str.split(",") if q.strip()]
            current_failure["offending_qids"].extend(qids)

    return failures


def op_court(
    state: Dict[str, Any],
    *,
    gold_version: str,
    baseline: str,
    k: int,
    tol_mrr: float,
    precision_floor: float,
    require_archived_improvement: bool,
) -> Tuple[str, List[Dict[str, Any]]]:
    """Return (verdict, structured_failures)."""

    # Ensure eval artifacts exist by running eval first
    summary, _ = op_eval(state, gold_version=gold_version, k=k)

    root = Path(__file__).resolve().parents[1]
    out_summary = root / "eval" / "out" / "summary.json"
    out_diff = root / "eval" / "out" / "diff.jsonl"

    gv = None if gold_version in ("latest", "") else gold_version
    gold_path = resolve_gold_path(gv)

    # Baseline resolution: "latest" => use same version as gold
    bv = None if baseline in ("latest", "") else baseline
    baseline_ver = bv or (gv or "v0")
    baseline_path = root / "eval" / "gold" / f"{baseline_ver}_baseline_summary.json"

    # Call court; it prints and raises SystemExit on failure.
    if not baseline_path.exists():
        return "FAIL", [{
            "rule": "baseline_missing",
            "tag": None,
            "mode": None,
            "metric": None,
            "baseline": None,
            "current": None,
            "delta": None,
            "threshold": None,
            "message": f"baseline_missing: {baseline_path}",
            "offending_qids": []
        }]

    # Capture stdout/stderr to parse court output
    captured_out = StringIO()
    captured_err = StringIO()

    try:
        with redirect_stdout(captured_out), redirect_stderr(captured_err):
            eval_court(
                out_summary,
                out_diff,
                gold_path,
                baseline_path,
                tol_active_mrr=float(tol_mrr),
                precision_floor=float(precision_floor),
                require_archived=bool(require_archived_improvement),
            )
    except SystemExit as e:
        # Court failed - parse the output
        output = captured_out.getvalue() + "\n" + captured_err.getvalue()
        failures = _parse_court_output(output)

        # If parsing found nothing, provide fallback
        if not failures:
            failures = [{
                "rule": "court_failed",
                "tag": None,
                "mode": None,
                "metric": None,
                "baseline": None,
                "current": None,
                "delta": None,
                "threshold": None,
                "message": f"court_failed: exit={getattr(e, 'code', 1)}",
                "offending_qids": []
            }]

        # Also try to extract offending qids from diff.jsonl if not captured in parsing
        if not any(f.get("offending_qids") for f in failures):
            try:
                import json
                offending_qids = []
                for line in out_diff.read_text().splitlines():
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    if row.get("status") in ("hurt", "helped"):
                        qid = row.get("query_id")
                        if qid:
                            offending_qids.append(qid)
                if offending_qids and failures:
                    failures[0]["offending_qids"] = offending_qids
            except Exception:
                pass

        return "FAIL", failures

    return "PASS", []
