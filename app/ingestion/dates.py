"""
"As of" dates for chunks (ADR-013).

A fact is only as fresh as the note it came from. This module finds the date a chunk was
written or confirmed, so Claude Code can tell newer facts from older ones. It looks at the
heading path first ("Career plan update (19 Dec 2026)"), then at the file name
("updates-2026-12.md"). It returns an ISO string: "YYYY-MM-DD", or "YYYY-MM" when only the
month is known, or None. ISO strings of the same kind sort by time.
"""

import re
from typing import Iterable, Optional

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\.?"

_ISO_DAY = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_DAY_MONTH_YEAR = re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MONTH},?\s+(\d{{4}})", re.I)
_MONTH_DAY_YEAR = re.compile(rf"\b{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})", re.I)
_MONTH_YEAR = re.compile(rf"\b{_MONTH}\s+(\d{{4}})", re.I)
_ISO_MONTH = re.compile(r"(?<!\d)(\d{4})-(\d{2})(?![\d-])")


def _valid(year: int, month: int, day: int = 1) -> bool:
    return 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31


def find_date(text: str) -> Optional[str]:
    """The first date in text as an ISO string, preferring full dates over month-only ones."""
    for match in _ISO_DAY.finditer(text):
        year, month, day = (int(g) for g in match.groups())
        if _valid(year, month, day):
            return f"{year:04d}-{month:02d}-{day:02d}"
    for match in _DAY_MONTH_YEAR.finditer(text):
        day, month, year = int(match.group(1)), _MONTHS[match.group(2).lower()], int(match.group(3))
        if _valid(year, month, day):
            return f"{year:04d}-{month:02d}-{day:02d}"
    for match in _MONTH_DAY_YEAR.finditer(text):
        month, day, year = _MONTHS[match.group(1).lower()], int(match.group(2)), int(match.group(3))
        if _valid(year, month, day):
            return f"{year:04d}-{month:02d}-{day:02d}"
    for match in _MONTH_YEAR.finditer(text):
        month, year = _MONTHS[match.group(1).lower()], int(match.group(2))
        if _valid(year, month):
            return f"{year:04d}-{month:02d}"
    for match in _ISO_MONTH.finditer(text):
        year, month = int(match.group(1)), int(match.group(2))
        if _valid(year, month):
            return f"{year:04d}-{month:02d}"
    return None


def as_of_date(heading_path: Iterable[str], file_name: str) -> Optional[str]:
    """Date of the deepest heading that has one, else the date in the file name, else None."""
    for heading in reversed(list(heading_path)):
        found = find_date(heading)
        if found:
            return found
    return find_date(file_name)
