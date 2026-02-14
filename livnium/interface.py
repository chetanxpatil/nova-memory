"""
livnium/interface.py
--------------------
Connects the GrowthMind (geometry) with the Semantic Bridge (language).
"""

from livnium.growth import GrowthMind
from ai.decoder_trainable import TrainableDecoder


class Livnium:
    def __init__(self, seed_text: str = "geometry is the seed of thought"):
        self.mind = GrowthMind(seed_text)
        self.decoder = TrainableDecoder()

    def observe(self, text: str):
        """Integrate a user input into the geometric structure."""
        _receipt, _node = self.mind.think(text)

    def respond(self, text: str) -> str:
        """Evolve GrowthMind, then decode a response from the active node lattice."""
        _receipt, node = self.mind.think(text)
        response = self.decoder.lattice_to_text(node.lattice)
        return response

    def show_mind(self):
        self.mind.show()
