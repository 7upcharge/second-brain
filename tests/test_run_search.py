import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import run_search


def chunk(chunk_id, heading_path, content, source="work/notes.md"):
    return {"chunk_id": chunk_id, "heading_path": heading_path, "content": content,
            "source": source, "section": heading_path[-1] if heading_path else "General"}


class RunSearchTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "work").mkdir()
        (self.root / "work" / "notes.json").write_text(json.dumps([
            chunk("c1", ["Goals"], "I want to learn the piano. " + "x" * 300),
            chunk("c2", ["Food"], "Pasta on Sunday."),
        ]), encoding="utf-8")
        (self.root / "home.json").write_text(json.dumps([
            chunk("c3", ["Travel"], "Plan a trip to the mountains.", source="home.md"),
        ]), encoding="utf-8")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_search.main([*args, "--processed-dir", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def test_loads_chunks_recursively(self):
        chunks = run_search.load_chunks(self.root)
        self.assertEqual({c["chunk_id"] for c in chunks}, {"c1", "c2", "c3"})

    def test_text_output_has_rank_heading_source_preview(self):
        code, out, _ = self.run_cli("piano")
        self.assertEqual(code, 0)
        self.assertIn("1. score=", out)
        self.assertIn("Goals", out)
        self.assertIn("source: work/notes.md", out)
        self.assertIn("...", out)  # long chunk preview is cut
        self.assertNotIn("x" * 250, out)
        self.assertNotIn("Pasta", out)

    def test_json_output_has_full_text(self):
        code, out, _ = self.run_cli("--json", "piano", "mountains")
        self.assertEqual(code, 0)
        items = json.loads(out)
        self.assertEqual({i["chunk_id"] for i in items}, {"c1", "c3"})
        first = next(i for i in items if i["chunk_id"] == "c1")
        self.assertEqual(set(first),
                         {"chunk_id", "heading_path", "source", "score", "as_of", "content"})
        self.assertIn("x" * 300, first["content"])

    def test_top_k(self):
        _, out, _ = self.run_cli("--json", "--top-k", "1", "piano", "mountains")
        self.assertEqual(len(json.loads(out)), 1)

    def test_no_match(self):
        code, out, _ = self.run_cli("spaceship")
        self.assertEqual(code, 0)
        self.assertIn("No matching notes", out)
        code, out, _ = self.run_cli("--json", "spaceship")
        self.assertEqual(json.loads(out), [])

    def test_missing_folder_exits_1(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_search.main(["goals", "--processed-dir", str(self.root / "nope")])
        self.assertEqual(code, 1)
        self.assertIn("run_ingestion.py", err.getvalue())

    def test_empty_folder_exits_1(self):
        empty = self.root / "empty"
        empty.mkdir()
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_search.main(["goals", "--processed-dir", str(empty)])
        self.assertEqual(code, 1)
        self.assertIn("run_ingestion.py", err.getvalue())


class LoadChunksTests(unittest.TestCase):
    def test_copies_in_extra_folders_are_skipped(self):
        import tempfile
        from run_search import load_chunks
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "_extra" / "os").mkdir(parents=True)
            original = {"chunk_id": "main", "content_hash": "h1", "content": "x", "source": "me.md"}
            copy = dict(original, chunk_id="copy", source="os/me.md")
            other = {"chunk_id": "other", "content_hash": "h2", "content": "y", "source": "os/b.md"}
            (base / "me.json").write_text(json.dumps([original]), encoding="utf-8")
            (base / "_extra" / "os" / "a.json").write_text(json.dumps([copy, other]), encoding="utf-8")
            self.assertEqual([c["chunk_id"] for c in load_chunks(base)], ["main", "other"])


if __name__ == "__main__":
    unittest.main()
