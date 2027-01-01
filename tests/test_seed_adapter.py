"""Offline tests: acquisition candidates -> Seed v0.3 adapter -> REAL repository validator."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validate_corpus import validate_files  # noqa: E402
from corpus_core import sha256_text  # noqa: E402

from scripts.corpus_acquisition.seed_adapter import (  # noqa: E402
    candidate_to_seed_record,
    convert_candidates_file,
    validate_seed_records,
)

SCHEMA = REPO_ROOT / "schemas/corpus_record.schema.json"


def web_candidate() -> dict:
    return {
        "id": "web_test0000000000000000000001",
        "work_group_id": "web_test0000000000000000000001",
        "candidate_format_version": "astral.corpus.candidate.v1",
        "text": "Euler's identity states e^{i*pi} + 1 = 0, connecting five fundamental constants.",
        "title": "Euler's identity",
        "source": "example_source",
        "source_url": "https://example.org/math/euler",
        "license": "CC-BY-4.0-placeholder",
        "language": "en",
        "origin_type": "web_document",
        "retrieved_at": "2027-01-01T00:00:00+00:00",
        "raw_sha256": "a" * 64,
        "cleaned_text_sha256": "0" * 64,
        "review_status": "quarantine_unapproved",
        "pii_scan_status": "pending",
        "quality_status": "pending",
        "split": None,
    }


def user_candidate() -> dict:
    return {
        "id": "userdoc_test00000000000000000001",
        "work_group_id": "userdoc_test00000000000000000001",
        "text": "Solve x^2 - 5x + 6 = 0. Derivation: (x-2)(x-3)=0, so x in {2, 3}.",
        "source": "user_contributed",
        "license": "pending_contributor_confirmation",
        "language": "en",
        "origin_type": "user_uploaded_math_or_educational_document",
        "rights_basis": "user_supplied_ownership_not_asserted",
        "rights_note": "Upload authorizes processing but does not establish authorship of embedded excerpts.",
        "original_file_sha256": "b" * 64,
        "review_status": "quarantine_unapproved",
        "pii_scan_status": "pending",
        "quality_status": "pending",
        "split": None,
    }


def validate_jsonl(path: Path) -> dict:
    return validate_files([path], SCHEMA)


class SeedAdapterTests(unittest.TestCase):
    def test_adapted_web_record_passes_real_validator(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "seed.jsonl"
            report = convert_candidates_file(_write_candidates([web_candidate()], td), out)
            self.assertEqual(report["converted"], 1, report)
            self.assertEqual(report["errors"], [])
            result = validate_jsonl(out)
            self.assertEqual(result["error_count"], 0, result)
            self.assertEqual(result["warning_count"], 0, result)
            rec = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
            self.assertIsNone(rec["split"])
            self.assertEqual(rec["review_status"], "quarantine_unapproved")
            self.assertEqual(rec["origin_type"], "third_party_published_text")
            self.assertEqual(rec["origin_type_candidate_value"], "web_document")
            self.assertEqual(rec["cleaned_text_sha256"], sha256_text(rec["text"]))
            self.assertIsNone(rec["training_approval_status"])

    def test_adapted_user_record_maps_to_human_authored(self):
        rec = candidate_to_seed_record(user_candidate())
        self.assertEqual(rec["origin_type"], "human_authored")
        self.assertEqual(rec["license"], "pending_contributor_confirmation")
        self.assertEqual(rec["rights_basis"], "user_supplied_ownership_not_asserted")
        self.assertIsNone(rec["author_confirmation"])
        self.assertEqual(rec["rights_verification_status"], "pending")

    def test_unmapped_origin_type_is_rejected(self):
        bad = web_candidate()
        bad["origin_type"] = "some_future_type"
        with self.assertRaises(ValueError):
            candidate_to_seed_record(bad)

    def test_approval_state_and_nonnull_split_are_rejected(self):
        approved = web_candidate()
        approved["training_approval_status"] = "approved_for_training"
        with self.assertRaises(ValueError):
            candidate_to_seed_record(approved)
        split = web_candidate()
        split["split"] = "train"
        with self.assertRaises(ValueError):
            candidate_to_seed_record(split)

    def test_raw_candidate_fails_schema_but_adapted_record_passes(self):
        """Proves the adapter is required and that the schema was NOT relaxed."""
        with tempfile.TemporaryDirectory() as td:
            raw_path = Path(td) / "raw.jsonl"
            raw_path.write_text(json.dumps(web_candidate(), ensure_ascii=False) + "\n", encoding="utf-8")
            raw_result = validate_jsonl(raw_path)
            self.assertGreater(raw_result["error_count"], 0)  # candidate origin_type not in schema enum
            adapted_path = Path(td) / "adapted.jsonl"
            convert_candidates_file(raw_path, adapted_path)
            adapted_result = validate_jsonl(adapted_path)
            self.assertEqual(adapted_result["error_count"], 0, adapted_result)

    def test_pii_precheck_records_findings_but_stays_pending(self):
        pii = web_candidate()
        pii["text"] = "Contact the author at lianxi@demo-university.cn for the full derivation."
        rec = candidate_to_seed_record(pii)
        self.assertGreaterEqual(rec["pii_precheck_findings"], 1)
        self.assertEqual(rec["pii_scan_status"], "pending")  # package-level scanner still pending

    def test_missing_required_field_is_caught_by_real_validator(self):
        with tempfile.TemporaryDirectory() as td:
            bad = candidate_to_seed_record(web_candidate())
            bad.pop("license")
            path = Path(td) / "bad.jsonl"
            path.write_text(json.dumps(bad, ensure_ascii=False) + "\n", encoding="utf-8")
            result = validate_jsonl(path)
            self.assertGreater(result["error_count"], 0)


def _write_candidates(candidates: list[dict], td: str) -> Path:
    path = Path(td) / "candidates.jsonl"
    path.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in candidates), encoding="utf-8")
    return path


if __name__ == "__main__":
    unittest.main()
