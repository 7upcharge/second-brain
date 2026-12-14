"""
Incremental indexing: store chunks, then embed only the new or changed ones.
This glue sits above storage and embeddings so neither needs to know the other.
"""

import logging
from typing import Any, Dict, List

from app.embeddings.base import EmbeddingError, EmbeddingProvider, normalize, text_for_embedding
from app.storage.store import Store

logger = logging.getLogger(__name__)


def index_chunks(
    store: Store, provider: EmbeddingProvider, chunks: List[Dict[str, Any]], batch_size: int = 32
) -> int:
    """Save chunks and embed those without a current vector. Returns how many were embedded."""
    for chunk in chunks:
        store.save_chunk(chunk)

    pending = store.chunks_needing_embedding(provider.model_id)
    for start in range(0, len(pending), batch_size):
        batch = pending[start:start + batch_size]
        texts = [text_for_embedding(c["heading_path"], c["content"]) for c in batch]
        vectors = provider.embed_documents(texts)
        if len(vectors) != len(batch):
            raise EmbeddingError(f"Provider returned {len(vectors)} vectors for {len(batch)} texts")
        for chunk, vector in zip(batch, vectors):
            if len(vector) != provider.dimensions:
                raise EmbeddingError(
                    f"Expected {provider.dimensions} dimensions, got {len(vector)}"
                )
            store.save_vector(chunk["chunk_id"], chunk["content_hash"], provider.model_id,
                              normalize(vector))
    logger.info("Embedded %d chunk(s), %d unchanged", len(pending), len(chunks) - len(pending))
    return len(pending)
