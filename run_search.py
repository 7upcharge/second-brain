"""
CLI: keyword search (BM25) over the processed chunks.

Usage:
    python run_search.py "what are my goals" "career plans"
    python run_search.py --top-k 3 --json "goals" "plans"

Each argument is one query; the rankings of all queries are combined.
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

from app.retrieval.keyword import KeywordIndex, KeywordResult

logger = logging.getLogger(__name__)

PREVIEW_CHARS = 200


def _main_documents_first(path: Path) -> tuple:
    """Sort key: data/documents outputs before extra-folder outputs (_extra/), then by path."""
    return ("_extra" in path.parts, str(path))


def load_chunks(processed_dir: Path) -> List[Dict[str, Any]]:
    """Read every chunk from all JSON files under processed_dir (recursively). Main documents
    come first; a chunk whose exact text already appeared (same content hash, for example a
    copied note in an extra folder) is skipped, so copies never crowd out other results."""
    chunks: List[Dict[str, Any]] = []
    seen_hashes = set()
    for path in sorted(processed_dir.rglob("*.json"), key=_main_documents_first):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            logger.warning("Skipping unreadable file %s: %s", path.name, error)
            continue
        if not isinstance(data, list):
            continue
        for item in data:
            if not isinstance(item, dict):
                continue
            content_hash = item.get("content_hash")
            if content_hash and content_hash in seen_hashes:
                continue
            if content_hash:
                seen_hashes.add(content_hash)
            chunks.append(item)
    return chunks


def heading_text(chunk: Dict[str, Any]) -> str:
    path = chunk.get("heading_path") or []
    return " > ".join(path) if path else str(chunk.get("section", ""))


def preview(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= PREVIEW_CHARS else flat[:PREVIEW_CHARS] + "..."


def format_text(results: List[KeywordResult]) -> str:
    if not results:
        return "No matching notes found."
    lines = []
    for r in results:
        as_of = f"  (as of {r.chunk['as_of']})" if r.chunk.get("as_of") else ""
        lines.append(f"{r.rank}. score={r.score:.4f}  {heading_text(r.chunk)}{as_of}")
        lines.append(f"   source: {r.chunk.get('source', '')}")
        lines.append(f"   {preview(str(r.chunk.get('content', '')))}")
    return "\n".join(lines)


def format_json(results: List[KeywordResult]) -> str:
    items = [
        {
            "chunk_id": r.chunk.get("chunk_id"),
            "heading_path": r.chunk.get("heading_path", []),
            "source": r.chunk.get("source"),
            "score": r.score,
            "as_of": r.chunk.get("as_of"),
            "content": r.chunk.get("content", ""),
        }
        for r in results
    ]
    return json.dumps(items, indent=2, ensure_ascii=False)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Second Brain keyword search")
    parser.add_argument("queries", nargs="+", help="one or more queries (each argument is one query)")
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

    results = KeywordIndex(chunks).search(args.queries, top_k=args.top_k)
    print(format_json(results) if args.json else format_text(results))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    # Windows pipes default to cp1252, which cannot print emoji or arrows in notes
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
