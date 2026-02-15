"""livnium/growth.py 🌿 — GrowthMind v2

Memory-first living index on top of Nova core geometry.

Key idea:
- Store ideas as nodes (text + lattice embedding)
- For each new text, choose best-matching node, then decide:
    merge vs branch vs counter-branch

This v2 fixes the core ambiguity proven in tests:
  tension = abs(polarity) is overloaded.

We instead derive two signals from polarity (polarity-only MVP):
  affinity = max(0, polarity)
  conflict = max(0, -polarity)
  novelty  = 1 - affinity
  tension  = wN*novelty + wC*conflict

Decision:
  if conflict >= counter_threshold -> counter-branch
  elif tension < merge_threshold   -> merge
  else                             -> branch

Om/Lo are used only as *threshold bias* (policy knob), not meaning.
"""

from __future__ import annotations

import hashlib
import json
import random
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Callable, Iterable, Literal, Optional

from ai.encoder import text_to_lattice
from core import verify_conservation
from core.semantic import compute_polarity

GROWTH_PATH = "growth_memory.json"


def clamp01(x: float) -> float:
    return float(max(0.0, min(1.0, x)))


def sha256_hash(text: str) -> str:
    """Generate SHA256 hash of text for audit trail."""
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def generate_interaction_id() -> str:
    """Generate unique interaction ID."""
    return str(uuid.uuid4())


def walk_nodes(node: "GrowthNode") -> Iterable["GrowthNode"]:
    yield node
    for c in node.children:
        yield from walk_nodes(c)


# ---------------------------------------------------------------------
# Dual Anchors: Om and Lo (policy knobs)
# ---------------------------------------------------------------------
class LivniumObserver:
    """Om — stability bias."""

    def __init__(self, anchor=(0, 0, 0)):
        self.name = "Om"
        self.anchor = anchor
        self.bias = 0.0  # positive increases merge threshold

    def bias_merge_threshold(self, node: "GrowthNode") -> float:
        return float(self.bias)


class LivniumLens:
    """Lo — exploration bias."""

    def __init__(self, anchor=(1, 1, 1)):
        self.name = "Lo"
        self.anchor = anchor
        self.bias = 0.0  # positive decreases merge threshold

    def bias_merge_threshold(self, node: "GrowthNode") -> float:
        return float(self.bias)


# ---------------------------------------------------------------------
# Update receipt (deterministic debug truth + audit trail)
# ---------------------------------------------------------------------
@dataclass(frozen=True)
class UpdateReceipt:
    mode: Literal["merge", "branch", "counter"]
    input_text: str

    chosen_node_id: str
    created_node_id: str | None
    parent_id: str | None

    polarity: float
    affinity: float
    conflict: float
    novelty: float
    tension: float

    merge_threshold: float
    counter_threshold: float
    om_bias: float
    lo_bias: float

    conservation_ok: bool
    conservation_delta: float | None

    # Audit trail fields (SHA256 hashing for immutable proof)
    interaction_id: str              # Unique ID for this interaction
    input_hash: str                  # SHA256 of input_text
    timestamp_ms: int                # Unix timestamp in milliseconds
    state_hash_before: str | None    # Hash of state before operation
    state_hash_after: str | None     # Hash of state after operation


# ---------------------------------------------------------------------
# Core node
# ---------------------------------------------------------------------
@dataclass
class GrowthNode:
    id: str
    kind: Literal["belief", "hypothesis", "counter", "evidence"] = "belief"

    text_summary: str = ""
    text_log: list[str] = field(default_factory=list)

    lattice: object | None = None  # LatticeState

    parent_id: str | None = None
    face: str | None = None
    children: list["GrowthNode"] = field(default_factory=list)

    # health / audit
    health: Literal["ok", "drifting"] = "ok"
    status: Literal["active", "archived"] = "active"
    created_step: int = 0
    last_updated_step: int = 0
    maintenance_log: list[dict] = field(default_factory=list)
    bundle_index: list[str] = field(default_factory=list)

    # last computed signals (debug/visualization)
    last_polarity: float = 0.0
    last_tension: float = 0.0

    @staticmethod
    def new(
        text: str,
        *,
        kind: str = "belief",
        parent_id: str | None = None,
        face: str | None = None,
        step: int = 0,
    ) -> "GrowthNode":
        # Deterministic UUID for reproducibility in self-tests
        # We include (text, step, kind) to ensure uniqueness across time/types for same text
        seed_str = f"{text}|{step}|{kind}"
        if parent_id:
            seed_str += f"|{parent_id}"
        if face:
            seed_str += f"|{face}"
            
        node_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, seed_str))
        lat = text_to_lattice(text)
        return GrowthNode(
            id=node_id,
            kind=kind,  # type: ignore
            text_summary=text,
            text_log=[text],
            lattice=lat,
            parent_id=parent_id,
            face=face,
            created_step=int(step),
            last_updated_step=int(step),
        )

    def merge_in(self, text: str, new_lattice, *, alpha: float | None = None) -> None:
        """Append thought to log; keep a stable summary; update lattice by blending weights.

        alpha defaults to 1/(n+1) where n is previous log length.
        """
        self.text_log.append(text)
        # v2 minimal: keep summary as first sentence-ish; you can add consolidation later.
        if not self.text_summary:
            self.text_summary = text

        if alpha is None:
            n = max(1, len(self.text_log))
            alpha = 1.0 / float(n)

        # Deterministic centroid blend on weights while keeping symbol layout stable.
        # We DO NOT rebalance here: conservation is a health signal, and rebalancing
        # would mask drift.
        try:
            a = self.lattice
            b = new_lattice
            a.weights = (1.0 - alpha) * a.weights + alpha * b.weights
            self.lattice = a
        except Exception:
            self.lattice = new_lattice

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "text_summary": self.text_summary,
            "text_log": list(self.text_log),
            "face": self.face,
            "parent_id": self.parent_id,
            "health": self.health,
            "status": self.status,
            "created_step": self.created_step,
            "last_updated_step": self.last_updated_step,
            "maintenance_log": list(self.maintenance_log),
            "bundle_index": list(self.bundle_index),
            "last_polarity": self.last_polarity,
            "last_tension": self.last_tension,
            "children": [c.to_dict() for c in self.children],
        }

    @staticmethod
    def from_dict(data: dict) -> "GrowthNode":
        # Backwards compatibility: old format stored "text"
        text_summary = data.get("text_summary") or data.get("text") or ""
        text_log = data.get("text_log")
        if not isinstance(text_log, list) or not text_log:
            text_log = [text_summary] if text_summary else []

        node = GrowthNode(
            id=str(data.get("id") or uuid.uuid4()),
            kind=data.get("kind", "belief"),
            text_summary=text_summary,
            text_log=text_log,
            lattice=text_to_lattice(text_summary) if text_summary else None,
            parent_id=data.get("parent_id"),
            face=data.get("face"),
            health=data.get("health", "ok"),
            status=data.get("status", "active"),
            created_step=int(data.get("created_step", 0)),
            last_updated_step=int(data.get("last_updated_step", 0)),
            maintenance_log=list(data.get("maintenance_log", [])),
            bundle_index=list(data.get("bundle_index", [])),
            last_polarity=float(data.get("last_polarity", data.get("polarity", 0.0))),
            last_tension=float(data.get("last_tension", data.get("tension", 0.0))),
        )
        node.children = [GrowthNode.from_dict(c) for c in data.get("children", [])]
        return node

    def summary(self, depth: int = 0) -> None:
        indent = "  " * depth
        print(
            f"{indent}- [{self.kind}] {self.text_summary} (log={len(self.text_log)}, children={len(self.children)}, "
            f"pol={self.last_polarity:+.2f}, tension={self.last_tension:.2f}, health={self.health})"
        )
        for c in self.children:
            c.summary(depth + 1)


# ---------------------------------------------------------------------
# The Mind (controller)
# ---------------------------------------------------------------------
@dataclass(frozen=True)
class ConsolidationReceipt:
    node_id: str
    kind: Literal["consolidate"]
    reason: str

    pre_summary: str
    post_summary: str

    pre_sigma: float | None
    post_sigma: float | None

    projection_applied: bool
    projection: str | None


@dataclass(frozen=True)
class HaircutPolicy:
    max_children_per_node: int = 12
    prune_leaf_kinds: list[str] = field(default_factory=lambda: ["evidence", "hypothesis"])
    min_leaf_age_steps: int = 50
    archive_instead_of_delete: bool = True
    merge_sibling_affinity: float = 0.85
    merge_sibling_conflict: float = 0.15
    # compress_children behavior
    compress_enable_hypothesis: bool = False
    max_ops: int = 50


@dataclass(frozen=True)
class HaircutOp:
    op_type: Literal["archive", "merge_siblings", "compress_children"]
    node_ids: list[str]
    details: dict


@dataclass(frozen=True)
class HaircutReceipt:
    policy: dict
    ops: list[HaircutOp]


@dataclass(frozen=True)
class NodeHit:
    node_id: str
    score: float
    status: str
    kind: str
    is_from_bundle: bool
    bundle_id: str | None
    summary: str


class GrowthMind:
    def __init__(
        self,
        seed_text: str = "geometry is the seed of thought",
        *,
        merge_threshold: float = 0.35,
        counter_threshold: float = 0.65,
        wN: float = 1.0,
        wC: float = 1.0,
        polarity_fn: Callable[[object, object], float] | None = None,
        auto_evidence_on_drift: bool = True,
    ):
        self.step = 0
        self.root = GrowthNode.new(seed_text, kind="belief", step=self.step)

        # Derived indexes (not serialized). Rebuilt deterministically.
        self._node_index: dict[str, GrowthNode] = {}
        self._active_ids: set[str] = set()
        self._index_dirty: bool = True
        self.om = LivniumObserver()
        self.lo = LivniumLens()
        self._last_timestamp_ms = 0

        self.merge_threshold = float(merge_threshold)
        self.counter_threshold = float(counter_threshold)
        self.wN = float(wN)
        self.wC = float(wC)

        self.polarity_fn = polarity_fn or (lambda a, b: float(compute_polarity(a, b)))
        self.auto_evidence_on_drift = bool(auto_evidence_on_drift)
        self.lattice_fn = text_to_lattice

        self._reindex()

    def _reindex(self) -> None:
        self._node_index = {}
        self._active_ids = set()
        for n in walk_nodes(self.root):
            self._node_index[n.id] = n
            if n.status == "active":
                self._active_ids.add(n.id)
        self._index_dirty = False

    def _maybe_reindex(self) -> None:
        if self._index_dirty:
            self._reindex()

    def maintenance_rebalance(self, node_id: str, *, reason: str = "manual") -> dict:
        """Explicit projection/repair operation.

        This is where rebalance belongs: as logged maintenance, not hidden in merge.
        Returns a log entry dict.
        """
        node = next((n for n in walk_nodes(self.root) if n.id == node_id), None)
        if node is None or node.lattice is None:
            raise ValueError(f"node not found: {node_id}")

        pre = float(node.lattice.total_sw())
        # Projection onto invariant manifold
        node.lattice.rebalance()
        post = float(node.lattice.total_sw())

        entry = {
            "kind": "maintenance",
            "projection_applied": True,
            "projection": "rebalance",
            "reason": reason,
            "pre_sigma": pre,
            "post_sigma": post,
        }
        node.maintenance_log.append(entry)
        node.health = "ok"
        return entry

    def consolidate(self, node_id: str, *, reason: str = "consolidate", apply_rebalance: bool = False) -> ConsolidationReceipt:
        """Explicit maintenance action: rewrite summary from append-only log and re-embed.

        Deterministic v1 summarizer (no LLM):
        - keep last K log entries
        - join with ' | '
        - truncate to 160 chars

        Optionally applies rebalance (projection) ONLY if logged.
        """
        node = next((n for n in walk_nodes(self.root) if n.id == node_id), None)
        if node is None:
            raise ValueError(f"node not found: {node_id}")

        pre_summary = node.text_summary
        pre_sigma = float(node.lattice.total_sw()) if node.lattice is not None else None

        K = 5
        tail = node.text_log[-K:] if node.text_log else [pre_summary]
        summary = " | ".join(tail)
        if len(summary) > 160:
            summary = summary[:157] + "..."

        node.text_summary = summary
        node.lattice = self.lattice_fn(summary)

        projection_applied = False
        projection = None
        if apply_rebalance and node.lattice is not None:
            # log projection explicitly
            pre = float(node.lattice.total_sw())
            node.lattice.rebalance()
            post = float(node.lattice.total_sw())
            node.maintenance_log.append({
                "kind": "maintenance",
                "projection_applied": True,
                "projection": "rebalance",
                "reason": reason,
                "pre_sigma": pre,
                "post_sigma": post,
            })
            projection_applied = True
            projection = "rebalance"
            node.health = "ok"

        post_sigma = float(node.lattice.total_sw()) if node.lattice is not None else None

        receipt = ConsolidationReceipt(
            node_id=node.id,
            kind="consolidate",
            reason=reason,
            pre_summary=pre_summary,
            post_summary=node.text_summary,
            pre_sigma=pre_sigma,
            post_sigma=post_sigma,
            projection_applied=projection_applied,
            projection=projection,
        )
        node.maintenance_log.append({"kind": "consolidate", **receipt.__dict__})
        return receipt

    def _best_node(self, new_lat) -> GrowthNode:
        # Memory-first: choose max affinity among ACTIVE nodes.
        best = self.root
        best_pol = -1e9
        self._maybe_reindex()
        for node_id in sorted(self._active_ids):  # deterministic iteration
            n = self._node_index.get(node_id)
            if n is None or n.lattice is None:
                continue
            p = float(self.polarity_fn(n.lattice, new_lat))
            if p > best_pol:
                best, best_pol = n, p
        return best

    def _conservation_health(self, *nodes: GrowthNode) -> tuple[bool, float | None]:
        deltas = []
        ok = True
        for n in nodes:
            if n is None or n.lattice is None:
                continue
            total = float(n.lattice.total_sw())
            delta = total - 486.0
            deltas.append(delta)
            if not verify_conservation(n.lattice):
                ok = False
        if not deltas:
            return ok, None
        # report max absolute drift
        return ok, float(max(abs(d) for d in deltas))

    def compute_state_hash(self) -> str:
        """Compute SHA256 hash of current tree state for audit trail.

        Returns deterministic hash based on tree structure, node IDs, and text content.
        """
        state_repr = json.dumps(self.root.to_dict(), sort_keys=True)
        return sha256_hash(state_repr)

    def think(self, text: str) -> tuple[UpdateReceipt, GrowthNode]:
        """Integrate a new text. Returns (receipt, active_node)."""
        # Audit trail: capture state before operation
        state_hash_before = self.compute_state_hash()
        interaction_id = generate_interaction_id()
        input_hash = sha256_hash(text)
        timestamp_ms = int(time.time() * 1000)
        if hasattr(self, "_last_timestamp_ms") and timestamp_ms <= self._last_timestamp_ms:
            timestamp_ms = self._last_timestamp_ms + 1
        self._last_timestamp_ms = timestamp_ms

        self.step += 1
        new_lat = self.lattice_fn(text)

        chosen = self._best_node(new_lat)
        pol = float(self.polarity_fn(chosen.lattice, new_lat)) if chosen.lattice is not None else 0.0
        pol = float(max(-1.0, min(1.0, pol)))

        affinity = clamp01(max(0.0, pol))
        conflict = clamp01(max(0.0, -pol))
        novelty = 1.0 - affinity
        tension = self.wN * novelty + self.wC * conflict

        om_bias = float(self.om.bias_merge_threshold(chosen))
        lo_bias = float(self.lo.bias_merge_threshold(chosen))

        merge_th_eff = clamp01(self.merge_threshold + om_bias - lo_bias)
        counter_th_eff = clamp01(self.counter_threshold)  # fixed in v2 minimal

        created: GrowthNode | None = None
        mode: Literal["merge", "branch", "counter"]

        if conflict >= counter_th_eff:
            mode = "counter"
            face = random.choice(["+X", "-X", "+Y", "-Y", "+Z", "-Z"])
            created = GrowthNode.new(text, kind="counter", parent_id=chosen.id, face=face, step=self.step)
            chosen.children.append(created)
            # index maintenance
            self._index_dirty = True
            self._reindex()
            active = created
        elif tension < merge_th_eff:
            mode = "merge"
            chosen.merge_in(text, new_lat)
            active = chosen
        else:
            mode = "branch"
            face = random.choice(["+X", "-X", "+Y", "-Y", "+Z", "-Z"])
            created = GrowthNode.new(text, kind="hypothesis", parent_id=chosen.id, face=face, step=self.step)
            chosen.children.append(created)
            self._index_dirty = True
            self._reindex()
            active = created

        # annotate chosen with last signals (debug)
        chosen.last_polarity = pol
        chosen.last_tension = float(tension)
        chosen.last_updated_step = int(self.step)

        ok, delta = self._conservation_health(chosen, created)  # health signal only

        # Quarantine tagging + optional evidence child (does not block the update)
        if not ok:
            chosen.health = "drifting"
            if self.auto_evidence_on_drift:
                # attach an evidence node holding the input that caused/observed drift
                ev = GrowthNode.new(
                    f"EVIDENCE: {text}",
                    kind="evidence",
                    parent_id=chosen.id,
                    face="E",
                    step=self.step,
                )
                chosen.children.append(ev)
                self._index_dirty = True
                self._reindex()

        # Audit trail: capture state after operation
        state_hash_after = self.compute_state_hash()

        receipt = UpdateReceipt(
            mode=mode,
            input_text=text,
            chosen_node_id=chosen.id,
            created_node_id=created.id if created else None,
            parent_id=chosen.id if created else None,
            polarity=pol,
            affinity=float(affinity),
            conflict=float(conflict),
            novelty=float(novelty),
            tension=float(tension),
            merge_threshold=float(merge_th_eff),
            counter_threshold=float(counter_th_eff),
            om_bias=om_bias,
            lo_bias=lo_bias,
            conservation_ok=bool(ok),
            conservation_delta=delta,
            # Audit trail fields
            interaction_id=interaction_id,
            input_hash=input_hash,
            timestamp_ms=timestamp_ms,
            state_hash_before=state_hash_before,
            state_hash_after=state_hash_after,
        )

        return receipt, active

    def conserve(self) -> bool:
        stable = True
        for n in walk_nodes(self.root):
            if n.lattice is None:
                continue
            if not verify_conservation(n.lattice):
                stable = False
                break
        return stable

    def show(self) -> None:
        print("\n🌌 Livnium GrowthMind v2 — Cognitive Geometry Tree")
        print(f"🌀 Om bias={self.om.bias} | 🔭 Lo bias={self.lo.bias}")
        self.root.summary()

    def compress_children(self, node_id: str, max_children: int = 8, reason: str = "api") -> HaircutReceipt:
        """Explicit maintenance: compress children of a specific node into a bundle.

        Deterministic rule:
        - target specific node
        - if children > max_children, archive oldest evidence/hypothesis
        - create bundle node
        """
        node = self._node_index.get(node_id)
        if node is None:
            raise ValueError(f"node not found: {node_id}")

        ops: list[HaircutOp] = []
        active_children = [c for c in node.children if c.status == "active"]
        
        # candidates: evidence first; optionally hypothesis; never belief/counter
        candidates = []
        for c in active_children:
            if c.kind in ("belief", "counter"):
                continue
            if c.kind == "evidence":
                candidates.append(c)
            elif c.kind == "hypothesis": 
                # explicit compress allows hypothesis
                candidates.append(c)

        # deterministic ordering: oldest first
        candidates = sorted(candidates, key=lambda n: (n.last_updated_step, n.created_step, n.id))

        # choose oldest so that after adding a bundle node we are within cap
        # (if we have N children, we want N_new <= max. Bundle adds 1. So we keep max-1 non-bundle children.)
        keep_count = max(1, max_children - 1)
        
        # If we don't have enough candidates to reduce count to keep_count, we just compress what we can
        # But determining "need" depends on total active.
        current_count = len(active_children)
        # We need final count <= max_children.
        # Final count = (current_count - num_archived) + 1 (for bundle)
        # So: current_count - num_archived + 1 <= max_children
        # => num_archived >= current_count + 1 - max_children
        
        min_archive_needed = current_count + 1 - max_children
        
        if min_archive_needed <= 0:
            # No compression needed to satisfy strict cap, but if called explicitly, maybe we usually want to bundle?
            # efficient-memory policy: only compress if over cap. 
            # If user explicitly called compress_children, presumably they want to enforce cap.
            # If we are already under cap, we do nothing.
            return HaircutReceipt(policy={"max_children": max_children}, ops=[])

        # Pick exactly enough to meet cap, or all candidates if we can't meet cap
        pick_count = min(len(candidates), min_archive_needed)
        # actually, if we archive, we should archive as much as possible? 
        # Usually 'compress' means "cleanup". Let's archive ALL candidates that are excess.
        # But wait, we want to keep *some* children active usually.
        # The logic in haircut was: pick = candidates[:need] where need = len - (max-1).
        
        pick = candidates[:pick_count]
        
        if not pick:
             return HaircutReceipt(policy={"max_children": max_children}, ops=[])

        # archive picked
        archived_ids = []
        summaries = []
        for c in pick:
            if c.status == "active":
                c.status = "archived"
                self._index_dirty = True
                ops.append(
                    HaircutOp(
                        op_type="archive",
                        node_ids=[c.id],
                        details={
                            "reason": f"compress_children {reason}",
                            "kind": c.kind,
                            "parent_id": node.parent_id,
                            "pre_summary": c.text_summary,
                            "step": self.step,
                        },
                    )
                )
                archived_ids.append(c.id)
                summaries.append(c.text_summary)

        # create bundle node as retrieval handle
        bundle_text = f"BUNDLE[{len(pick)}]:" + ",".join(archived_ids)
        bundle = GrowthNode.new(bundle_text, kind="evidence", parent_id=node.id, face="B", step=self.step)
        bundle.bundle_index = list(archived_ids)
        bundle.text_log = [
            "ARCHIVED_IDS: " + ",".join(archived_ids),
            "ARCHIVED_SUMMARIES: " + " | ".join(summaries),
        ]
        bundle.text_summary = bundle_text
        node.children.append(bundle)
        self._index_dirty = True
        self._reindex()

        ops.append(
            HaircutOp(
                op_type="compress_children",
                node_ids=[node.id] + archived_ids + [bundle.id],
                details={
                    "parent_id": node.id,
                    "archived_child_ids": archived_ids,
                    "bundle_node_id": bundle.id,
                    "pre_active_children": len(active_children),
                    "post_active_children": len([c for c in node.children if c.status == 'active']),
                    "bundle_summary": bundle.text_summary,
                    "step": self.step,
                },
            )
        )
        
        rec = HaircutReceipt(policy={"max_children": max_children, "reason": reason}, ops=ops)
        node.maintenance_log.append({"kind": "compress", "ops": [asdict(o) for o in ops]})
        return rec

    def haircut(self, policy: HaircutPolicy | None = None) -> HaircutReceipt:
        """Explicit structural maintenance: prune/archive/merge with a receipt.

        Deterministic rules:
        - never deletes belief nodes
        - never merges counter into belief
        - archives instead of deleting
        """
        policy = policy or HaircutPolicy()
        ops: list[HaircutOp] = []

        def archive(node: GrowthNode, reason: str):
            if node.status == "archived":
                return
            node.status = "archived"
            self._index_dirty = True
            # do not immediately rebuild in loops; caller may rebuild once
            ops.append(
                HaircutOp(
                    op_type="archive",
                    node_ids=[node.id],
                    details={
                        "reason": reason,
                        "kind": node.kind,
                        "parent_id": node.parent_id,
                        "pre_summary": node.text_summary,
                        "pre_log_tail": node.text_log[-3:],
                        "step": self.step,
                    },
                )
            )

        # 1) Prune/Archive dead leaves
        for node in sorted(list(walk_nodes(self.root)), key=lambda n: n.id):
            if len(ops) >= policy.max_ops:
                break
            if node.kind == "belief":
                continue
            if node.status != "active":
                continue
            if node.children:
                continue
            age = self.step - int(node.last_updated_step)
            if node.kind in set(policy.prune_leaf_kinds) and age >= policy.min_leaf_age_steps:
                # Don't auto-archive "hypothesis" leaves by TTL; keep them unless explicitly merged.
                # Evidence leaves can be TTL-pruned safely.
                if node.kind == "evidence":
                    archive(node, reason=f"leaf_ttl age={age}")

        # 2) Compress children if a node has too many ACTIVE children
        for parent in sorted(list(walk_nodes(self.root)), key=lambda n: n.id):
            if len(ops) >= policy.max_ops:
                break
            active_children = [c for c in parent.children if c.status == "active"]
            if len(active_children) <= policy.max_children_per_node:
                continue

            # candidates: evidence first; optionally hypothesis; never belief/counter
            candidates = []
            for c in active_children:
                if c.kind in ("belief", "counter"):
                    continue
                if c.kind == "evidence":
                    candidates.append(c)
                elif c.kind == "hypothesis" and policy.compress_enable_hypothesis:
                    candidates.append(c)

            # deterministic ordering: oldest first
            candidates = sorted(candidates, key=lambda n: (n.last_updated_step, n.created_step, n.id))

            # choose oldest so that after adding a bundle node we are within cap
            need = len(active_children) - max(1, policy.max_children_per_node - 1)
            pick = candidates[:need]
            if pick:
                # archive picked
                archived_ids = []
                summaries = []
                for c in pick:
                    archive(c, reason=f"compress_children parent={parent.id}")
                    archived_ids.append(c.id)
                    summaries.append(c.text_summary)

                # create bundle node as retrieval handle
                # Bundle node is an *index handle* to archived children.
                bundle_text = f"BUNDLE[{len(pick)}]:" + ",".join(archived_ids)
                bundle = GrowthNode.new(bundle_text, kind="evidence", parent_id=parent.id, face="B", step=self.step)
                bundle.bundle_index = list(archived_ids)
                # store deterministic compact logs
                bundle.text_log = [
                    "ARCHIVED_IDS: " + ",".join(archived_ids),
                    "ARCHIVED_SUMMARIES: " + " | ".join(summaries),
                ]
                bundle.text_summary = bundle_text
                parent.children.append(bundle)
                self._index_dirty = True
                self._reindex()

                ops.append(
                    HaircutOp(
                        op_type="compress_children",
                        node_ids=[parent.id] + archived_ids + [bundle.id],
                        details={
                            "parent_id": parent.id,
                            "archived_child_ids": archived_ids,
                            "bundle_node_id": bundle.id,
                            "pre_active_children": len(active_children),
                            "post_active_children": len([c for c in parent.children if c.status == 'active']),
                            "bundle_summary": bundle.text_summary,
                            "step": self.step,
                        },
                    )
                )

        # 3) Merge siblings (simple deterministic pass)
        for parent in sorted(list(walk_nodes(self.root)), key=lambda n: n.id):
            if len(ops) >= policy.max_ops:
                break
            active_children = [c for c in parent.children if c.status == "active"]
            if len(active_children) < 2:
                continue

            # try merge pairs in deterministic order
            active_children = sorted(active_children, key=lambda n: n.id)
            for i in range(len(active_children)):
                if len(ops) >= policy.max_ops:
                    break
                a = active_children[i]
                if a.kind == "counter":
                    continue
                for j in range(i + 1, len(active_children)):
                    b = active_children[j]
                    if b.kind == "counter":
                        continue
                    if a.kind == "belief" or b.kind == "belief":
                        # only merge beliefs with beliefs under strict conditions; skip in v1
                        continue
                    if a.lattice is None or b.lattice is None:
                        continue
                    p = float(self.polarity_fn(a.lattice, b.lattice))
                    affinity = clamp01(max(0.0, p))
                    conflict = clamp01(max(0.0, -p))
                    if affinity >= policy.merge_sibling_affinity and conflict <= policy.merge_sibling_conflict:
                        # merge b into a, archive b
                        pre_a_log = len(a.text_log)
                        for t in b.text_log:
                            a.text_log.append(t)
                        a.text_summary = a.text_summary or b.text_summary
                        a.last_updated_step = self.step
                        archive(b, reason=f"merged_into {a.id}")
                        ops.append(
                            HaircutOp(
                                op_type="merge_siblings",
                                node_ids=[a.id, b.id],
                                details={
                                    "parent_id": parent.id,
                                    "polarity": p,
                                    "affinity": affinity,
                                    "conflict": conflict,
                                    "a_log_pre": pre_a_log,
                                    "a_log_post": len(a.text_log),
                                },
                            )
                        )
                        break

        receipt = HaircutReceipt(policy=policy.__dict__, ops=ops)
        # log receipt at root for audit
        self.root.maintenance_log.append({"kind": "haircut", "ops": [asdict(o) for o in ops], "policy": policy.__dict__})
        return receipt

    def retrieve(self, query: str, *, k: int = 5, expand_bundles: bool = False) -> list[NodeHit]:
        """Deterministic retrieval ranking.

        - searches active nodes only by default
        - bundles are returned as pointers unless expand_bundles=True
        - read-only: does not mutate tree
        """
        self._maybe_reindex()
        query_lat = self.lattice_fn(query)

        kind_rank = {"belief": 0, "counter": 1, "hypothesis": 2, "evidence": 3}

        candidates: list[tuple[GrowthNode, bool, str | None]] = []
        # (node, is_from_bundle, bundle_id)

        for node_id in sorted(self._active_ids):
            n = self._node_index.get(node_id)
            if n is None:
                continue
            candidates.append((n, False, None))

        if expand_bundles:
            # Expand bundles from active set (deterministic order: bundle_index order)
            # We do NOT unarchive; we just include archived children as candidates.
            id_map = self._node_index
            for n, _, _ in list(candidates):
                if n.face == "B" and n.bundle_index:
                    for cid in n.bundle_index:
                        child = id_map.get(cid)
                        if child is None:
                            continue
                        candidates.append((child, True, n.id))

        hits: list[NodeHit] = []
        for n, from_bundle, bundle_id in candidates:
            if n.lattice is None:
                continue
            score = float(self.polarity_fn(n.lattice, query_lat))
            hits.append(
                NodeHit(
                    node_id=n.id,
                    score=score,
                    status=n.status,
                    kind=n.kind,
                    is_from_bundle=from_bundle,
                    bundle_id=bundle_id,
                    summary=n.text_summary,
                )
            )

        # Deterministic sort: score desc, kind rank, last_updated_step desc, id
        # Precompute last_updated lookup
        last_updated = {nid: n.last_updated_step for nid, n in self._node_index.items()}

        def sort_key(h: NodeHit):
            return (
                -h.score,
                kind_rank.get(h.kind, 99),
                -last_updated.get(h.node_id, 0),
                h.node_id,
            )

        hits.sort(key=sort_key)
        return hits[: int(k)]

    def save(self, path: str = GROWTH_PATH) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.root.to_dict(), f, indent=2)

    def load(self, path: str = GROWTH_PATH) -> None:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.root = GrowthNode.from_dict(data)
        self._index_dirty = True
        self._reindex()
