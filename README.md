# Nova Cognitive Datastore

**Regression testing and audit trails for AI memory systems**

Nova is a quality control layer for stateful AI applications. It provides deterministic receipts, regression testing, and explainable failures for memory operations — like CI/CD for vector databases.

---

## What Nova Does

Most vector databases (Pinecone, Weaviate, Chroma) give you **storage and retrieval**. Nova gives you **quality gates and audit trails**.

### Core Features

1. **Regression Court** — Catches memory drift before production
   - Define "correct" behavior with a gold query set
   - Court evaluates every state change against baseline
   - Blocks promotion if quality regresses

2. **Deterministic Receipts** — Every operation produces hash-verifiable proof
   - What changed
   - When it changed
   - State hash before and after
   - Full audit trail for compliance

3. **Explainable Failures** — When quality breaks, know exactly why
   ```json
   {
     "rule": "RuleA",
     "tag": "active_win",
     "metric": "active_only.mrr_mean",
     "baseline": 1.0,
     "current": 0.3333,
     "delta": -0.6667,
     "offending_qids": ["q_alpha_lattice"]
   }
   ```

4. **Safe Maintenance Operations** — Archive-only pruning, compression, rebalancing
   - No destructive deletes
   - Operations are reversible
   - Quality preserved through changes

---

## The Problem Nova Solves

**Without Nova:**
```
Engineer: "Our RAG quality dropped"
Team: "When? Which queries? Why?"
Engineer: "No idea. Users are complaining."
```

**With Nova:**
```
Court: "FAIL - RuleA: active_win MRR dropped 1.0 → 0.33"
Court: "Offending queries: q_alpha_lattice"
Court: "State hash: 5442c9c... → c30819c..."
Engineer: "Got it. I can debug this."
```

---

## Architecture

```
┌─────────────────────────────────────┐
│   Your Application (RAG/Agent)      │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│      Nova Memory OS (HTTP API)      │
│  • Deterministic writes             │
│  • Regression court                 │
│  • Maintenance operations           │
│  • Audit receipts                   │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│    Memory State (mind.json)         │
│  • Tree-structured nodes            │
│  • Lattice embeddings               │
│  • Maintenance logs                 │
└─────────────────────────────────────┘
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install fastapi uvicorn pydantic
```

### 2. Start Server
```bash
python3 -m uvicorn server.app:app --host 127.0.0.1 --port 8089
```

### 3. Health Check
```bash
curl -s http://127.0.0.1:8089/health
```

### 4. Write Memory
```bash
curl -X POST http://127.0.0.1:8089/memory/write \
  -H "Content-Type: application/json" \
  -d '{"text": "geometry is the foundation of thought"}'
```

### 5. Run Court (Regression Test)
```bash
curl -X POST http://127.0.0.1:8089/memory/court \
  -H "Content-Type: application/json" \
  -d '{"gold_version":"v0","baseline":"v0","k":5}' | jq
```

---

## API Endpoints

### Memory Operations
- `POST /memory/write` — Add new memory (with deterministic receipt)
- `POST /memory/retrieve` — Query memory (with ranked results)
- `POST /memory/maintenance` — Run maintenance (rebalance, haircut, compress, consolidate)

### Quality Gates
- `POST /memory/eval` — Evaluate current state against gold set
- `POST /memory/court` — Regression test with explainable pass/fail

### System
- `GET /health` — Health check with current state hash

---

## Testing & Validation

### Run Unit Tests
```bash
# Determinism proofs
python3 tests/test_receipt_determinism.py
python3 tests/test_retrieve_determinism.py
python3 tests/test_haircut_surgery.py

# All tests
pytest tests/
```

### Run Drift Benchmark (Stability Test)
```bash
# Generates CSV showing stability through maintenance operations
AUTO_BASELINE=1 NOVA_GOLD=v0 python3 benchmark/run_drift_benchmark.py

# Output: benchmark/out/drift.csv
# Shows: PASS through maintenance → FAIL on noise injection
```

Expected output:
```csv
step,court_verdict,court_rule,court_tag,baseline,current,delta
baseline,PASS,,,,
maintenance_rebalance,PASS,,,,
haircut,PASS,,,,
compress_children,PASS,,,,
writes+10_more,FAIL,RuleA,active_win,1.0,0.333,-0.667
```

---

## Key Concepts

### Deterministic Receipts
Every write produces a frozen receipt object:
```python
UpdateReceipt(
    mode="merge",               # merge | branch | counter
    chosen_node_id="...",
    polarity=0.85,
    tension=0.15,
    conservation_ok=True,       # Health signal
    conservation_delta=0.002
)
```

State changes are hash-verifiable:
```python
state_hash_before = "5442c9c..."
# ... perform operations ...
state_hash_after = "c30819c..."
```

### Regression Court
Court evaluates memory against a gold query set:

**Gold Set** (`eval/gold/v0.jsonl`):
```json
{"query_id": "q_alpha", "query_text": "lattice geometry", "tags": ["active_win"], "expected_hits": ["node_xyz"]}
{"query_id": "q_beta", "query_text": "compressed evidence", "tags": ["archived_needed"], "expected_hits": ["bundle_abc"]}
```

**Court Rules**:
- **RuleA**: active_win queries must not regress (MRR tolerance)
- **RuleC**: bundle_expansion must meet precision floor
- **RuleB**: archived_needed queries must improve with bundle expansion

**Verdict**:
- `PASS` → Safe to promote to production
- `FAIL` → Structured explanation of what broke

### Maintenance Operations

**Rebalance** — Project lattice weights onto invariant manifold
```bash
curl -X POST http://127.0.0.1:8089/memory/maintenance \
  -d '{"op":"maintenance_rebalance","params":{"node_id":"root"}}'
```

**Haircut** — Archive old evidence nodes, compress children into bundles
```bash
curl -X POST http://127.0.0.1:8089/memory/maintenance \
  -d '{"op":"haircut","params":{"policy":{"max_children_per_node":12}}}'
```

**Compress Children** — Bundle archived nodes for retrieval
```bash
curl -X POST http://127.0.0.1:8089/memory/maintenance \
  -d '{"op":"compress_children","params":{"node_id":"root","max_children":8}}'
```

**Consolidate** — Rewrite node summary from append-only log
```bash
curl -X POST http://127.0.0.1:8089/memory/maintenance \
  -d '{"op":"consolidate","params":{"node_id":"root"}}'
```

---

## Project Structure

```
nova/
├── livnium/              # Core memory engine (GrowthMind v2)
│   └── growth.py         # Memory operations, maintenance, retrieval
├── server/               # HTTP API boundary
│   ├── app.py           # FastAPI endpoints
│   ├── ops.py           # Operation handlers + court parsing
│   ├── schemas.py       # Request/response models (CourtFailure, etc.)
│   └── state_store.py   # JSON state persistence + locking
├── eval/                 # Evaluation harness + court
│   ├── run_eval.py      # Gold set evaluation + regression court
│   └── gold/            # Gold query sets (v0.jsonl, baselines)
├── benchmark/            # Drift stability benchmark
│   ├── run_drift_benchmark.py  # HTTP-only client
│   └── out/             # drift.csv, drift.jsonl
├── tests/                # Correctness proofs
│   ├── test_receipt_determinism.py
│   ├── test_retrieve_determinism.py
│   └── test_haircut_surgery.py
├── core/                 # Shared utilities
│   ├── semantic.py      # Polarity computation
│   ├── lattice.py       # Geometric embedding
│   └── audit.py         # Receipt validation
├── ai/                   # Embedding layer
│   └── encoder.py       # text_to_lattice()
└── state/                # Persistent state
    └── mind.json        # Current memory state
```

---

## Recent Updates

**SHA256 Audit Trail** (Feb 2026)
- Every interaction now includes hash-verifiable cryptographic hashes
- Unique interaction IDs, input hashes, state before/after
- Full audit chain for compliance and debugging
- See [AUDIT_TRAIL.md](AUDIT_TRAIL.md) for details

## Use Cases

### 1. Production RAG Systems
**Problem**: Search quality degrades after document updates
**Solution**: Run court before deploying new embeddings

### 2. Long-Running AI Agents
**Problem**: Conversation quality drops after 10K interactions
**Solution**: Court catches drift, maintenance operations restore quality

### 3. Regulated AI Applications (Healthcare, Finance, Legal)
**Problem**: Need audit trail for compliance
**Solution**: Deterministic receipts + state hashes = verifiable audit log

### 4. AI Infrastructure Teams
**Problem**: Need testing story for agent memory
**Solution**: Integrate Nova court as CI/CD gate

---

## Documentation

- **[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** — Court failure explanation overview
- **[COURT_IMPROVEMENTS.md](COURT_IMPROVEMENTS.md)** — Technical details on structured failures
- **[walkthrough.md](walkthrough.md)** — Verification walkthrough (proofs + evidence)
- **[benchmark/IMPROVED_OUTPUT_EXAMPLE.md](benchmark/IMPROVED_OUTPUT_EXAMPLE.md)** — CSV output examples

---

## Current Status

**Correctness**: ✅ Tests pass, receipts work, court works
**Functionality**: ✅ Memory operations, maintenance, retrieval, regression testing
**Production Readiness**: ⚠️ MVP — needs larger gold set, performance testing, auth
**Market Validation**: 🔄 Early stage — seeking customers with RAG drift pain

---

## What Makes Nova Different

| Vector Databases (Pinecone, Weaviate) | Nova |
|----------------------------------------|------|
| Storage + retrieval | Quality gates + audit trails |
| Silent drift | Explainable regressions |
| No regression testing | Built-in promotion court |
| Async logs | Deterministic receipts |
| Manual validation | Automated quality checks |

**Tagline**: "CI/CD for AI memory systems"

---

## Limitations & Future Work

### Current Limitations
- **Small gold set** (3 queries) — needs 50-100 for statistical robustness
- **Toy embeddings** (lattice geometry) — can swap for sentence-transformers or OpenAI
- **No scalability testing** — tested at ~100 nodes, not 100K+
- **No auth/rate-limiting** — localhost MVP only
- **No competitive benchmarks** — no comparison to Pinecone/Weaviate

### Roadmap
1. **Grow gold set** to 50-100 queries (diverse tags, real workload)
2. **Add naive baseline comparison** (BM25 or cosine) to prove value
3. **Integrate production embeddings** (sentence-transformers plug-in)
4. **Performance benchmarks** (10K+ nodes, 100+ qps)
5. **Add "top competing nodes" to failures** (court becomes debugger)
6. **Customer validation** (find 5 companies with RAG drift pain)

---

## License

See [LICENSE](LICENSE) file.
**TL;DR**: Personal and educational use only. No commercial use or redistribution without permission.

---

## Citation

If you reference this work, please cite:

```
Nova Cognitive Datastore
Regression Testing and Audit Trails for AI Memory Systems
2025
```

---

## Contact

For questions, collaboration, or commercial licensing inquiries, please open an issue on GitHub.

---

**Built with**: Python, FastAPI, deterministic geometry, and a belief that AI memory should be testable.
