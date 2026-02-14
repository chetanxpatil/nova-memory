from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict

from .lock import file_lock


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


DEFAULT_STATE: Dict[str, Any] = {
    "version": 1,
    # Stored as a GrowthNode.to_dict() snapshot (plus __meta__), see eval/run_eval.py::make_snapshot.
    "mind_snapshot": {},
    # Append-only receipts for write + maintenance.
    "ledger": [],
}


class JsonStateStore:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)

    def lock_path(self) -> str:
        return self.path + ".lock"

    def load_locked(self):
        """Context manager for exclusive lock around load→mutate→save."""
        return file_lock(self.lock_path(), timeout_s=10.0)

    def load(self) -> Dict[str, Any]:
        if not os.path.exists(self.path):
            self.save(dict(DEFAULT_STATE))
        with open(self.path, "rb") as f:
            raw = f.read()
        return json.loads(raw.decode("utf-8"))

    def save(self, state: Dict[str, Any]) -> str:
        raw = canonical_json(state)
        tmp = self.path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(raw)
        os.replace(tmp, self.path)
        return sha256_bytes(raw)

    def hash(self, state: Dict[str, Any]) -> str:
        return sha256_bytes(canonical_json(state))
