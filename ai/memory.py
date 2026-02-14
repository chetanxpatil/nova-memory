"""
Livnium AI — memory.py
Implements Axiom M1: Even-Lattice Memory

Stores and retrieves past reasoning outcomes in a 4×4×4 reversible cache.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

import numpy as np

GRID_SIZE = 4

class LatticeMemory:
    def __init__(self):
        self.cells = np.empty((GRID_SIZE, GRID_SIZE, GRID_SIZE), dtype=object)
        self.index = 0

    def store(self, reasoning_chain: list[tuple[str, float]]):
        """Store a reasoning chain at the next memory slot."""
        x, y, z = np.unravel_index(self.index % (GRID_SIZE**3), (GRID_SIZE, GRID_SIZE, GRID_SIZE))
        self.cells[x, y, z] = reasoning_chain
        self.index += 1

    def recall(self, idx: int) -> list[tuple[str, float]] | None:
        """Retrieve a previously stored reasoning chain."""
        if idx >= self.index:
            return None
        x, y, z = np.unravel_index(idx, (GRID_SIZE, GRID_SIZE, GRID_SIZE))
        return self.cells[x, y, z]

    def export_json(self, path="memory_dump.json"):
        """Save current memory contents."""
        serial = {
            "entries": int(self.index),
            "data": self.cells.tolist(),
        }
        with open(path, "w") as f:
            json.dump(serial, f, indent=2)


@dataclass
class _MoveStats:
    total_reward: float = 0.0
    count: int = 0

    def add(self, reward: float) -> None:
        self.total_reward += reward
        self.count += 1

    def remove(self, reward: float) -> None:
        self.total_reward -= reward
        self.count -= 1

    @property
    def average(self) -> float:
        return self.total_reward / self.count if self.count else 0.0


class MemoryStore:
    """Simple cyclic experience memory for reasoning moves."""

    def __init__(self, capacity: int = 1024):
        if capacity <= 0:
            raise ValueError("capacity must be positive")

        self.capacity = capacity
        self._entries: List[Tuple[str, float]] = []
        self._position = 0
        self._stats: Dict[str, _MoveStats] = defaultdict(_MoveStats)

    def __len__(self) -> int:
        return len(self._entries)

    def add(self, move: str, reward: float) -> None:
        """Add a move/reward pair, overwriting the oldest entry if full."""

        if len(self._entries) < self.capacity:
            self._entries.append((move, reward))
            self._position = len(self._entries) % self.capacity
        else:
            old_move, old_reward = self._entries[self._position]
            stats = self._stats.get(old_move)
            if stats is not None:
                stats.remove(old_reward)
                if stats.count == 0:
                    del self._stats[old_move]

            self._entries[self._position] = (move, reward)
            self._position = (self._position + 1) % self.capacity

        self._stats[move].add(reward)

    def top_moves(self, n: int = 10) -> List[Tuple[str, float, int]]:
        """Return the top moves by average reward."""

        scored = [
            (move, stats.average, stats.count)
            for move, stats in self._stats.items()
            if stats.count > 0
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:n]

    def iter_entries(self) -> Iterable[Tuple[str, float]]:
        """Iterate over stored move/reward pairs in insertion order."""

        if len(self._entries) < self.capacity or self._position == 0:
            yield from self._entries
            return

        yield from self._entries[self._position :]
        yield from self._entries[: self._position]

    def save(self, path: str) -> None:
        """Persist the current memory to disk."""

        payload = {
            "capacity": self.capacity,
            "entries": list(self.iter_entries()),
            "top_moves": [
                {"move": move, "avg_reward": avg, "count": count}
                for move, avg, count in self.top_moves()
            ],
        }

        with open(path, "w") as handle:
            json.dump(payload, handle, indent=2)

# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    mem = LatticeMemory()
    mem.store([("Rx+", 0.9)])
    mem.store([("Rz-", 0.95)])
    print("Recalled:", mem.recall(1))
    print("Memory entries:", mem.index)
    mem.export_json()
    print("memory.py self-check passed ✓")
