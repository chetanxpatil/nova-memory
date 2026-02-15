#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

BASE_URL="${NOVA_BASE_URL:-http://127.0.0.1:8089}"
STATE_PATH="${NOVA_STATE_PATH:-$ROOT_DIR/state/mind.json}"

echo "== Nova audit trail verification =="
echo "ROOT: $ROOT_DIR"
echo "BASE_URL: $BASE_URL"
echo "STATE_PATH: $STATE_PATH"

# 0) Health check
python3 - <<PY
import json, sys
from urllib.request import urlopen
base="$BASE_URL"
try:
    with urlopen(base+"/health", timeout=3) as r:
        obj=json.loads(r.read().decode('utf-8'))
    assert obj.get('ok') is True
    print("health ok state_hash=", obj.get('state_hash'))
except Exception as e:
    print("ERROR: server not reachable at /health. Start it with:\n  python3 -m uvicorn server.app:app --host 127.0.0.1 --port 8089", file=sys.stderr)
    raise
PY

# 1) API audit fields present + continuity across two writes
python3 - <<PY
import json
from urllib.request import Request, urlopen

BASE="$BASE_URL"

def post(path, payload):
    data=json.dumps(payload).encode('utf-8')
    req=Request(BASE+path, data=data, headers={'Content-Type':'application/json'}, method='POST')
    with urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode('utf-8'))

r1=post('/memory/write', {'text':'verify write 1', 'meta':{'kind':'belief'}})
r2=post('/memory/write', {'text':'verify write 2', 'meta':{'kind':'belief'}})
ur1=r1['receipt']['update_receipt']
ur2=r2['receipt']['update_receipt']
need={'interaction_id','input_hash','timestamp_ms','state_hash_before','state_hash_after'}
assert need.issubset(set(ur1.keys())), f"missing fields in write1: {need-set(ur1.keys())}"
assert need.issubset(set(ur2.keys())), f"missing fields in write2: {need-set(ur2.keys())}"
assert ur1['state_hash_after']==ur2['state_hash_before'], 'continuity failed: op1.after != op2.before'
assert int(ur2['timestamp_ms']) >= int(ur1['timestamp_ms']), 'timestamp monotonicity failed'
print('api audit fields ok + continuity ok')
PY

# 2) Persistence: audit fields present in state ledger
python3 - <<PY
import json
from pathlib import Path
p=Path("$STATE_PATH")
state=json.loads(p.read_text())
ledger=state.get('ledger',[])
assert ledger, 'ledger empty'
ur=ledger[-1].get('update_receipt',{})
need={'interaction_id','input_hash','timestamp_ms','state_hash_before','state_hash_after'}
assert need.issubset(set(ur.keys())), f"ledger missing: {need-set(ur.keys())}"
print('persistence ok: ledger[-1].update_receipt has all audit fields')
PY

# 3) Server-level behavior checks (STRICT: court must PASS)
python3 - <<PY
import json, sys
from urllib.request import Request, urlopen

BASE="$BASE_URL"

def post(path, payload):
    data=json.dumps(payload).encode('utf-8')
    req=Request(BASE+path, data=data, headers={'Content-Type':'application/json'}, method='POST')
    with urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))

# retrieve works
r = post('/memory/retrieve', {'query':'verify', 'k':5, 'expand_bundles': False})
assert r.get('ok') is True and isinstance(r.get('hits'), list)

# maintenance works (safe op)
m = post('/memory/maintenance', {'op':'consolidate', 'params':{}, 'dry_run': False})
assert m.get('ok') is True

# eval returns expected summary shape
E = post('/memory/eval', {'gold_version':'v0', 'k': 5})
assert E.get('ok') is True
summ = E.get('summary', {})
# minimal shape check
_ = summ.get('modes', {}).get('active_only', {}).get('overall', {}).get('mrr_mean', None)
assert _ is not None, 'eval summary missing active_only.overall.mrr_mean'

# court must PASS
C = post('/memory/court', {'gold_version':'v0', 'baseline':'v0', 'k': 5})
verdict = C.get('verdict')
if verdict != 'PASS':
    print('COURT_FAIL_RESPONSE:', json.dumps(C, indent=2)[:4000], file=sys.stderr)
assert verdict == 'PASS', f"court verdict expected PASS, got {verdict}"
print('server-level: retrieve/maintenance/eval/court PASS')
PY

# 4) Engine/unit tests
python3 tests/test_audit_trail.py
python3 tests/test_receipt_determinism.py
python3 tests/test_retrieve_determinism.py
python3 tests/test_haircut_surgery.py

# 4) Optional drift benchmark
if [[ "${RUN_BENCHMARK:-0}" == "1" ]]; then
  echo "RUN_BENCHMARK=1: running drift benchmark"
  AUTO_BASELINE=${AUTO_BASELINE:-1} NOVA_GOLD=${NOVA_GOLD:-v0} python3 benchmark/run_drift_benchmark.py
fi

echo "✅ VERIFY_AUDIT_TRAIL PASS"
