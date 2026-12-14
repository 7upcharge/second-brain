"""Tests for incremental indexing with the fake provider."""

import sys
import unittest
from pathlib import Path

project_root = Path(__file__).parent.parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.embeddings.base import EmbeddingError
from app.embeddings.fake import FakeEmbeddingProvider
from app.indexer import index_chunks
from app.storage.store import Store


def chunk(cid: str, content: str, hash_: str) -> dict:
    return {"chunk_id": cid, "source": "n.md", "section": "S", "heading_path": ["S"],
            "content": content, "content_hash": hash_}


class BadProvider(FakeEmbeddingProvider):
    def embed_documents(self, texts):
        return [[1.0]]  # wrong count and size


class TestIndexer(unittest.TestCase):

    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.close)
        self.provider = FakeEmbeddingProvider()

    def test_second_run_embeds_nothing(self):
        chunks = [chunk("a", "red tomatoes", "h1"), chunk("b", "blue ocean", "h2")]
        self.assertEqual(index_chunks(self.store, self.provider, chunks), 2)
        self.assertEqual(index_chunks(self.store, self.provider, chunks), 0)
        self.assertEqual(self.provider.documents_embedded, 2)

    def test_only_changed_chunk_is_embedded_again(self):
        index_chunks(self.store, self.provider,
                     [chunk("a", "red tomatoes", "h1"), chunk("b", "blue ocean", "h2")])
        n = index_chunks(self.store, self.provider,
                         [chunk("a", "green tomatoes", "h3"), chunk("b", "blue ocean", "h2")])
        self.assertEqual(n, 1)

    def test_batching_embeds_everything(self):
        chunks = [chunk(f"c{i}", f"word{i} text", f"h{i}") for i in range(5)]
        self.assertEqual(index_chunks(self.store, self.provider, chunks, batch_size=2), 5)

    def test_bad_provider_output_fails_loudly(self):
        with self.assertRaises(EmbeddingError):
            index_chunks(self.store, BadProvider(), [chunk("a", "x y", "h1"), chunk("b", "z w", "h2")])


if __name__ == "__main__":
    unittest.main()
