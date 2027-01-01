import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.corpus_acquisition.collect_web import Collector
from scripts.corpus_acquisition.web_common import Extractor, safe_url
from scripts.corpus_acquisition.import_user_documents import import_directory


class CollectorTests(unittest.TestCase):
    def test_html_extractor_removes_scripts_and_navigation(self):
        parser = Extractor()
        parser.feed('<html lang="en"><head><title>Math Page</title></head><body><nav>menu</nav><main><h1>Algebra</h1><p>x + 2 = 5</p><script>secret()</script></main></body></html>')
        title, text, lang, robots, canonical = parser.result()
        self.assertEqual(title, "Math Page")
        self.assertEqual(lang, "en")
        self.assertIn("x + 2 = 5", text)
        self.assertNotIn("secret", text)
        self.assertNotIn("menu", text)

    def test_url_policy_rejects_local_and_off_list_hosts(self):
        self.assertIsNone(safe_url("http://127.0.0.1/admin", {"example.com"}))
        self.assertIsNone(safe_url("https://example.net/page", {"example.com"}))

    def test_source_not_approved_does_not_make_requests(self):
        with tempfile.TemporaryDirectory() as td:
            collector = Collector({}, Path(td) / "out", Path(td) / "cache", None)
            result = collector.crawl_source({
                "source_id": "pending-example",
                "allowed_domains": ["example.com"],
                "collection_status": "review_required",
                "rights_basis": "licensed"
            })
            self.assertEqual(result["status"], "skipped")

    def test_user_docs_are_quarantined_and_rerun_deduplicates(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "incoming"
            root.mkdir()
            (root / "math.md").write_text("# Quadratic equation\nSolve x^2 - 5x + 6 = 0.\nDerivation: (x-2)(x-3)=0.", encoding="utf-8")
            (root / "graph.png").write_bytes(b"not-a-real-image-but-image-extension")
            output = Path(td) / "out.jsonl"
            report = Path(td) / "report.json"
            result = import_directory(root, output, report, ["Reasoning", "SFT"])
            self.assertEqual(result["summary"]["imported"], 1)
            self.assertEqual(result["summary"]["needs_visual_review"], 1)
            record = json.loads(output.read_text(encoding="utf-8").splitlines()[0])
            self.assertIsNone(record["split"])
            self.assertEqual(record["review_status"], "quarantine_unapproved")
            self.assertEqual(record["rights_basis"], "user_supplied_ownership_not_asserted")
            self.assertIn("x^2 - 5x + 6", record["text"])
            rerun = import_directory(root, output, report, ["Reasoning", "SFT"])
            self.assertEqual(rerun["summary"]["duplicates"], 1)
            self.assertEqual(len(output.read_text(encoding="utf-8").splitlines()), 1)

    def test_docx_math_and_embedded_image_detection(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "incoming"
            root.mkdir()
            docx = root / "worksheet.docx"
            document_xml = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
            <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
              xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
              <w:body><w:p><w:r><w:t>Quadratic formula: </w:t></w:r>
              <m:oMath><m:sSup><m:e><m:r><m:t>x</m:t></m:r></m:e><m:sup><m:r><m:t>2</m:t></m:r></m:sup></m:sSup></m:oMath>
              <w:r><w:t> is a square.</w:t></w:r></w:p></w:body></w:document>'''
            with zipfile.ZipFile(docx, "w") as zf:
                zf.writestr("word/document.xml", document_xml)
                zf.writestr("word/media/diagram.png", b"fake-image")
            output, report = Path(td) / "out.jsonl", Path(td) / "report.json"
            result = import_directory(root, output, report, ["Reasoning"])
            self.assertEqual(result["summary"]["imported"], 1)
            record = json.loads(output.read_text(encoding="utf-8").splitlines()[0])
            self.assertIn("x^{2}", record["text"])
            self.assertTrue(record["embedded_images_present"])
            self.assertEqual(record["media_extraction_status"], "images_not_extracted_review_required")


if __name__ == "__main__":
    unittest.main()
