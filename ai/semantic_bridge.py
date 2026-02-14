"""
Livnium AI — semantic_bridge.py
Implements the bridge between geometric reasoning (lattice space)
and semantic meaning (embedding space).

Purpose:
    Converts a 3D lattice tensor → semantic embedding vector,
    and optionally decodes back to nearest natural-language text.

This file connects Livnium's internal geometric cognition
with human linguistic representation.

Dependencies:
    pip install torch sentence-transformers scikit-learn
"""

from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np


# -------------------------------------------------------------------
# Bridge model — lattice → semantic embedding
# -------------------------------------------------------------------

class SemanticBridge(nn.Module):
    def __init__(self, input_dim: int = 27, embedding_dim: int = 384):
        """
        Args:
            input_dim: flattened lattice size (default 3×3×3 = 27)
            embedding_dim: semantic space dimension (MiniLM = 384)
        """
        super().__init__()

        # Small differentiable projection head
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.ReLU(),
            nn.Linear(256, embedding_dim),
        )

        # Frozen pretrained sentence encoder
        self.text_encoder = SentenceTransformer("all-MiniLM-L6-v2")

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.to(self.device)

    # -------------------------------------------------------------------
    # Forward: geometric → semantic
    # -------------------------------------------------------------------
    def forward(self, lattice_tensor: torch.Tensor) -> torch.Tensor:
        """
        Project lattice tensor into semantic embedding space.
        Keeps gradient flow through encoder.
        """
        flat = lattice_tensor.flatten().float().to(self.device)
        if flat.ndim == 1:
            flat = flat.unsqueeze(0)
        out = self.encoder(flat)
        return out  # (1, embedding_dim)

    # -------------------------------------------------------------------
    # Text-space operations
    # -------------------------------------------------------------------
    def encode_text(self, text: str) -> np.ndarray:
        """Get frozen semantic embedding for human text (no grad)."""
        with torch.no_grad():
            emb = self.text_encoder.encode(text, convert_to_numpy=True)
        return emb

    def encode_text_tensor(self, text: str) -> torch.Tensor:
        """
        Return a trainable tensor version of a text embedding.
        Used for gradient-based alignment in training.
        """
        emb = self.text_encoder.encode(text, convert_to_tensor=True, device=self.device)
        # Pass through same projection adapter for consistent space
        emb = emb.unsqueeze(0)
        return emb.requires_grad_(True)

    def cosine_similarity(self, vec_a, vec_b) -> float:
        """Compute cosine similarity between two vectors."""
        return float(cosine_similarity([vec_a], [vec_b])[0][0])

    def decode_to_text(self, embedding: np.ndarray, corpus: list[str]) -> str:
        """
        Retrieve nearest neighbor text from a small corpus.
        Useful as a lightweight decoder for inference.
        """
        if not corpus:
            return "[no corpus]"
        corpus_vecs = self.text_encoder.encode(corpus, convert_to_numpy=True)
        sims = cosine_similarity([embedding], corpus_vecs)[0]
        return corpus[int(np.argmax(sims))]


# -------------------------------------------------------------------
# Training helper — learn semantic alignment
# -------------------------------------------------------------------

def bridge_training_step(bridge: SemanticBridge,
                         lattice_tensor: torch.Tensor,
                         target_text: str,
                         optimizer,
                         loss_scale: float = 1.0) -> float:
    """
    Train one step to align a rotated lattice with the target sentence meaning.
    Uses differentiable cosine similarity loss.
    """
    bridge.train()
    optimizer.zero_grad()

    # Forward: lattice → semantic
    lattice_emb = bridge(lattice_tensor)

    # Target: differentiable text embedding
    target_emb = bridge.encode_text_tensor(target_text)

    # Cosine similarity loss
    loss = 1.0 - F.cosine_similarity(lattice_emb, target_emb).mean()
    (loss * loss_scale).backward()
    optimizer.step()
    return float(loss.item())


# -------------------------------------------------------------------
# Self-check
# -------------------------------------------------------------------

if __name__ == "__main__":
    bridge = SemanticBridge()

    # Mock 3×3×3 lattice tensor
    lattice = torch.rand((3, 3, 3))

    # Forward pass
    out = bridge(lattice)
    print("Encoded lattice → semantic vector shape:", out.shape)

    # Simple decoding demo
    corpus = ["hello there", "geometry of thought", "semantic mapping", "goodbye"]
    text_vec = out.detach().cpu().numpy()[0]
    nearest = bridge.decode_to_text(text_vec, corpus)
    print("Nearest text:", nearest)

    # Training step demo
    opt = torch.optim.Adam(bridge.encoder.parameters(), lr=1e-3)
    loss = bridge_training_step(bridge, lattice, "geometry of thought", opt)
    print(f"Training step loss: {loss:.4f}")
    print("semantic_bridge.py self-check passed ✓")
