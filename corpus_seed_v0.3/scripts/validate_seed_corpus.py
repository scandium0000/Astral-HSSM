#!/usr/bin/env python3
"""Validate the 130-chapter author-claimed quarantine seed."""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "data/quarantine/author_claimed_authorized/author_novel_chapters.jsonl"
REPORT = ROOT / "reports/seed_validation.json"


def validate() -> dict:
    errors, records = [], []
    if not CANDIDATE.is_file():
        errors.append(f"missing candidate file: {CANDIDATE}")
    else:
        for line_no, line in enumerate(CANDIDATE.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except Exception as exc:
                errors.append(f"line {line_no}: invalid JSON: {exc}")
                continue
            for key in ("text", "source", "license", "language", "work_group_id", "cleaned_text_sha256"):
                if not r.get(key):
                    errors.append(f"line {line_no}: missing {key}")
            digest = hashlib.sha256(r.get("text", "").encode("utf-8")).hexdigest()
            if digest != r.get("cleaned_text_sha256"):
                errors.append(f"line {line_no}: SHA-256 mismatch")
            if r.get("license") != "AUTHOR_CLAIMED_AUTHORIZED":
                errors.append(f"line {line_no}: unexpected license classification")
            if r.get("origin_type") != "human_authored_ai_assisted_edit":
                errors.append(f"line {line_no}: unexpected origin_type")
            if r.get("split") is not None:
                errors.append(f"line {line_no}: split must remain unset")
            if len(r.get("text", "")) < 100:
                errors.append(f"line {line_no}: suspiciously short chapter")
            records.append(r)
    chapter_nums = [r.get("chapter_number") for r in records]
    if len(records) != 130:
        errors.append(f"expected 130 chapter records, got {len(records)}")
    if len(set(chapter_nums)) != len(chapter_nums):
        errors.append("duplicate chapter_number found")
    if len({r.get("work_group_id") for r in records}) != 1 and records:
        errors.append("chapters must share exactly one work_group_id")
    summary = {
        "status": "passed" if not errors else "failed",
        "candidate_records": len(records), "total_characters": sum(len(r.get("text", "")) for r in records),
        "cjk_characters": sum(sum(0x4E00 <= ord(c) <= 0x9FFF for c in r.get("text", "")) for r in records),
        "all_records_in_quarantine": str(CANDIDATE.resolve()).find("/quarantine/") >= 0,
        "all_same_work_group": len({r.get("work_group_id") for r in records}) == 1 if records else False,
        "rights_status": "author_claimed_authorized_self_attested_not_independently_verified",
        "origin_type": "human_authored_ai_assisted_edit", "errors": errors,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = validate()
    print(json.dumps(s, ensure_ascii=False))
    sys.exit(0 if s["status"] == "passed" else 1)
