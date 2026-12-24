import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import run_remember
import run_review


class RunRememberCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.docs = self.root / "documents"
        self.docs.mkdir()
        self.out = self.root / "processed"
        self.base = ["--docs-dir", str(self.docs), "--output-dir", str(self.out),
                     "--sources-file", str(self.root / "no-sources.txt")]

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = run_remember.main([*self.base, *args])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_saves_a_fact_and_refreshes_notes(self):
        code, out, _ = self.run_cli("--topic", "Hobbies", "I started learning the cello.")
        self.assertEqual(code, 0)
        self.assertIn("Saved to", out)
        self.assertIn("Notes refreshed", out)
        self.assertTrue(any((self.docs / "memories").glob("*.md")))
        self.assertTrue(any(self.out.rglob("*.json")))

    def test_same_fact_twice_is_not_added_again(self):
        self.run_cli("--no-ingest", "I started learning the cello.")
        code, out, _ = self.run_cli("--no-ingest", "I started learning the cello.")
        self.assertEqual(code, 0)
        self.assertIn("Already in your notes", out)

    def test_no_ingest_leaves_processed_folder_empty(self):
        code, _, _ = self.run_cli("--no-ingest", "I like green tea.")
        self.assertEqual(code, 0)
        self.assertFalse(self.out.exists())

    def test_auto_saves_under_auto_folder(self):
        self.run_cli("--no-ingest", "--auto", "I am reading a book on gardens.")
        self.assertTrue(any((self.docs / "memories" / "auto").glob("*.md")))


class RunReviewCliTests(unittest.TestCase):
    def test_missing_processed_folder_returns_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = run_review.main(["--processed-dir", str(Path(tmp) / "none")])
        self.assertEqual(code, 1)
        self.assertIn("run_ingestion.py", stderr.getvalue())

    def test_json_output_has_both_lists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs, out = root / "documents", root / "processed"
            docs.mkdir()
            (docs / "a.md").write_text(
                "# Plans\n\nI will practise the cello every evening.\n", encoding="utf-8")
            (docs / "b.md").write_text(
                "# Plans\n\nI will practise the cello every evening.\n", encoding="utf-8")
            import run_ingestion
            with contextlib.redirect_stdout(io.StringIO()):
                run_ingestion.main(["--docs-dir", str(docs), "--output-dir", str(out),
                                    "--sources-file", str(root / "none.txt")])
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = run_review.main(["--json", "--processed-dir", str(out)])
        self.assertEqual(code, 0)
        data = json.loads(stdout.getvalue())
        self.assertEqual(set(data), {"duplicates", "same_topic"})


if __name__ == "__main__":
    unittest.main()
