"""
CLI: measure retrieval quality (hit rate @K) against a private evaluation set.

Usage:
    python run_eval.py                      # uses data/eval/questions.json
    python run_eval.py --top-k 3 --eval-file path/to/questions.json

The evaluation file is a JSON list of cases (see app/retrieval/evaluate.py).
It holds personal questions, so it lives in data/ and is never committed.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List

project_root = Path(__file__).parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.retrieval.evaluate import EvaluationError, evaluate
from app.retrieval.keyword import KeywordIndex
from run_search import load_chunks


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Second Brain retrieval evaluation")
    parser.add_argument("--top-k", type=int, default=5, help="results per question (default: 5)")
    parser.add_argument("--eval-file", default=str(project_root / "data/eval/questions.json"))
    parser.add_argument("--processed-dir", default=str(project_root / "data/processed"))
    args = parser.parse_args(argv)
    if args.top_k < 1:
        parser.error("--top-k must be at least 1")

    eval_path = Path(args.eval_file)
    if not eval_path.is_file():
        print(f"Evaluation file not found: {eval_path}. "
              "Create a JSON list of questions with expected chunk IDs.", file=sys.stderr)
        return 1
    chunks = load_chunks(Path(args.processed_dir))
    if not chunks:
        print(f"No processed notes found in {args.processed_dir}. "
              "Run run_ingestion.py first.", file=sys.stderr)
        return 1

    try:
        cases = json.loads(eval_path.read_text(encoding="utf-8"))
        if not isinstance(cases, list) or not cases:
            raise EvaluationError("the evaluation file must be a non-empty JSON list")
        report = evaluate(KeywordIndex(chunks), cases, top_k=args.top_k)
    except (json.JSONDecodeError, EvaluationError) as error:
        print(f"Bad evaluation file: {error}", file=sys.stderr)
        return 1

    for case in report.cases:
        print(f"{'HIT ' if case.hit else 'MISS'}  {case.question}")
    hits = sum(c.hit for c in report.cases)
    print(f"\nHit rate @{report.top_k}: {hits}/{len(report.cases)} = {report.hit_rate:.0%}")
    return 0


if __name__ == "__main__":
    # Windows pipes default to cp1252, which cannot print emoji or arrows in notes
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
