"""
Tests for Phase 2.2 Document Ingestion Pipeline.
"""

import json
import os
from pathlib import Path
import unittest
import sys
import tempfile

# Ensure project root is in sys.path
project_root = Path(__file__).parent.parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.ingestion.cleaner import clean_markdown
from app.ingestion.chunker import chunk_document
from app.ingestion.pipeline import IngestionPipeline


class TestDocumentIngestion(unittest.TestCase):

    def test_clean_markdown(self):
        raw = "# Header\r\n\r\n\r\n\r\nText with trailing space   \n- List item\x07\n"
        cleaned = clean_markdown(raw)
        self.assertNotIn("\r", cleaned)
        self.assertNotIn("\x07", cleaned)
        self.assertNotIn("\n\n\n", cleaned)
        self.assertIn("# Header", cleaned)
        self.assertIn("- List item", cleaned)

    def test_chunk_metadata_schema(self):
        raw_md = "# Section 1\nContent line 1\n\n## Section 2\nContent line 2"
        chunks = chunk_document(raw_md, source_path="data/documents/test.md")
        
        self.assertGreater(len(chunks), 0)
        
        required_keys = {
            "chunk_id",
            "source",
            "file_name",
            "file_type",
            "section",
            "chunk_index",
            "created_at",
            "content"
        }
        
        for idx, chunk in enumerate(chunks):
            self.assertTrue(required_keys.issubset(chunk.keys()))
            self.assertEqual(chunk["file_name"], "test.md")
            self.assertEqual(chunk["file_type"], "markdown")
            self.assertEqual(chunk["chunk_index"], idx)
            self.assertIsInstance(chunk["chunk_id"], str)
            self.assertIsInstance(chunk["section"], str)
            self.assertIsInstance(chunk["created_at"], str)

    def test_pipeline_ingestion(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs_dir = Path(tmp) / "data" / "documents"
            output_dir = Path(tmp) / "data" / "processed"
            docs_dir.mkdir(parents=True)
            (docs_dir / "sample.md").write_text(
                "# Projects\nBuilt a weather app.\n\n## Skills\nPython and SQL.\n",
                encoding="utf-8",
            )

            summary = IngestionPipeline(
                docs_dir=str(docs_dir), output_dir=str(output_dir)
            ).run()

            self.assertEqual(summary["processed_files"], 1)
            self.assertEqual(summary["total_chunks"], 2)

            chunks = json.loads((output_dir / "sample.json").read_text(encoding="utf-8"))

        self.assertEqual([c["section"] for c in chunks], ["Projects", "Skills"])
        self.assertEqual(chunks[0]["file_name"], "sample.md")
        self.assertEqual(chunks[0]["source"], "data/documents/sample.md")
        self.assertIn("weather app", chunks[0]["content"])


if __name__ == "__main__":
    unittest.main()
