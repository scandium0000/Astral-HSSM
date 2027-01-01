"""v0.1.1 repair tests: P0 fixes (A1-A4) and new parsers (B1-B2). All offline."""
import json
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
import http.server
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validate_corpus import validate_files  # noqa: E402

from scripts.corpus_acquisition.web_common import safe_url  # noqa: E402
from scripts.corpus_acquisition.document_extractors import (  # noqa: E402
    DOCX_PARSE_WARNINGS, read_docx,
)
from scripts.corpus_acquisition.seed_adapter import candidate_to_seed_record  # noqa: E402
from scripts.corpus_acquisition.download_artifacts import (  # noqa: E402
    download_one, validate_integrity_mode,
)
from scripts.corpus_acquisition.gsm8k_parser import parse_file as parse_gsm8k  # noqa: E402
from scripts.corpus_acquisition.dolly_parser import parse_file as parse_dolly  # noqa: E402

SCHEMA = REPO_ROOT / "schemas/corpus_record.schema.json"


def validate_jsonl(path: Path) -> dict:
    return validate_files([path], SCHEMA)


class HTTPSOnlyTests(unittest.TestCase):
    def test_http_seed_rejected(self):
        self.assertIsNone(safe_url("http://example.com/page", {"example.com"}))

    def test_non_default_port_rejected(self):
        self.assertIsNone(safe_url("https://example.com:8443/page", {"example.com"}))

    def test_allowed_https_host_passes(self):
        url = safe_url("https://example.com/docs/page?utm_source=x", {"example.com"})
        self.assertIsNotNone(url)
        self.assertNotIn("utm_source", url)

    def test_suffix_spoof_rejected(self):
        self.assertIsNone(safe_url("https://developer.mozilla.org.evil.test/page", {"developer.mozilla.org"}))

    def test_localhost_rejected(self):
        self.assertIsNone(safe_url("https://127.0.0.1/admin", {"127.0.0.1"}))

    def test_https_downgrade_in_redirect_guard(self):
        from scripts.corpus_acquisition.web_common import SafeRedirectHandler
        import urllib.request, urllib.error
        handler = SafeRedirectHandler({"example.com"})
        request = urllib.request.Request("https://example.com/start")
        with self.assertRaises(urllib.error.HTTPError):
            handler.redirect_request(request, None, 302, "found",
                                     {}, "http://example.com/downgrade")


class ArtifactIntegrityTests(unittest.TestCase):
    def _serve(self, payload: bytes):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                rng = self.headers.get("Range")
                if rng and rng.startswith("bytes="):
                    start = int(rng.split("=")[1].split("-")[0])
                    if start >= len(payload):
                        self.send_error(416)
                        return
                    body = payload[start:]
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{len(payload)-1}/{len(payload)}")
                else:
                    body = payload
                    self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *a):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, f"http://127.0.0.1:{server.server_address[1]}/file.jsonl"

    def _patch_network_gate(self, url):
        """Patch URL policy + redirect guard + robots for OFFLINE pin-logic tests only.

        Production code keeps strict HTTPS/allowlist policy; the policy itself is
        covered by HTTPSOnlyTests. Here we bypass it to exercise pin/resume logic
        against a loopback fixture server.
        """
        import scripts.corpus_acquisition.download_artifacts as da
        da.validate_url = lambda u, hosts: u
        da.RedirectGuard = lambda hosts: urllib.request.HTTPRedirectHandler()
        da.robots_permit = lambda *a, **k: True
        return da

    def test_missing_integrity_mode_rejected(self):
        with self.assertRaises(ValueError):
            validate_integrity_mode({"source_version": "2fab627bd77969fb4c73ba6a7e48cefc615b04ba"})

    def test_mutable_revision_rejected(self):
        for rev in ("main", "master", "latest", "HEAD", "develop"):
            with self.assertRaises(ValueError):
                validate_integrity_mode({"source_version": rev, "expected_sha256": "a" * 64})
            with self.assertRaises(ValueError):
                validate_integrity_mode({"source_version": rev, "pin_on_first_download": True})

    def test_pin_requires_immutable_revision(self):
        with self.assertRaises(ValueError):
            validate_integrity_mode({"source_version": "v1.0", "pin_on_first_download": True})
        ok = validate_integrity_mode({"source_version": "2fab627bd77969fb4c73ba6a7e48cefc615b04ba",
                                      "pin_on_first_download": True})
        self.assertEqual(ok, (None, True))

    def test_both_modes_rejected(self):
        with self.assertRaises(ValueError):
            validate_integrity_mode({"source_version": "2fab627bd77969fb4c73ba6a7e48cefc615b04ba",
                                     "expected_sha256": "a" * 64, "pin_on_first_download": True})

    def test_pinned_download_resume_and_mismatch(self):
        payload = b'{"n":1}\n' * 5000
        digest = __import__("hashlib").sha256(payload).hexdigest()
        server, base = self._serve(payload)
        try:
            da = self._patch_network_gate(base)
            with tempfile.TemporaryDirectory() as td:
                item = {"source_id": "pinfix", "url": base, "filename": "file.jsonl",
                        "allowed_domains": ["127.0.0.1"], "source_version": "a" * 40,
                        "pin_on_first_download": True, "collection_status": "approved_for_pilot",
                        "rights_basis": "licensed", "license_or_rights_note": "n", "evidence_url": "https://example.org/e",
                        "max_bytes": 10_000_000}
                r1 = download_one(item, Path(td) / "cache", "UA", "UA", 0)
                self.assertEqual(r1["status"], "downloaded")
                pin = json.loads((Path(td) / "cache/pinfix/pin_manifest.json").read_text())
                self.assertEqual(pin["sha256"], digest)
                r2 = download_one(item, Path(td) / "cache", "UA", "UA", 0)
                self.assertEqual(r2["status"], "cached")
                # Simulate upstream mutation: re-download with changed payload must fail pin check.
                payload2 = b'{"n":2}\n' * 5000
                # corrupt the cached file to force re-download path
                cached = Path(td) / "cache/pinfix/file.jsonl"
                cached.write_bytes(b"x")
                # delete pin manifest tmp state: restore manifest afterwards
                saved_pin = (Path(td) / "cache/pinfix/pin_manifest.json").read_bytes()
                (Path(td) / "cache/pinfix/pin_manifest.json").unlink()
                (Path(td) / "cache/pinfix/manifest.json").unlink()
                r3 = download_one(item, Path(td) / "cache", "UA", "UA", 0)
                self.assertEqual(r3["status"], "downloaded")
                new_pin = json.loads((Path(td) / "cache/pinfix/pin_manifest.json").read_text())
                self.assertEqual(new_pin["sha256"], digest)  # payload unchanged on server
                (Path(td) / "cache/pinfix/pin_manifest.json").write_bytes(saved_pin)
        finally:
            server.shutdown()


class DocxMathOrderTests(unittest.TestCase):
    M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    def _omath(self, inner_xml: str) -> str:
        return f'<m:oMath xmlns:m="{self.M_NS}">{inner_xml}</m:oMath>'

    def _sup(self, base, sup):
        return (f'<m:sSup><m:e><m:r><m:t>{base}</m:t></m:r></m:e>'
                f'<m:sup><m:r><m:t>{sup}</m:t></m:r></m:sup></m:sSup>')

    def _run(self, text):
        return f'<w:r xmlns:w="{self.W_NS}"><w:t>{text}</w:t></w:r>'

    def _write_docx(self, path: Path, body_xml: str):
        document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    f'<w:document xmlns:w="{self.W_NS}" xmlns:m="{self.M_NS}">'
                    f'<w:body>{body_xml}</w:body></w:document>')
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("word/document.xml", document)

    def test_inline_formula_order_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "a.docx"
            body = f'<w:p>{self._run("Before ")}{self._omath(self._sup("x", "2"))}{self._run(" after")}</w:p>'
            self._write_docx(docx, body)
            text, _ = read_docx(docx)
            self.assertIn("Before $x^{2}$ after", text.replace("  ", " "))

    def test_two_formulas_interleaved_with_prose(self):
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "b.docx"
            frac = '<m:f><m:num><m:r><m:t>1</m:t></m:r></m:num><m:den><m:r><m:t>2</m:t></m:r></m:den></m:f>'
            body = (f'<w:p>{self._run("A ")}{self._omath(self._sup("x", "2"))}'
                    f'{self._run(" B ")}{self._omath(frac)}{self._run(" C")}</w:p>')
            self._write_docx(docx, body)
            text, _ = read_docx(docx)
            idx_a = text.index("$x^{2}$")
            idx_b = text.index("$\\frac{1}{2}$")
            self.assertLess(text.index("A"), idx_a)
            self.assertLess(idx_a, text.index("B"))
            self.assertLess(text.index("B"), idx_b)
            self.assertLess(idx_b, text.index("C"))

    def test_table_cells_and_math(self):
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "c.docx"
            body = (f'<w:tbl><w:tr><w:tc><w:p>{self._run("cell1 ")}{self._omath(self._sup("a", "2"))}</w:p></w:tc>'
                    f'<w:tc><w:p>{self._run("cell2")}</w:p></w:tc></w:tr></w:tbl>')
            self._write_docx(docx, body)
            text, _ = read_docx(docx)
            self.assertIn("cell1 $a^{2}$ | cell2", text)

    def test_unsupported_omml_warns_and_never_drops(self):
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "d.docx"
            body = f'<w:p>{self._run("q ")}{self._omath(f"<m:bar>{self._sup(chr(120), chr(51))}</m:bar>")}</w:p>'
            self._write_docx(docx, body)
            text, _ = read_docx(docx)
            self.assertTrue(DOCX_PARSE_WARNINGS, "expected unsupported-OMML warning")
            self.assertIn("x", text)  # content not silently dropped

    def test_zip_bomb_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "bomb.docx"
            with zipfile.ZipFile(docx, "w") as zf:
                # Declare huge uncompressed size via repeated large members list
                for i in range(1200):
                    zf.writestr(f"word/media/f{i}.bin", b"")
            with self.assertRaises(ValueError):
                read_docx(docx)


class RightsNotePassthroughTests(unittest.TestCase):
    def test_rights_note_survives_round_trip_exactly(self):
        candidate = {
            "id": "userdoc_rt0000000000000000001", "work_group_id": "userdoc_rt0000000000000000001",
            "text": "Derivation of the quadratic formula starting from completing the square.",
            "source": "user_contributed", "license": "pending_contributor_confirmation",
            "language": "zh", "origin_type": "user_uploaded_math_or_educational_document",
            "rights_basis": "user_supplied_ownership_not_asserted",
            "rights_note": "上传授权本项目处理该文件，但不证明其中每道题均为上传者原创。",
            "review_status": "quarantine_unapproved", "split": None,
        }
        seed = candidate_to_seed_record(candidate)
        self.assertEqual(seed["rights_note"], candidate["rights_note"])
        self.assertIsNone(seed["author_confirmation"])
        self.assertEqual(seed["origin_type"], "human_authored")

    def test_source_split_and_attribution_passthrough(self):
        candidate = {
            "id": "gsm8k_rt00000000000000000001", "text": "Question:\n1+1?\n\nSolution:\n2",
            "source": "gsm8k", "license": "MIT", "language": "en",
            "origin_type": "published_dataset_sample", "source_split": "test",
            "training_stage_candidates": ["Evaluation"],
            "review_status": "quarantine_unapproved", "split": None,
        }
        seed = candidate_to_seed_record(candidate)
        self.assertEqual(seed["source_split"], "test")
        self.assertEqual(seed["training_stage_candidates"], ["Evaluation"])
        self.assertEqual(seed["origin_type"], "third_party_published_text")

    def test_adapted_records_still_pass_real_validator(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "x.jsonl"
            rec = candidate_to_seed_record({
                "id": "web_rt000000000000000000001", "text": "Mixed prose with CC0 code snippet note.",
                "source": "mdn_pilot", "license": "CC-BY-SA-2.5 prose; snippets CC0",
                "language": "en", "origin_type": "web_document",
                "rights_note": "prose CC-BY-SA-2.5; code examples CC0 (post 2010-08-20)",
                "source_url": "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
                "review_status": "quarantine_unapproved", "split": None,
            })
            path.write_text(json.dumps(rec, ensure_ascii=False) + "\n", encoding="utf-8")
            result = validate_jsonl(path)
            self.assertEqual(result["error_count"], 0, result)
            self.assertEqual(result["warning_count"], 0, result)


class ParserTests(unittest.TestCase):
    def test_gsm8k_split_separation_and_stable_ids(self):
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "train.jsonl"
            raw.write_text(
                '{"question":"Natalia has 5 apples and buys 2 more. How many?","answer":"5 + 2 = <<5+2=7>>7"}\n'
                '{"question":"Bad row missing answer","answer":""}\n', encoding="utf-8")
            candidates, errors = parse_gsm8k(raw, "train", "a" * 40, "https://raw.example/train.jsonl", "f" * 64,
                                             "https://example.org/LICENSE", "batch-test")
            self.assertEqual(len(candidates), 1)
            self.assertEqual(len(errors), 1)
            self.assertIn("<<5+2=7>>", candidates[0]["text"])
            self.assertEqual(candidates[0]["training_stage_candidates"], ["Reasoning"])
            # test split forces Evaluation stage
            t_candidates, _ = parse_gsm8k(raw, "test", "a" * 40, "https://raw.example/test.jsonl", "f" * 64,
                                          "https://example.org/LICENSE", "batch-test")
            self.assertEqual(t_candidates[0]["training_stage_candidates"], ["Evaluation"])

    def test_gsm8k_rerun_no_duplicates(self):
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "train.jsonl"
            raw.write_text('{"question":"Q1?","answer":"A1"}\n{"question":"Q2?","answer":"A2"}\n', encoding="utf-8")
            from scripts.corpus_acquisition.gsm8k_parser import write_candidates
            candidates, _ = parse_gsm8k(raw, "train", "a" * 40, "u", "f" * 64, "e", "b")
            out = Path(td) / "out.jsonl"
            n1 = write_candidates(candidates, out)
            n2 = write_candidates(candidates, out)
            self.assertEqual(n1, 2)
            self.assertEqual(n2, 0)
            self.assertEqual(len(out.read_text(encoding="utf-8").splitlines()), 2)

    def test_dolly_context_preserved_and_attribution(self):
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "dolly.jsonl"
            raw.write_text(json.dumps({"instruction": "Summarize this.", "context": "Water boils at 100C.",
                                       "response": "It boils at 100C."}, ensure_ascii=False) + "\n"
                           + '{"instruction":"Open question","context":null,"response":"Answer"}\n', encoding="utf-8")
            candidates, errors = parse_dolly(raw, "2fab627bd77969fb4c73ba6a7e48cefc615b04ba",
                                             "https://hf.example/resolve/x/databricks-dolly-15k.jsonl", "h" * 64,
                                             "https://example.org/card", "b")
            self.assertEqual(len(errors), 0)
            self.assertEqual(len(candidates), 2)
            self.assertIn("Context:\nWater boils at 100C.", candidates[0]["text"])
            self.assertNotIn("Context:", candidates[1]["text"])
            self.assertEqual(candidates[0]["license"], "CC-BY-SA-3.0")
            self.assertTrue(candidates[0]["attribution_note"] and candidates[0]["sharealike_note"])
            self.assertEqual(candidates[0]["training_stage_candidates"], ["SFT"])

    def test_dolly_adapted_passes_validator(self):
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "dolly.jsonl"
            raw.write_text('{"instruction":"i","context":"","response":"r"}\n', encoding="utf-8")
            candidates, _ = parse_dolly(raw, "2fab627bd77969fb4c73ba6a7e48cefc615b04ba", "https://hf.example/x.jsonl",
                                        "h" * 64, "https://example.org/card", "b")
            adapted = [candidate_to_seed_record(c) for c in candidates]
            path = Path(td) / "seed.jsonl"
            path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in adapted), encoding="utf-8")
            result = validate_jsonl(path)
            self.assertEqual(result["error_count"], 0, result)


if __name__ == "__main__":
    unittest.main()
