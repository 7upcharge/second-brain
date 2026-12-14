"""Tests for SQLite storage (in memory, made-up content)."""

import sys
import unittest
from pathlib import Path

project_root = Path(__file__).parent.parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.storage.store import Store, StorageError


def make_chunk(cid: str, content: str, hash_: str) -> dict:
    return {
        "chunk_id": cid, "source": "notes.md", "section": "Garden",
        "heading_path": ["Garden"], "content": content, "content_hash": hash_,
    }


class TestStore(unittest.TestCase):

    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)

    def test_new_chunk_needs_embedding(self):
        self.store.save_chunk(make_chunk("a", "tomatoes", "h1"))
        self.assertEqual([c["chunk_id"] for c in self.store.chunks_needing_embedding("m")], ["a"])

    def test_embedded_chunk_is_skipped(self):
        self.store.save_chunk(make_chunk("a", "tomatoes", "h1"))
        self.store.save_vector("a", "h1", "m", [1.0, 0.0])
        self.assertEqual(self.store.chunks_needing_embedding("m"), [])

    def test_changed_hash_needs_embedding_again(self):
        self.store.save_chunk(make_chunk("a", "tomatoes", "h1"))
        self.store.save_vector("a", "h1", "m", [1.0, 0.0])
        self.store.save_chunk(make_chunk("a", "peppers", "h2"))
        self.assertEqual(len(self.store.chunks_needing_embedding("m")), 1)

    def test_other_model_needs_embedding(self):
        self.store.save_chunk(make_chunk("a", "tomatoes", "h1"))
        self.store.save_vector("a", "h1", "old", [1.0, 0.0])
        self.assertEqual(len(self.store.chunks_needing_embedding("new")), 1)

    def test_load_vectors_only_for_requested_model(self):
        self.store.save_chunk(make_chunk("a", "tomatoes", "h1"))
        self.store.save_vector("a", "h1", "old", [1.0, 0.0])
        chunks, matrix = self.store.load_vectors("new")
        self.assertEqual(chunks, [])
        chunks, matrix = self.store.load_vectors("old")
        self.assertEqual(matrix.shape, (1, 2))
        self.assertEqual(chunks[0]["heading_path"], ["Garden"])

    def test_mixed_dimensions_fail_loudly(self):
        self.store.save_chunk(make_chunk("a", "x", "h1"))
        self.store.save_chunk(make_chunk("b", "y", "h2"))
        self.store.save_vector("a", "h1", "m", [1.0, 0.0])
        self.store.save_vector("b", "h2", "m", [1.0, 0.0, 0.0])
        with self.assertRaises(StorageError):
            self.store.load_vectors("m")


if __name__ == "__main__":
    unittest.main()
