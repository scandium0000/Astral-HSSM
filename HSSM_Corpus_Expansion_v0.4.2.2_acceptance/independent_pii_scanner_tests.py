#!/usr/bin/env python3
"""Independent self-tests for the HSSM v0.4.2.2 package PII scanner.

All PII markers used here are synthetic test fixtures created under pytest's temporary
directories. No real contact information is used, and no test fixture is written into
any formal corpus package.

Run:
    HSSM_PII_SCANNER=/path/to/package/scripts/package_pii_scan.py \
        python3 -m pytest -q independent_pii_scanner_tests.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

FAKE_EMAIL = "scanner.selftest@selftest-pii.invalid"
FAKE_PHONE = "13900000000"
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
        here / "HSSM_Corpus_Expansion_v0.4.2.2_reviewed" / "scripts" / "package_pii_scan.py",
    ])
    for c in candidates:
        if c.is_file():
            return c
    raise RuntimeError(
        "package_pii_scan.py not found. Set HSSM_PII_SCANNER to the extracted package's "
        "scripts/package_pii_scan.py path."
    )


def _load_scanner():
    path = _find_scanner()
    spec = importlib.util.spec_from_file_location("package_pii_scan_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_cn_id() -> str:
    """Construct a synthetic 18-digit CN resident-ID-shaped test string with valid checksum."""
    base = "11010519900307001"
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check = "10X98765432"
    idx = sum(int(base[i]) * weights[i] for i in range(17)) % 11
    return base + check[idx]


def test_scanner_detects_fictional_email(tmp_path: Path):
    scanner = _load_scanner()
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "note.md").write_text(f"contact: {FAKE_EMAIL}\n", encoding="utf-8")
    report = scanner.scan_package_tree(tmp_path)
    assert report["status"] == "failed"
    types = {h["type"] for h in report["unresolved_hits"]}
    assert "email_contact" in types
    # Report must not leak the matched text itself
    serialized = json.dumps(report, ensure_ascii=False)
    assert FAKE_EMAIL not in serialized


def test_scanner_detects_fictional_phone_and_other_categories(tmp_path: Path):
    scanner = _load_scanner()
    lines = [
        f"phone marker: {FAKE_PHONE}",
        f"card marker: {FAKE_CARD}",
        f"id marker: {_fake_cn_id()}",
    ]
    (tmp_path / "data.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    report = scanner.scan_package_tree(tmp_path)
    types = {h["type"] for h in report["unresolved_hits"]}
    assert "mobile_phone" in types
    assert "luhn_card_number" in types
    assert "cn_resident_id_checksum_valid" in types
    assert report["unresolved_pii_hit_count"] >= 3
    serialized = json.dumps(report, ensure_ascii=False)
    assert FAKE_PHONE not in serialized
    assert FAKE_CARD not in serialized


def test_python_script_files_are_scanned(tmp_path: Path):
    scanner = _load_scanner()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "fake_builder.py").write_text(
        f'FAKE_CONTACT = "{FAKE_EMAIL}"\n', encoding="utf-8"
    )
    report = scanner.scan_package_tree(tmp_path)
    hit_files = {h["file"] for h in report["unresolved_hits"]}
    assert "scripts/fake_builder.py" in hit_files
    assert "scripts/fake_builder.py" in report["text_files"]
    assert report["status"] == "failed"


def test_removing_fake_markers_makes_scan_pass(tmp_path: Path):
    scanner = _load_scanner()
    (tmp_path / "a.txt").write_text(
        f"email {FAKE_EMAIL}\nphone {FAKE_PHONE}\n", encoding="utf-8"
    )
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "m.py").write_text(f"X = '{FAKE_EMAIL}'\n", encoding="utf-8")
    first = scanner.scan_package_tree(tmp_path)
    assert first["status"] == "failed"
    # Remove synthetic markers
    for p in tmp_path.rglob("*"):
        if p.is_file():
            t = p.read_text(encoding="utf-8")
            t = t.replace(FAKE_EMAIL, "[FAKE_EMAIL_REMOVED]").replace(FAKE_PHONE, "[FAKE_PHONE_REMOVED]")
            p.write_text(t, encoding="utf-8")
    second = scanner.scan_package_tree(tmp_path)
    assert second["status"] == "passed"
    assert second["unresolved_pii_hit_count"] == 0


def test_scoped_package_name_not_flagged_as_email(tmp_path: Path):
    scanner = _load_scanner()
    (tmp_path / "doc.md").write_text(
        "See https://www.npmjs.com/package/@braintree/sanitize-url and @braintree.\n",
        encoding="utf-8",
    )
    report = scanner.scan_package_tree(tmp_path)
    assert report["unresolved_pii_hit_count"] == 0
    assert report["raw_heuristic_hit_count"] == 0
    assert report["status"] == "passed"


def test_hex_token_false_positive_is_recorded_and_filtered(tmp_path: Path):
    scanner = _load_scanner()
    hex_token = "a" * 10 + FAKE_PHONE + "b" * 43
    assert len(hex_token) == 64
    (tmp_path / "hash.json").write_text(json.dumps({"cleaned_text_sha256": hex_token}), encoding="utf-8")
    report = scanner.scan_package_tree(tmp_path)
    assert report["raw_heuristic_hit_count"] >= 1
    assert report["hex_token_filtered_hit_count"] >= 1
    assert report["unresolved_pii_hit_count"] == 0
    assert report["status"] == "passed"


def test_binary_files_are_listed_not_counted_as_scanned(tmp_path: Path):
    scanner = _load_scanner()
    (tmp_path / "blob.bin").write_bytes(b"\x00\x01\x02" + FAKE_EMAIL.encode())
    report = scanner.scan_package_tree(tmp_path)
    assert report["binary_files_count"] == 1
    assert report["text_files_scanned"] == 0
    assert report["binary_files"][0]["file"] == "blob.bin"
    assert "not scanned as text" in report["binary_files"][0]["rule"]
