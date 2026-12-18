"""
CLI: list duplicate notes and topics that appear in more than one document.

Usage:
    python run_review.py
    python run_review.py --json        (for Claude Code)

It only lists candidates with headings and dates; it never prints whole notes.
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List

project_root = Path(__file__).parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.memory.review import Pair, find_duplicates, find_topic_overlaps
from run_search import heading_text, load_chunks


def describe(chunk: Dict[str, Any]) -> Dict[str, Any]:
    return {"chunk_id": chunk.get("chunk_id"), "heading": heading_text(chunk),
            "source": chunk.get("source"), "as_of": chunk.get("as_of")}


def as_dicts(pairs: List[Pair]) -> List[Dict[str, Any]]:
    return [{"reason": p.reason, "first": describe(p.first), "second": describe(p.second)}
            for p in pairs]


def format_text(title: str, pairs: List[Pair]) -> List[str]:
    lines = [f"{title}: {len(pairs)}"]
    for p in pairs:
        for side in (p.first, p.second):
            d = describe(side)
            date = d["as_of"] or "no date"
            lines.append(f"   - {d['heading']}  [{date}]  ({d['source']})")
        lines.append(f"     reason: {p.reason}")
    return lines


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Second Brain memory review")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--processed-dir", default=str(project_root / "data/processed"))
    args = parser.parse_args(argv)

    chunks = load_chunks(Path(args.processed_dir))
    if not chunks:
        print(f"No processed notes found in {args.processed_dir}. "
              "Run run_ingestion.py first.", file=sys.stderr)
        return 1

    duplicates = find_duplicates(chunks)
    overlaps = find_topic_overlaps(chunks)
    if args.json:
        print(json.dumps({"duplicates": as_dicts(duplicates),
                          "same_topic": as_dicts(overlaps)}, indent=2, ensure_ascii=False))
    else:
        print("\n".join(format_text("Possible duplicates", duplicates)
                        + format_text("Same topic in different files (check which is current)",
                                      overlaps)))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    # Windows pipes default to cp1252, which cannot print emoji or arrows in notes
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
