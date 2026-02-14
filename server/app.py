from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .schemas import (
    CourtFailure,
    CourtReq,
    CourtResp,
    EvalReq,
    EvalResp,
    MaintenanceReq,
    MaintenanceResp,
    RetrieveHit,
    RetrieveReq,
    RetrieveResp,
    WriteReq,
    WriteResp,
)
from .state_store import JsonStateStore
from . import ops

APP_NAME = "nova-memory-service"

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = os.environ.get("NOVA_STATE_PATH", str((ROOT / "state" / "mind.json").resolve()))

store = JsonStateStore(os.path.abspath(STATE_PATH))

app = FastAPI(title=APP_NAME, version="0.1.0")

# Local-only MVP: permissive CORS for easy demo.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    state = store.load()
    return {"ok": True, "state_hash": store.hash(state)}


@app.post("/memory/write", response_model=WriteResp)
def memory_write(req: WriteReq):
    with store.load_locked():
        state = store.load()
        state, receipt = ops.op_write(state, text=req.text, meta=req.meta, seed_text=req.seed_text, dry_run=req.dry_run)
        state_hash = store.hash(state) if req.dry_run else store.save(state)
        root_id = (state.get("mind_snapshot") or {}).get("id") or "root"
    return WriteResp(ok=True, receipt=receipt, root_id=root_id, state_hash=state_hash)


@app.post("/memory/retrieve", response_model=RetrieveResp)
def memory_retrieve(req: RetrieveReq):
    state = store.load()
    hits, _ = ops.op_retrieve(state, query=req.query, k=req.k, expand_bundles=req.expand_bundles)
    return RetrieveResp(ok=True, hits=[RetrieveHit(**h) for h in hits], state_hash=store.hash(state))


@app.post("/memory/maintenance", response_model=MaintenanceResp)
def memory_maintenance(req: MaintenanceReq):
    with store.load_locked():
        state = store.load()
        state, receipt = ops.op_maintenance(state, op=req.op, params=req.params, dry_run=req.dry_run)
        state_hash = store.hash(state) if req.dry_run else store.save(state)
    return MaintenanceResp(ok=True, receipt=receipt, state_hash=state_hash)


@app.post("/memory/eval", response_model=EvalResp)
def memory_eval(req: EvalReq):
    state = store.load()
    summary, artifacts = ops.op_eval(state, gold_version=req.gold_version, k=req.k)
    return EvalResp(ok=True, summary=summary, artifacts=artifacts, state_hash=store.hash(state))


@app.post("/memory/court", response_model=CourtResp)
def memory_court(req: CourtReq):
    state = store.load()
    verdict, failures = ops.op_court(
        state,
        gold_version=req.gold_version,
        baseline=req.baseline,
        k=req.k,
        tol_mrr=req.tolerance_active_mrr,
        precision_floor=req.precision_floor,
        require_archived_improvement=req.require_archived_improvement,
    )
    ok = verdict == "PASS"
    # Convert dict failures to CourtFailure models
    structured_failures = [CourtFailure(**f) for f in failures]
    return CourtResp(ok=ok, verdict=verdict, failures=structured_failures, state_hash=store.hash(state))
