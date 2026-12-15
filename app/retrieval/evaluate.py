"""
Retrieval evaluation (ADR-006): hit rate @K over a set of questions with expected chunk IDs.

A case is a dict:
    {"question": "...",                 # used as the query when "queries" is missing
     "queries": ["...", "..."],         # optional: keyword queries, as Claude Code would write them
     "expected": ["chunk_id", ...]}     # empty list = irrelevant question, must return nothing

A normal case is a hit when at least one expected chunk is in the top K results.
An irrelevant case (empty "expected") is a hit when nothing is returned.
"""

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence

from app.retrieval.keyword import KeywordIndex

logger = logging.getLogger(__name__)


class EvaluationError(ValueError):
    """Raised when an evaluation case is malformed."""


@dataclass
class CaseResult:
    question: str
    hit: bool
    irrelevant: bool
    returned_ids: List[str]


@dataclass
class EvaluationReport:
    top_k: int
    cases: List[CaseResult]

    @property
    def hit_rate(self) -> float:
        return sum(c.hit for c in self.cases) / len(self.cases) if self.cases else 0.0


def _queries_for(case: Dict[str, Any]) -> List[str]:
    question = case.get("question")
    if not isinstance(question, str) or not question.strip():
        raise EvaluationError("every case needs a non-empty 'question'")
    queries = case.get("queries") or [question]
    if not isinstance(queries, list) or not all(isinstance(q, str) for q in queries):
        raise EvaluationError(f"'queries' must be a list of strings: {question!r}")
    return queries


def evaluate(index: KeywordIndex, cases: Sequence[Dict[str, Any]], top_k: int = 5) -> EvaluationReport:
    """Run every case against the index and report which ones found an expected chunk."""
    results: List[CaseResult] = []
    for case in cases:
        queries = _queries_for(case)
        expected = case.get("expected", [])
        if not isinstance(expected, list):
            raise EvaluationError(f"'expected' must be a list: {case['question']!r}")
        returned = [str(r.chunk.get("chunk_id")) for r in index.search(queries, top_k=top_k)]
        irrelevant = len(expected) == 0
        hit = not returned if irrelevant else any(chunk_id in returned for chunk_id in expected)
        results.append(CaseResult(case["question"], hit, irrelevant, returned))
    return EvaluationReport(top_k=top_k, cases=results)
