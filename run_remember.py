"""
CLI: save one new fact as a dated memory, then refresh the processed notes.

Usage:
    python run_remember.py --topic Career "I want to pursue an MBA."
    python run_remember.py "I switched to Linux."          (topic defaults to Notes)
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import List

project_root = Path(__file__).parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.ingestion.pipeline import run_pipeline
from app.ingestion.sources import read_sources_file
from app.memory.remember import MemorySaveError, remember


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Save a new fact to the Second Brain")
    parser.add_argument("fact", help="the fact to remember, one sentence")
    parser.add_argument("--topic", default="Notes", help="heading for the fact (default: Notes)")
    parser.add_argument("--docs-dir", default=str(project_root / "data/documents"))
    parser.add_argument("--output-dir", default=str(project_root / "data/processed"))
    parser.add_argument("--no-ingest", action="store_true", help="do not refresh processed notes")
    parser.add_argument("--auto", action="store_true",
                        help="mark as captured automatically: saved under memories/auto/")
    parser.add_argument("--sources-file", default=str(project_root / "data/sources.txt"))
    args = parser.parse_args(argv)

    try:
        result = remember(Path(args.docs_dir), args.fact, args.topic, auto=args.auto)
    except MemorySaveError as error:
        print(f"Not saved: {error}.", file=sys.stderr)
        return 1
    if not result.added:
        print("Already in your notes, nothing added.")
        return 0
    print(f"Saved to {result.path.as_posix()}.")
    if not args.no_ingest:
        summary = run_pipeline(docs_dir=args.docs_dir, output_dir=args.output_dir,
                               extra_dirs=read_sources_file(Path(args.sources_file)))
        print(f"Notes refreshed: {summary['total_chunks']} pieces.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    sys.exit(main())
