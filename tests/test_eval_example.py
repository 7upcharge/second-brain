import json
import unittest
from pathlib import Path

from app.retrieval.evaluate import evaluate
from app.retrieval.keyword import KeywordIndex

EXAMPLE = Path(__file__).parent.parent / "docs" / "examples" / "eval-questions.example.json"


class EvalExampleFileTest(unittest.TestCase):
    def test_example_file_is_accepted_by_evaluate(self) -> None:
        cases = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        chunks = [{"chunk_id": "c1", "heading_path": ["Plans"], "content": "made up gardening notes"}]
        report = evaluate(KeywordIndex(chunks), cases, top_k=5)
        self.assertEqual(len(report.cases), 2)
        # The placeholder ID is not a real chunk, so only the "irrelevant" case can hit.
        self.assertEqual([c.hit for c in report.cases], [False, True])


if __name__ == "__main__":
    unittest.main()
