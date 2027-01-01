#!/usr/bin/env python3
"""Independent self-tests for HSSM v0.4.2.3 field-aware package PII scanner.

All PII markers are synthetic fixtures created only under pytest temporary directories.
No real personal information is used. No test fixture is written into a formal package.

Run:
    HSSM_PII_SCANNER=/path/to/extracted/package/scripts/package_pii_scan.py \
        python3 -m pytest -q independent_pii_scanner_tests.py
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

FAKE_EMAIL = "scanner.selftest@selftest-pii.invalid"
FAKE_LANDLINE = "010-55501234"
FAKE_MOBILE = "13900000000"
FAKE_CARD = "4111 1111 1111 1111"


def _find_scanner() -> Path:
    env = os.environ.get("HSSM_PII_SCANNER")
    candidates = []
    if env:
        candidates.append(Path(env))
    here = Path(__file__).resolve().parent
    candidates.extend([
        here / "package_pii_scan.py",
        here / "scripts" / "package_pii_scan.py",
        here / "HSSM_Corpus_Expansion_v0.4.2.3_reviewed" / "scripts" / "package_pii_scan.py",
    ])
    for c in candidates:
        if c.is_file():
            return c
    raise RuntimeError("package_pii_scan.py not found; set HSSM_PII_SCANNER")


def _load_scanner():
    path = _find_scanner()
    spec = importlib.util.spec_from_file_location("package_pii_scan_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_cn_id() -> str:
    base = "11010519900307001"
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check = "10X98765432"
    idx = sum(int(base[i]) * weights[i] for i in range(17)) % 11
    return base + check[idx]


def _hex_token_with_mobile() -> str:
    # 64-char hex-compatible token containing an 11-digit synthetic mobile pattern.
    token = "a" * 10 + FAKE_MOBILE + "b" * 43
    assert len(token) == 64
    return token


def test_01_fictional_email_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "note.txt").write_text(f"contact {FAKE_EMAIL}\n", encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert "email_contact" in rep["unresolved_by_type"]
    assert FAKE_EMAIL not in json.dumps(rep, ensure_ascii=False)


def test_02_fictional_landline_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "note.txt").write_text(f"tel {FAKE_LANDLINE}\n", encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert "formatted_landline" in rep["unresolved_by_type"]


def test_03_fictional_cn_mobile_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "note.txt").write_text(f"mobile {FAKE_MOBILE}\n", encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert "mobile_phone" in rep["unresolved_by_type"]


def test_04_fictional_valid_card_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "note.txt").write_text(f"card {FAKE_CARD}\n", encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert "luhn_card_number" in rep["unresolved_by_type"]


def test_05_fictional_cn_resident_id_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "note.txt").write_text(f"id {_fake_cn_id()}\n", encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert "cn_resident_id_checksum_valid" in rep["unresolved_by_type"]


def test_06_python_script_with_fictional_email_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "fake_builder.py").write_text(f'CONTACT = "{FAKE_EMAIL}"\n', encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    files = {h["file"] for h in rep["unresolved_hits"]}
    assert "scripts/fake_builder.py" in files


def test_07_json_ordinary_field_mobile_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "note.json").write_text(json.dumps({"note": f"call {FAKE_MOBILE}"}), encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert any(h.get("field") == "note" and h["type"] == "mobile_phone"
               for h in rep["unresolved_hits"])


def test_08_plain_text_hex_looking_personal_info_detected(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "notes.md").write_text(f"hex-looking: {_hex_token_with_mobile()}\n", encoding="utf-8")
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert rep["unresolved_pii_hit_count"] >= 1
    assert rep["hash_field_filtered_hit_count"] == 0


def test_09_json_body_field_hex_looking_mobile_not_exempted(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "record.jsonl").write_text(
        json.dumps({"id": "x", "text": _hex_token_with_mobile()}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert rep["unresolved_pii_hit_count"] >= 1
    assert rep["hash_field_filtered_hit_count"] == 0


def test_10_whitelisted_sha256_field_hash_filtered(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "report.json").write_text(
        json.dumps({"cleaned_text_sha256": _hex_token_with_mobile()}), encoding="utf-8"
    )
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "passed"
    assert rep["raw_heuristic_hit_count"] >= 1
    assert rep["hash_field_filtered_hit_count"] >= 1
    assert rep["unresolved_pii_hit_count"] == 0


def test_11_unknown_json_field_hash_lookalike_not_exempted(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "report.json").write_text(
        json.dumps({"unknown_hash_lookalike": _hex_token_with_mobile()}), encoding="utf-8"
    )
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert rep["hash_field_filtered_hit_count"] == 0
    assert rep["unresolved_pii_hit_count"] >= 1


def test_12_malformed_json_no_field_exemption(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "broken.json").write_text(
        '{"cleaned_text_sha256": "' + _hex_token_with_mobile() + '"', encoding="utf-8"
    )
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "failed"
    assert rep["parse_error_count"] >= 1
    assert rep["hash_field_filtered_hit_count"] == 0
    assert rep["unresolved_pii_hit_count"] >= 1


def test_13_removing_markers_rescan_passes(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "a.txt").write_text(f"{FAKE_EMAIL}\n{FAKE_MOBILE}\n", encoding="utf-8")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "m.py").write_text(f'X = "{FAKE_EMAIL}"\n', encoding="utf-8")
    (tmp_path / "data.json").write_text(json.dumps({"note": FAKE_MOBILE}), encoding="utf-8")
    first = sc.scan_package_tree(tmp_path)
    assert first["status"] == "failed"
    for p in tmp_path.rglob("*"):
        if p.is_file():
            t = p.read_text(encoding="utf-8")
            t = t.replace(FAKE_EMAIL, "[REMOVED_EMAIL]").replace(FAKE_MOBILE, "[REMOVED_NUMBER]")
            p.write_text(t, encoding="utf-8")
    second = sc.scan_package_tree(tmp_path)
    assert second["status"] == "passed"
    assert second["unresolved_pii_hit_count"] == 0


def test_14_scoped_package_name_not_flagged(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "doc.md").write_text(
        "npm package @braintree/sanitize-url and @braintree scope.\n", encoding="utf-8"
    )
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "passed"
    assert rep["raw_heuristic_hit_count"] == 0


def test_15_example_domains_follow_existing_rule(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "doc.txt").write_text(
        "example domains: user@example.com user@example.org user@example.net\n", encoding="utf-8"
    )
    rep = sc.scan_package_tree(tmp_path)
    assert rep["raw_heuristic_hit_count"] == 0
    assert rep["status"] == "passed"
    # non-example fictional domain must still be flagged
    (tmp_path / "doc2.txt").write_text(f"contact {FAKE_EMAIL}\n", encoding="utf-8")
    rep2 = sc.scan_package_tree(tmp_path)
    assert rep2["status"] == "failed"
    assert "email_contact" in rep2["unresolved_by_type"]


def test_16_binary_file_listed_and_status_incomplete_until_approved(tmp_path: Path):
    sc = _load_scanner()
    blob = b"\x00\x01\x02binary-not-scanned" + FAKE_EMAIL.encode()
    (tmp_path / "blob.bin").write_bytes(blob)
    rep = sc.scan_package_tree(tmp_path)
    assert rep["binary_files_count"] == 1
    assert rep["unreviewed_binary_files_count"] == 1
    assert rep["text_files_scanned"] == 0
    assert rep["status"] == "incomplete"
    entry = rep["binary_files"][0]
    assert entry["file"] == "blob.bin" and entry["bytes"] == len(blob) and len(entry["sha256"]) == 64
    approved = [{"file": "blob.bin", "sha256": entry["sha256"], "review_status": "approved",
                 "reason": "synthetic approved-binary test fixture"}]
    rep2 = sc.scan_package_tree(tmp_path, approved_binary_files=approved)
    assert rep2["reviewed_binary_files_count"] == 1
    assert rep2["unreviewed_binary_files_count"] == 0
    assert rep2["status"] == "passed"


def test_17_checksum_manifest_hash_column_exempt_but_malformed_line_scanned(tmp_path: Path):
    sc = _load_scanner()
    (tmp_path / "checksums.sha256").write_text(
        f"{_hex_token_with_mobile()}  data/file.jsonl\n", encoding="utf-8"
    )
    rep = sc.scan_package_tree(tmp_path)
    assert rep["status"] == "passed"
    assert rep["hash_field_filtered_hit_count"] >= 1
    (tmp_path / "checksums.sha256").write_text(
        f"not-a-checksum-line {_hex_token_with_mobile()}\n", encoding="utf-8"
    )
    rep2 = sc.scan_package_tree(tmp_path)
    assert rep2["status"] == "failed"
    assert rep2["unresolved_pii_hit_count"] >= 1
