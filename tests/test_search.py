"""Tests for semantic search using the fake provider and an in-memory store."""

import sys
import unittest
from pathlib import Path

project_root = Path(__file__).parent.parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.embeddings.fake import FakeEmbeddingProvider
from app.indexer import index_chunks
from app.retrieval.search import search
from app.storage.store import Store, StorageError


def chunk(cid: str, content: str) -> dict:
    return {"chunk_id": cid, "source": "n.md", "section": "S", "heading_path": [],
            "content": content, "content_hash": "h-" + cid}


class TestSearch(unittest.TestCase):

    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.provider = FakeEmbeddingProvider()
        index_chunks(self.store, self.provider, [
            chunk("garden", "I grow tomatoes and peppers in my garden"),
            chunk("tax", "Quarterly tax filing deadlines and receipts"),
            chunk("hike", "Weekend hiking trips in the mountains"),
        ])

    def test_best_match_is_first(self):
        results = search(self.store, self.provider, "tomatoes in the garden")
        self.assertEqual(results[0].chunk["chunk_id"], "garden")
        self.assertEqual(results[0].rank, 1)

    def test_scores_are_descending(self):
        results = search(self.store, self.provider, "garden tax hiking", min_score=0.0)
        scores = [r.score for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_irrelevant_question_returns_nothing(self):
        self.assertEqual(search(self.store, self.provider, "quantum spaceship"), [])

    def test_top_k_limits_results(self):
        results = search(self.store, self.provider, "garden tax hiking", top_k=2, min_score=0.0)
        self.assertEqual(len(results), 2)

    def test_empty_store_returns_nothing(self):
        empty = Store(":memory:")
        self.addCleanup(empty.close)
        self.assertEqual(search(empty, self.provider, "garden"), [])

    def test_other_model_vectors_are_not_compared(self):
        other = FakeEmbeddingProvider(dimensions=16, model_id="fake/other")
        self.assertEqual(search(self.store, other, "tomatoes garden"), [])

    def test_invalid_top_k(self):
        with self.assertRaises(ValueError):
            search(self.store, self.provider, "garden", top_k=0)


if __name__ == "__main__":
    unittest.main()
