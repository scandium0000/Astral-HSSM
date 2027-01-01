#!/usr/bin/env python3
"""Validate quarantine JSONL against schema, hash, split and provenance rules."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import jsonschema

from corpus_core import is_http_url, sha256_text, utc_now, write_json

ROOT = Path(__file__).resolve().parents[1]


def collect_files(inputs: list[Path]) -> list[Path]:
    out = set()
    for p in inputs:
        if p.is_dir():
            out.update(x.resolve() for x in p.rglob("*.jsonl") if x.is_file())
        elif p.is_file() and p.suffix == ".jsonl":
            out.add(p.resolve())
    return sorted(out)


def validate_files(inputs: list[Path], schema_path: Path | None = None) -> dict:
    schema_path = schema_path or (ROOT / "schemas/corpus_record.schema.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    file_results = []
    total, errors_n, warning_n = 0, 0, 0
    for path in collect_files(inputs):
        parts = path.parts
        errors, warnings = [], []
        if any(parts[i] == "data" and parts[i + 1] == "raw" for i in range(len(parts) - 1)):
            errors.append("file is inside forbidden data/raw directory")
        ids = set()
        count = 0
        with path.open(encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                if not line.strip():
                    continue
                count += 1
                try:
                    r = json.loads(line)
                except Exception as exc:
                    errors.append(f"line {lineno}: invalid JSON {exc}")
                    continue
                for err in validator.iter_errors(r):
                    errors.append(f"line {lineno}: schema {list(err.path)}: {err.message[:180]}")
                text = r.get("text")
                if isinstance(text, str) and r.get("cleaned_text_sha256") != sha256_text(text):
                    errors.append(f"line {lineno}: cleaned_text_sha256 does not match text field")
                if r.get("split") is not None:
                    errors.append(f"line {lineno}: quarantine record must have split=null")
                if r.get("source_url") is not None and not is_http_url(r.get("source_url")):
                    errors.append(f"line {lineno}: non-HTTP source_url (use null plus source_identifier)")
                if not r.get("work_group_id"):
                    warnings.append(f"line {lineno}: work_group_id missing; grouping before split is required")
                rid = r.get("id")
                if rid in ids:
                    errors.append(f"line {lineno}: duplicate id {rid}")
                ids.add(rid)
                if r.get("license") == "AUTHOR_CLAIMED_AUTHORIZED" and r.get("origin_type") != "human_authored_ai_assisted_edit":
                    errors.append(f"line {lineno}: author license requires explicit origin_type")
        total += count; errors_n += len(errors); warning_n += len(warnings)
        file_results.append({"file": str(path), "records": count, "error_count": len(errors), "warning_count": len(warnings),
                             "errors": errors[:100], "warnings_sample": warnings[:10]})
    report = {"generated_at_utc": utc_now(), "records_checked": total, "error_count": errors_n, "warning_count": warning_n,
              "status": "passed" if errors_n == 0 else "failed", "files": file_results,
              "note": "Passing structural validation never grants training approval."}
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, action="append", required=True)
    ap.add_argument("--output", type=Path, default=ROOT / "reports/schema_validation.json")
    args = ap.parse_args()
    report = validate_files(args.input)
    write_json(args.output, report)
    print(json.dumps({"status": report["status"], "records": report["records_checked"], "errors": report["error_count"], "warnings": report["warning_count"]}, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
