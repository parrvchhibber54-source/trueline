"""Extraction has to work on what people actually keep, and fail loudly when it cannot."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from trueline_gate import extract as ex  # noqa: E402
from trueline_gate.ingest import ingest  # noqa: E402


class ExtractTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="trueline-extract-"))

    def test_invalid_utf8_is_reported_instead_of_indexing_replacement_characters(self):
        for suffix in (".md", ".py", ".html", ".vtt"):
            with self.subTest(suffix=suffix):
                path = self.dir / ("note" + suffix)
                path.write_bytes("café".encode("latin-1"))
                self.assertEqual(ex.extract(path), ("", "encoding"))
        path = self.dir / "utf8.md"
        path.write_text("café", encoding="utf-8")
        self.assertEqual(ex.extract(path), ("café", "ok"))

    def test_html_drops_script_and_keeps_text(self) -> None:
        p = self.dir / "a.html"
        p.write_text("<html><body><h1>Runbook</h1><script>bad()</script>"
                     "<p>The cache ttl is 900 seconds.</p></body></html>")
        text, status = ex.extract(p)
        self.assertEqual(status, "ok")
        self.assertIn("900 seconds", text)
        self.assertNotIn("bad()", text)

    def test_docx_reads_paragraphs_without_a_dependency(self) -> None:
        p = self.dir / "b.docx"
        xml = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
               'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>The batch size is 500 records.'
               '</w:t></w:r></w:p><w:p><w:r><w:t>Second paragraph.</w:t></w:r></w:p></w:body></w:document>')
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("word/document.xml", xml)
        text, status = ex.extract(p)
        self.assertEqual(status, "ok")
        self.assertIn("500 records", text)
        self.assertIn("Second paragraph.", text)

    def test_pdf_without_the_optional_dependency_says_so(self) -> None:
        p = self.dir / "c.pdf"
        p.write_bytes(b"%PDF-1.4 not really a pdf")
        original = ex._pdf

        def missing(_path):
            raise ImportError("no pypdf")

        ex._pdf = missing
        try:
            text, status = ex.extract(p)
        finally:
            ex._pdf = original
        self.assertEqual(status, "missing:pypdf")
        self.assertEqual(text, "")

    def test_unsupported_file_is_reported_not_silently_skipped(self) -> None:
        p = self.dir / "d.xyz"
        p.write_text("hello")
        self.assertEqual(ex.extract(p), ("", "error:unsupported"))

    def test_ingest_reports_an_unsupported_extension(self) -> None:
        vault = self.dir / "notes"
        vault.mkdir()
        (vault / "note.md").write_text("a note about the jetty", encoding="utf-8")
        (vault / "export.csv").write_text("name,qty\nbolt,3\n", encoding="utf-8")
        errors = io.StringIO()

        with redirect_stderr(errors):
            summary = ingest(vault, self.dir / "out")

        self.assertEqual(summary["documents"], 1)
        self.assertEqual(summary["skipped"], {"unsupported": 1})
        self.assertEqual(errors.getvalue().strip(),
                         "skipped 1 file with an extension trueline does not read: .csv")

    def test_ingest_groups_unsupported_extensions_and_preserves_other_skips(self) -> None:
        vault = self.dir / "notes"
        vault.mkdir()
        (vault / "nested").mkdir()
        (vault / "note.MD").write_text("visible", encoding="utf-8")
        (vault / "first.csv").write_text("one", encoding="utf-8")
        (vault / "nested" / "second.CSV").write_text("two", encoding="utf-8")
        (vault / "third.xyz").write_text("three", encoding="utf-8")
        (vault / "README").write_text("no extension", encoding="utf-8")
        (vault / "broken.txt").write_bytes(b"\xff")
        errors = io.StringIO()

        with redirect_stderr(errors):
            summary = ingest(vault, self.dir / "out")

        self.assertEqual(summary["documents"], 1)
        self.assertEqual(summary["skipped"], {"encoding": 1, "unsupported": 4})
        self.assertIn("skipped 1 file(s) (encoding): broken.txt", errors.getvalue())
        self.assertIn("skipped 4 files with extensions trueline does not read: "
                      "(no extension) (1), .csv (2), .xyz (1)", errors.getvalue())
        self.assertNotIn("first.csv", errors.getvalue())
        self.assertNotIn("second.CSV", errors.getvalue())

    def test_ingest_with_only_supported_files_has_no_unsupported_skip(self) -> None:
        vault = self.dir / "notes"
        vault.mkdir()
        (vault / "note.md").write_text("visible", encoding="utf-8")
        errors = io.StringIO()

        with redirect_stderr(errors):
            summary = ingest(vault, self.dir / "out")

        self.assertEqual(summary["documents"], 1)
        self.assertEqual(summary["skipped"], {})
        self.assertEqual(errors.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
