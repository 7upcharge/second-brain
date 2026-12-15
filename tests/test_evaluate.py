import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import run_eval
from app.retrieval.evaluate import EvaluationError, evaluate
from app.retrieval.keyword import KeywordIndex

CHUNKS = [
    {"chunk_id": "c1", "heading_path": ["Hobbies"], "content": "I enjoy painting landscapes."},
    {"chunk_id": "c2", "heading_path": ["Goals"], "content": "Save money for a bicycle."},
    {"chunk_id": "c3", "heading_path": ["Food"], "content": "Favourite meal is lentil soup."},
]


class EvaluateTests(unittest.TestCase):
    def setUp(self):
        self.index = KeywordIndex(CHUNKS)

    def test_hit_and_miss(self):
        report = evaluate(self.index, [
            {"question": "painting", "expected": ["c1"]},
            {"question": "painting", "expected": ["c2"]},
        ])
        self.assertEqual([c.hit for c in report.cases], [True, False])
        self.assertAlmostEqual(report.hit_rate, 0.5)

    def test_extra_queries_are_used(self):
        report = evaluate(self.index, [
            {"question": "what do I like to do", "queries": ["painting"], "expected": ["c1"]},
        ])
        self.assertTrue(report.cases[0].hit)

    def test_irrelevant_question_must_return_nothing(self):
        report = evaluate(self.index, [
            {"question": "volcano", "expected": []},
            {"question": "painting", "expected": []},
        ])
        self.assertEqual([c.hit for c in report.cases], [True, False])
        self.assertTrue(report.cases[0].irrelevant)

    def test_empty_case_list_gives_zero(self):
        self.assertEqual(evaluate(self.index, []).hit_rate, 0.0)

    def test_malformed_case_raises(self):
        with self.assertRaises(EvaluationError):
            evaluate(self.index, [{"expected": ["c1"]}])
        with self.assertRaises(EvaluationError):
            evaluate(self.index, [{"question": "x", "queries": "x"}])


class RunEvalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "processed").mkdir()
        (self.root / "processed" / "n.json").write_text(json.dumps(CHUNKS), encoding="utf-8")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_eval.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_prints_hit_rate(self):
        eval_file = self.root / "q.json"
        eval_file.write_text(json.dumps([
            {"question": "painting", "expected": ["c1"]},
            {"question": "bicycle", "expected": ["c3"]},
        ]), encoding="utf-8")
        code, out, _ = self.run_cli("--eval-file", str(eval_file),
                                    "--processed-dir", str(self.root / "processed"))
        self.assertEqual(code, 0)
        self.assertIn("Hit rate @5: 1/2 = 50%", out)

    def test_missing_eval_file_exits_1(self):
        code, _, err = self.run_cli("--eval-file", str(self.root / "none.json"),
                                    "--processed-dir", str(self.root / "processed"))
        self.assertEqual(code, 1)
        self.assertIn("not found", err)

    def test_bad_json_exits_1(self):
        bad = self.root / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        code, _, err = self.run_cli("--eval-file", str(bad),
                                    "--processed-dir", str(self.root / "processed"))
        self.assertEqual(code, 1)
        self.assertIn("Bad evaluation file", err)

    def test_no_processed_notes_exits_1(self):
        f = self.root / "q.json"
        f.write_text("[]", encoding="utf-8")
        code, _, err = self.run_cli("--eval-file", str(f), "--processed-dir", str(self.root / "empty"))
        self.assertEqual(code, 1)
        self.assertIn("run_ingestion.py", err)


if __name__ == "__main__":
    unittest.main()
