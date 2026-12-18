"""
Extra source folders (ADR-017).

`data/sources.txt` lists folders outside data/documents that should also be searchable, one
per line, for example another notes folder on the same computer. Lines starting with "#" and
empty lines are ignored; "~" and environment variables are expanded. The file lives in data/,
so it is private and never committed.
"""

import logging
import os
from pathlib import Path
from typing import Iterable, List

logger = logging.getLogger(__name__)


def read_sources_file(path: Path) -> List[str]:
    """Folder paths listed in the sources file, or an empty list if there is no file."""
    if not path.exists():
        return []
    folders = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        folders.append(os.path.expandvars(os.path.expanduser(line)))
    return folders


def combine(*groups: Iterable[str]) -> List[str]:
    """All folders from all groups, first occurrence wins, keeping order."""
    seen, result = set(), []
    for group in groups:
        for folder in group:
            key = os.path.normcase(os.path.abspath(folder))
            if key not in seen:
                seen.add(key)
                result.append(folder)
    return result
