"""
Embedding provider interface and shared vector helpers.
Real providers live in their own files; this module knows no provider details.
"""

import math
from typing import List, Protocol


class EmbeddingError(Exception):
    """Raised when a provider cannot produce a valid embedding."""


class EmbeddingProvider(Protocol):
    """What every embedding provider must offer (see docs/ARCHITECTURE.md)."""

    model_id: str
    dimensions: int

    def embed_documents(self, texts: List[str]) -> List[List[float]]: ...

    def embed_query(self, text: str) -> List[float]: ...


def normalize(vector: List[float]) -> List[float]:
    """Scale a vector to length 1 so cosine similarity becomes a dot product."""
    length = math.sqrt(sum(x * x for x in vector))
    if length == 0.0:
        raise EmbeddingError("Cannot normalize a zero vector")
    return [x / length for x in vector]


def text_for_embedding(heading_path: List[str], content: str) -> str:
    """Embedded text includes the heading path (ARCHITECTURE invariant 5)."""
    if not heading_path:
        return content
    return " > ".join(heading_path) + "\n" + content
