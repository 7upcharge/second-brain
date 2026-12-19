"""
Keyword search: Okapi BM25 over chunk dictionaries from the ingestion pipeline.
Several queries are ranked separately and combined with reciprocal rank fusion.
Standard library only. Knows nothing about storage or embeddings.
"""

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence

logger = logging.getLogger(__name__)

K1 = 1.5
B = 0.75
RRF_K = 60
# With several queries (the way Claude Code searches), a chunk counts for a query only if its
# matched terms carry more than this share of the query's total IDF weight (two equally
# rare words: both must match). Rare words weigh
# more, so one common word ("group", "type") is not enough when the important word ("blood")
# appears nowhere in the notes. A single plain query stays lenient, because a natural question
# usually contains words the notes never use (ADR-012).
MIN_COVERAGE = 0.5

STOP_WORDS = frozenset(
    """a an and are as at be been but by can could did do does for from had has have he her his
    how i if in into is it its me my of on or our she so than that the their them then there
    these they this to was we were what when where which who why will with would you your""".split()
)

_WORD = re.compile(r"[a-z0-9]+")


@dataclass
class KeywordResult:
    rank: int
    score: float
    chunk: Dict[str, Any]


@dataclass
class RelatedResult:
    rank: int
    score: float
    chunk: Dict[str, Any]
    shared_terms: List[str]


def tokenize(text: str) -> List[str]:
    """Lowercase word tokens without stop words."""
    return [word for word in _WORD.findall(text.lower()) if word not in STOP_WORDS]


def _chunk_tokens(chunk: Dict[str, Any]) -> List[str]:
    """Tokens of a chunk: heading path first, then content (headings carry meaning)."""
    heading = " ".join(chunk.get("heading_path") or [])
    return tokenize(f"{heading} {chunk.get('content', '')}")


class KeywordIndex:
    """BM25 index built in memory from a list of chunks."""

    def __init__(self, chunks: Sequence[Dict[str, Any]]) -> None:
        self._chunks = list(chunks)
        self._term_counts = [Counter(_chunk_tokens(c)) for c in self._chunks]
        self._lengths = [sum(counts.values()) for counts in self._term_counts]
        total = sum(self._lengths)
        self._avg_length = total / len(self._chunks) if self._chunks else 0.0
        self._doc_freq: Counter = Counter()
        for counts in self._term_counts:
            self._doc_freq.update(counts.keys())

    def _idf(self, term: str) -> float:
        n = self._doc_freq.get(term, 0)
        return math.log(1 + (len(self._chunks) - n + 0.5) / (n + 0.5))

    def _bm25(self, index: int, terms: List[str]) -> float:
        counts = self._term_counts[index]
        norm = 1 - B + B * self._lengths[index] / self._avg_length
        score = 0.0
        for term in terms:
            tf = counts.get(term, 0)
            if tf:
                score += self._idf(term) * tf * (K1 + 1) / (tf + K1 * norm)
        return score

    def _coverage(self, index: int, terms: List[str]) -> float:
        """Share of the query's IDF weight that this chunk contains (0.0 to 1.0)."""
        total = sum(self._idf(term) for term in terms)
        if total <= 0:
            return 0.0
        counts = self._term_counts[index]
        return sum(self._idf(term) for term in terms if counts.get(term)) / total

    def _rank_one(self, query: str, strict: bool) -> List[int]:
        """Chunk indexes that match the query, best first; ties keep chunk order.
        When strict, a chunk must also carry more than MIN_COVERAGE of the query weight."""
        terms = list(dict.fromkeys(tokenize(query)))
        scored = [(self._bm25(i, terms), i) for i in range(len(self._chunks))]
        matched = [(s, i) for s, i in scored
                   if s > 0 and (not strict or self._coverage(i, terms) > MIN_COVERAGE)]
        matched.sort(key=lambda pair: (-pair[0], pair[1]))
        return [i for _, i in matched]

    def related(self, chunk_id: str, top_k: int = 5, n_terms: int = 8,
                min_shared: int = 2) -> List[RelatedResult]:
        """The other chunks most related to one chunk: BM25 with that chunk's rarest terms
        (highest term frequency x IDF). A chunk must share at least min_shared of them."""
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        position = next((i for i, c in enumerate(self._chunks)
                         if c.get("chunk_id") == chunk_id), None)
        if position is None:
            raise KeyError(f"No chunk with id {chunk_id!r}")
        counts = self._term_counts[position]
        ranked_terms = sorted(counts, key=lambda t: (-counts[t] * self._idf(t), t))
        terms = ranked_terms[:n_terms]
        own_hash = self._chunks[position].get("content_hash")
        found = []
        for i, chunk in enumerate(self._chunks):
            if i == position or (own_hash and chunk.get("content_hash") == own_hash):
                continue
            shared = [t for t in terms if self._term_counts[i].get(t)]
            if len(shared) < min_shared:
                continue
            found.append((self._bm25(i, terms), i, shared))
        found.sort(key=lambda item: (-item[0], item[1]))
        return [RelatedResult(rank=n, score=score, chunk=self._chunks[i], shared_terms=shared)
                for n, (score, i, shared) in enumerate(found[:top_k], start=1)]

    def search(self, queries: Sequence[str], top_k: int = 5) -> List[KeywordResult]:
        """Combine the rankings of all queries (reciprocal rank fusion), return up to top_k."""
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        strict = len(queries) > 1
        fused: Dict[int, float] = {}
        for query in queries:
            for position, index in enumerate(self._rank_one(query, strict), start=1):
                fused[index] = fused.get(index, 0.0) + 1.0 / (RRF_K + position)
        ordered = sorted(fused.items(), key=lambda item: (-item[1], item[0]))[:top_k]
        return [
            KeywordResult(rank=n, score=score, chunk=self._chunks[index])
            for n, (index, score) in enumerate(ordered, start=1)
        ]
