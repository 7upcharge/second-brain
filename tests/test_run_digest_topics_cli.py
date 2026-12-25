import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import run_digest
import run_topics


def run_main(module, args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = module.main(args)
    return code, out.getvalue(), err.getvalue()


class RunDigestCliTests(unittest.TestCase):
    def test_parse_since_date_and_time(self):
        self.assertEqual(run_digest.parse_since("2026-12-18T09:30").replace(tzinfo=None),
                         datetime(2026, 12, 18, 9, 30))
        self.assertIsNotNone(run_digest.parse_since("2026-12-18").tzinfo)

    def test_parse_since_default_is_yesterday_midnight(self):
        since = run_digest.parse_since(None)
        self.assertEqual((since.hour, since.minute, since.second), (0, 0, 0))
        self.assertLess(since, datetime.now().astimezone())

    def test_bad_since_is_a_clear_error(self):
        with self.assertRaises(SystemExit) as caught, contextlib.redirect_stderr(io.StringIO()) as err:
            run_digest.main(["--since", "yesterday"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--since must look like", err.getvalue())

    def test_empty_projects_folder_prints_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = run_main(run_digest, ["--since", "2026-12-18", "--projects-dir", tmp])
        self.assertEqual(code, 0)
        self.assertIn("(0 found)", out)


class RunTopicsCliTests(unittest.TestCase):
    def test_text_output_marks_thin_topics(self):
        chunks = [
            {"heading_path": ["Me", "Goals"], "content": "word " * 50, "source": "a.md", "as_of": "2026-12-19"},
            {"heading_path": ["Me", "Coffee"], "content": "filter coffee", "source": "a.md", "as_of": None},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.json").write_text(json.dumps(chunks), encoding="utf-8")
            code, out, _ = run_main(run_topics, ["--processed-dir", tmp])
        self.assertEqual(code, 0)
        self.assertIn("Me > Coffee  (thin)", out)
        self.assertIn("no date", out)
        self.assertIn("2 topics, 1 thin", out)

    def test_empty_folder_says_to_run_ingestion(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run_main(run_topics, ["--processed-dir", tmp])
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("run_ingestion.py", err)


if __name__ == "__main__":
    unittest.main()
