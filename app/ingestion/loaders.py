"""
Loaders: turn each supported file type into Markdown text for the chunker (ADR-015).

- .md / .markdown  read as is
- .txt             a WhatsApp chat export becomes one "## <date>" section per day;
                   any other text file becomes "# <file name>" plus its text
- .pdf             one "## Page N" section per page (pypdf; no OCR for scanned pages)

Everything downstream (cleaning, chunking, dates, search) stays the same.
"""

import logging
import re
from pathlib import Path
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

SUPPORTED_SUFFIXES = {".md": "markdown", ".markdown": "markdown", ".txt": "text", ".pdf": "pdf"}
MAX_PDF_BYTES = 30 * 1024 * 1024

# "12/9/26, 9:41 PM - Name: message"  or  "[12/09/2026, 21:41:05] Name: message"
_WHATSAPP_LINE = re.compile(
    r"^\[?(\d{1,2}[/.]\d{1,2}[/.]\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap]\.?[Mm]\.?)?)\]?"
    r"\s*(?:-\s*)?([^:]{1,60}):\s?(.*)$"
)


class LoaderError(ValueError):
    """Raised when a file cannot be turned into text."""


def file_type(path: Path) -> str:
    return SUPPORTED_SUFFIXES.get(path.suffix.lower(), "unknown")


def is_supported(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_SUFFIXES


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LoaderError(f"{path} is not valid UTF-8 text: {exc.reason}") from exc
    except OSError as exc:
        raise LoaderError(f"Cannot read {path}: {exc.strerror or exc}") from exc


def whatsapp_to_markdown(text: str, title: str) -> str | None:
    """A WhatsApp export as Markdown grouped by day, or None if the text is not one."""
    lines = text.splitlines()
    matched = [_WHATSAPP_LINE.match(line) for line in lines]
    hits = sum(1 for m in matched if m)
    if hits < 3 or hits < 0.5 * sum(1 for line in lines if line.strip()):
        return None
    days: Dict[str, List[str]] = {}
    order: List[str] = []
    current: List[str] | None = None
    for line, match in zip(lines, matched):
        if match:
            day, time, sender, message = match.groups()
            if day not in days:
                days[day] = []
                order.append(day)
            current = days[day]
            current.append(f"- {time.strip()} {sender.strip()}: {message.strip()}")
        elif current is not None and line.strip():
            current[-1] += " " + line.strip()  # continuation of a multi-line message
    parts = [f"# {title}"]
    for day in order:
        parts += ["", f"## {day}", "", *days[day]]
    return "\n".join(parts) + "\n"


def _pdf_pages(path: Path) -> List[Tuple[int, str]]:
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as exc:  # pragma: no cover - pypdf is in requirements.txt
        raise LoaderError("pypdf is not installed; run: pip install -r requirements.txt") from exc
    if path.stat().st_size > MAX_PDF_BYTES:
        raise LoaderError(f"{path} is larger than {MAX_PDF_BYTES // (1024 * 1024)} MB")
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise LoaderError(f"{path} is password-protected")
        pages = []
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append((number, text))
        return pages
    except PdfReadError as exc:
        raise LoaderError(f"{path} is not a readable PDF: {exc}") from exc


def pdf_to_markdown(path: Path) -> str:
    pages = _pdf_pages(path)
    if not pages:
        logger.warning("%s has no extractable text (it may be scanned images)", path.name)
    parts = [f"# {path.stem}"]
    for number, text in pages:
        # A "#" at the start of a PDF line is text, not a heading
        safe = "\n".join("\\" + line if line.lstrip().startswith("#") else line
                         for line in text.splitlines())
        parts += ["", f"## Page {number}", "", safe]
    return "\n".join(parts) + "\n"


def load_as_markdown(path: Path) -> str:
    """The file's content as Markdown text, ready for cleaning and chunking."""
    kind = file_type(path)
    if kind == "markdown":
        return _read_text(path)
    if kind == "text":
        text = _read_text(path)
        return whatsapp_to_markdown(text, path.stem) or f"# {path.stem}\n\n{text}"
    if kind == "pdf":
        return pdf_to_markdown(path)
    raise LoaderError(f"Unsupported file type: {path.suffix}")
