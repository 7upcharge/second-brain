"""
Document Ingestion Pipeline module.
Orchestrates reading, cleaning, chunking, and saving Markdown documents as JSON.
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any

from app.ingestion.cleaner import clean_markdown
from app.ingestion.chunker import chunk_document
from app.ingestion.dates import as_of_date
from app.ingestion.loaders import LoaderError, file_type, is_supported, load_as_markdown

logger = logging.getLogger(__name__)


class IngestionError(Exception):
    """Raised when a single document cannot be read or decoded."""


class IngestionPipeline:
    """
    Ingestion pipeline for processing Markdown documents into metadata-enriched JSON chunks.
    """

    def __init__(self, docs_dir: str = "data/documents", output_dir: str = "data/processed"):
        self.docs_dir = Path(docs_dir)
        self.output_dir = Path(output_dir)

    def discover_markdown_files(self) -> List[Path]:
        """
        Detects all supported documents (.md, .markdown, .txt, .pdf) inside the documents
        directory, including subdirectories. The name is kept for compatibility.
        """
        if not self.docs_dir.exists():
            return []
        return sorted(p for p in self.docs_dir.rglob("*") if p.is_file() and is_supported(p))

    def process_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Processes a single Markdown file: reads UTF-8, cleans, chunks, and returns chunk dictionaries.
        """
        try:
            raw_text = load_as_markdown(file_path)
        except LoaderError as exc:
            raise IngestionError(str(exc)) from exc

        cleaned_text = clean_markdown(raw_text)
        
        # Calculate relative path string for source metadata
        try:
            rel_source = file_path.relative_to(self.docs_dir.parent.parent)
        except ValueError:
            try:
                rel_source = file_path.relative_to(self.docs_dir.parent)
            except ValueError:
                rel_source = file_path

        chunks = chunk_document(
            cleaned_text=cleaned_text,
            source_path=str(rel_source)
        )
        for chunk in chunks:
            chunk["file_type"] = file_type(file_path)
            chunk["as_of"] = as_of_date(chunk.get("heading_path") or [], file_path.name)

        return chunks

    def save_chunks(self, file_path: Path, chunks: List[Dict[str, Any]]) -> Path:
        """
        Saves chunks to a JSON file inside the output directory.
        The folder structure under docs_dir is mirrored, so two documents with the
        same file name in different folders get different output files.
        """
        try:
            relative = file_path.relative_to(self.docs_dir)
        except ValueError:
            relative = Path(file_path.name)
        if file_type(file_path) == "markdown":
            out_path = self.output_dir / relative.with_suffix(".json")
        else:
            out_path = self.output_dir / relative.with_name(relative.name + ".json")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False)

        return out_path

    def run(self) -> Dict[str, Any]:
        """
        Runs the full ingestion pipeline for all supported documents.
        Returns a summary of processed files and total chunks.
        """
        md_files = self.discover_markdown_files()
        results = {
            "processed_files": 0,
            "total_chunks": 0,
            "files": [],
            "failed_files": []
        }

        if not md_files:
            logger.info("No supported documents found in %s", self.docs_dir)
            return results

        logger.info("Found %d document(s) in '%s'", len(md_files), self.docs_dir)

        for md_file in md_files:
            logger.info("Processing: %s", md_file)
            try:
                chunks = self.process_file(md_file)
            except IngestionError as exc:
                # One bad file must not stop the rest, but it is reported, never hidden
                logger.error("Skipped: %s", exc)
                results["failed_files"].append({"file_name": md_file.name, "error": str(exc)})
                continue
            saved_path = self.save_chunks(md_file, chunks)

            results["processed_files"] += 1
            results["total_chunks"] += len(chunks)
            results["files"].append({
                "file_name": md_file.name,
                "output_path": str(saved_path),
                "num_chunks": len(chunks)
            })
            logger.info("  -> Generated %d chunk(s) saved to '%s'", len(chunks), saved_path)

        return results


def run_pipeline(docs_dir: str = "data/documents", output_dir: str = "data/processed") -> Dict[str, Any]:
    """
    Convenience function to run the ingestion pipeline.
    """
    pipeline = IngestionPipeline(docs_dir=docs_dir, output_dir=output_dir)
    return pipeline.run()
