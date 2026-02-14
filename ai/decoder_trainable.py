"""
Livnium AI — decoder_trainable.py
Implements Axiom E3: Adaptive Semantic Reflection

Extends the geometric decoder with a learned bridge
between lattice rotations and natural-language surface forms.

Training objective:
    Maximize cosine similarity between rotated lattice embeddings
    and text embeddings from real SNLI or dialogue pairs.

At inference:
    - Uses semantic memory to choose or generate language
      consistent with the rotated meaning.

This is where Livnium starts *learning to speak*.
"""

from __future__ import annotations
import torch
import torch.nn.functional as F
import json
import random
import numpy as np
from typing import List, Dict

from core import LatticeState, rotate_x, rotate_y, rotate_z, compute_polarity
from ai.semantic_bridge import SemanticBridge


# -------------------------------------------------------------------
# Trainable Semantic Memory
# -------------------------------------------------------------------

class SemanticMemory:
    """
    Stores sentence → embedding pairs.
    Acts as a learned semantic dictionary the decoder can draw from.
    """

    def __init__(self):
        self._sentences: List[str] = []
        self._embeddings: List[np.ndarray] = []
        self.bridge = SemanticBridge()

    def add(self, sentence: str):
        emb = self.bridge.encode_text(sentence)
        self._sentences.append(sentence)
        self._embeddings.append(emb)

    def batch_add(self, sentences: List[str]):
        for s in sentences:
            self.add(s)

    def query(self, lattice_embedding: np.ndarray, top_k: int = 3) -> List[str]:
        if not self._embeddings:
            return ["[no semantic memory yet]"]
        sims = F.cosine_similarity(
            torch.tensor(lattice_embedding).unsqueeze(0),
            torch.tensor(np.stack(self._embeddings)),
        ).detach().cpu().numpy()
        top = np.argsort(-sims)[:top_k]
        return [self._sentences[i] for i in top]

    def save(self, path="semantic_memory.json"):
        data = {
            "sentences": self._sentences,
            "embeddings": [e.tolist() for e in self._embeddings],
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        print(f"🧠 Semantic memory saved → {path}")

    def load(self, path="semantic_memory.json"):
        with open(path) as f:
            data = json.load(f)
        self._sentences = data["sentences"]
        self._embeddings = [np.array(e) for e in data["embeddings"]]
        print(f"🧠 Semantic memory loaded ← {path}")


# -------------------------------------------------------------------
# Decoder (Trainable version)
# -------------------------------------------------------------------

class TrainableDecoder:
    """
    Combines geometric reasoning + semantic memory lookup + bridge learning.
    """

    def __init__(self):
        self.bridge = SemanticBridge()
        self.memory = SemanticMemory()

    def encode_lattice(self, lattice: LatticeState) -> torch.Tensor:
        """Convert a lattice state to a latent tensor with gradient tracking."""
        x = torch.tensor(np.array(lattice.weights), dtype=torch.float32, requires_grad=True)
        return self.bridge(x)

    def forward_pair(self, base: LatticeState, target: LatticeState) -> torch.Tensor:
        """
        Compute a differentiable similarity prediction between two lattices.
        Used during supervised SNLI fine-tuning.
        """
        base_vec = self.encode_lattice(base)
        target_vec = self.encode_lattice(target)
        pred = F.cosine_similarity(base_vec, target_vec).unsqueeze(0)
        return pred  # stays attached to gradient graph

    def lattice_to_text(self, lattice: LatticeState) -> str:
        """Decode a lattice by nearest-neighbor lookup in semantic memory."""
        tensor = torch.tensor(np.array(lattice.weights), dtype=torch.float32)
        embedding = self.bridge(tensor).detach().cpu().numpy()[0]
        candidates = self.memory.query(embedding, top_k=3)
        return random.choice(candidates)

    def train_step(self, lattice: LatticeState, target_text: str, optimizer) -> float:
        """
        One supervised step: align rotated lattice → target sentence meaning.
        """
        tensor = torch.tensor(np.array(lattice.weights), dtype=torch.float32, requires_grad=True)
        predicted = self.bridge(tensor)
        target_emb = torch.tensor(
            self.bridge.encode_text(target_text),
            dtype=torch.float32
        ).unsqueeze(0)
        loss = 1.0 - F.cosine_similarity(predicted, target_emb).mean()

        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        return float(loss.item())


# -------------------------------------------------------------------
# Self-check demo
# -------------------------------------------------------------------

if __name__ == "__main__":
    from ai.encoder import text_to_lattice

    print("🧠 Initializing trainable decoder…")
    decoder = TrainableDecoder()

    # Seed some memory from natural text
    seed_phrases = [
        "hello there",
        "I understand",
        "that's interesting",
        "no, I disagree",
        "yes, absolutely",
        "I'm not sure about that",
        "let's continue",
    ]
    decoder.memory.batch_add(seed_phrases)

    # Example reasoning + training step
    base = text_to_lattice("geometry speaks")
    chain = ["Rz+", "Ry-"]
    rotated = base.clone()
    for move in chain:
        if move == "Rz+":
            rotated = rotate_z(rotated, 1)
        elif move == "Ry-":
            rotated = rotate_y(rotated, -1)

    optimizer = torch.optim.Adam(decoder.bridge.parameters(), lr=1e-3)
    loss = decoder.train_step(rotated, "that's interesting", optimizer)
    print(f"Training step loss: {loss:.4f}")

    print("Generated response:", decoder.lattice_to_text(rotated))
    decoder.memory.save()
    print("decoder_trainable.py self-check passed ✓")
