"""
CLI: a short digest of your Claude Code conversations, for automatic capture (ADR-018).

Usage:
    python run_digest.py                       conversations since yesterday 00:00
    python run_digest.py --since 2026-12-18    since that day
    python run_digest.py --since 2026-12-18T09:00

Only your messages and Claude's written replies are included, shortened and with
secret-looking strings masked. It prints to the screen and writes nothing.
"""

import argparse
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import List

project_root = Path(__file__).parent.resolve()
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.capture.transcripts import find_sessions, format_digest


def parse_since(value: str | None) -> datetime:
    if not value:
        yesterday = datetime.now().astimezone() - timedelta(days=1)
        return yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.astimezone()


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Digest of Claude Code conversations")
    parser.add_argument("--since", help="start date or time, YYYY-MM-DD[THH:MM] (default: yesterday)")
    parser.add_argument("--projects-dir", default=str(Path.home() / ".claude" / "projects"))
    parser.add_argument("--max-chars", type=int, default=40000)
    args = parser.parse_args(argv)
    try:
        since = parse_since(args.since)
    except ValueError:
        parser.error("--since must look like 2026-12-18 or 2026-12-18T09:00")
    sessions = find_sessions(Path(args.projects_dir), since)
    print(f"# Conversations since {since:%Y-%m-%d %H:%M} ({len(sessions)} found)\n")
    print(format_digest(sessions, args.max_chars))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    # Windows pipes default to cp1252, which cannot print emoji or arrows in notes
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
