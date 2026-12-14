"""Tests for the embedding interface helpers and the fake provider (no network)."""

import math
import sys
import unittest
from pathlib import Path

project_root = Path(__file__).parent.parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.embeddings.base import EmbeddingError, normalize, text_for_embedding
from app.embeddings.fake import FakeEmbeddingProvider


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


class TestEmbeddings(unittest.TestCase):

    def test_normalize_gives_unit_length(self):
        v = normalize([3.0, 4.0])
        self.assertAlmostEqual(math.sqrt(sum(x * x for x in v)), 1.0)

    def test_normalize_zero_vector_fails(self):
        with self.assertRaises(EmbeddingError):
            normalize([0.0, 0.0])

    def test_text_for_embedding_includes_heading_path(self):
        self.assertEqual(text_for_embedding(["A", "B"], "body"), "A > B\nbody")
        self.assertEqual(text_for_embedding([], "body"), "body")

    def test_fake_is_deterministic_and_sized(self):
        p = FakeEmbeddingProvider(dimensions=32)
        a = p.embed_documents(["hello world"])[0]
        b = p.embed_documents(["hello world"])[0]
        self.assertEqual(a, b)
        self.assertEqual(len(a), 32)

    def test_shared_words_score_higher(self):
        p = FakeEmbeddingProvider()
        q = p.embed_query("garden tomatoes")
        close, far = p.embed_documents(["growing tomatoes in the garden", "quarterly tax filing"])
        self.assertGreater(dot(q, close), dot(q, far))

    def test_empty_text_fails(self):
        with self.assertRaises(EmbeddingError):
            FakeEmbeddingProvider().embed_query("   ")


if __name__ == "__main__":
    unittest.main()
