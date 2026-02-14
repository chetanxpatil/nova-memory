from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class WriteReq(BaseModel):
    seed_text: Optional[str] = None
    text: str
    meta: Dict[str, Any] = Field(default_factory=dict)
    dry_run: bool = False


class WriteResp(BaseModel):
    ok: bool
    receipt: Dict[str, Any]
    root_id: str
    state_hash: str


class RetrieveReq(BaseModel):
    query: str
    k: int = 5
    expand_bundles: bool = False


class RetrieveHit(BaseModel):
    node_id: str
    summary: str
    score: float
    is_from_bundle: bool = False
    kind: str | None = None
    status: str | None = None
    bundle_id: str | None = None


class RetrieveResp(BaseModel):
    ok: bool
    hits: List[RetrieveHit]
    state_hash: str


class MaintenanceReq(BaseModel):
    op: Literal["consolidate", "haircut", "compress_children", "maintenance_rebalance"]
    params: Dict[str, Any] = Field(default_factory=dict)
    dry_run: bool = False


class MaintenanceResp(BaseModel):
    ok: bool
    receipt: Dict[str, Any]
    state_hash: str


class EvalReq(BaseModel):
    gold_version: str = "latest"
    k: int = 5


class EvalResp(BaseModel):
    ok: bool
    summary: Dict[str, Any]
    artifacts: Dict[str, str]
    state_hash: str


class CourtReq(BaseModel):
    gold_version: str = "latest"
    baseline: str = "latest"
    k: int = 5
    tolerance_active_mrr: float = 0.05
    precision_floor: float = 0.05
    require_archived_improvement: bool = True


class CourtFailure(BaseModel):
    """Structured court failure with explainable details."""
    rule: str
    tag: Optional[str] = None
    metric: Optional[str] = None
    mode: Optional[str] = None
    baseline: Optional[float] = None
    current: Optional[float] = None
    delta: Optional[float] = None
    threshold: Optional[float] = None
    message: str = ""
    offending_qids: List[str] = Field(default_factory=list)


class CourtResp(BaseModel):
    ok: bool
    verdict: Literal["PASS", "FAIL"]
    failures: List[CourtFailure] = Field(default_factory=list)
    state_hash: str
