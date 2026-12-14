"""
Document Ingestion Pipeline module.
Orchestrates reading, cleaning, chunking, and saving Markdown documents as JSON.
"""

import json
from pathlib import Path
from typing import List, Dict, Any

from app.ingestion.cleaner import clean_markdown
from app.ingestion.chunker import chunk_document


class IngestionPipeline:
    """
    Ingestion pipeline for processing Markdown documents into metadata-enriched JSON chunks.
    """

    def __init__(self, docs_dir: str = "data/documents", output_dir: str = "data/processed"):
        self.docs_dir = Path(docs_dir)
        self.output_dir = Path(output_dir)

    def discover_markdown_files(self) -> List[Path]:
        """
        Detects all .md files inside the specified documents directory (including subdirectories).
        """
        if not self.docs_dir.exists():
            return []
        
        md_files = sorted(list(self.docs_dir.rglob("*.md")))
        return md_files

    def process_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Processes a single Markdown file: reads UTF-8, cleans, chunks, and returns chunk dictionaries.
        """
        with open(file_path, "r", encoding="utf-8") as f:
            raw_text = f.read()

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
        out_path = self.output_dir / relative.with_suffix(".json")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(chunks, f, indent=2, ensure_ascii=False)

        return out_path

    def run(self) -> Dict[str, Any]:
        """
        Runs the full ingestion pipeline for all detected .md files.
        Returns a summary of processed files and total chunks.
        """
        md_files = self.discover_markdown_files()
        results = {
            "processed_files": 0,
            "total_chunks": 0,
            "files": []
        }

        if not md_files:
            print(f"No .md files found in {self.docs_dir}")
            return results

        print(f"Found {len(md_files)} markdown file(s) in '{self.docs_dir}'")

        for md_file in md_files:
            print(f"Processing: {md_file}")
            chunks = self.process_file(md_file)
            saved_path = self.save_chunks(md_file, chunks)
            
            results["processed_files"] += 1
            results["total_chunks"] += len(chunks)
            results["files"].append({
                "file_name": md_file.name,
                "output_path": str(saved_path),
                "num_chunks": len(chunks)
            })
            print(f"  -> Generated {len(chunks)} chunk(s) saved to '{saved_path}'")

        return results


def run_pipeline(docs_dir: str = "data/documents", output_dir: str = "data/processed") -> Dict[str, Any]:
    """
    Convenience function to run the ingestion pipeline.
    """
    pipeline = IngestionPipeline(docs_dir=docs_dir, output_dir=output_dir)
    return pipeline.run()
