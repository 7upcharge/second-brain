"""
Tests for Phase 2.2 Document Ingestion Pipeline.
"""

import hashlib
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
from app.ingestion.pipeline import IngestionError, IngestionPipeline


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
            "heading_path",
            "chunk_index",
            "created_at",
            "content",
            "content_hash"
        }
        
        for idx, chunk in enumerate(chunks):
            self.assertTrue(required_keys.issubset(chunk.keys()))
            self.assertEqual(chunk["file_name"], "test.md")
            self.assertEqual(chunk["file_type"], "markdown")
            self.assertEqual(chunk["chunk_index"], idx)
            self.assertIsInstance(chunk["chunk_id"], str)
            self.assertIsInstance(chunk["section"], str)
            self.assertIsInstance(chunk["created_at"], str)

    def chunk_ids(self, text, source="data/documents/test.md"):
        return [c["chunk_id"] for c in chunk_document(text, source_path=source)]

    def test_chunk_ids_are_identical_across_runs(self):
        text = "# Garden\nPlant tomatoes.\n\n## Tools\nBuy a spade."
        ids = self.chunk_ids(text)
        self.assertEqual(ids, self.chunk_ids(text))
        # Fixed value: fails if the ID scheme changes, which would orphan stored vectors
        self.assertEqual(ids[0], "test_47aa654d3598d169")

    def test_chunk_ids_are_unique_within_document(self):
        long_section = "# Log\n" + "\n\n".join(f"Entry {i} " + "x" * 400 for i in range(10))
        text = long_section + "\n\n# Notes\nFirst.\n\n# Notes\nSecond."
        ids = self.chunk_ids(text)
        self.assertGreater(len(ids), 4)
        self.assertEqual(len(ids), len(set(ids)))

    def test_chunk_ids_survive_edits_in_other_sections(self):
        before = self.chunk_ids("# Garden\nPlant tomatoes.\n\n# Tools\nBuy a spade.")
        after = self.chunk_ids(
            "# Weather\nSunny.\n\n# Garden\nPlant beans.\n\n# Tools\nBuy a spade."
        )
        self.assertEqual(after[1:], before)

    def test_chunk_ids_differ_between_folders(self):
        text = "# Garden\nPlant tomatoes."
        self.assertNotEqual(
            self.chunk_ids(text, "data/documents/a/notes.md"),
            self.chunk_ids(text, "data/documents/b/notes.md"),
        )

    def test_heading_path_follows_heading_levels(self):
        text = "Intro.\n# Career\nSome text.\n## Goals\nLearn Rust.\n### Soon\nBuild a CLI.\n## Skills\nPython.\n# Health\nWalk daily."
        chunks = chunk_document(text, source_path="data/documents/test.md")
        self.assertEqual(
            [c["heading_path"] for c in chunks],
            [[], ["Career"], ["Career", "Goals"], ["Career", "Goals", "Soon"], ["Career", "Skills"], ["Health"]],
        )
        self.assertEqual(chunks[3]["section"], "Soon")

    def test_same_heading_under_different_parents_gets_independent_ids(self):
        before = chunk_document("# Health\n## Goals\nWalk daily.", "data/documents/test.md")
        after = chunk_document(
            "# Work\n## Goals\nShip the app.\n# Health\n## Goals\nWalk daily.", "data/documents/test.md"
        )
        # A new "Goals" under another parent must not shift this chunk's ID
        self.assertEqual(before[-1]["chunk_id"], after[-1]["chunk_id"])
        self.assertEqual(after[-1]["heading_path"], ["Health", "Goals"])

    def test_hash_lines_inside_code_blocks_are_not_headings(self):
        text = (
            "# Setup\nRun this:\n\n```bash\n# install the tools\npip install rich\n```\n\n"
            "~~~~python\n# a comment\n~~~\n## still code\n~~~~\n\n# Usage\nCall it."
        )
        chunks = chunk_document(text, source_path="data/documents/test.md")
        self.assertEqual([c["heading_path"] for c in chunks], [["Setup"], ["Usage"]])
        self.assertIn("# install the tools", chunks[0]["content"])
        # A shorter "~~~" does not close a "~~~~" block
        self.assertIn("## still code", chunks[0]["content"])

    def test_unclosed_code_block_runs_to_end_of_document(self):
        text = "# Notes\n```\n# not a heading\n"
        chunks = chunk_document(text, source_path="data/documents/test.md")
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["heading_path"], ["Notes"])

    def test_heading_only_sections_are_skipped(self):
        text = "# Career\n\n## Goals\nLearn Rust.\n\n## Empty\n\n# Health\nWalk daily.\n\n## Trailing"
        chunks = chunk_document(text, source_path="data/documents/test.md")
        self.assertEqual([c["heading_path"] for c in chunks], [["Career", "Goals"], ["Health"]])
        # The skipped parent heading survives in the child's heading_path, not in its text
        self.assertTrue(chunks[0]["content"].startswith("## Goals"))

    def test_document_with_only_headings_gives_no_chunks(self):
        self.assertEqual(chunk_document("# Title\n\n## Part", source_path="data/documents/test.md"), [])

    def test_content_hash_is_sha256_of_content(self):
        chunks = chunk_document("# Garden\nPlant tomatoes.", source_path="data/documents/test.md")
        expected = hashlib.sha256(chunks[0]["content"].encode("utf-8")).hexdigest()
        self.assertEqual(chunks[0]["content_hash"], expected)

    def test_content_hash_changes_only_with_content(self):
        before = chunk_document("# Garden\nPlant tomatoes.\n\n# Tools\nBuy a spade.", "data/documents/test.md")
        after = chunk_document("# Garden\nPlant beans.\n\n# Tools\nBuy a spade.", "data/documents/test.md")
        self.assertNotEqual(before[0]["content_hash"], after[0]["content_hash"])
        self.assertEqual(before[1]["content_hash"], after[1]["content_hash"])
        # Same ID, new hash: the store will know this one chunk needs a new vector
        self.assertEqual(before[0]["chunk_id"], after[0]["chunk_id"])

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

    def test_same_file_name_in_different_folders_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs_dir = Path(tmp) / "data" / "documents"
            output_dir = Path(tmp) / "data" / "processed"
            for folder, text in (("work", "# Plans\nShip the app."), ("home", "# Plans\nPaint the fence.")):
                (docs_dir / folder).mkdir(parents=True)
                (docs_dir / folder / "notes.md").write_text(text, encoding="utf-8")

            summary = IngestionPipeline(docs_dir=str(docs_dir), output_dir=str(output_dir)).run()

            self.assertEqual(summary["processed_files"], 2)
            work = json.loads((output_dir / "work" / "notes.json").read_text(encoding="utf-8"))
            home = json.loads((output_dir / "home" / "notes.json").read_text(encoding="utf-8"))
        self.assertIn("Ship the app", work[0]["content"])
        self.assertIn("Paint the fence", home[0]["content"])

    def test_unreadable_file_is_reported_and_others_still_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs_dir = Path(tmp) / "data" / "documents"
            output_dir = Path(tmp) / "data" / "processed"
            docs_dir.mkdir(parents=True)
            (docs_dir / "good.md").write_text("# Notes\nAll fine.", encoding="utf-8")
            (docs_dir / "bad.md").write_bytes(b"# Notes\n\xff\xfe not utf-8")
            pipeline = IngestionPipeline(docs_dir=str(docs_dir), output_dir=str(output_dir))

            with self.assertRaises(IngestionError) as ctx:
                pipeline.process_file(docs_dir / "bad.md")
            self.assertIn("bad.md", str(ctx.exception))

            with self.assertLogs("app.ingestion.pipeline", level="ERROR"):
                summary = pipeline.run()

        self.assertEqual(summary["processed_files"], 1)
        self.assertEqual([f["file_name"] for f in summary["failed_files"]], ["bad.md"])

    def test_empty_document_gives_no_chunks(self):
        self.assertEqual(chunk_document("", "data/documents/test.md"), [])
        self.assertEqual(chunk_document(clean_markdown("  \n\n \n"), "data/documents/test.md"), [])

    def test_document_without_headings_is_one_chunk_with_empty_path(self):
        chunks = chunk_document("Just a note.\n\nSecond paragraph.", "data/documents/test.md")
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["heading_path"], [])
        self.assertEqual(chunks[0]["section"], "General")

    def test_very_long_paragraph_is_split_into_bounded_chunks(self):
        text = "# Log\n" + "word " * 1000  # one 5000-character line, no paragraph breaks
        chunks = chunk_document(text, "data/documents/test.md", max_chunk_chars=1200, overlap_chars=200)
        self.assertGreater(len(chunks), 3)
        for chunk in chunks:
            self.assertLessEqual(len(chunk["content"]), 1200)
            self.assertGreater(len(chunk["content"]), 20)  # no tiny heading-only leftover
            self.assertEqual(chunk["heading_path"], ["Log"])
        self.assertEqual(len({c["chunk_id"] for c in chunks}), len(chunks))

    def test_long_text_without_spaces_is_still_split(self):
        chunks = chunk_document("# Blob\n" + "x" * 3000, "data/documents/test.md")
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c["content"]) <= 1200 for c in chunks))


if __name__ == "__main__":
    unittest.main()
