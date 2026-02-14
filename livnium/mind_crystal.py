# livnium/mind_crystal.py
"""
Livnium Mind Crystal — Snapshot and Revival System
--------------------------------------------------
Captures the full cognitive geometry, memory, and growth state
into a single reversible structure ("mind crystal").

Purpose:
    - Freeze Livnium's full state into a self-contained .json
    - Restore it exactly later (ΣSW, polarity, memory, growth tree)
"""

from __future__ import annotations
import json
import os
import datetime
from pathlib import Path

CRYSTAL_DIR = Path("mind_crystals")
CRYSTAL_DIR.mkdir(exist_ok=True)

def snapshot(name: str = "default"):
    """Create a full-state snapshot of Livnium."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    crystal_path = CRYSTAL_DIR / f"{name}_{timestamp}.json"

    state = {
        "timestamp": timestamp,
        "semantic_memory": _read_safe("semantic_memory.json"),
        "growth_tree": _read_safe("growth_tree.json"),
        "rotation_policy": _read_safe("memory_snli_trained.json"),
        "notes": "Frozen equilibrium of the Livnium cognitive lattice.",
    }

    with open(crystal_path, "w") as f:
        json.dump(state, f, indent=2)

    print(f"💎 Mind crystal saved → {crystal_path}")
    return crystal_path


def restore(crystal_file: str):
    """Reconstitute a Livnium mind crystal (restores memory & growth)."""
    if not os.path.exists(crystal_file):
        raise FileNotFoundError(f"No such mind crystal: {crystal_file}")

    with open(crystal_file) as f:
        state = json.load(f)

    _write_safe("semantic_memory.json", state.get("semantic_memory"))
    _write_safe("growth_tree.json", state.get("growth_tree"))
    _write_safe("memory_snli_trained.json", state.get("rotation_policy"))

    print(f"🌌 Mind crystal restored ← {crystal_file}")
    return state


def _read_safe(path: str):
    if not os.path.exists(path):
        return None
    with open(path) as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return f"⚠️ Corrupted or non-JSON file at {path}"


def _write_safe(path: str, data):
    if data is None:
        return
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python -m livnium.mind_crystal [snapshot|restore] [name_or_file]")
        sys.exit(1)

    mode = sys.argv[1]
    if mode == "snapshot":
        name = sys.argv[2] if len(sys.argv) > 2 else "default"
        snapshot(name)
    elif mode == "restore":
        if len(sys.argv) < 3:
            print("Please specify the crystal file to restore.")
            sys.exit(1)
        restore(sys.argv[2])
    else:
        print(f"Unknown mode: {mode}")
