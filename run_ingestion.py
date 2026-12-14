"""
CLI entrypoint to run the Second Brain document ingestion pipeline.

Usage:
    python run_ingestion.py
    python run_ingestion.py --docs-dir data/documents --output-dir data/processed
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


def main():
    parser = argparse.ArgumentParser(
        description="Second Brain Document Ingestion Pipeline"
    )
    parser.add_argument(
        "--docs-dir",
        type=str,
        default="data/documents",
        help="Directory containing source markdown files (default: data/documents)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="data/processed",
        help="Directory to save processed JSON chunks (default: data/processed)"
    )

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    print("==========================================")
    print("  Second Brain — Document Ingestion CLI   ")
    print("==========================================")
    
    summary = run_pipeline(docs_dir=args.docs_dir, output_dir=args.output_dir)

    print("\n------------------------------------------")
    print(f"Ingestion complete!")
    print(f"Total Files Processed : {summary['processed_files']}")
    print(f"Total Chunks Created  : {summary['total_chunks']}")
    print(f"Files Skipped (errors): {len(summary['failed_files'])}")
    print("------------------------------------------")
    return 1 if summary["failed_files"] else 0


if __name__ == "__main__":
    sys.exit(main())
