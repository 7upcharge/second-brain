import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.ingestion.pipeline import IngestionPipeline
from app.ingestion.sources import combine, read_sources_file
from app.memory.remember import remember


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ExtraFolderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.docs, self.out, self.extra = base / "documents", base / "processed", base / "life-os"
        write(self.docs / "me.md", "# Me\nI like chess.\n")
        write(self.extra / "projects" / "app.md", "# App\nA weather app.\n")
        write(self.extra / ".claude" / "skills" / "x.md", "# Skill\nhidden\n")
        write(self.extra / "node_modules" / "pkg" / "readme.md", "# Pkg\nvendored\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_pipeline(self, extra=True):
        dirs = [str(self.extra)] if extra else []
        return IngestionPipeline(str(self.docs), str(self.out), extra_dirs=dirs).run()

    def test_extra_folder_is_read_with_its_own_source_label(self):
        summary = self.run_pipeline()
        self.assertEqual(summary["processed_files"], 2)
        chunks = json.loads((self.out / "_extra" / "life-os" / "projects" / "app.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual(chunks[0]["source"], "life-os/projects/app.md")

    def test_hidden_and_tool_folders_are_skipped(self):
        self.run_pipeline()
        self.assertFalse((self.out / "_extra" / "life-os" / ".claude").exists())
        self.assertFalse((self.out / "_extra" / "life-os" / "node_modules").exists())

    def test_outputs_of_deleted_documents_are_removed(self):
        self.run_pipeline()
        (self.docs / "me.md").unlink()
        summary = self.run_pipeline()
        self.assertFalse((self.out / "me.json").exists())
        self.assertEqual(len(summary["removed_outputs"]), 1)

    def test_extra_outputs_survive_a_run_without_that_folder(self):
        self.run_pipeline()
        self.run_pipeline(extra=False)
        self.assertTrue((self.out / "_extra" / "life-os" / "projects" / "app.json").exists())

    def test_missing_extra_folder_is_reported_and_nothing_is_pruned(self):
        self.run_pipeline()
        (self.docs / "me.md").unlink()
        pipeline = IngestionPipeline(str(self.docs), str(self.out),
                                     extra_dirs=[str(Path(self.tmp.name) / "gone")])
        summary = pipeline.run()
        self.assertEqual(len(summary["missing_dirs"]), 1)
        self.assertEqual(summary["removed_outputs"], [])
        self.assertTrue((self.out / "me.json").exists())


class SourcesFileTests(unittest.TestCase):
    def test_reads_folders_skipping_comments_and_blanks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sources.txt"
            path.write_text("# my folders\n\nC:/notes\n  D:/more  \n", encoding="utf-8")
            self.assertEqual(read_sources_file(path), ["C:/notes", "D:/more"])
            self.assertEqual(read_sources_file(Path(tmp) / "missing.txt"), [])

    def test_combine_removes_duplicates(self):
        self.assertEqual(combine(["a", "b"], ["b", "c"]), ["a", "b", "c"])


class AutoMemoryTests(unittest.TestCase):
    def test_auto_memories_go_to_their_own_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp)
            result = remember(docs, "Finished the first exam.", "Education",
                              date(2026, 12, 20), auto=True)
            self.assertEqual(result.path, docs / "memories" / "auto" / "2026-12.md")
            text = result.path.read_text(encoding="utf-8")
            self.assertIn("# Memories captured automatically, December 2026", text)
            self.assertIn("## Education (20 Dec 2026)", text)


if __name__ == "__main__":
    unittest.main()
