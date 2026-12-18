"""
CLI: the knowledge map of the notes.

Usage:
    python run_topics.py                     all topics with size and date; thin ones marked
    python run_topics.py --since 2026-12-01  only topics dated on or after that day
    python run_topics.py --json              for Claude Code
"""

import argparse
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path
from typing import List

project_root = Path(__file__).parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.assistant.topics import build_topics, changed_since
from run_search import load_chunks


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Second Brain knowledge map")
    parser.add_argument("--since", help="only topics dated on or after this date (YYYY-MM-DD or YYYY-MM)")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--processed-dir", default=str(project_root / "data/processed"))
    args = parser.parse_args(argv)

    chunks = load_chunks(Path(args.processed_dir))
    if not chunks:
        print(f"No processed notes found in {args.processed_dir}. "
              "Run run_ingestion.py first.", file=sys.stderr)
        return 1

    topics = build_topics(chunks)
    if args.since:
        topics = changed_since(topics, args.since)

    if args.json:
        print(json.dumps([dict(asdict(t), thin=t.thin) for t in topics], indent=2, ensure_ascii=False))
        return 0
    for t in topics:
        flag = "  (thin)" if t.thin else ""
        date = t.as_of or "no date"
        print(f"{t.words:5d} words  [{date}]  {t.heading}{flag}")
    print(f"\n{len(topics)} topics, {sum(t.thin for t in topics)} thin "
          f"(fewer than 40 words), {sum(1 for t in topics if t.as_of)} dated.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    # Windows pipes default to cp1252, which cannot print emoji or arrows in notes
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
