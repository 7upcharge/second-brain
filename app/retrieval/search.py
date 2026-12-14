"""
Semantic search: embed the query, score against stored vectors, rank.
Uses the store only through load_vectors(), so it does not know how storage is built.
"""

import logging
from dataclasses import dataclass
from typing import Any, Dict, List

import numpy as np

from app.embeddings.base import EmbeddingProvider, normalize
from app.storage.store import Store, StorageError

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    rank: int
    score: float
    chunk: Dict[str, Any]


def search(
    store: Store,
    provider: EmbeddingProvider,
    query: str,
    top_k: int = 5,
    min_score: float = 0.2,
) -> List[SearchResult]:
    """Return up to top_k chunks scoring at least min_score (cosine), best first."""
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    chunks, matrix = store.load_vectors(provider.model_id)
    if not chunks:
        return []
    query_vector = np.asarray(normalize(provider.embed_query(query)), dtype=np.float32)
    if matrix.shape[1] != query_vector.shape[0]:
        raise StorageError(
            f"Query has {query_vector.shape[0]} dimensions, stored vectors have {matrix.shape[1]}"
        )
    scores = matrix @ query_vector
    order = np.argsort(-scores, kind="stable")[:top_k]
    results = []
    for index in order:
        if scores[index] < min_score:
            break
        results.append(SearchResult(rank=len(results) + 1, score=float(scores[index]),
                                    chunk=chunks[int(index)]))
    return results
