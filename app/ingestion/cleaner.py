"""
Markdown text cleaning module.
Cleans superfluous formatting while preserving meaningful Markdown structural elements.
"""

import re


def clean_markdown(text: str) -> str:
    """
    Cleans raw markdown text while preserving structural elements:
    - Normalizes line endings to standard Unix format (\\n).
    - Removes unprintable / control characters (except tabs and newlines).
    - Strips trailing whitespace from each line.
    - Collapses 3 or more consecutive newlines into double newlines (preserving paragraph breaks).
    - Strips leading and trailing blank lines from document boundaries.
    """
    if not text:
        return ""

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove non-printable control characters, keeping standard whitespace (\t, \n)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)

    # Strip trailing whitespace on each line while preserving indentation
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines)

    # Collapse multiple consecutive blank lines (>= 3 newlines -> 2 newlines)
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Return trimmed document
    return text.strip()
