"""
Writing new memories (ADR-013).

A memory is one short fact, saved as a dated bullet in a monthly Markdown file:

    data/documents/memories/2026-12.md
    # Memories, December 2026
    ## Career (19 Dec 2026)
    - I want to pursue an MBA.

The heading carries the date, so the ingestion pipeline gives the chunk an "as of" date and
newer facts can win over older ones. A fact already present anywhere in the documents
(ignoring case, spacing and punctuation) is not added twice.
"""

import logging
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

logger = logging.getLogger(__name__)

MAX_FACT_CHARS = 1000
DEFAULT_TOPIC = "Notes"
MEMORY_DIR = "memories"
AUTO_DIR = "auto"  # memories captured automatically, kept apart so they are easy to check


class MemorySaveError(ValueError):
    """Raised when a memory cannot be saved (empty, too long, bad topic)."""


@dataclass
class RememberResult:
    path: Path
    added: bool
    reason: str


def normalize(text: str) -> str:
    """Lowercase words only, single-spaced: used to spot facts that are already saved."""
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def clean_fact(text: str) -> str:
    fact = " ".join(text.split()).lstrip("-*• ").strip()
    if not fact:
        raise MemorySaveError("the fact is empty")
    if len(fact) > MAX_FACT_CHARS:
        raise MemorySaveError(f"the fact is longer than {MAX_FACT_CHARS} characters")
    return fact


def clean_topic(topic: str) -> str:
    cleaned = " ".join(topic.replace("#", " ").split()).strip()
    return cleaned[:80] if cleaned else DEFAULT_TOPIC


def already_saved(docs_dir: Path, fact: str) -> bool:
    """True if the same words already appear in any document line."""
    wanted = normalize(fact)
    if not wanted or not docs_dir.exists():
        return False
    for path in docs_dir.rglob("*.md"):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for line in text.splitlines():
            if normalize(line) == wanted:
                return True
    return False


def remember(docs_dir: Path, fact: str, topic: str = DEFAULT_TOPIC,
             today: date | None = None, auto: bool = False) -> RememberResult:
    """Append the fact under a dated topic heading in this month's memory file.
    Automatically captured facts go to memories/auto/ instead."""
    fact = clean_fact(fact)
    topic = clean_topic(topic)
    today = today or date.today()
    folder = docs_dir / MEMORY_DIR / AUTO_DIR if auto else docs_dir / MEMORY_DIR
    path = folder / f"{today:%Y-%m}.md"

    if already_saved(docs_dir, fact):
        return RememberResult(path=path, added=False, reason="already saved")

    heading = f"## {topic} ({today.day} {today:%b %Y})"
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else (f"# Memories captured automatically, {today:%B %Y}\n" if auto
                                                         else f"# Memories, {today:%B %Y}\n")
    lines = existing.rstrip("\n").split("\n")
    last_heading = next((line for line in reversed(lines) if line.startswith("## ")), None)
    if last_heading == heading:
        lines.append(f"- {fact}")
    else:
        lines += ["", heading, "", f"- {fact}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("Saved a memory under %s in %s", heading, path.name)
    return RememberResult(path=path, added=True, reason="saved")
