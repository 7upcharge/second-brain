import json
import tempfile
import unittest
import zipfile
from unittest import mock
from pathlib import Path

from app.ingestion.loaders import (LoaderError, file_type, load_as_markdown,
                                   whatsapp_to_markdown)
from app.ingestion import loaders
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


def tiny_docx(path, paragraphs, table=None):
    """A minimal .docx: paragraphs are (style or None, text); table is a list of rows."""
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = ""
    for style, text in paragraphs:
        ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        body += f"<w:p>{ppr}<w:r><w:t>{text}</w:t></w:r></w:p>"
    for row in table or []:
        cells = "".join(f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in row)
        body += f"<w:tbl><w:tr>{cells}</w:tr></w:tbl>"
    xml = (f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{ns}">'
           f"<w:body>{body}</w:body></w:document>")
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)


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
        self.assertEqual(file_type(Path("a.docx")), "docx")
        self.assertEqual(file_type(Path("a.HTM")), "html")
        self.assertEqual(file_type(Path("a.html")), "html")
        self.assertEqual(file_type(Path("a.doc")), "unknown")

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

    def test_docx_headings_become_markdown_headings(self):
        path = self.dir / "plan.docx"
        tiny_docx(path, [("Title", "Study plan"), ("Heading1", "Goals"),
                         (None, "Learn SQL this month."), ("Heading2", "Week 1"),
                         (None, "# not a heading")],
                  table=[["Mon", "Practice joins"]])
        lines = load_as_markdown(path).splitlines()
        self.assertIn("# Study plan", lines)
        self.assertNotIn("# plan", lines)
        self.assertIn("# Goals", lines)
        self.assertIn("## Week 1", lines)
        self.assertIn("Learn SQL this month.", lines)
        self.assertIn("- Mon | Practice joins", lines)
        self.assertIn("\\# not a heading", lines)

    def test_docx_without_title_uses_file_name(self):
        path = self.dir / "notes.docx"
        tiny_docx(path, [(None, "Build a habit tracker."), ("Heading1", "Ideas")])
        self.assertTrue(load_as_markdown(path).startswith("# notes"))

    def test_broken_docx_raises_loader_error(self):
        path = self.dir / "broken.docx"
        path.write_bytes(b"not a zip")
        with self.assertRaises(LoaderError):
            load_as_markdown(path)
        empty_zip = self.dir / "empty.docx"
        with zipfile.ZipFile(empty_zip, "w") as archive:
            archive.writestr("other.txt", "x")
        with self.assertRaises(LoaderError):
            load_as_markdown(empty_zip)

    def test_html_keeps_headings_and_drops_scripts_and_styles(self):
        path = self.dir / "article.html"
        path.write_text(
            "<html><head><title>Saved page</title><style>p {color: red}</style></head>"
            "<body><script>var secret = 1;</script><h1>Sleep habits</h1>"
            "<p>Go to bed <b>early</b> &amp; wake up early.</p><h2>Tips</h2>"
            "<ul><li>No screens</li><li>Read a book</li></ul><p># not a heading</p>"
            "<table><tr><td>Mon</td><td>Run</td></tr></table></body></html>", encoding="utf-8")
        lines = load_as_markdown(path).splitlines()
        self.assertIn("# Sleep habits", lines)
        self.assertIn("## Tips", lines)
        self.assertIn("Go to bed early & wake up early.", lines)
        self.assertIn("- No screens", lines)
        self.assertIn("\\# not a heading", lines)
        text = "\n".join(lines)
        self.assertNotIn("secret", text)
        self.assertNotIn("color", text)
        self.assertIn("Mon", text)

    def test_html_without_heading_uses_page_title(self):
        path = self.dir / "page.htm"
        path.write_text("<html><head><title>My page</title></head><body><p>Hello</p></body></html>",
                        encoding="utf-8")
        self.assertTrue(load_as_markdown(path).startswith("# My page\n"))

    def test_html_in_windows_encoding_is_still_read(self):
        path = self.dir / "old.html"
        path.write_bytes("<p>caf\xe9 notes</p>".encode("latin-1"))
        self.assertIn("café notes", load_as_markdown(path))

    def test_oversized_files_are_refused_with_a_clear_message(self):
        one_mb = 1024 * 1024
        big = b"x" * (one_mb + 1)
        cases = [("MAX_PDF_BYTES", "big.pdf", big), ("MAX_HTML_BYTES", "big.html", big)]
        for limit, name, data in cases:
            path = self.dir / name
            path.write_bytes(data)
            with mock.patch.object(loaders, limit, one_mb):
                with self.assertRaisesRegex(LoaderError, "larger than 1 MB"):
                    load_as_markdown(path)
        # a small .docx whose text part unpacks to more than the limit (a "zip bomb")
        bomb = self.dir / "bomb.docx"
        with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("word/document.xml", "<a>" + "x" * (one_mb + 1) + "</a>")
        self.assertLess(bomb.stat().st_size, one_mb)
        with mock.patch.object(loaders, "MAX_DOCX_BYTES", one_mb):
            with self.assertRaisesRegex(LoaderError, "text part larger than 1 MB"):
                load_as_markdown(bomb)

    def test_page_without_visible_text_still_gets_a_title(self):
        path = self.dir / "blank.html"
        path.write_text("<html><body><script>x = 1</script></body></html>", encoding="utf-8")
        self.assertEqual(load_as_markdown(path), "# blank\n")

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
        tiny_docx(docs / "plan.docx", [("Heading1", "Goals"), (None, "I like cycling.")])
        (docs / "ignore.doc").write_bytes(b"x")
        summary = IngestionPipeline(docs_dir=str(docs), output_dir=str(out)).run()
        self.assertEqual(summary["processed_files"], 5)
        self.assertEqual(summary["failed_files"], [])
        for name in ["notes.json", "notes.txt.json", "notes.pdf.json", "chat.txt.json",
                     "plan.docx.json"]:
            self.assertTrue((out / name).exists(), name)
        pdf_chunks = json.loads((out / "notes.pdf.json").read_text(encoding="utf-8"))
        self.assertEqual({c["file_type"] for c in pdf_chunks}, {"pdf"})


if __name__ == "__main__":
    unittest.main()
