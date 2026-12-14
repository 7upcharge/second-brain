"""
Markdown chunker module.
Splits cleaned Markdown text into section-aware chunks with metadata suitable for semantic retrieval.
"""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Dict, List, Any, Optional, Tuple


FENCE_PATTERN = re.compile(r'^(`{3,}|~{3,})')


def read_fence(line: str) -> Optional[str]:
    """
    Returns the fence run (e.g. "```" or "~~~~") if the line starts a fenced code block,
    otherwise None. Up to three spaces of indentation are allowed, as in CommonMark.
    """
    stripped = line.lstrip(" ")
    if len(line) - len(stripped) > 3:
        return None
    match = FENCE_PATTERN.match(stripped)
    return match.group(1) if match else None


def is_closing_fence(line: str, open_fence: str) -> bool:
    """
    A code block closes on a line made only of the same fence character,
    at least as long as the opening fence.
    """
    fence = read_fence(line)
    return (
        fence is not None
        and fence[0] == open_fence[0]
        and len(fence) >= len(open_fence)
        and line.strip() == fence
    )


def extract_sections(text: str) -> List[Dict[str, Any]]:
    """
    Parses Markdown text into section blocks based on headings (#, ##, ###, etc.).
    Returns a list of dicts with keys: 'section', 'heading_path', 'content'.
    'heading_path' lists the enclosing headings from the top level down, e.g.
    ["Career", "Goals"]; it is empty for text before the first heading.
    """
    lines = text.split("\n")
    sections = []

    current_section = "General"
    current_lines = []
    # (level, title) of each open heading, outermost first
    heading_stack: List[Tuple[int, str]] = []
    
    # Heading regex matching # Header, ## Header, etc.
    heading_pattern = re.compile(r'^(#{1,6})\s+(.+)$')
    # Fence that opened the current code block, e.g. "```"; None outside code blocks
    open_fence: Optional[str] = None
    # True once the current section has text besides its heading line
    has_body = False

    for line in lines:
        fence = read_fence(line)
        if open_fence is None and fence is not None:
            open_fence = fence
        elif open_fence is not None and is_closing_fence(line, open_fence):
            open_fence = None
            current_lines.append(line)
            has_body = True
            continue

        # Inside a code block, "# ..." is a comment or shell prompt, not a heading
        match = heading_pattern.match(line.strip()) if open_fence is None else None
        if match:
            # Save the previous section only if it has a body. A heading followed directly
            # by a sub-heading is not lost: it stays in the sub-heading's heading_path.
            if has_body:
                sections.append({
                    "section": current_section,
                    "heading_path": [title for _, title in heading_stack],
                    "content": "\n".join(current_lines).strip()
                })
            current_lines = []
            has_body = False

            # Clean heading title (strip trailing formatting if any)
            heading_title = match.group(2).strip()
            # Strip markdown inline links or bolding in headings if present
            heading_title = re.sub(r'[*_`]', '', heading_title)
            current_section = heading_title

            # A heading closes every open heading at its own level or deeper
            level = len(match.group(1))
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading_title))

            current_lines.append(line)
        else:
            current_lines.append(line)
            if line.strip():
                has_body = True

    # Flush remaining content
    if has_body:
        sections.append({
            "section": current_section,
            "heading_path": [title for _, title in heading_stack],
            "content": "\n".join(current_lines).strip()
        })

    return sections


def split_long_line(line: str, max_chars: int) -> List[str]:
    """
    Cuts a single line that is longer than max_chars into pieces of at most max_chars,
    breaking at the last space before the limit (or exactly at the limit if there is none).
    """
    pieces = []
    rest = line
    while len(rest) > max_chars:
        cut = rest.rfind(" ", 0, max_chars + 1)
        if cut <= 0:
            cut = max_chars
        pieces.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest:
        pieces.append(rest)
    return pieces


def split_text_by_size(text: str, max_chars: int = 1200, overlap_chars: int = 200) -> List[str]:
    """
    Splits long section content into sub-chunks based on max character size and overlap,
    preferring paragraph breaks (\\n\\n) or line breaks (\\n).
    """
    if len(text) <= max_chars:
        return [text]
        
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = []
    current_length = 0
    
    for para in paragraphs:
        para_len = len(para)
        
        # If single paragraph exceeds max_chars, split by lines
        if para_len > max_chars:
            if current_chunk:
                chunks.append("\n\n".join(current_chunk).strip())
                current_chunk = []
                current_length = 0
                
            # A line longer than max_chars would otherwise become one oversized chunk
            # Pieces leave room for the overlap text, so a chunk stays within max_chars
            piece_chars = max(max_chars - overlap_chars - 1, 1)
            lines = [piece for line in para.split("\n") for piece in split_long_line(line, piece_chars)]
            sub_chunk = []
            sub_len = 0
            for line in lines:
                if sub_len + len(line) > max_chars and sub_chunk:
                    chunks.append("\n".join(sub_chunk).strip())
                    # Keep overlap from end of sub_chunk
                    overlap_text = "\n".join(sub_chunk)[-overlap_chars:]
                    sub_chunk = [overlap_text, line] if overlap_text else [line]
                    sub_len = sum(len(l) for l in sub_chunk)
                else:
                    sub_chunk.append(line)
                    sub_len += len(line) + 1
            if sub_chunk:
                chunks.append("\n".join(sub_chunk).strip())
        elif current_length + para_len + 2 > max_chars and current_chunk:
            chunks.append("\n\n".join(current_chunk).strip())
            # Overlap: keep the last paragraph if small enough
            last_para = current_chunk[-1]
            if len(last_para) < overlap_chars:
                current_chunk = [last_para, para]
                current_length = len(last_para) + len(para) + 2
            else:
                current_chunk = [para]
                current_length = para_len
        else:
            current_chunk.append(para)
            current_length += para_len + 2
            
    if current_chunk:
        chunks.append("\n\n".join(current_chunk).strip())
        
    return chunks


def build_chunk_id(source: str, heading_path: List[str], section_chunk_index: int) -> str:
    """
    Builds a chunk ID that is identical on every run for the same source, heading path and position.
    The index counts chunks within the section, so edits elsewhere in the document do not change it.
    """
    key = json.dumps([source, heading_path, section_chunk_index], ensure_ascii=False)
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return f"{Path(source).stem}_{digest}"


def compute_content_hash(content: str) -> str:
    """
    Returns the SHA-256 hex digest of the chunk text.
    Same ID + same hash means the chunk is unchanged and need not be embedded again.
    """
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def chunk_document(
    cleaned_text: str,
    source_path: str,
    max_chunk_chars: int = 1200,
    overlap_chars: int = 200
) -> List[Dict[str, Any]]:
    """
    Chunks cleaned Markdown text into section-aware chunks with required metadata:
    - chunk_id
    - source
    - file_name
    - file_type
    - section
    - heading_path
    - chunk_index
    - created_at
    - content
    - content_hash
    """
    norm_path = Path(source_path)
    file_name = norm_path.name
    rel_source = str(norm_path).replace("\\", "/")
    
    sections = extract_sections(cleaned_text)
    chunks = []
    chunk_index = 0
    # Sections sharing a heading path share a counter, so their chunk IDs stay unique
    section_counts: Dict[Tuple[str, ...], int] = {}
    created_at = datetime.now(timezone.utc).isoformat()

    for section_block in sections:
        section_name = section_block["section"]
        heading_path = section_block["heading_path"]
        path_key = tuple(heading_path)
        raw_content = section_block["content"]
        
        # Split block if too large
        sub_texts = split_text_by_size(raw_content, max_chars=max_chunk_chars, overlap_chars=overlap_chars)
        
        for sub_text in sub_texts:
            if not sub_text.strip():
                continue
                
            section_chunk_index = section_counts.get(path_key, 0)
            section_counts[path_key] = section_chunk_index + 1
            chunk_id = build_chunk_id(rel_source, heading_path, section_chunk_index)
            
            chunk_item = {
                "chunk_id": chunk_id,
                "source": rel_source,
                "file_name": file_name,
                "file_type": "markdown",
                "section": section_name,
                "heading_path": heading_path,
                "chunk_index": chunk_index,
                "created_at": created_at,
                "content": sub_text,
                "content_hash": compute_content_hash(sub_text)
            }
            
            chunks.append(chunk_item)
            chunk_index += 1
            
    return chunks
