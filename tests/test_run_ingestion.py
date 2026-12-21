import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import run_ingestion
import run_search


class RunIngestionCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.docs = self.root / "documents"
        self.docs.mkdir()
        (self.docs / "plans.md").write_text(
            "# Plans\n\nI will practise the cello every evening this winter.\n", encoding="utf-8")
        self.extra = self.root / "project"
        self.extra.mkdir()
        (self.extra / "README.md").write_text(
            "# Garden Robot\n\nA small robot that waters tomatoes.\n", encoding="utf-8")
        self.out = self.root / "processed"
        # an absent sources file, so the real data/sources.txt is never read
        self.base = ["--docs-dir", str(self.docs), "--output-dir", str(self.out),
                     "--sources-file", str(self.root / "no-sources.txt")]

    def run_cli(self, *extra):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = run_ingestion.main([*self.base, *extra])
        return code, stdout.getvalue()

    def search(self, query):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            run_search.main([query, "--json", "--processed-dir", str(self.out)])
        return json.loads(out.getvalue())

    def test_plain_run_writes_chunks_and_exits_zero(self):
        code, text = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("Total Files Processed : 1", text)
        self.assertTrue(self.search("cello"))

    def test_include_dir_makes_project_notes_searchable(self):
        code, text = self.run_cli("--include-dir", str(self.extra))
        self.assertEqual(code, 0)
        self.assertIn("Extra folders read    : 1 of 1", text)
        self.assertTrue(self.search("tomatoes"))

    def test_missing_include_dir_is_reported_and_exits_one(self):
        missing = self.root / "does-not-exist"
        code, text = self.run_cli("--include-dir", str(missing))
        self.assertEqual(code, 1)
        self.assertIn("Folder not found", text)
        # the notes that do exist are still processed
        self.assertTrue(self.search("cello"))


if __name__ == "__main__":
    unittest.main()
