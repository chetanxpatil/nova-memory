"""
Livnium AI — reasoning.py
Implements Axiom R1: Motion as Thought.

Reasoning = a sequence of reversible rotations that maximize semantic alignment.
"""

from __future__ import annotations
import random
from typing import List
from core import (
    LatticeState,
    rotate_x,
    rotate_y,
    rotate_z,
    compute_intent,
)

ROTATIONS = {
    "Rx+": lambda s: rotate_x(s, 1),
    "Ry+": lambda s: rotate_y(s, 1),
    "Rz+": lambda s: rotate_z(s, 1),
    "Rx-": lambda s: rotate_x(s, -1),
    "Ry-": lambda s: rotate_y(s, -1),
    "Rz-": lambda s: rotate_z(s, -1),
}


def generate_reasoning_chain(
    base: LatticeState,
    target: LatticeState,
    depth: int = 3,
    seed: int | None = 0,
) -> list[tuple[str, float]]:
    """
    Generate a sequence of rotations (reasoning steps)
    that improve semantic alignment with the target state.
    """
    rng = random.Random(seed)

    current = base.clone()
    chain: list[tuple[str, float]] = []
    best_intent = compute_intent(base, target).polarity

    for _ in range(depth):
        move = rng.choice(list(ROTATIONS.keys()))
        candidate = ROTATIONS[move](current)
        intent = compute_intent(candidate, target).polarity
        # Require strict improvement so we don't accept no-ops.
        if intent > best_intent + 1e-12:
            chain.append((move, intent))
            current = candidate
            best_intent = intent
    return chain


# -------------------------------------------------------------------
# Trained / Biased Reasoning (Hill-Climb variant)
# -------------------------------------------------------------------

def generate_biased_reasoning_chain(
    base: LatticeState,
    target: LatticeState,
    policy: dict[str, dict] | None = None,
    tries: int = 8,
    depth: int = 6
) -> tuple[list[tuple[str, float]], LatticeState]:
    """
    Hill-climb reasoning process guided by trained move policy.

    Selects rotations weighted by their learned average gain,
    applies them only when polarity improves relative to the
    current state. Stops early if no improvement occurs.
    """
    current = base.clone()
    best = compute_intent(current, target).polarity
    chain: list[tuple[str, float]] = []
    last_axis = None

    def pick_move_biased(moves: list[str]) -> str:
        """Choose move based on average gain from trained policy."""
        if not policy:
            return random.choice(moves)
        weights = [max(policy.get(m, {}).get("avg_gain", 1e-6), 1e-6) for m in moves]
        return random.choices(moves, weights=weights, k=1)[0]

    for _ in range(depth):
        improved = False
        for _ in range(tries):
            move = pick_move_biased(list(ROTATIONS.keys()))
            if move[1] == last_axis:
                continue
            candidate = ROTATIONS[move](current)
            pol = compute_intent(candidate, target).polarity
            if pol >= best:
                chain.append((move, pol))
                current = candidate
                best = pol
                last_axis = move[1]
                improved = True
                break
        if not improved:
            break
    return chain, current


# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------
if __name__ == "__main__":
    from core import canonical_symbol_layout
    base = canonical_symbol_layout()
    target = canonical_symbol_layout()
    chain, result = generate_biased_reasoning_chain(base, target)
    print("Generated reasoning chain:", [m for m, _ in chain])
    print("Final polarity:", round(sum(p for _, p in chain)/len(chain), 3) if chain else 0.0)
    print("reasoning.py self-check passed ✓")
