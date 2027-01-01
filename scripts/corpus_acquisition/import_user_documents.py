#!/usr/bin/env python3
"""Import user-supplied math/problem documents as quarantined corpus candidates.

Supported: TXT, MD, RST, TEX, HTML, DOCX, and text-based PDF.
No OCR is performed. Scanned PDFs are reported as needs_ocr.
Original files are never modified or copied into the output corpus.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .document_extractors import extract, normalize_document

SUPPORTED = {".txt", ".md", ".markdown", ".rst", ".tex", ".html", ".htm", ".docx", ".pdf"}
IMAGE_FORMATS = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}
MAX_FILE_BYTES = 100 * 1024 * 1024


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def guess_language(text: str) -> str:
    cjk = len(re.findall(r"[\u3400-\u9fff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if cjk > latin * 0.35 and cjk > 10:
        return "zh"
    if latin > 20:
        return "en"
    return "und"


def import_directory(input_dir: Path, output_path: Path, report_path: Path, intended_stages: list[str]) -> dict[str, Any]:
    if not input_dir.exists() or not input_dir.is_dir():
        raise ValueError(f"Input directory does not exist: {input_dir}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {"created_at": now_utc(), "input_root": input_dir.name, "imported": [], "duplicates": [], "skipped": [], "needs_ocr": [], "needs_visual_review": [], "errors": []}
    existing_ids: set[str] = set()
    existing_hashes: set[str] = set()
    if output_path.exists():
        with output_path.open("r", encoding="utf-8") as existing_stream:
            for line in existing_stream:
                try:
                    old = json.loads(line)
                    existing_ids.add(old.get("id", ""))
                    if old.get("original_file_sha256"):
                        existing_hashes.add(old["original_file_sha256"])
                except json.JSONDecodeError:
                    continue
    with output_path.open("a", encoding="utf-8", newline="\n") as out:
        for path in sorted(input_dir.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(input_dir).as_posix()
            if path.suffix.lower() in IMAGE_FORMATS:
                report["needs_visual_review"].append({"file": relative, "reason": "image requires visual transcription; no OCR is run by this importer"})
                continue
            if path.suffix.lower() not in SUPPORTED:
                continue
            try:
                size = path.stat().st_size
                if size == 0 or size > MAX_FILE_BYTES:
                    report["skipped"].append({"file": relative, "reason": f"file size outside allowed range: {size}"})
                    continue
                raw = path.read_bytes()
                try:
                    extracted, parser, has_images = extract(path)
                except RuntimeError as exc:
                    report["skipped"].append({"file": relative, "reason": str(exc)})
                    continue
                text = normalize_document(extracted)
                if len(text) < 20:
                    item = {"file": relative, "reason": "no extractable text; scanned PDF may need OCR"}
                    if path.suffix.lower() == ".pdf":
                        report["needs_ocr"].append(item)
                    else:
                        report["skipped"].append(item)
                    continue
                text_hash = sha256(text.encode("utf-8"))
                raw_hash = sha256(raw)
                if raw_hash in existing_hashes:
                    report["duplicates"].append({"file": relative, "reason": "identical original file content already imported", "sha256": raw_hash})
                    continue
                doc_id = "userdoc_" + sha256((relative + "\n" + raw_hash).encode("utf-8"))[:24]
                if doc_id in existing_ids:
                    report["duplicates"].append({"file": relative, "id": doc_id, "reason": "already imported"})
                    continue
                record = {
                    "id": doc_id,
                    "work_group_id": doc_id,
                    "candidate_format_version": "astral.corpus.candidate.v1",
                    "text": text,
                    "source": "user_contributed",
                    "source_type": "user_uploaded_document",
                    "source_file_name": Path(relative).name,
                    "source_relative_path": relative,
                    "content_format": path.suffix.lower().lstrip("."),
                    "extractor": parser,
                    "license": "pending_contributor_confirmation",
                    "rights_basis": "user_supplied_ownership_not_asserted",
                    "rights_note": "Upload authorizes processing in this project, but does not by itself establish that every embedded question or excerpt is user-authored or reusable.",
                    "language": guess_language(text),
                    "origin_type": "user_uploaded_math_or_educational_document",
                    "subject_area": "mathematics_or_education",
                    "document_role": "question_solution_derivation_mixed_or_unknown",
                    "training_stage_candidates": intended_stages,
                    "ingested_at": now_utc(),
                    "original_file_sha256": raw_hash,
                    "cleaned_text_sha256": text_hash,
                    "review_status": "quarantine_unapproved",
                    "pii_scan_status": "pending",
                    "quality_status": "pending",
                    "split": None,
                    "segmentation_status": "document_level_preserve_question_solution_context",
                    "embedded_images_present": has_images,
                    "media_extraction_status": "images_not_extracted_review_required" if has_images else "no_embedded_images_detected",
                }
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                existing_ids.add(doc_id)
                existing_hashes.add(raw_hash)
                report["imported"].append({"file": relative, "id": doc_id, "chars": len(text), "language": record["language"], "sha256": raw_hash, "embedded_images_present": has_images})
            except Exception as exc:
                report["errors"].append({"file": relative, "error": str(exc)})
    report["summary"] = {key: len(report[key]) for key in ["imported", "duplicates", "skipped", "needs_ocr", "needs_visual_review", "errors"]}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Import personal math documents into Astral-HSSM quarantine.")
    ap.add_argument("--input-dir", required=True, type=Path, help="Folder containing your own uploaded documents")
    ap.add_argument("--output", type=Path, default=Path("data/quarantine/user_contributed/math_documents.jsonl"))
    ap.add_argument("--report", type=Path, default=Path("reports/user_document_import.json"))
    ap.add_argument("--stages", default="Reasoning,SFT", help="Comma-separated candidate training stages")
    args = ap.parse_args()
    try:
        stages = [x.strip() for x in args.stages.split(",") if x.strip()]
        result = import_directory(args.input_dir, args.output, args.report, stages)
        print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
        return 1 if result["errors"] else 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
