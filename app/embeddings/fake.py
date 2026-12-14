"""
Deterministic fake embedding provider for tests. Makes no network calls.
Words are hashed into buckets (bag of words), so texts that share words get
similar vectors and tests can check ranking without a real model.
"""

import hashlib
import re
from typing import List

from app.embeddings.base import EmbeddingError, normalize


class FakeEmbeddingProvider:
    def __init__(self, dimensions: int = 64, model_id: str = "fake/bag-of-words"):
        self.dimensions = dimensions
        self.model_id = model_id
        self.documents_embedded = 0  # lets tests check what was (re)embedded

    def _embed(self, text: str) -> List[float]:
        vector = [0.0] * self.dimensions
        for word in re.findall(r"\w+", text.lower()):
            digest = hashlib.sha256(word.encode("utf-8")).digest()
            vector[int.from_bytes(digest[:4], "big") % self.dimensions] += 1.0
        if not any(vector):
            raise EmbeddingError("Text has no words to embed")
        return normalize(vector)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        self.documents_embedded += len(texts)
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text)
