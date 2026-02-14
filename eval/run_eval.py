#!/usr/bin/env python3
"""Deterministic retrieval evaluation harness.

Modes:
- active_only: expand_bundles=False
- bundle_expansion: expand_bundles=True

This harness is designed to be run against a frozen snapshot.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

# local imports
import sys
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from livnium.growth import GrowthMind, GrowthNode, HaircutPolicy

HERE = Path(__file__).resolve().parent
GOLD_DIR = HERE / "gold"
GOLD_DIR.mkdir(exist_ok=True)
GOLD_LATEST_PTR = GOLD_DIR / "latest.jsonl"
SNAPSHOT = HERE / "snapshot.json"
OUTDIR = HERE / "out"
OUTDIR.mkdir(exist_ok=True)


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_text(p.read_text())


def precision_at_k(hits: list[str], gold: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top = hits[:k]
    if not top:
        return 0.0
    return sum(1 for h in top if h in gold) / float(len(top))


def recall_at_k(hits: list[str], gold: set[str], k: int) -> float:
    if not gold:
        return 0.0
    top = hits[:k]
    return sum(1 for h in top if h in gold) / float(len(gold))


def mrr(hits: list[str], gold: set[str]) -> float:
    for i, h in enumerate(hits, start=1):
        if h in gold:
            return 1.0 / float(i)
    return 0.0


def resolve_gold_path(version: str | None) -> Path:
    """Resolve gold set path.

    If version is None, use GOLD_LATEST_PTR which points to a versioned jsonl.
    """
    if version:
        return GOLD_DIR / f"{version}.jsonl"
    if GOLD_LATEST_PTR.exists():
        ptr = json.loads(GOLD_LATEST_PTR.read_text())
        target = ptr.get("_pointer")
        if target:
            return GOLD_DIR / target
    # fallback
    return GOLD_DIR / "v0.jsonl"


def load_gold(version: str | None) -> list[dict]:
    rows = []
    path = resolve_gold_path(version)
    if not path.exists():
        return rows
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def build_demo_mind() -> GrowthMind:
    """Create a deterministic demo mind/corpus for quick eval runs.

    Uses the real polarity_fn (compute_polarity) so retrieval quality is meaningful.
    """
    mind = GrowthMind(seed_text="seed", auto_evidence_on_drift=False)
    p = mind.root

    # add children
    nodes = [
        GrowthNode.new("alpha", kind="belief", parent_id=p.id, step=1),
        GrowthNode.new("beta", kind="hypothesis", parent_id=p.id, step=2),
        GrowthNode.new("gamma", kind="evidence", parent_id=p.id, step=3),
    ]
    for i, n in enumerate(nodes):
        n.last_updated_step = 10 + i
    p.children.extend(nodes)

    # add evidence leaves to trigger a bundle
    for i in range(12):
        c = GrowthNode.new(f"ev{i}", kind="evidence", parent_id=p.id, step=i)
        c.created_step = i
        c.last_updated_step = i
        p.children.append(c)

    mind.step = 100
    mind._reindex()
    mind.haircut(HaircutPolicy(max_children_per_node=8, min_leaf_age_steps=10_000, max_ops=200))
    mind._reindex()
    return mind


def make_snapshot(mind: GrowthMind) -> dict:
    snap = mind.root.to_dict()
    snap["__meta__"] = {
        "step": mind.step,
    }
    return snap


def load_snapshot() -> dict:
    return json.loads(SNAPSHOT.read_text())


def mind_from_snapshot(snap: dict) -> GrowthMind:
    # Create a mind and replace root; rebuild indexes
    mind = GrowthMind(seed_text="seed", auto_evidence_on_drift=False)
    mind.root = GrowthNode.from_dict(snap)
    mind.step = int(snap.get("__meta__", {}).get("step", 0))
    mind._reindex()
    return mind


def run(mind: GrowthMind, gold_rows: list[dict], k: int, *, gold_version: str, snapshot_hash: str) -> dict:
    modes = {
        "active_only": False,
        "bundle_expansion": True,
    }

    results_path = OUTDIR / "results.jsonl"
    if results_path.exists():
        results_path.unlink()

    # metrics accumulator: mode -> group -> lists
    summaries = {m: {"overall": {"p@k": [], "r@k": [], "mrr": []}, "by_tag": {}} for m in modes}

    diff_path = OUTDIR / "diff.jsonl"
    if diff_path.exists():
        diff_path.unlink()

    for row in gold_rows:
        qid = row.get("query_id") or row.get("qid")
        qtext = row.get("query_text") or row.get("query")
        tags = list(row.get("tags", []) or [])
        gold = set((row.get("expected_hits", []) or []) + (row.get("expected_any_of", []) or []))

        topk_by_mode: dict[str, list[str]] = {}
        best_rank_by_mode: dict[str, int | None] = {}
        hit_at_k_by_mode: dict[str, bool] = {}

        for mode, expand in modes.items():
            hits = mind.retrieve(qtext, k=max(k, 50), expand_bundles=expand)
            hit_ids = [h.node_id for h in hits]
            topk = hit_ids[:k]
            topk_by_mode[mode] = topk

            # best rank (1-based) of any gold hit
            best_rank = None
            for i, hid in enumerate(hit_ids, start=1):
                if hid in gold:
                    best_rank = i
                    break
            best_rank_by_mode[mode] = best_rank
            hit_at_k_by_mode[mode] = any(h in gold for h in topk)

            metrics = {
                "precision@k": precision_at_k(hit_ids, gold, k),
                "recall@k": recall_at_k(hit_ids, gold, k),
                "mrr": mrr(hit_ids, gold),
            }

            summaries[mode]["overall"]["p@k"].append(metrics["precision@k"])
            summaries[mode]["overall"]["r@k"].append(metrics["recall@k"])
            summaries[mode]["overall"]["mrr"].append(metrics["mrr"])

            for tag in tags:
                summaries[mode]["by_tag"].setdefault(tag, {"p@k": [], "r@k": [], "mrr": []})
                summaries[mode]["by_tag"][tag]["p@k"].append(metrics["precision@k"])
                summaries[mode]["by_tag"][tag]["r@k"].append(metrics["recall@k"])
                summaries[mode]["by_tag"][tag]["mrr"].append(metrics["mrr"])

            stability_hash = sha256_text(json.dumps(topk))

            out_row = {
                "gold_version": gold_version,
                "snapshot_hash": snapshot_hash,
                "query_id": qid,
                "query_text": qtext,
                "tags": tags,
                "mode": mode,
                "k": k,
                "metrics": metrics,
                "stability_hash": stability_hash,
                "hits": [asdict(h) for h in hits[:k]],
            }
            with results_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(out_row) + "\n")

        # diff row comparing the two modes
        a = "active_only"
        b = "bundle_expansion"
        best_a = best_rank_by_mode.get(a)
        best_b = best_rank_by_mode.get(b)

        helped = False
        hurt = False
        if best_a is None and best_b is not None:
            helped = True
        elif best_a is not None and best_b is None:
            hurt = True
        elif best_a is not None and best_b is not None:
            helped = best_b < best_a
            hurt = best_b > best_a

        status = "same"
        if helped:
            status = "helped"
        elif hurt:
            status = "hurt"

        new_hits = [h for h in topk_by_mode[b] if h not in set(topk_by_mode[a])]

        diff_row = {
            "gold_version": gold_version,
            "snapshot_hash": snapshot_hash,
            "query_id": qid,
            "query_text": qtext,
            "tags": tags,
            "k": k,
            "best_rank_active_only": best_a,
            "best_rank_bundle_expansion": best_b,
            "hit_active_only": hit_at_k_by_mode.get(a, False),
            "hit_bundle_expansion": hit_at_k_by_mode.get(b, False),
            "status": status,
            "new_hits_by_expansion": new_hits,
            "topk_active_only": topk_by_mode[a],
            "topk_bundle_expansion": topk_by_mode[b],
        }
        with diff_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(diff_row) + "\n")

    summary = {"k": k, "gold_version": gold_version, "snapshot_hash": snapshot_hash, "modes": {}}

    def agg(lst):
        return float(sum(lst) / max(1, len(lst)))

    for mode in modes:
        overall = summaries[mode]["overall"]
        out_mode = {
            "overall": {
                "precision@k_mean": agg(overall["p@k"]),
                "recall@k_mean": agg(overall["r@k"]),
                "mrr_mean": agg(overall["mrr"]),
                "n_queries": len(overall["p@k"]),
            },
            "by_tag": {},
        }
        for tag, d in summaries[mode]["by_tag"].items():
            out_mode["by_tag"][tag] = {
                "precision@k_mean": agg(d["p@k"]),
                "recall@k_mean": agg(d["r@k"]),
                "mrr_mean": agg(d["mrr"]),
                "n_queries": len(d["p@k"]),
            }

        summary["modes"][mode] = out_mode

    (OUTDIR / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def _load_json(p: Path) -> dict:
    return json.loads(p.read_text())


def _load_jsonl(p: Path) -> list[dict]:
    rows = []
    if not p.exists():
        return rows
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def _court(summary_path: Path, diff_path: Path, gold_path: Path, baseline_path: Path,
           *, tol_active_mrr: float, precision_floor: float, require_archived: bool) -> None:
    if not summary_path.exists():
        raise SystemExit(f"Court requires summary.json. Missing: {summary_path}")
    if not diff_path.exists():
        raise SystemExit(f"Court requires diff.jsonl. Missing: {diff_path}")
    if not gold_path.exists():
        raise SystemExit(f"Court requires gold file. Missing: {gold_path}")
    if not baseline_path.exists():
        raise SystemExit(f"Court requires baseline summary. Missing: {baseline_path}")

    summ = _load_json(summary_path)
    base = _load_json(baseline_path)
    diff_rows = _load_jsonl(diff_path)
    gold_rows = _load_jsonl(gold_path)

    # Tag discovery from gold file (authoritative)
    tags = set()
    for r in gold_rows:
        for t in (r.get("tags") or []):
            tags.add(t)

    failures: list[str] = []

    def get_metric(blob: dict, mode: str, group: str, metric: str, tag: str | None = None):
        m = blob["modes"][mode]
        if group == "overall":
            return m["overall"][metric]
        if group == "by_tag":
            if not tag:
                raise ValueError("tag required")
            return m["by_tag"][tag][metric]
        raise ValueError(group)

    # RULE C: precision floor overall for bundle_expansion
    cur_p = get_metric(summ, "bundle_expansion", "overall", "precision@k_mean")
    if cur_p < precision_floor:
        failures.append(f"RuleC precision floor violated: bundle_expansion overall precision@k_mean={cur_p:.4f} < {precision_floor:.4f}")

    # RULE A: active_win must not regress on active_only MRR beyond tolerance
    if "active_win" in tags:
        if "active_win" in summ["modes"]["active_only"]["by_tag"] and "active_win" in base["modes"]["active_only"]["by_tag"]:
            cur = get_metric(summ, "active_only", "by_tag", "mrr_mean", tag="active_win")
            b = get_metric(base, "active_only", "by_tag", "mrr_mean", tag="active_win")
            if cur < b - tol_active_mrr:
                failures.append(f"RuleA active_win regression: active_only mrr_mean={cur:.4f} < baseline {b:.4f} - tol {tol_active_mrr:.4f}")
        else:
            failures.append("RuleA active_win present in gold tags but missing in summary by_tag (no queries tagged or tag mismatch)")

    # RULE B: bundle expansion must help archived_needed (>= recall)
    if require_archived and "archived_needed" in tags:
        if "archived_needed" in summ["modes"]["active_only"]["by_tag"] and "archived_needed" in summ["modes"]["bundle_expansion"]["by_tag"]:
            r_a = get_metric(summ, "active_only", "by_tag", "recall@k_mean", tag="archived_needed")
            r_b = get_metric(summ, "bundle_expansion", "by_tag", "recall@k_mean", tag="archived_needed")
            if r_b < r_a:
                failures.append(f"RuleB archived_needed violated: bundle_expansion recall@k_mean={r_b:.4f} < active_only recall@k_mean={r_a:.4f}")
        else:
            failures.append("RuleB archived_needed present in gold tags but missing in summary by_tag (no queries tagged or tag mismatch)")

    # Explain failures with relevant qids from diff.jsonl
    def qids_for(tag: str, predicate):
        out = []
        for r in diff_rows:
            if tag not in (r.get("tags") or []):
                continue
            if predicate(r):
                out.append(r.get("query_id"))
        return out

    if failures:
        print("COURT FAIL")
        for msg in failures:
            print("-", msg)

        if "active_win" in tags:
            hurt_q = qids_for("active_win", lambda r: r.get("status") == "hurt")
            if hurt_q:
                print(f"  active_win hurt queries: {hurt_q}")

        if "archived_needed" in tags:
            miss_q = qids_for("archived_needed", lambda r: (not r.get("hit_bundle_expansion", False)))
            if miss_q:
                print(f"  archived_needed misses under expansion: {miss_q}")

        raise SystemExit(2)

    print("COURT PASS")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--make-snapshot", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--court", action="store_true", help="Run Promotion Court checks after eval (fails nonzero on regression)")
    ap.add_argument("--baseline", type=str, default=None, help="Baseline gold version to compare against (default: current gold_version)")
    ap.add_argument("--tolerance-active-mrr", type=float, default=0.05)
    ap.add_argument("--precision-floor", type=float, default=0.05)
    ap.add_argument("--require-archived-improvement", action="store_true", default=True,
                    help="If archived_needed exists, require bundle_expansion recall@k >= active_only recall@k")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--use-demo", action="store_true", help="Use built-in demo mind instead of snapshot (ids will change each run)")
    ap.add_argument("--gold", type=str, default=None, help="Gold version to use (e.g., v0). Default: latest pointer")
    ap.add_argument("--set-latest", type=str, default=None, help="Set latest pointer to a gold version (e.g., v0)")
    ap.add_argument("--gen-gold", action="store_true", help="Generate expected_hits in the selected gold file from snapshot top-1 (bootstrap only)")
    args = ap.parse_args()

    if args.set_latest:
        (GOLD_DIR / "latest.jsonl").write_text(json.dumps({"_pointer": f"{args.set_latest}.jsonl"}) + "\n")
        print(f"Set latest gold -> {args.set_latest}")

    if args.make_snapshot:
        mind = build_demo_mind()
        snap = make_snapshot(mind)
        SNAPSHOT.write_text(json.dumps(snap, indent=2))
        print(f"Wrote snapshot: {SNAPSHOT}")

        # also dump helpful node ids
        ids = []
        def walk(d):
            ids.append((d.get('id'), d.get('kind'), d.get('status'), d.get('text_summary')))
            for c in d.get('children', []):
                walk(c)
        walk(snap)
        (OUTDIR / "snapshot_ids.json").write_text(json.dumps(ids, indent=2))
        print(f"Wrote ids: {OUTDIR/'snapshot_ids.json'}")

    if args.gen_gold:
        if not SNAPSHOT.exists():
            raise SystemExit(f"No snapshot found. Run --make-snapshot first: {SNAPSHOT}")
        snap = load_snapshot()
        mind = mind_from_snapshot(snap)

        gold_path = resolve_gold_path(args.gold)
        gold_rows = load_gold(args.gold)
        if not gold_rows:
            raise SystemExit(f"Gold set empty. Add query rows first in: {gold_path}")

        new_rows = []
        for row in gold_rows:
            qtext = row["query_text"]
            hits = mind.retrieve(qtext, k=1, expand_bundles=False)
            exp = [hits[0].node_id] if hits else []
            row2 = dict(row)
            row2["expected_hits"] = exp
            new_rows.append(row2)

        gold_path.write_text("\n".join(json.dumps(r) for r in new_rows) + "\n")
        print(f"Wrote gold expected_hits from snapshot (bootstrap): {gold_path}")

    if args.run or args.court:
        gold_path = resolve_gold_path(args.gold)
        gold = load_gold(args.gold)
        if not gold:
            raise SystemExit(f"Gold set empty. Edit: {gold_path}")

        if args.use_demo:
            mind = build_demo_mind()
        else:
            if not SNAPSHOT.exists():
                raise SystemExit(f"No snapshot found. Run --make-snapshot first: {SNAPSHOT}")
            snap = load_snapshot()
            mind = mind_from_snapshot(snap)

        snapshot_hash = sha256_file(SNAPSHOT) if SNAPSHOT.exists() else "no_snapshot"
        gold_version = (args.gold or json.loads(GOLD_LATEST_PTR.read_text()).get('_pointer','v0.jsonl').replace('.jsonl',''))

        summary = run(mind, gold, k=int(args.k), gold_version=gold_version, snapshot_hash=snapshot_hash)

        # Only write baseline when explicitly running eval (not court-only)
        if args.run and not args.court:
            baseline_path = GOLD_DIR / f"{gold_version}_baseline_summary.json"
            baseline_path.write_text(json.dumps(summary, indent=2))

        print(json.dumps(summary, indent=2))

        if args.court:
            # baseline version defaults to current gold_version
            baseline_ver = args.baseline or gold_version
            baseline_path = GOLD_DIR / f"{baseline_ver}_baseline_summary.json"
            _court(
                OUTDIR / "summary.json",
                OUTDIR / "diff.jsonl",
                gold_path,
                baseline_path,
                tol_active_mrr=float(args.tolerance_active_mrr),
                precision_floor=float(args.precision_floor),
                require_archived=bool(args.require_archived_improvement),
            )


if __name__ == "__main__":
    main()
