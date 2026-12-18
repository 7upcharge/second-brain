import json
import tempfile
import unittest
from pathlib import Path

from app.ingestion.loaders import (LoaderError, file_type, load_as_markdown,
                                   whatsapp_to_markdown)
from app.ingestion.pipeline import IngestionPipeline


def tiny_pdf(page_texts):
    """A minimal valid PDF with one text line per page (no external tools needed)."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", None,
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in page_texts:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        content_ref = len(objects)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                       f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_ref} 0 R >>")
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return out


WHATSAPP = """12/10/26, 9:41 PM - Asha: Are we meeting tomorrow?
12/10/26, 9:42 PM - Ben: Yes, at the library.
It opens at 9.
12/11/26, 8:00 AM - Asha: On my way
"""


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_file_types(self):
        self.assertEqual(file_type(Path("a.MD")), "markdown")
        self.assertEqual(file_type(Path("a.txt")), "text")
        self.assertEqual(file_type(Path("a.pdf")), "pdf")
        self.assertEqual(file_type(Path("a.docx")), "unknown")

    def test_plain_text_gets_a_title(self):
        path = self.dir / "reading-list.txt"
        path.write_text("Atomic Habits\nDeep Work\n", encoding="utf-8")
        self.assertEqual(load_as_markdown(path), "# reading-list\n\nAtomic Habits\nDeep Work\n")

    def test_whatsapp_export_is_grouped_by_day(self):
        md = whatsapp_to_markdown(WHATSAPP, "Study group")
        self.assertIn("# Study group", md)
        self.assertIn("## 12/10/26", md)
        self.assertIn("## 12/11/26", md)
        self.assertIn("- 9:42 PM Ben: Yes, at the library. It opens at 9.", md)

    def test_ordinary_text_is_not_mistaken_for_whatsapp(self):
        self.assertIsNone(whatsapp_to_markdown("Note: buy milk\nTodo: call mum\n", "x"))

    def test_pdf_pages_become_sections(self):
        path = self.dir / "lecture.pdf"
        path.write_bytes(tiny_pdf(["Gradient descent basics", "Backpropagation"]))
        md = load_as_markdown(path)
        self.assertIn("# lecture", md)
        self.assertIn("## Page 1", md)
        self.assertIn("Gradient descent basics", md)
        self.assertIn("## Page 2", md)

    def test_broken_pdf_raises_loader_error(self):
        path = self.dir / "broken.pdf"
        path.write_bytes(b"not a pdf at all")
        with self.assertRaises(LoaderError):
            load_as_markdown(path)

    def test_pipeline_reads_all_types_and_keeps_names_apart(self):
        docs, out = self.dir / "documents", self.dir / "processed"
        docs.mkdir()
        (docs / "notes.md").write_text("# Notes\nI like chess.\n", encoding="utf-8")
        (docs / "notes.txt").write_text("I like tennis.\n", encoding="utf-8")
        (docs / "notes.pdf").write_bytes(tiny_pdf(["I like football"]))
        (docs / "chat.txt").write_text(WHATSAPP, encoding="utf-8")
        (docs / "ignore.docx").write_bytes(b"x")
        summary = IngestionPipeline(docs_dir=str(docs), output_dir=str(out)).run()
        self.assertEqual(summary["processed_files"], 4)
        self.assertEqual(summary["failed_files"], [])
        for name in ["notes.json", "notes.txt.json", "notes.pdf.json", "chat.txt.json"]:
            self.assertTrue((out / name).exists(), name)
        pdf_chunks = json.loads((out / "notes.pdf.json").read_text(encoding="utf-8"))
        self.assertEqual({c["file_type"] for c in pdf_chunks}, {"pdf"})


if __name__ == "__main__":
    unittest.main()
