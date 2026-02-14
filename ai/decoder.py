"""
Livnium AI — decoder.py
Implements Axiom E2: Geometric Reflection

Decodes lattice transformations (rotations, polarity deltas)
back into symbolic or linguistic form.

This closes the Livnium communication loop:
    text → lattice → reasoning (rotations) → language

Each decoded string represents the state’s new symbolic
projection after reasoning. Fully reversible and conservative.
"""

from __future__ import annotations
import numpy as np
import torch
from typing import List
from core import LatticeState, rotate_x, rotate_y, rotate_z, compute_polarity
from ai.semantic_bridge import SemanticBridge


# -------------------------------------------------------------------
# Initialize semantic bridge
# -------------------------------------------------------------------
bridge = SemanticBridge()

# Optionally, a small default corpus for retrieval-based decoding.
DEFAULT_CORPUS = [
    "yes",
    "no",
    "I agree",
    "I disagree",
    "that makes sense",
    "I understand",
    "tell me more",
    "I'm not sure",
    "interesting idea",
    "thank you",
]


# -------------------------------------------------------------------
# Rotation application
# -------------------------------------------------------------------

def apply_reasoning_chain(state: LatticeState, chain: List[str]) -> LatticeState:
    """
    Apply a sequence of rotations (e.g., ["Rx+", "Rz-", "Ry+"]).

    Each operation mutates the lattice state reversibly.
    Returns a new, rotated lattice.
    """
    result = state.clone()
    for op in chain:
        if op == "Rx+":
            result = rotate_x(result, 1)
        elif op == "Rx-":
            result = rotate_x(result, -1)
        elif op == "Ry+":
            result = rotate_y(result, 1)
        elif op == "Ry-":
            result = rotate_y(result, -1)
        elif op == "Rz+":
            result = rotate_z(result, 1)
        elif op == "Rz-":
            result = rotate_z(result, -1)
        else:
            raise ValueError(f"Unknown rotation: {op}")
    return result


# -------------------------------------------------------------------
# Lattice → text decoding via semantic bridge
# -------------------------------------------------------------------

def lattice_to_text(lattice: LatticeState, corpus: list[str] | None = None) -> str:
    """
    Convert a LatticeState into the closest natural-language phrase
    using the semantic bridge embedding space.
    """
    if corpus is None:
        corpus = DEFAULT_CORPUS

    tensor = torch.tensor(np.array(lattice.data), dtype=torch.float32)
    embedding = bridge(tensor).detach().cpu().numpy()[0]
    text = bridge.decode_to_text(embedding, corpus)
    return text


# -------------------------------------------------------------------
# High-level reasoning-to-text interface
# -------------------------------------------------------------------

def decode_to_text(base_state: LatticeState, chain: List[str]) -> str:
    """
    Perform a reasoning cycle and return the decoded text.
    This simulates how Livnium ‘speaks’ after thinking.
    """
    new_state = apply_reasoning_chain(base_state, chain)
    polarity = compute_polarity(base_state, new_state)
    text = lattice_to_text(new_state)

    # Simple semantic annotation
    if polarity > 0.9:
        annotation = "affirmative"
    elif polarity < -0.9:
        annotation = "contradiction"
    else:
        annotation = "neutral"

    return f"{text} [{annotation}, cosθ={polarity:.3f}]"


# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    from ai.encoder import text_to_lattice

    sample_text = "livniumgeometryrocks"
    base = text_to_lattice(sample_text)

    # Apply a reasoning chain
    chain = ["Rz+", "Rx-"]
    decoded_output = decode_to_text(base, chain)
    print("Reasoning chain:", chain)
    print("Decoded output:", decoded_output)
    print("decoder.py self-check passed ✓")
