"""
CLI: list the chunks most related to one chunk (shared rare words, BM25).

Usage:
    python run_related.py <chunk_id>
    python run_related.py --top-k 3 --json <chunk_id>

Chunk ids come from `run_search.py --json` or `run_topics.py`.
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import List

project_root = Path(__file__).parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.retrieval.keyword import KeywordIndex, RelatedResult
from run_search import heading_text, load_chunks, preview


def format_text(results: List[RelatedResult]) -> str:
    if not results:
        return "No related notes found."
    lines = []
    for r in results:
        as_of = f"  (as of {r.chunk['as_of']})" if r.chunk.get("as_of") else ""
        lines.append(f"{r.rank}. score={r.score:.4f}  {heading_text(r.chunk)}{as_of}")
        lines.append(f"   source: {r.chunk.get('source', '')}  id: {r.chunk.get('chunk_id', '')}")
        lines.append(f"   shared words: {', '.join(r.shared_terms)}")
        lines.append(f"   {preview(str(r.chunk.get('content', '')))}")
    return "\n".join(lines)


def format_json(results: List[RelatedResult]) -> str:
    items = [
        {
            "chunk_id": r.chunk.get("chunk_id"),
            "heading_path": r.chunk.get("heading_path", []),
            "source": r.chunk.get("source"),
            "score": r.score,
            "as_of": r.chunk.get("as_of"),
            "shared_terms": r.shared_terms,
            "content": r.chunk.get("content", ""),
        }
        for r in results
    ]
    return json.dumps(items, indent=2, ensure_ascii=False)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Second Brain: notes related to one chunk")
    parser.add_argument("chunk_id", help="id of the chunk (from run_search.py --json)")
    parser.add_argument("--top-k", type=int, default=5, help="number of results (default: 5)")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--processed-dir", default=str(project_root / "data/processed"),
                        help="folder with chunk JSON files (default: data/processed)")
    args = parser.parse_args(argv)
    if args.top_k < 1:
        parser.error("--top-k must be at least 1")

    chunks = load_chunks(Path(args.processed_dir))
    if not chunks:
        print(f"No processed notes found in {args.processed_dir}. "
              "Run run_ingestion.py first.", file=sys.stderr)
        return 1
    try:
        results = KeywordIndex(chunks).related(args.chunk_id, top_k=args.top_k)
    except KeyError:
        print(f"No chunk with id {args.chunk_id!r}. Get ids from: "
              "python run_search.py --json \"your topic\"", file=sys.stderr)
        return 1
    print(format_json(results) if args.json else format_text(results))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
