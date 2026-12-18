import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from app.assistant.topics import build_topics, changed_since
import run_topics


def chunk(path, content, source="a.md", as_of=None):
    return {"heading_path": path, "content": content, "source": source, "as_of": as_of}


CHUNKS = [
    chunk(["Me", "Goals"], "word " * 30),
    chunk(["Me", "Goals"], "word " * 30),
    chunk(["Me", "Coffee"], "I like filter coffee"),
    chunk(["Updates", "Career (19 Dec 2026)"], "word " * 50, source="b.md", as_of="2026-12-19"),
    chunk(["Updates", "Skills"], "word " * 50, source="b.md", as_of="2026-11"),
]


class TopicTests(unittest.TestCase):
    def test_groups_by_source_and_heading(self):
        topics = build_topics(CHUNKS)
        self.assertEqual([t.heading for t in topics],
                         ["Me > Goals", "Me > Coffee", "Updates > Career (19 Dec 2026)", "Updates > Skills"])
        goals = topics[0]
        self.assertEqual((goals.pieces, goals.words, goals.thin), (2, 60, False))
        self.assertTrue(topics[1].thin)

    def test_changed_since(self):
        topics = build_topics(CHUNKS)
        self.assertEqual([t.heading for t in changed_since(topics, "2026-12-01")],
                         ["Updates > Career (19 Dec 2026)"])
        self.assertEqual(len(changed_since(topics, "2026-11")), 2)

    def test_cli_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            processed = Path(tmp)
            (processed / "a.json").write_text(json.dumps(CHUNKS), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = run_topics.main(["--json", "--since", "2026-12", "--processed-dir", tmp])
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual([d["heading"] for d in data], ["Updates > Career (19 Dec 2026)"])
        self.assertIn("thin", data[0])


if __name__ == "__main__":
    unittest.main()
