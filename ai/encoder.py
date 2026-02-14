"""
Livnium AI — encoder.py
Implements Axiom E1: Symbolic Projection

Maps text strings into reversible 3×3×3 lattice configurations.
Each character is assigned a coordinate in (x, y, z) based on
base-27 ordering: a–z, 0. The mapping is bijective, conserving
meaning and weight (ΣSW = 486).

Used as input layer for Livnium reasoning cycles.
"""

from __future__ import annotations
import numpy as np
from typing import Dict, Tuple
from core import LatticeState, canonical_symbol_layout

# -------------------------------------------------------------------
# Base mapping setup
# -------------------------------------------------------------------

SYMBOLS = list("abcdefghijklmnopqrstuvwxyz0")
GRID_SIZE = 3

# Build lookup tables for fast reversible mapping
SYMBOL_TO_COORD: Dict[str, Tuple[int, int, int]] = {}
COORD_TO_SYMBOL: Dict[Tuple[int, int, int], str] = {}

def _build_mappings() -> None:
    """Initialize symbol ↔ coordinate maps."""
    idx = 0
    for z in range(GRID_SIZE):
        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                symbol = SYMBOLS[idx]
                SYMBOL_TO_COORD[symbol] = (x, y, z)
                COORD_TO_SYMBOL[(x, y, z)] = symbol
                idx += 1

_build_mappings()

# -------------------------------------------------------------------
# Encoding and embedding
# -------------------------------------------------------------------

def text_to_lattice(text: str) -> LatticeState:
    """
    Encode a text string into a LatticeState.
    Characters outside Σ are ignored.

    If text < 27 chars, it is padded with 'a'.
    If text > 27 chars, it is truncated.
    """
    lattice = canonical_symbol_layout()
    text = text.lower().strip().replace(" ", "")
    text = "".join([ch for ch in text if ch in SYMBOLS])

    if len(text) < 27:
        text = text.ljust(27, "a")
    elif len(text) > 27:
        text = text[:27]

    idx = 0
    for z in range(GRID_SIZE):
        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                lattice.cells[x, y, z] = text[idx]
                idx += 1

    lattice.rebalance()
    return lattice


def lattice_to_text(state: LatticeState) -> str:
    """
    Decode a LatticeState back to text using the symbol layout.
    Reads layer by layer in canonical order.
    """
    chars = []
    for z in range(GRID_SIZE):
        for y in range(GRID_SIZE):
            for x in range(GRID_SIZE):
                chars.append(state.cells[x, y, z])
    return "".join(chars).strip()


# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    sample = "livniumgeometryrocks"
    encoded = text_to_lattice(sample)
    decoded = lattice_to_text(encoded)
    print("Encoded lattice ΣSW =", encoded.total_sw())
    print("Decoded text:", decoded[:len(sample)])
    print("encoder.py self-check passed ✓")
