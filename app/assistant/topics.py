"""
Knowledge map (ADR-016): what the notes cover, how much, and how fresh.

Groups chunks by document and heading path into topics, counts their words, and keeps the
newest `as_of` date. Thin topics (few words) are likely knowledge gaps. The code only measures;
Claude Code turns the map into reviews and recommendations.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

THIN_WORDS = 40


@dataclass
class Topic:
    heading: str
    source: str
    pieces: int
    words: int
    as_of: Optional[str]

    @property
    def thin(self) -> bool:
        return self.words < THIN_WORDS


def build_topics(chunks: Sequence[Dict[str, Any]]) -> List[Topic]:
    """One topic per (source, heading path), in the order they first appear."""
    topics: Dict[tuple, Topic] = {}
    for chunk in chunks:
        path = chunk.get("heading_path") or [str(chunk.get("section", ""))]
        source = str(chunk.get("source", ""))
        key = (source, tuple(path))
        words = len(str(chunk.get("content", "")).split())
        as_of = chunk.get("as_of")
        if key not in topics:
            topics[key] = Topic(" > ".join(path), source, 0, 0, None)
        topic = topics[key]
        topic.pieces += 1
        topic.words += words
        if as_of and (topic.as_of is None or as_of > topic.as_of):
            topic.as_of = as_of
    return list(topics.values())


def changed_since(topics: Sequence[Topic], since: str) -> List[Topic]:
    """Topics whose as_of date is on or after `since` (ISO date or month)."""
    return [t for t in topics if t.as_of and t.as_of[:len(since)] >= since[:len(t.as_of)]]
