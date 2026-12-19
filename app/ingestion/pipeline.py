"""
Document Ingestion Pipeline module.
Orchestrates reading, cleaning, chunking, and saving Markdown documents as JSON.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from app.ingestion.cleaner import clean_markdown
from app.ingestion.chunker import chunk_document
from app.ingestion.dates import as_of_date
from app.ingestion.loaders import LoaderError, file_type, is_supported, load_as_markdown

logger = logging.getLogger(__name__)


class IngestionError(Exception):
    """Raised when a single document cannot be read or decoded."""


IGNORED_DIR_NAMES = {"node_modules", "__pycache__", "venv", ".venv"}
EXTRA_OUTPUT_DIR = "_extra"


def _is_ignored(relative: Path) -> bool:
    """Hidden folders (.git, .claude, ...) and tool folders are never read."""
    return any(part.startswith(".") or part in IGNORED_DIR_NAMES for part in relative.parts[:-1])


class IngestionPipeline:
    """
    Ingestion pipeline: reads documents from data/documents and from optional extra folders
    (ADR-017), turns them into chunks with metadata, and saves one JSON file per document.
    """

    def __init__(self, docs_dir: str = "data/documents", output_dir: str = "data/processed",
                 extra_dirs: Sequence[str] = ()):
        self.docs_dir = Path(docs_dir)
        self.output_dir = Path(output_dir)
        self.extra_dirs = [Path(d) for d in extra_dirs]

    def _discover(self, root: Path) -> List[Path]:
        if not root.exists():
            return []
        return sorted(p for p in root.rglob("*")
                      if p.is_file() and is_supported(p) and not _is_ignored(p.relative_to(root)))

    def discover_markdown_files(self) -> List[Path]:
        """
        Detects all supported documents (.md, .markdown, .txt, .pdf, .docx, .html, .htm) inside the documents
        directory, including subdirectories. The name is kept for compatibility.
        """
        return self._discover(self.docs_dir)

    def _sources(self) -> List[Tuple[Path, Optional[str]]]:
        """(root folder, label) pairs: the documents folder first, then each extra folder."""
        return [(self.docs_dir, None)] + [(d, d.name) for d in self.extra_dirs]

    def process_file(self, file_path: Path, root: Optional[Path] = None,
                     label: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Processes one document: loads it as Markdown, cleans, chunks, and returns chunk dictionaries.
        Documents from an extra folder get the source "<folder name>/<path inside it>".
        """
        try:
            raw_text = load_as_markdown(file_path)
        except LoaderError as exc:
            raise IngestionError(str(exc)) from exc

        cleaned_text = clean_markdown(raw_text)

        if label is not None and root is not None:
            rel_source = Path(label) / file_path.relative_to(root)
        else:
            try:
                rel_source = file_path.relative_to(self.docs_dir.parent.parent)
            except ValueError:
                try:
                    rel_source = file_path.relative_to(self.docs_dir.parent)
                except ValueError:
                    rel_source = file_path

        chunks = chunk_document(
            cleaned_text=cleaned_text,
            source_path=str(rel_source).replace("\\", "/")
        )
        for chunk in chunks:
            chunk["file_type"] = file_type(file_path)
            chunk["as_of"] = as_of_date(chunk.get("heading_path") or [], file_path.name)

        return chunks

    def output_path(self, file_path: Path, root: Optional[Path] = None,
                    label: Optional[str] = None) -> Path:
        """
        Where a document's chunks are saved. The folder structure is mirrored, so documents
        with the same name in different folders never collide; extra folders go under _extra/.
        """
        root = root or self.docs_dir
        try:
            relative = file_path.relative_to(root)
        except ValueError:
            relative = Path(file_path.name)
        base = self.output_dir / EXTRA_OUTPUT_DIR / label if label else self.output_dir
        if file_type(file_path) == "markdown":
            return base / relative.with_suffix(".json")
        return base / relative.with_name(relative.name + ".json")

    def save_chunks(self, file_path: Path, chunks: List[Dict[str, Any]],
                    root: Optional[Path] = None, label: Optional[str] = None) -> Path:
        """Saves chunks to the document's JSON file inside the output directory."""
        out_path = self.output_path(file_path, root, label)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False)
        return out_path

    def _prune(self, keep: Set[Path]) -> List[str]:
        """Remove processed files whose document no longer exists, so deleted notes stop
        appearing in search. Only .json files inside the output directory are touched."""
        removed = []
        if not self.output_dir.exists():
            return removed
        extra_base = (self.output_dir / EXTRA_OUTPUT_DIR).resolve()
        labels_read = {d.name for d in self.extra_dirs}
        for path in sorted(self.output_dir.rglob("*.json")):
            resolved = path.resolve()
            if extra_base in resolved.parents:
                # Outputs of an extra folder are only pruned when that folder was read
                label = resolved.relative_to(extra_base).parts[0]
                if label not in labels_read:
                    continue
            if resolved not in keep:
                path.unlink()
                removed.append(str(path))
                logger.info("Removed stale output %s", path)
        return removed

    def run(self) -> Dict[str, Any]:
        """
        Runs the full ingestion pipeline for all supported documents in all source folders.
        Returns a summary of processed files and total chunks.
        """
        results: Dict[str, Any] = {
            "processed_files": 0,
            "total_chunks": 0,
            "files": [],
            "failed_files": [],
            "missing_dirs": [],
            "removed_outputs": [],
        }
        keep: Set[Path] = set()

        for root, label in self._sources():
            if label and not root.is_dir():
                logger.error("Extra folder not found: %s", root)
                results["missing_dirs"].append(str(root))
                continue
            files = self._discover(root)
            logger.info("Found %d document(s) in '%s'", len(files), root)
            for doc in files:
                out_path = self.output_path(doc, root, label)
                keep.add(out_path.resolve())  # a file that fails keeps its last good output
                logger.info("Processing: %s", doc)
                try:
                    chunks = self.process_file(doc, root, label)
                except IngestionError as exc:
                    # One bad file must not stop the rest, but it is reported, never hidden
                    logger.error("Skipped: %s", exc)
                    results["failed_files"].append({"file_name": doc.name, "error": str(exc)})
                    continue
                saved_path = self.save_chunks(doc, chunks, root, label)
                results["processed_files"] += 1
                results["total_chunks"] += len(chunks)
                results["files"].append({
                    "file_name": doc.name,
                    "output_path": str(saved_path),
                    "num_chunks": len(chunks)
                })
                logger.info("  -> Generated %d chunk(s) saved to '%s'", len(chunks), saved_path)

        # Never prune when a source folder is missing: its outputs may only be unreachable
        if not results["missing_dirs"]:
            results["removed_outputs"] = self._prune(keep)
        return results


def run_pipeline(docs_dir: str = "data/documents", output_dir: str = "data/processed",
                 extra_dirs: Sequence[str] = ()) -> Dict[str, Any]:
    """
    Convenience function to run the ingestion pipeline.
    """
    pipeline = IngestionPipeline(docs_dir=docs_dir, output_dir=output_dir, extra_dirs=extra_dirs)
    return pipeline.run()
