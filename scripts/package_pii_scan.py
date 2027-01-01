#!/usr/bin/env python3
"""Field-aware full-package PII scanner for HSSM Corpus Expansion v0.4.2.3.

Rules:
- Uses corpus_core.scan_pii on every text value/file. No extension or directory exclusions.
- Hash false-positive exemption is FIELD-AWARE and fail-closed:
  * Only applies to values parsed from JSON / JSONL where the containing field name is in
    HASH_FIELD_WHITELIST (or a value inside a whitelisted hash-map field) AND the complete
    value matches ^[a-f0-9]{64}$ (SHA-256).
  * Checksum manifests are parsed line-by-line; only a valid "^[a-f0-9]{64}  path" hash column
    is exempted.
  * Plain text (including record body text, Markdown, Python scripts) NEVER receives a hash
    exemption; a 64-hex string in prose or unknown fields remains an unresolved PII hit.
  * Unparseable JSON/JSONL never receives field-level exemption; its raw text is scanned normally.
- Binary files are listed with path/bytes/sha256. Unreviewed binary files make the overall
  status "incomplete"; only explicitly approved (path + sha256 + review_status=approved) binary
  entries are accepted.
- Reports store only path, field path, detector type, span and classification; never matched text.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from corpus_core import scan_pii  # noqa: E402

SCANNER_VERSION = "hssm-package-pii-scan-0.4.2.3"

SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
SHA256_ALGO = {"algorithm": "sha256", "length": 64, "pattern": "^[a-f0-9]{64}$"}

# Explicit SHA-256 field whitelist derived from actual package JSONL/JSON/report fields.
HASH_FIELD_WHITELIST = {
    "sha256",
    "content_sha256",
    "cleaned_text_sha256",
    "text_sha256",
    "file_sha256",
    "baseline_sha256",
    "pre_redaction_text_sha256",
    "pre_redaction_sha256",
    "post_redaction_sha256",
    "raw_file_sha256",
    "catalog_csv_sha256",
    "source_file_sha256",
    "removed_cleaned_sha256",
    "retained_cleaned_sha256",
    "retained_pre_redaction_sha256",
    "baseline_zip_sha256",
    "source_zip_sha256",
    "v040_zip_sha256",
    "zip_sha256",
    "full_zip_sha256",
    "overlay_zip_sha256",
    "data_zip_sha256",
}
# Fields that are dictionaries mapping arbitrary keys -> SHA-256 hex values.
HASH_MAP_FIELD_WHITELIST = {
    "data_file_hashes",
    "quarantine_files_sha256",
    "file_sha256_map",
    "files_sha256",
}
CHECKSUM_MANIFEST_BASENAMES = {"checksums.sha256", "OVERLAY_SHA256SUMS.txt"}
CHECKSUM_LINE_RE = re.compile(r"^([0-9a-fA-F]{64})  (.+)$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _new_bucket() -> dict:
    return {
        "raw_hit_count": 0,
        "hash_field_filtered_hit_count": 0,
        "unresolved_hit_count": 0,
        "raw_by_type": collections.Counter(),
        "filtered_by_type": collections.Counter(),
        "unresolved_by_type": collections.Counter(),
        "unresolved_hits": [],
        "filtered_hits": [],
    }


def _scan_string_value(value: str, field_name: str | None, field_path: str,
                       hash_field_exempt: bool, bucket: dict, span_basis: str) -> None:
    """Scan one string value with optional field-level hash exemption."""
    if not value:
        return
    hits = scan_pii(value)
    if not hits:
        return
    exempt_value = hash_field_exempt and isinstance(value, str) and SHA256_RE.fullmatch(value) is not None
    for f in hits:
        a, b = int(f["span"][0]), int(f["span"][1])
        bucket["raw_hit_count"] += 1
        bucket["raw_by_type"][f["type"]] += 1
        if exempt_value:
            bucket["hash_field_filtered_hit_count"] += 1
            bucket["filtered_by_type"][f["type"]] += 1
            bucket["filtered_hits"].append({
                "type": f["type"], "span": [a, b], "span_basis": span_basis,
                "field": field_path, "field_name": field_name,
                "classification": "hash_field_false_positive",
                "hash_algorithm": "sha256",
                "rule": "complete value in whitelisted SHA-256 field and matches ^[a-f0-9]{64}$",
            })
        else:
            bucket["unresolved_hit_count"] += 1
            bucket["unresolved_by_type"][f["type"]] += 1
            bucket["unresolved_hits"].append({
                "type": f["type"], "span": [a, b], "span_basis": span_basis,
                "field": field_path, "field_name": field_name,
                "classification": "unresolved_pii_hit",
            })


def _walk_json_value(obj, path: tuple, parent_key: str | None, in_hash_map: bool, bucket: dict) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            child_in_map = in_hash_map or (k in HASH_MAP_FIELD_WHITELIST)
            _walk_json_value(v, path + (str(k),), str(k), child_in_map, bucket)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _walk_json_value(item, path + (str(idx),), parent_key, in_hash_map, bucket)
    elif isinstance(obj, str):
        field_path = ".".join(path)
        field_name = parent_key
        exempt = in_hash_map or (field_name in HASH_FIELD_WHITELIST)
        _scan_string_value(obj, field_name, field_path, exempt, bucket, "json_value")


def _scan_raw_text_no_exemption(text: str, bucket: dict, span_basis: str, field_label: str = "") -> None:
    for f in scan_pii(text):
        a, b = int(f["span"][0]), int(f["span"][1])
        bucket["raw_hit_count"] += 1
        bucket["raw_by_type"][f["type"]] += 1
        bucket["unresolved_hit_count"] += 1
        bucket["unresolved_by_type"][f["type"]] += 1
        bucket["unresolved_hits"].append({
            "type": f["type"], "span": [a, b], "span_basis": span_basis,
            "field": field_label or None, "field_name": None,
            "classification": "unresolved_pii_hit",
        })


def _scan_jsonl_text(text: str, bucket: dict, parse_errors: list, rel: str) -> None:
    # Split strictly on \n: JSON string values may legitimately contain Unicode
    # line-separator characters (\x0b, \x85, \u2028, ...) which str.splitlines()
    # would treat as line breaks, splitting a valid JSONL record mid-string.
    # Raw newlines inside JSON strings are always escaped, so this is safe.
    for lineno, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            parse_errors.append({"file": rel, "line": lineno, "error": "json_decode_error"})
            _scan_raw_text_no_exemption(line, bucket, f"raw_line_{lineno}", f"line:{lineno}")
            continue
        _walk_json_value(obj, (f"line[{lineno}]",), None, False, bucket)


def _scan_json_text(text: str, bucket: dict, parse_errors: list, rel: str) -> None:
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        parse_errors.append({"file": rel, "line": None, "error": "json_decode_error"})
        _scan_raw_text_no_exemption(text, bucket, "raw_text_no_field_context")
        return
    _walk_json_value(obj, (), None, False, bucket)


def _scan_checksum_manifest(text: str, bucket: dict, parse_errors: list, rel: str) -> None:
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        m = CHECKSUM_LINE_RE.match(line)
        if not m:
            parse_errors.append({"file": rel, "line": lineno, "error": "checksum_line_format_error"})
            _scan_raw_text_no_exemption(line, bucket, f"raw_line_{lineno}", f"line:{lineno}")
            continue
        hash_part, path_part = m.group(1), m.group(2)
        # Validate hash column as SHA-256 (lowercase) and scan it with field-level exemption only if valid.
        if SHA256_RE.fullmatch(hash_part):
            _scan_string_value(hash_part, "checksum_sha256_hash_column",
                               f"line[{lineno}].hash", True, bucket, "checksum_hash_column")
        else:
            parse_errors.append({"file": rel, "line": lineno, "error": "checksum_hash_not_lowercase_sha256"})
            _scan_raw_text_no_exemption(hash_part, bucket, f"raw_line_{lineno}.hash", f"line:{lineno}.hash")
        _scan_raw_text_no_exemption(path_part, bucket, f"raw_line_{lineno}.path", f"line:{lineno}.path")


def _format_for(rel: str) -> str:
    name = Path(rel).name
    if name in CHECKSUM_MANIFEST_BASENAMES:
        return "checksum_manifest"
    if rel.endswith(".jsonl"):
        return "jsonl"
    if rel.endswith(".json"):
        return "json"
    return "text"


def scan_package_tree(root: Path, approved_binary_files: list[dict] | None = None) -> dict:
    root = Path(root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(str(root))
    approved_map = {}
    for entry in (approved_binary_files or []):
        if entry.get("review_status") == "approved" and entry.get("file") and entry.get("sha256"):
            approved_map[(entry["file"], entry["sha256"])] = entry

    all_files = sorted(p for p in root.rglob("*") if p.is_file())
    text_files = []
    binary_files = []
    reviewed_binary = []
    unreviewed_binary = []
    parse_errors = []
    file_results = []
    decode_notes = []
    total = _new_bucket()

    for p in all_files:
        rel = p.relative_to(root).as_posix()
        data = p.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if b"\x00" in data[:8192]:
            entry = {
                "file": rel, "bytes": len(data), "sha256": digest,
                "rule": "binary (NUL byte in first 8192 bytes); not scanned as text",
            }
            if (rel, digest) in approved_map:
                ap = approved_map[(rel, digest)]
                entry["review_status"] = "approved"
                entry["reason"] = ap.get("reason")
                reviewed_binary.append(entry)
            else:
                entry["review_status"] = "unreviewed"
                unreviewed_binary.append(entry)
            binary_files.append(entry)
            continue

        try:
            text = data.decode("utf-8")
            decode = "utf-8"
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
            decode = "utf-8-replace"
            decode_notes.append({"file": rel, "decode": decode, "replacement_chars": text.count("\ufffd")})
        fmt = _format_for(rel)
        bucket = _new_bucket()
        parse_before = len(parse_errors)
        if fmt == "jsonl":
            _scan_jsonl_text(text, bucket, parse_errors, rel)
        elif fmt == "json":
            _scan_json_text(text, bucket, parse_errors, rel)
        elif fmt == "checksum_manifest":
            _scan_checksum_manifest(text, bucket, parse_errors, rel)
        else:
            _scan_raw_text_no_exemption(text, bucket, "raw_text")
        parse_ok = len(parse_errors) == parse_before
        text_files.append(rel)
        total["raw_hit_count"] += bucket["raw_hit_count"]
        total["hash_field_filtered_hit_count"] += bucket["hash_field_filtered_hit_count"]
        total["unresolved_hit_count"] += bucket["unresolved_hit_count"]
        total["raw_by_type"].update(bucket["raw_by_type"])
        total["filtered_by_type"].update(bucket["filtered_by_type"])
        total["unresolved_by_type"].update(bucket["unresolved_by_type"])
        for h in bucket["filtered_hits"]:
            total["filtered_hits"].append({"file": rel, **h})
        for h in bucket["unresolved_hits"]:
            total["unresolved_hits"].append({"file": rel, **h})
        file_results.append({
            "file": rel, "format": fmt, "parse_ok": parse_ok,
            "bytes": len(data), "sha256": digest, "decode": decode,
            "raw_hits": bucket["raw_hit_count"],
            "hash_field_filtered_hits": bucket["hash_field_filtered_hit_count"],
            "unresolved_hits": bucket["unresolved_hit_count"],
            "raw_by_type": dict(sorted(bucket["raw_by_type"].items())),
            "unresolved_detail": bucket["unresolved_hits"],
        })

    if total["unresolved_hit_count"] > 0:
        status = "failed"
    elif unreviewed_binary:
        status = "incomplete"
    else:
        status = "passed"

    return {
        "scanner_version": SCANNER_VERSION,
        "root_name": root.name,
        "status": status,
        "scan_policy": {
            "scope": "every regular file under package root; no extension or directory exclusions",
            "detector": "corpus_core.scan_pii (email, CN mobile, international phone, formatted landline, CN resident ID checksum, Luhn card number)",
            "hash_filter": "field-aware only: parsed JSON/JSONL value under whitelisted SHA-256 field or hash-map field and complete value matches ^[a-f0-9]{64}$; checksum manifest valid lowercase SHA-256 hash column; plain text never exempted; unparseable JSON/JSONL never field-exempted",
            "hash_field_whitelist": sorted(HASH_FIELD_WHITELIST),
            "hash_map_field_whitelist": sorted(HASH_MAP_FIELD_WHITELIST),
            "binary_rule": "NUL byte in first 8192 bytes => binary; listed with path/bytes/sha256; unreviewed binary makes status 'incomplete'",
            "report_privacy": "reports contain path/field/type/span/classification only; matched text is never stored",
        },
        "files_discovered": len(all_files),
        "text_files_scanned": len(text_files),
        "binary_files_count": len(binary_files),
        "reviewed_binary_files_count": len(reviewed_binary),
        "unreviewed_binary_files_count": len(unreviewed_binary),
        "binary_files": binary_files,
        "reviewed_binary_files": reviewed_binary,
        "unreviewed_binary_files": unreviewed_binary,
        "decode_notes": decode_notes,
        "parse_errors": parse_errors[:200],
        "parse_error_count": len(parse_errors),
        "raw_heuristic_hit_count": total["raw_hit_count"],
        "raw_hits_by_type": dict(sorted(total["raw_by_type"].items())),
        "hash_field_filtered_hit_count": total["hash_field_filtered_hit_count"],
        "hash_field_filtered_by_type": dict(sorted(total["filtered_by_type"].items())),
        "unresolved_pii_hit_count": total["unresolved_hit_count"],
        "unresolved_by_type": dict(sorted(total["unresolved_by_type"].items())),
        "unresolved_hits": total["unresolved_hits"][:200],
        "hash_field_filtered_hits_sample": total["filtered_hits"][:100],
        "text_files": text_files,
        "file_results": file_results,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--binary-allowlist", type=Path, default=None)
    args = ap.parse_args()
    approved = None
    if args.binary_allowlist and args.binary_allowlist.is_file():
        approved = json.loads(args.binary_allowlist.read_text(encoding="utf-8"))
        if isinstance(approved, dict):
            approved = approved.get("approved_binary_files", [])
    report = scan_package_tree(args.root, approved_binary_files=approved)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": report["status"], "files_discovered": report["files_discovered"],
        "text_files_scanned": report["text_files_scanned"],
        "binary_files": report["binary_files_count"],
        "unreviewed_binary_files": report["unreviewed_binary_files_count"],
        "raw_heuristic_hit_count": report["raw_heuristic_hit_count"],
        "hash_field_filtered_hit_count": report["hash_field_filtered_hit_count"],
        "unresolved_pii_hit_count": report["unresolved_pii_hit_count"],
    }, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
