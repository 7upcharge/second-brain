"""
CLI entrypoint to run the Second Brain document ingestion pipeline.

Usage:
    python run_ingestion.py
    python run_ingestion.py --docs-dir data/documents --output-dir data/processed
    python run_ingestion.py --include-dir C:/path/to/other/notes

Extra folders listed in data/sources.txt (one per line) are always read too (ADR-017).
"""

import argparse
import logging
import os
import sys
from pathlib import Path

# Add project root to path for module imports
project_root = Path(__file__).parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.ingestion.pipeline import run_pipeline
from app.ingestion.sources import combine, read_sources_file


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Second Brain Document Ingestion Pipeline"
    )
    parser.add_argument(
        "--docs-dir",
        type=str,
        default=str(project_root / "data/documents"),
        help="Directory containing source markdown files (default: data/documents)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(project_root / "data/processed"),
        help="Directory to save processed JSON chunks (default: data/processed)"
    )

    parser.add_argument("--include-dir", action="append", default=[],
                        help="extra folder to read; can be given more than once")
    parser.add_argument("--sources-file", default=str(project_root / "data/sources.txt"),
                        help="file listing extra folders (default: data/sources.txt)")
    args = parser.parse_args(argv)
    extra_dirs = combine(read_sources_file(Path(args.sources_file)), args.include_dir)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    print("==========================================")
    print("  Second Brain — Document Ingestion CLI   ")
    print("==========================================")
    
    summary = run_pipeline(docs_dir=args.docs_dir, output_dir=args.output_dir, extra_dirs=extra_dirs)

    print("\n------------------------------------------")
    print(f"Ingestion complete!")
    print(f"Total Files Processed : {summary['processed_files']}")
    print(f"Total Chunks Created  : {summary['total_chunks']}")
    print(f"Files Skipped (errors): {len(summary['failed_files'])}")
    if extra_dirs:
        print(f"Extra folders read    : {len(extra_dirs) - len(summary['missing_dirs'])} of {len(extra_dirs)}")
    for missing in summary["missing_dirs"]:
        print(f"Folder not found      : {missing}")
    if summary["removed_outputs"]:
        print(f"Removed stale outputs : {len(summary['removed_outputs'])}")
    print("------------------------------------------")
    return 1 if summary["failed_files"] or summary["missing_dirs"] else 0


if __name__ == "__main__":
    sys.exit(main())
