#!/usr/bin/env python3
"""Adapter: map acquisition-pilot candidate records to Seed v0.3 quarantine records.

This module is the ONLY sanctioned path from collector/importer candidate output
(astral.corpus.candidate.v1) to Seed v0.3 corpus records. It never relaxes the
real repository validator: the produced records must pass
``scripts/validate_corpus.py`` with ``schemas/corpus_record.schema.json``.

Key adaptations
---------------
- ``origin_type``: candidate values such as ``web_document`` and
  ``user_uploaded_math_or_educational_document`` are mapped onto the Seed v0.3
  enum (``third_party_published_text`` / ``human_authored``). The original
  candidate value is preserved in ``origin_type_candidate_value``.
- ``cleaned_text_sha256`` is recomputed with the real ``corpus_core.sha256_text``.
- A PII **pre-check** using ``corpus_core.scan_pii`` records the raw finding
  count in ``pii_precheck_findings``. This is NOT the package-level
  ``package_pii_scan.py`` run: ``pii_scan_status`` stays ``pending`` until the
  repository scanner runs at the build gate.
- Quarantine invariants are enforced: candidates carrying any approval state or
  a non-null ``split`` are rejected. Output records always have
  ``split=None``, ``review_status=quarantine_unapproved``,
  ``training_approval_status=None``.

Known integration blocker (recorded, not faked): full historical cross-version
deduplication and the package-level PII scan are build-gate components and are
not executed inside this adapter. They run when the fail-closed build pipeline
processes the quarantine output (see CORPUS_ACQUISITION_PILOT.md).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from corpus_core import scan_pii, sha256_text  # noqa: E402

# Candidate origin_type -> Seed v0.3 schema enum value.
ORIGIN_TYPE_MAP: dict[str, str] = {
    "web_document": "third_party_published_text",
    "user_uploaded_math_or_educational_document": "human_authored",
    "published_dataset_sample": "third_party_published_text",
}

PASSTHROUGH_KEYS = (
    "candidate_format_version",
    "collection_batch_id",
    "collection_status",
    "source_version",
    "source_type",
    "source_file_name",
    "source_relative_path",
    "content_format",
    "extractor",
    "subject_area",
    "document_role",
    "training_stage_candidates",
    "ingested_at",
    "retrieved_at",
    "original_file_sha256",
    "raw_sha256",
    "license_or_rights_note",
    "evidence_url",
    "segmentation_status",
    "embedded_images_present",
    "media_extraction_status",
    # v0.1.1 provenance additions (schema allows additionalProperties; enums unchanged)
    "rights_note",
    "source_split",
    "attribution_note",
    "sharealike_note",
    "source_line_index",
    "original_question",
    "original_answer",
    "original_instruction",
    "original_context",
    "original_response",
    "language_detected",
)


def candidate_to_seed_record(candidate: dict[str, Any]) -> dict[str, Any]:
    """Convert one candidate record into a Seed v0.3 compatible quarantine record."""
    if candidate.get("split") is not None:
        raise ValueError(f"candidate {candidate.get('id')!r}: split must be null")
    review_status = candidate.get("review_status")
    if review_status not in (None, "quarantine_unapproved"):
        raise ValueError(f"candidate {candidate.get('id')!r}: review_status must be quarantine_unapproved")
    if candidate.get("training_approval_status") not in (None, "not_approved_quarantine_only"):
        raise ValueError(f"candidate {candidate.get('id')!r}: candidates must not carry a training approval state")

    origin_type = candidate.get("origin_type")
    mapped = ORIGIN_TYPE_MAP.get(origin_type)
    if mapped is None:
        raise ValueError(f"candidate {candidate.get('id')!r}: unmapped candidate origin_type: {origin_type!r}")

    text = candidate.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"candidate {candidate.get('id')!r}: text field is empty or missing")

    record_id = candidate.get("id")
    if not isinstance(record_id, str) or not record_id:
        raise ValueError("candidate id is missing")

    seed: dict[str, Any] = {
        "id": record_id,
        "text": text,
        "source": candidate.get("source") or "unknown",
        "license": candidate.get("license") or "UNKNOWN",
        "language": candidate.get("language") or "und",
        "origin_type": mapped,
        "origin_type_candidate_value": origin_type,
        "split": None,
        "cleaned_text_sha256": sha256_text(text),
        "work_group_id": candidate.get("work_group_id") or record_id,
        "source_url": candidate.get("source_url"),
        "title": candidate.get("title"),
        "creator": candidate.get("creator"),
        "rights_basis": candidate.get("rights_basis"),
        "rights_verification_status": "pending",
        "author_confirmation": None,
        "eligibility_tier": None,
        "training_approval_status": None,
        "quarantine_status": "quarantine_unapproved",
        "review_status": "quarantine_unapproved",
        "pii_scan_status": "pending",
        "pii_precheck_findings": len(scan_pii(text)),
        "quality_status": "pending",
        "seed_adapter_version": "astral.seed-adapter.v1",
    }
    for key in PASSTHROUGH_KEYS:
        if key in candidate:
            seed[key] = candidate[key]
    return seed


def convert_candidates_file(input_path: Path, output_path: Path) -> dict[str, Any]:
    """Convert a candidates JSONL file; returns a conversion report."""
    converted, errors = 0, []
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with input_path.open(encoding="utf-8") as src, output_path.open("w", encoding="utf-8", newline="\n") as dst:
        for lineno, line in enumerate(src, 1):
            if not line.strip():
                continue
            try:
                candidate = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append({"line": lineno, "error": f"invalid JSON: {exc}"})
                continue
            try:
                seed = candidate_to_seed_record(candidate)
            except ValueError as exc:
                errors.append({"line": lineno, "error": str(exc)})
                continue
            dst.write(json.dumps(seed, ensure_ascii=False) + "\n")
            converted += 1
    return {"input": str(input_path), "output": str(output_path), "converted": converted, "errors": errors}


def validate_seed_records(paths: list[Path], schema_path: Path | None = None) -> dict[str, Any]:
    """Run the REAL repository Seed v0.3 validator over JSONL files."""
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    from validate_corpus import validate_files  # local module, real implementation

    return validate_files([Path(p) for p in paths], schema_path or (REPO_ROOT / "schemas/corpus_record.schema.json"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Convert acquisition candidates to Seed v0.3 quarantine records and validate them.")
    ap.add_argument("--candidates", required=True, type=Path, help="Candidates JSONL file")
    ap.add_argument("--output", required=True, type=Path, help="Converted Seed records JSONL output")
    ap.add_argument("--report", type=Path, help="Optional JSON report path")
    args = ap.parse_args()
    report = convert_candidates_file(args.candidates, args.output)
    if report["converted"] and not report["errors"]:
        validation = validate_seed_records([args.output])
        report["seed_v03_validation"] = {
            "status": validation.get("status"),
            "records_checked": validation.get("records_checked"),
            "error_count": validation.get("error_count"),
            "warning_count": validation.get("warning_count"),
        }
        ok = validation.get("status") == "passed" and validation.get("error_count") == 0
    else:
        report["seed_v03_validation"] = {"status": "not_run", "reason": "conversion errors or nothing converted"}
        ok = False
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
