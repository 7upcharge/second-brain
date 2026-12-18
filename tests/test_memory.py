import contextlib
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.ingestion.pipeline import IngestionPipeline
from app.memory.remember import MemorySaveError, normalize, remember
from app.memory.review import find_duplicates, find_topic_overlaps, topic_words
import run_remember
import run_review

DAY = date(2026, 12, 19)


class RememberTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.docs = Path(self.tmp.name) / "data" / "documents"
        self.docs.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_saves_dated_fact_in_monthly_file(self):
        result = remember(self.docs, "I want to learn Rust.", "Learning", DAY)
        self.assertTrue(result.added)
        self.assertEqual(result.path, self.docs / "memories" / "2026-12.md")
        text = result.path.read_text(encoding="utf-8")
        self.assertIn("# Memories, December 2026", text)
        self.assertIn("## Learning (19 Dec 2026)", text)
        self.assertIn("- I want to learn Rust.", text)

    def test_same_topic_same_day_shares_a_heading(self):
        remember(self.docs, "Fact one.", "Learning", DAY)
        remember(self.docs, "Fact two.", "Learning", DAY)
        text = (self.docs / "memories" / "2026-12.md").read_text(encoding="utf-8")
        self.assertEqual(text.count("## Learning"), 1)
        remember(self.docs, "Fact three.", "Health", DAY)
        text = (self.docs / "memories" / "2026-12.md").read_text(encoding="utf-8")
        self.assertIn("## Health (19 Dec 2026)", text)

    def test_duplicate_fact_is_not_added(self):
        (self.docs / "old.md").write_text("# Me\n- I like green tea!\n", encoding="utf-8")
        result = remember(self.docs, "i like  GREEN tea", "Food", DAY)
        self.assertFalse(result.added)
        self.assertFalse((self.docs / "memories").exists())

    def test_rejects_empty_and_too_long(self):
        with self.assertRaises(MemorySaveError):
            remember(self.docs, "   ", "Notes", DAY)
        with self.assertRaises(MemorySaveError):
            remember(self.docs, "x" * 1001, "Notes", DAY)

    def test_topic_cannot_inject_headings(self):
        remember(self.docs, "A fact.", "# Evil\n## Topic", DAY)
        text = (self.docs / "memories" / "2026-12.md").read_text(encoding="utf-8")
        self.assertIn("## Evil Topic (19 Dec 2026)", text)

    def test_normalize(self):
        self.assertEqual(normalize("  Hello, World! "), "hello world")

    def test_memory_gets_as_of_date_after_ingestion(self):
        remember(self.docs, "I want to learn Rust.", "Learning", DAY)
        out = Path(self.tmp.name) / "data" / "processed"
        IngestionPipeline(docs_dir=str(self.docs), output_dir=str(out)).run()
        chunks = json.loads((out / "memories" / "2026-12.json").read_text(encoding="utf-8"))
        self.assertEqual([c["as_of"] for c in chunks], ["2026-12-19"])

    def test_cli(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = run_remember.main([
                "--docs-dir", str(self.docs),
                "--output-dir", str(Path(self.tmp.name) / "data" / "processed"),
                "--topic", "Learning", "I want to learn Rust."])
        self.assertEqual(code, 0)
        self.assertIn("Notes refreshed", stdout.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as again:
            run_remember.main(["--docs-dir", str(self.docs), "--no-ingest", "I want to learn Rust."])
        self.assertIn("Already in your notes", again.getvalue())


def chunk(cid, heading_path, content, source="a.md", content_hash=None, as_of=None):
    return {"chunk_id": cid, "heading_path": heading_path, "content": content, "source": source,
            "content_hash": content_hash or cid, "as_of": as_of}


class ReviewTests(unittest.TestCase):
    def test_exact_and_near_duplicates(self):
        chunks = [
            chunk("a", ["Food"], "I cook pasta every Sunday evening at home", content_hash="h1"),
            chunk("b", ["Food"], "I cook pasta every Sunday evening at home", content_hash="h1"),
            chunk("c", ["Cooking"], "I cook pasta every Sunday evening at home today"),
            chunk("d", ["Music"], "I practise the guitar"),
        ]
        reasons = {(p.first["chunk_id"], p.second["chunk_id"]): p.reason
                   for p in find_duplicates(chunks)}
        self.assertEqual(reasons[("a", "b")], "same text")
        self.assertIn(("a", "c"), reasons)
        self.assertNotIn(("a", "d"), reasons)

    def test_topic_words_drop_numbers_dates_and_generic_words(self):
        self.assertEqual(topic_words(chunk("x", ["14. Career Direction"], "")), {"career", "direction"})
        self.assertEqual(topic_words(chunk("x", ["Career plan update (19 Dec 2026)"], "")), {"career"})

    def test_same_topic_in_different_files_only(self):
        chunks = [
            chunk("old", ["14. Career Direction"], "AI engineer", source="me.md"),
            chunk("new", ["Career plan update (19 Dec 2026)"], "MBA", source="updates.md",
                  as_of="2026-12-19"),
            chunk("same", ["Career notes"], "x", source="me.md"),
        ]
        pairs = [(p.first["chunk_id"], p.second["chunk_id"]) for p in find_topic_overlaps(chunks)]
        self.assertIn(("old", "new"), pairs)
        self.assertNotIn(("old", "same"), pairs)

    def test_cli_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            processed = Path(tmp) / "processed"
            processed.mkdir()
            (processed / "a.json").write_text(json.dumps([
                chunk("old", ["Career Direction"], "AI engineer", source="me.md"),
                chunk("new", ["Career update"], "MBA", source="up.md", as_of="2026-12-19"),
            ]), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = run_review.main(["--json", "--processed-dir", str(processed)])
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual(len(data["same_topic"]), 1)
        self.assertNotIn("content", data["same_topic"][0]["first"])


if __name__ == "__main__":
    unittest.main()
