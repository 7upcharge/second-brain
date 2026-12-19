"""
Loaders: turn each supported file type into Markdown text for the chunker (ADR-015).

- .md / .markdown  read as is
- .txt             a WhatsApp chat export becomes one "## <date>" section per day;
                   any other text file becomes "# <file name>" plus its text
- .pdf             one "## Page N" section per page (pypdf; no OCR for scanned pages)
- .docx            Word headings become Markdown headings (standard library only)
- .html / .htm     a page saved from the web: h1-h6 become headings; scripts and styles dropped

Everything downstream (cleaning, chunking, dates, search) stays the same.
"""

import logging
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

SUPPORTED_SUFFIXES = {".md": "markdown", ".markdown": "markdown", ".txt": "text", ".pdf": "pdf",
                    ".docx": "docx", ".html": "html", ".htm": "html"}
MAX_PDF_BYTES = 30 * 1024 * 1024
MAX_HTML_BYTES = 10 * 1024 * 1024
MAX_DOCX_BYTES = 30 * 1024 * 1024  # size of the file and of its unpacked text part

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_HEADING_STYLE = re.compile(r"^heading\s*([1-6])$", re.IGNORECASE)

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


def _docx_paragraph_text(paragraph: ElementTree.Element) -> str:
    parts: List[str] = []
    for node in paragraph.iter():
        if node.tag == f"{_W}t" and node.text:
            parts.append(node.text)
        elif node.tag in (f"{_W}tab", f"{_W}br", f"{_W}cr"):
            parts.append(" ")
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def _docx_paragraph_to_markdown(paragraph: ElementTree.Element) -> str:
    text = _docx_paragraph_text(paragraph)
    if not text:
        return ""
    properties = paragraph.find(f"{_W}pPr")
    style = properties.find(f"{_W}pStyle") if properties is not None else None
    style_id = (style.get(f"{_W}val") if style is not None else "") or ""
    if style_id.lower() == "title":
        return f"# {text}"
    match = _HEADING_STYLE.match(style_id)
    if match:
        return f"{'#' * int(match.group(1))} {text}"
    if properties is not None and properties.find(f"{_W}numPr") is not None:
        return f"- {text}"
    # A "#" at the start of ordinary text is text, not a heading
    return "\\" + text if text.startswith("#") else text


def docx_to_markdown(path: Path) -> str:
    """A Word file as Markdown: Heading styles become # headings, table rows become ' | ' lines."""
    if path.stat().st_size > MAX_DOCX_BYTES:
        raise LoaderError(f"{path} is larger than {MAX_DOCX_BYTES // (1024 * 1024)} MB")
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_BYTES:
                raise LoaderError(f"{path} has a text part larger than "
                                  f"{MAX_DOCX_BYTES // (1024 * 1024)} MB")
            root = ElementTree.fromstring(archive.read(info))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
        raise LoaderError(f"{path} is not a readable Word (.docx) file: {exc}") from exc
    except OSError as exc:
        raise LoaderError(f"Cannot read {path}: {exc.strerror or exc}") from exc
    body = root.find(f"{_W}body")
    if body is None:
        raise LoaderError(f"{path} has no document body")
    lines: List[str] = []
    for block in body:
        if block.tag == f"{_W}p":
            line = _docx_paragraph_to_markdown(block)
            if line:
                lines += ["", line]
        elif block.tag == f"{_W}tbl":
            for row in block.iter(f"{_W}tr"):
                cells = [" ".join(filter(None, (_docx_paragraph_text(p)
                                                for p in cell.iter(f"{_W}p"))))
                         for cell in row.findall(f"{_W}tc")]
                if any(cells):
                    lines += ["", "- " + " | ".join(cells)]
    if not lines:
        logger.warning("%s has no text", path.name)
    starts_with_title = len(lines) > 1 and lines[1].startswith("# ")
    head = [] if starts_with_title else [f"# {path.stem}"]
    return "\n".join(head + lines) + "\n"


class _HtmlToMarkdown(HTMLParser):
    """Collects the visible text of a page; h1-h6 become headings, li becomes a bullet."""

    _SKIP = {"script", "style", "noscript", "template", "head", "svg"}
    _BLOCK = {"p", "div", "br", "ul", "ol", "table", "tr", "section", "article", "blockquote",
              "pre", "header", "footer", "nav", "main", "aside", "form"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: List[str] = []
        self.title = ""
        self._buffer: List[str] = []
        self._prefix = ""
        self._skip_depth = 0
        self._in_title = False

    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._buffer)).strip()
        self._buffer = []
        if text and not self._prefix and text.startswith("#"):
            text = "\\" + text  # plain text starting with "#" is not a heading
        if text:
            self.lines += ["", self._prefix + text]
        self._prefix = ""

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "title":
            self._in_title = True
        elif tag in self._SKIP:
            self._skip_depth += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self._flush()
            self._prefix = "#" * int(tag[1]) + " "
        elif tag == "li":
            self._flush()
            self._prefix = "- "
        elif tag in self._BLOCK or tag in ("td", "th"):
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag in self._SKIP:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif re.fullmatch(r"h[1-6]", tag) or tag in ("li", "td", "th") or tag in self._BLOCK:
            self._flush()

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        elif self._skip_depth == 0:
            self._buffer.append(data)


def html_to_markdown(path: Path) -> str:
    """A saved web page as Markdown. Local files only: no link is ever followed."""
    try:
        if path.stat().st_size > MAX_HTML_BYTES:
            raise LoaderError(f"{path} is larger than {MAX_HTML_BYTES // (1024 * 1024)} MB")
        raw = path.read_bytes()
    except OSError as exc:
        raise LoaderError(f"Cannot read {path}: {exc.strerror or exc}") from exc
    try:
        html = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        html = raw.decode("cp1252", errors="replace")  # old pages saved in a Windows encoding
    parser = _HtmlToMarkdown()
    parser.feed(html)
    parser.close()
    parser._flush()
    if not parser.lines:
        logger.warning("%s has no visible text", path.name)
    first = parser.lines[1] if len(parser.lines) > 1 else ""
    if first.startswith("# "):
        head: List[str] = []
    else:
        title = re.sub(r"\s+", " ", parser.title).strip() or path.stem
        head = [f"# {title}"]
    return "\n".join(head + parser.lines) + "\n"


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
    if kind == "docx":
        return docx_to_markdown(path)
    if kind == "html":
        return html_to_markdown(path)
    raise LoaderError(f"Unsupported file type: {path.suffix}")
