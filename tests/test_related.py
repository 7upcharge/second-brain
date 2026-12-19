import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import run_related
from app.retrieval.keyword import KeywordIndex


def chunk(chunk_id, heading, content, content_hash=None):
    item = {"chunk_id": chunk_id, "heading_path": [heading], "content": content,
            "source": f"{chunk_id}.md", "section": heading}
    if content_hash:
        item["content_hash"] = content_hash
    return item


CHUNKS = [
    chunk("a", "Piano", "I practise the piano every evening and want to play Chopin nocturnes."),
    chunk("b", "Music goal", "My goal is a Chopin recital; the piano teacher says practise daily."),
    chunk("c", "Food", "Pasta with tomato sauce on Sunday."),
    chunk("d", "Travel", "A trip to the mountains in June."),
    chunk("e", "Chopin", "Listening to Chopin on the train.", content_hash="same"),
    chunk("f", "Copy", "Listening to Chopin on the train.", content_hash="same"),
]


class RelatedTests(unittest.TestCase):
    def test_related_chunk_is_found_and_unrelated_is_not(self):
        results = KeywordIndex(CHUNKS).related("a")
        ids = [r.chunk["chunk_id"] for r in results]
        self.assertEqual(ids[0], "b")
        self.assertNotIn("a", ids)
        self.assertNotIn("c", ids)
        self.assertNotIn("d", ids)
        self.assertIn("chopin", results[0].shared_terms)

    def test_exact_copy_is_not_listed_as_related(self):
        ids = [r.chunk["chunk_id"] for r in KeywordIndex(CHUNKS).related("e", min_shared=1)]
        self.assertNotIn("f", ids)

    def test_unknown_id_and_bad_top_k_raise(self):
        index = KeywordIndex(CHUNKS)
        with self.assertRaises(KeyError):
            index.related("nope")
        with self.assertRaises(ValueError):
            index.related("a", top_k=0)

    def test_top_k_limits_results(self):
        self.assertLessEqual(len(KeywordIndex(CHUNKS).related("a", top_k=1)), 1)


class RunRelatedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "notes.json").write_text(json.dumps(CHUNKS), encoding="utf-8")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_related.main([*args, "--processed-dir", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def test_text_output(self):
        code, out, _ = self.run_cli("a")
        self.assertEqual(code, 0)
        self.assertIn("Music goal", out)
        self.assertIn("shared words:", out)

    def test_json_output(self):
        code, out, _ = self.run_cli("a", "--json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(data[0]["chunk_id"], "b")
        self.assertIn("shared_terms", data[0])

    def test_unknown_id_gives_clear_error(self):
        code, _, err = self.run_cli("nope")
        self.assertEqual(code, 1)
        self.assertIn("No chunk with id", err)

    def test_missing_notes_folder_message(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_related.main(["a", "--processed-dir", str(self.root / "empty")])
        self.assertEqual(code, 1)
        self.assertIn("run_ingestion.py", err.getvalue())


if __name__ == "__main__":
    unittest.main()
