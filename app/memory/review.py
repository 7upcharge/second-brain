"""
Memory review (ADR-013): find chunks that repeat each other, and topics that are described
in more than one document and may disagree. The code only points at candidates; Claude Code
(or the user) reads them and decides which fact is current.
"""

import re
from dataclasses import dataclass
from itertools import combinations
from typing import Any, Dict, List, Sequence

from app.retrieval.keyword import tokenize

NEAR_DUPLICATE = 0.8
MIN_TOKENS = 5
# Words in headings that say nothing about the topic itself
GENERIC_HEADING_WORDS = frozenset(
    """update updates confirmed notes note current new old plan plans memories memory part
    jan feb mar apr may jun jul aug sep sept oct nov dec january february march april june
    july august september october november december""".split()
)


@dataclass
class Pair:
    first: Dict[str, Any]
    second: Dict[str, Any]
    reason: str


def _tokens(chunk: Dict[str, Any]) -> set:
    return set(tokenize(str(chunk.get("content", ""))))


def find_duplicates(chunks: Sequence[Dict[str, Any]]) -> List[Pair]:
    """Exact (same content hash) and near (80% shared words) duplicate chunks."""
    pairs: List[Pair] = []
    token_sets = [_tokens(c) for c in chunks]
    for i, j in combinations(range(len(chunks)), 2):
        a, b = chunks[i], chunks[j]
        if a.get("content_hash") and a.get("content_hash") == b.get("content_hash"):
            pairs.append(Pair(a, b, "same text"))
            continue
        ta, tb = token_sets[i], token_sets[j]
        if len(ta) >= MIN_TOKENS and len(tb) >= MIN_TOKENS:
            overlap = len(ta & tb) / len(ta | tb)
            if overlap >= NEAR_DUPLICATE:
                pairs.append(Pair(a, b, f"{overlap:.0%} of words shared"))
    return pairs


def topic_words(chunk: Dict[str, Any]) -> set:
    """Meaningful words of the chunk's own heading (numbering, dates and generic words removed)."""
    path = chunk.get("heading_path") or []
    heading = re.sub(r"\(.*?\)", " ", path[-1]) if path else ""
    return {w for w in tokenize(heading) if not w.isdigit() and w not in GENERIC_HEADING_WORDS}


def find_topic_overlaps(chunks: Sequence[Dict[str, Any]]) -> List[Pair]:
    """Chunks from different files whose headings share a topic word: they may disagree."""
    pairs: List[Pair] = []
    words = [topic_words(c) for c in chunks]
    for i, j in combinations(range(len(chunks)), 2):
        a, b = chunks[i], chunks[j]
        if a.get("source") == b.get("source"):
            continue
        shared = words[i] & words[j]
        if shared:
            pairs.append(Pair(a, b, "same topic: " + ", ".join(sorted(shared))))
    return pairs
