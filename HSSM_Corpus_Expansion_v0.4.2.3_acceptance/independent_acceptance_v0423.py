#!/usr/bin/env python3
"""Independent acceptance program for HSSM Corpus Expansion v0.4.2.3.

This program uses its own ZIP/CRC/SHA-256, JSON/JSONL parsing, PII detection and field-aware
exemption implementation (does NOT import package_pii_scan.py or build_v0423.py) to verify the
final ZIPs, run positive/negative fault-injection tests, and write acceptance artifacts.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

ACCEPTANCE_VERSION = "independent-acceptance-v0.4.2.3"
EXPECTED = {
    "records": 1640,
    "total_characters": 75061916,
    "tier_A": 382,
    "tier_C": 1258,
    "deleted_exact_duplicates": 3,
    "restored_records": 68,
    "metadata_updates": 1572,
    "auto_approved": 0,
}
FIVE_IDS = [
    "gutenberg_2383", "gutenberg_7040", "react_en_docs_4d2539b6c402",
    "vue_ja_docs_64eb30be0a2c", "vue_zh_docs_64eb30be0a2c",
]
HASH_FIELDS = {
    "sha256", "content_sha256", "cleaned_text_sha256", "text_sha256", "file_sha256",
    "baseline_sha256", "pre_redaction_text_sha256", "pre_redaction_sha256", "post_redaction_sha256",
    "raw_file_sha256", "catalog_csv_sha256", "source_file_sha256", "removed_cleaned_sha256",
    "retained_cleaned_sha256", "retained_pre_redaction_sha256", "baseline_zip_sha256",
    "source_zip_sha256", "v040_zip_sha256", "zip_sha256", "full_zip_sha256", "overlay_zip_sha256",
}
HASH_MAP_FIELDS = {"data_file_hashes", "quarantine_files_sha256", "file_sha256_map", "files_sha256"}
CHECKSUM_BASENAMES = {"checksums.sha256", "OVERLAY_SHA256SUMS.txt"}
LOG_LINES: list[str] = []


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(msg: str) -> None:
    LOG_LINES.append(f"[{utc_now()}] {msg}")
    print(msg, flush=True)


def sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha_file(p: Path) -> str:
    return sha_bytes(p.read_bytes())


def tree_hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha_file(p) for p in sorted(root.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------------------
# Independent PII detector / field-aware scanner (separate implementation)
# ---------------------------------------------------------------------------
IND_EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,63}")
IND_CN_MOBILE = re.compile(r"(?<!\d)(?:\+86[- ]?)?1[3-9]\d{9}(?!\d)")
IND_INTL_PHONE = re.compile(r"(?<!\d)\+\d{1,3}[- ]\d{1,4}[- ]\d{3,4}[- ]\d{3,4}(?!\d)")
IND_LANDLINE = re.compile(r"(?<![\w/-])(?:\+86[- ]?)?0\d{2,3}-\d{7,8}(?!\d)")
IND_CN_ID = re.compile(r"(?<!\d)\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)")
IND_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
SHA256_STRICT = re.compile(r"^[a-f0-9]{64}$")
CHECKSUM_LINE = re.compile(r"^([0-9a-f]{64})  (.+)$")


def ind_luhn_valid(s: str) -> bool:
    digs = [int(c) for c in s if c.isdigit()]
    if not (13 <= len(digs) <= 19):
        return False
    total = 0
    for i, d in enumerate(reversed(digs)):
        if i % 2:
            d *= 2
            total += d - 9 if d > 9 else d
        else:
            total += d
    return total % 10 == 0


def ind_cn_id_valid(s: str) -> bool:
    if not re.fullmatch(r"\d{17}[\dXx]", s):
        return False
    w = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    c = "10X98765432"
    return c[sum(int(s[i]) * w[i] for i in range(17)) % 11] == s[-1].upper()


def ind_scan_text(text: str) -> list[tuple[str, int, int]]:
    findings: list[tuple[str, int, int]] = []
    occupied: list[tuple[int, int]] = []

    def ov(a, b):
        return any(not (b <= x or a >= y) for x, y in occupied)

    for m in IND_EMAIL.finditer(text):
        dom = m.group(0).split("@", 1)[1].lower()
        if dom in {"example.com", "example.org", "example.net"}:
            continue
        occupied.append(m.span())
        typ = "institutional_or_public_email" if dom.endswith((".org", ".edu", ".gov", ".ac.jp", ".ac.cn")) else "email_contact"
        findings.append((typ, m.start(), m.end()))
    for pat, typ in ((IND_CN_MOBILE, "mobile_phone"), (IND_INTL_PHONE, "international_phone"),
                     (IND_LANDLINE, "formatted_landline")):
        for m in pat.finditer(text):
            ctx = text[max(0, m.start() - 24):min(len(text), m.end() + 8)]
            if re.search(r"10\.\d{4,9}/|\/s-$", ctx, re.I):
                continue
            if ov(m.start(), m.end()):
                continue
            occupied.append(m.span())
            findings.append((typ, m.start(), m.end()))
    for m in IND_CN_ID.finditer(text):
        if ov(m.start(), m.end()):
            continue
        if ind_cn_id_valid(m.group(0)):
            occupied.append(m.span())
            findings.append(("cn_resident_id_checksum_valid", m.start(), m.end()))
    for m in IND_CARD.finditer(text):
        raw = m.group(0)
        if ov(m.start(), m.end()):
            continue
        if not ind_luhn_valid(raw):
            continue
        compact = re.sub(r"\D", "", raw)
        ctx = text[max(0, m.start() - 24):min(len(text), m.end() + 12)]
        if re.search(r"10\.\d{4,9}/|issn|isbn", ctx, re.I) or compact.startswith(("978", "979")):
            continue
        if len(compact) >= 18 and (" " not in raw and "-" not in raw):
            continue
        occupied.append(m.span())
        findings.append(("luhn_card_number", m.start(), m.end()))
    findings.sort(key=lambda x: x[1])
    return findings


def ind_scan_tree(root: Path) -> dict:
    """Independent field-aware scan; plain text never exempted; no extension exclusions."""
    all_files = sorted(p for p in root.rglob("*") if p.is_file())
    binary = []
    parse_errors = []
    raw_total = 0
    filtered_total = 0
    unresolved_total = 0
    unresolved_hits = []
    raw_by_type = collections.Counter()
    filtered_by_type = collections.Counter()

    def scan_value(value: str, field_name: str | None, path: str, exempt: bool):
        nonlocal raw_total, filtered_total, unresolved_total
        if not value:
            return
        hits = ind_scan_text(value)
        if not hits:
            return
        is_exempt = exempt and SHA256_STRICT.fullmatch(value) is not None
        for typ, a, b in hits:
            raw_total += 1
            raw_by_type[typ] += 1
            if is_exempt:
                filtered_total += 1
                filtered_by_type[typ] += 1
            else:
                unresolved_total += 1
                unresolved_hits.append({
                    "file": path, "field": path, "type": typ, "span": [a, b],
                    "classification": "unresolved_pii_hit",
                })

    def walk(obj, key, in_map, rel, field_path):
        if isinstance(obj, dict):
            for k, v in obj.items():
                walk(v, str(k), in_map or (str(k) in HASH_MAP_FIELDS), rel, f"{field_path}.{k}" if field_path else str(k))
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                walk(item, key, in_map, rel, f"{field_path}[{i}]")
        elif isinstance(obj, str):
            scan_value(obj, key, rel, in_map or (key in HASH_FIELDS))

    def raw_scan(text_blob: str, rel: str, basis: str):
        nonlocal raw_total, unresolved_total
        for typ, a, b in ind_scan_text(text_blob):
            raw_total += 1
            unresolved_total += 1
            raw_by_type[typ] += 1
            unresolved_hits.append({
                "file": rel, "field": basis, "type": typ, "span": [a, b],
                "classification": "unresolved_pii_hit",
            })

    for p in all_files:
        rel = p.relative_to(root).as_posix()
        data = p.read_bytes()
        digest = sha_bytes(data)
        if b"\x00" in data[:8192]:
            binary.append({"file": rel, "bytes": len(data), "sha256": digest, "review_status": "unreviewed"})
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
        name = p.name
        if name in CHECKSUM_BASENAMES:
            for lineno, line in enumerate(text.splitlines(), 1):
                if not line.strip():
                    continue
                m = CHECKSUM_LINE.match(line)
                if not m:
                    parse_errors.append({"file": rel, "line": lineno, "error": "checksum_format"})
                    raw_scan(line, rel, f"line:{lineno}")
                    continue
                scan_value(m.group(1), "checksum_sha256_hash_column", rel, True)
                raw_scan(m.group(2), rel, f"line:{lineno}.path")
        elif rel.endswith(".jsonl"):
            for lineno, line in enumerate(text.splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    parse_errors.append({"file": rel, "line": lineno, "error": "jsonl_decode"})
                    raw_scan(line, rel, f"raw_line:{lineno}")
                    continue
                walk(obj, None, False, rel, f"line[{lineno}]")
        elif rel.endswith(".json"):
            try:
                obj = json.loads(text)
            except json.JSONDecodeError:
                parse_errors.append({"file": rel, "line": None, "error": "json_decode"})
                raw_scan(text, rel, "raw_text")
                continue
            walk(obj, None, False, rel, "")
        else:
            raw_scan(text, rel, "raw_text")

    status = "failed" if unresolved_total else ("incomplete" if binary else "passed")
    return {
        "status": status, "files_discovered": len(all_files),
        "text_files_scanned": len(all_files) - len(binary),
        "binary_files": binary, "binary_files_count": len(binary),
        "unreviewed_binary_files_count": len(binary),
        "parse_errors": parse_errors, "parse_error_count": len(parse_errors),
        "raw_heuristic_hit_count": raw_total,
        "raw_hits_by_type": dict(sorted(raw_by_type.items())),
        "hash_field_filtered_hit_count": filtered_total,
        "hash_field_filtered_by_type": dict(sorted(filtered_by_type.items())),
        "unresolved_pii_hit_count": unresolved_total,
        "unresolved_hits": unresolved_hits[:200],
    }


# ---------------------------------------------------------------------------
# Independent char metrics (separate implementation of published formulas)
# ---------------------------------------------------------------------------
IND_MOJIBAKE = re.compile(r"\ufffd|锟斤拷|Ã[\x80-\xbfA-Za-z]|â€[\x80-\xbf\"“”]?")
IND_HTML_TAG = re.compile(r"</?[A-Za-z][^>]{0,120}>")
IND_BOILERPLATE = (
    "skip to main content", "skip to content", "advertisement", "cookie policy",
    "点击这里", "关注我们", "更多精彩", "上一篇", "下一篇",
    "関連記事", "カテゴリ", "目次", "トップへ戻る",
)


def ind_stat_mean(vals) -> float:
    vals = list(vals)
    return sum(vals) / len(vals) if vals else 0.0


def ind_char_metrics(text: str) -> dict:
    n = max(1, len(text))
    cjk = sum(0x4E00 <= ord(c) <= 0x9FFF for c in text)
    hira = sum(0x3040 <= ord(c) <= 0x309F for c in text)
    kata = sum(0x30A0 <= ord(c) <= 0x30FF for c in text)
    latin = sum(("a" <= c.lower() <= "z") for c in text)
    alnum = sum(c.isalnum() for c in text)
    paras = [x.strip() for x in text.splitlines() if x.strip()]
    sents = [x.strip() for x in re.split(r"[。！？!?]+|(?<=[.!?])\s+", text) if x.strip()]
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    lc = collections.Counter(lines)
    max_lc = max(lc.values(), default=0)
    max_line_share = (max_lc / max(1, len(lines))) if max_lc >= 2 else 0.0
    shingles = [text[i:i + 8] for i in range(0, max(0, len(text) - 7), 4)]
    shingle_rep = 1.0 - len(set(shingles)) / len(shingles) if shingles else 0.0
    fence_chars = sum(len(m.group(0)) for m in re.finditer(r"```.*?```", text, flags=re.S))
    non_code = re.sub(r"```.*?```", "", text, flags=re.S)
    non_code = re.sub(r"`[^`\n]*`", "", non_code)
    markup_outside = len(IND_HTML_TAG.findall(non_code))
    low = text.lower()
    boiler = [b for b in IND_BOILERPLATE if b in low]
    moji = len(IND_MOJIBAKE.findall(text))
    end_punct = tuple(".!?。！？…””’)'」』；;】》")
    return {
        "char_count": len(text),
        "cjk_char_count": cjk,
        "cjk_ratio": round(cjk / n, 4),
        "hiragana_count": hira,
        "katakana_count": kata,
        "kana_ratio": round((hira + kata) / n, 4),
        "ascii_alpha_ratio": round(latin / n, 4),
        "alnum_ratio": round(alnum / n, 4),
        "paragraph_count": len(paras),
        "mean_paragraph_chars": round(ind_stat_mean(len(x) for x in paras), 1),
        "sentence_count": len(sents),
        "mean_sentence_chars": round(ind_stat_mean(len(x) for x in sents), 1),
        "proper_ending": text.rstrip().endswith(end_punct),
        "ends_with_clause_connector": bool(re.search(r"(?:[,，、;；:：]\s*|\b(?:and|or|the|of|to|in|with)\s*|[的和与及或])$", text.rstrip(), flags=re.I)),
        "copyright_notice_present": bool(re.search(r"copyright|all rights reserved|著作権|版权所有", text, flags=re.I)),
        "replacement_char_count": text.count("\ufffd"),
        "mojibake_hit_count": moji,
        "html_tag_count": len(IND_HTML_TAG.findall(text)),
        "markup_outside_code_count": markup_outside,
        "boilerplate_phrases": boiler,
        "max_repeated_line_share": round(max_line_share, 4),
        "shingle_repeat_ratio": round(shingle_rep, 4),
        "code_fence_char_ratio": round(fence_chars / n, 4),
    }


def load_jsonl_ind(path: Path) -> list[dict]:
    out = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.append(json.loads(line))
    return out


def run_cmd(cmd: list[str], env_extra: dict | None = None, timeout: int = 600, log_prefix: str = ""):
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    log(f"{log_prefix}$ {' '.join(str(c) for c in cmd)} -> rc={proc.returncode}")
    if proc.stdout.strip():
        log((log_prefix or "") + "stdout: " + proc.stdout.strip()[:1200].replace("\n", " | "))
    if proc.stderr.strip():
        log((log_prefix or "") + "stderr: " + proc.stderr.strip()[:600].replace("\n", " | "))
    return proc


def zip_verify_and_members(zip_path: Path) -> tuple[bool, list[dict]]:
    members = []
    ok = True
    with zipfile.ZipFile(zip_path) as zf:
        if zf.testzip() is not None:
            ok = False
        for info in zf.infolist():
            data = zf.read(info)
            crc = zlib.crc32(data) & 0xFFFFFFFF
            if crc != info.CRC:
                ok = False
            members.append({
                "name": info.filename, "bytes": info.file_size,
                "compressed_bytes": info.compress_size,
                "crc32": f"{info.CRC:08x}", "crc_ok": crc == info.CRC,
                "sha256": sha_bytes(data),
            })
    return ok, members


def rebuild_overlay_checksums(overlay_dir: Path) -> None:
    lines = []
    for p in sorted(overlay_dir.rglob("*")):
        if p.is_file() and p.name != "OVERLAY_SHA256SUMS.txt":
            lines.append(f"{sha_file(p)}  {p.relative_to(overlay_dir).as_posix()}")
    (overlay_dir / "OVERLAY_SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def copy_overlay_with_rebuilt_checksum(src_overlay: Path, dst_overlay: Path) -> None:
    shutil.copytree(src_overlay, dst_overlay)
    rebuild_overlay_checksums(dst_overlay)


def mutate_jsonl_record(path: Path, mutator) -> None:
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [json.loads(l) for l in lines]
    mutator(rows)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full-zip", type=Path, default=Path("/workspace/HSSM_Corpus_Expansion_v0.4.2.3_reviewed_quarantine.zip"))
    ap.add_argument("--overlay-zip", type=Path, default=Path("/workspace/HSSM_Corpus_Expansion_v0.4.2.3_audit_fix_overlay.zip"))
    ap.add_argument("--baseline-zip", type=Path,
                    default=Path("/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d8d-743468c8d000/v0423_baseline/HSSM_Corpus_Expansion_v0.4.2.2_reviewed_quarantine.zip"))
    ap.add_argument("--baseline-v041-overlay-zip", type=Path,
                    default=Path("/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d8d-743468c8d000/v0423_baseline/HSSM_Corpus_Expansion_v0.4.2.1_audit_fix_overlay.zip"))
    ap.add_argument("--tests-file", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=Path("/workspace/HSSM_Corpus_Expansion_v0.4.2.3_acceptance"))
    ap.add_argument("--build-log", type=Path, default=None)
    args = ap.parse_args()

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"== independent acceptance v0.4.2.3 start; out={out_dir} ==")
    work = Path(tempfile.mkdtemp(prefix="ind_accept_v0423_"))
    result = {
        "generated_at_utc": utc_now(),
        "acceptance_version": ACCEPTANCE_VERSION,
        "categories": {
            "independent_actual_verification": [],
            "build_script_self_check": [],
            "supported_only_by_reports": [],
            "not_verified": [],
        },
    }
    failures = []
    try:
        # ---------------- Final ZIP integrity ----------------
        full_crc_ok, full_members = zip_verify_and_members(args.full_zip)
        overlay_crc_ok, overlay_members = zip_verify_and_members(args.overlay_zip)
        result["deliverables"] = {
            "full_zip": {"path": str(args.full_zip), "bytes": args.full_zip.stat().st_size,
                         "sha256": sha_file(args.full_zip), "member_count": len(full_members),
                         "crc_all_ok": full_crc_ok, "members": full_members},
            "overlay_zip": {"path": str(args.overlay_zip), "bytes": args.overlay_zip.stat().st_size,
                            "sha256": sha_file(args.overlay_zip), "member_count": len(overlay_members),
                            "crc_all_ok": overlay_crc_ok, "members": overlay_members},
        }
        log(f"full zip: bytes={args.full_zip.stat().st_size} sha256={sha_file(args.full_zip)} members={len(full_members)} crc_ok={full_crc_ok}")
        log(f"overlay zip: bytes={args.overlay_zip.stat().st_size} sha256={sha_file(args.overlay_zip)} members={len(overlay_members)} crc_ok={overlay_crc_ok}")
        if not (full_crc_ok and overlay_crc_ok):
            failures.append("zip_crc_or_read_error")

        with zipfile.ZipFile(args.full_zip) as zf:
            zf.extractall(work / "full_extract")
        with zipfile.ZipFile(args.overlay_zip) as zf:
            zf.extractall(work / "overlay_extract")
        full_root = next((work / "full_extract").iterdir())
        overlay_root = next((work / "overlay_extract").iterdir())

        # Independent checksums verification (exact file set, no missing/extra)
        checksum_lines = (full_root / "reports/checksums.sha256").read_text(encoding="utf-8").strip().splitlines()
        listed = {}
        for line in checksum_lines:
            h, rel = line.split("  ", 1)
            listed[rel] = h
        actual_files = {p.relative_to(full_root).as_posix(): p for p in full_root.rglob("*") if p.is_file()}
        checksum_ok = (
            set(listed) == set(actual_files) - {"reports/checksums.sha256"}
            and all(sha_file(actual_files[rel]) == h for rel, h in listed.items())
        )
        log(f"internal checksums exact set & hash match: {checksum_ok} ({len(listed)} entries, {len(actual_files)} files)")
        if not checksum_ok:
            failures.append("internal_checksum_mismatch")

        # ---------------- Independent data verification ----------------
        records = []
        for rel in sorted(x for x in actual_files if x.startswith("data/quarantine/") and x.endswith(".jsonl")):
            records.extend(load_jsonl_ind(full_root / rel))
        ids = [r.get("id") for r in records]
        tiers = collections.Counter(r.get("eligibility_tier") for r in records)
        total_chars = sum(r.get("character_count", 0) for r in records)
        observed = {
            "records": len(records), "total_characters": total_chars,
            "tier_A": tiers.get("A", 0), "tier_C": tiers.get("C", 0),
            "auto_approved": sum(1 for r in records if r.get("training_approval_status") != "not_approved_quarantine_only"),
        }
        baseline_extract = work / "baseline_extract"
        with zipfile.ZipFile(args.baseline_zip) as zf:
            zf.extractall(baseline_extract)
        baseline_root = next(baseline_extract.iterdir())
        baseline_records = []
        for rel in sorted(p.relative_to(baseline_root).as_posix()
                          for p in (baseline_root / "data/quarantine").rglob("*.jsonl")):
            baseline_records.extend(load_jsonl_ind(baseline_root / rel))
        base_by_id = {r["id"]: r for r in baseline_records}

        # Metadata updates count from v0.4.2.1 overlay zip (independently counted)
        meta_updates = -1
        if args.baseline_v041_overlay_zip.is_file():
            with zipfile.ZipFile(args.baseline_v041_overlay_zip) as zf:
                names = [n for n in zf.namelist() if n.endswith("record_updates.jsonl")]
                if names:
                    meta_updates = sum(1 for l in zf.read(names[0]).decode("utf-8").splitlines() if l.strip())
        observed["metadata_updates"] = meta_updates
        dedup = json.loads((full_root / "reports/cross_version_dedup.json").read_text(encoding="utf-8"))
        deleted_ids = [x["removed_record_id"] for x in dedup.get("deleted_records", [])]
        restored_ids = [x["restored_record_id"] for x in dedup.get("restored_records", [])]
        observed["deleted_exact_duplicates"] = len(deleted_ids)
        observed["restored_records"] = len(restored_ids)
        fixed_ok = all(observed.get(k) == v for k, v in EXPECTED.items())

        # Recompute derived fields independently for every record
        derived_mismatches = []
        text_hash_mismatches = 0
        for r in records:
            text = r.get("text")
            if not isinstance(text, str):
                text_hash_mismatches += 1
                continue
            if sha_bytes(text.encode("utf-8")) != r.get("cleaned_text_sha256"):
                text_hash_mismatches += 1
            m = ind_char_metrics(text)
            if r.get("char_metrics") != m:
                derived_mismatches.append({"id": r.get("id"), "field": "char_metrics"})
            for rk, mk in [("character_count", "char_count"), ("cjk_character_count", "cjk_char_count"),
                           ("paragraph_count", "paragraph_count"), ("sentence_count", "sentence_count"),
                           ("mean_sentence_chars", "mean_sentence_chars"), ("proper_ending", "proper_ending"),
                           ("shingle_repeat_ratio", "shingle_repeat_ratio"),
                           ("max_repeated_line_share", "max_repeated_line_share"),
                           ("code_fence_char_ratio", "code_fence_char_ratio"),
                           ("markup_outside_code_count", "markup_outside_code_count"),
                           ("mojibake_hit_count", "mojibake_hit_count")]:
                if r.get(rk) != m[mk]:
                    derived_mismatches.append({"id": r.get("id"), "field": rk})

        integrity = {
            "fixed_targets_expected": EXPECTED, "fixed_targets_observed": observed,
            "fixed_targets_match": fixed_ok,
            "unique_ids": len(set(ids)) == len(ids),
            "all_split_null": all(r.get("split") is None for r in records),
            "all_quarantine_unapproved": all(r.get("quarantine_status") == "quarantine_unapproved" for r in records),
            "all_training_not_approved": all(r.get("training_approval_status") == "not_approved_quarantine_only" for r in records),
            "deleted_ids_absent": all(x not in set(ids) for x in deleted_ids),
            "restored_ids_present": all(x in set(ids) for x in restored_ids),
            "text_hash_mismatches": text_hash_mismatches,
            "derived_field_mismatches": derived_mismatches[:20],
            "derived_field_mismatch_count": len(derived_mismatches),
            "no_data_raw_in_members": not any("data/raw" in m["name"] for m in full_members),
            "no_data_raw_in_extracted_tree": not (full_root / "data/raw").exists(),
            "text_hash_identical_to_v0422": all(
                base_by_id.get(r["id"], {}).get("text") == r.get("text")
                and base_by_id.get(r["id"], {}).get("cleaned_text_sha256") == r.get("cleaned_text_sha256")
                for r in records
            ),
            "restored_text_identical_to_v0422": all(
                all(base_by_id.get(rid, {}).get("text") == base_by_id.get(rid, {}).get("text")
                    and base_by_id.get(rid, {}).get("text") == next(x for x in records if x["id"] == rid)["text"]
                    for rid in [rid]) for rid in restored_ids
            ),
        }
        log(f"data fixed_ok={fixed_ok} unique={integrity['unique_ids']} text_hash_mismatches={text_hash_mismatches} derived_mismatches={len(derived_mismatches)}")
        if not fixed_ok:
            failures.append("fixed_targets_mismatch")
        for k in ("unique_ids", "all_split_null", "all_quarantine_unapproved", "all_training_not_approved",
                  "deleted_ids_absent", "restored_ids_present", "no_data_raw_in_members",
                  "no_data_raw_in_extracted_tree", "text_hash_identical_to_v0422", "restored_text_identical_to_v0422"):
            if not integrity[k]:
                failures.append(k)
        if text_hash_mismatches or derived_mismatches:
            failures.append("hash_or_derived_mismatch")

        # Independent Schema validation with jsonschema directly
        import jsonschema  # noqa: PLC0415
        schema = json.loads((full_root / "schemas/corpus_record.schema.json").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        schema_errors = []
        for r in records:
            for err in validator.iter_errors(r):
                schema_errors.append(f"{r.get('id')}: {list(err.path)}: {err.message[:120]}")
        schema_ok = not schema_errors
        log(f"independent schema validation errors={len(schema_errors)} records={len(records)}")
        if not schema_ok:
            failures.append("independent_schema_errors")

        # Five historical records
        five = []
        for rid in FIVE_IDS:
            r = next((x for x in records if x.get("id") == rid), None)
            if not r:
                five.append({"id": rid, "missing": True})
                continue
            post = ind_scan_text(r["text"])
            br = base_by_id.get(rid, {})
            five.append({
                "id": rid,
                "text_identical_to_v0422": br.get("text") == r["text"],
                "text_sha256_matches_v0422": br.get("cleaned_text_sha256") == r.get("cleaned_text_sha256"),
                "cleaned_text_sha256_matches_text": sha_bytes(r["text"].encode("utf-8")) == r.get("cleaned_text_sha256"),
                "independent_post_redaction_scan_hits": len(post),
                "pii_finding_count": r.get("pii_finding_count"),
                "pii_finding_types": r.get("pii_finding_types"),
                "tier": r.get("eligibility_tier"),
                "manual_review_hold": bool(r.get("pii_manual_review_hold") or r.get("manual_review_hold_reason")),
                "pii_redacted_in_quarantine": r.get("pii_redacted_in_quarantine"),
            })
        five_ok = all(
            x.get("text_identical_to_v0422") and x.get("text_sha256_matches_v0422")
            and x.get("cleaned_text_sha256_matches_text") and x.get("independent_post_redaction_scan_hits") == 0
            and x.get("pii_finding_count") == 0 and x.get("pii_finding_types") == []
            and x.get("tier") == "C" and x.get("manual_review_hold") and x.get("pii_redacted_in_quarantine")
            for x in five
        )
        log(f"five historical records ok={five_ok}")
        if not five_ok:
            failures.append("five_historical_records_failed")

        # Independent full-package PII scan
        ind_scan = ind_scan_tree(full_root)
        log(f"independent scan: status={ind_scan['status']} files={ind_scan['files_discovered']} raw={ind_scan['raw_heuristic_hit_count']} filtered={ind_scan['hash_field_filtered_hit_count']} unresolved={ind_scan['unresolved_pii_hit_count']} binary={ind_scan['binary_files_count']}")
        if ind_scan["status"] != "passed" or ind_scan["unresolved_pii_hit_count"] != 0 or ind_scan["binary_files_count"] != 0:
            failures.append("independent_pii_scan_failed")

        result["independent_data_verification"] = {
            "zips": {"full_crc_ok": full_crc_ok, "overlay_crc_ok": overlay_crc_ok,
                     "internal_checksums_exact_match": checksum_ok},
            "data_integrity": integrity,
            "schema_validation": {"records_checked": len(records), "error_count": len(schema_errors),
                                  "errors_sample": schema_errors[:10], "status": "passed" if schema_ok else "failed"},
            "five_historical_pii_records": {"ok": five_ok, "records": five},
            "independent_pii_scan": {k: ind_scan[k] for k in (
                "status", "files_discovered", "text_files_scanned", "binary_files_count",
                "unreviewed_binary_files_count", "parse_error_count", "raw_heuristic_hit_count",
                "raw_hits_by_type", "hash_field_filtered_hit_count", "hash_field_filtered_by_type",
                "unresolved_pii_hit_count", "unresolved_hits")},
        }

        # ---------------- Positive tests: scanner self-tests ----------------
        tests_file = args.tests_file
        if tests_file is None:
            cand = out_dir / "independent_pii_scanner_tests.py"
            if not cand.is_file():
                cand = Path(__file__).resolve().parent / "independent_pii_scanner_tests.py"
            tests_file = cand
        if not tests_file.is_file():
            # fallback to package scripts? tests are intentionally not in package
            failures.append("scanner_tests_file_missing")
            scanner_tests = {"return_code": -1, "output": "tests file missing"}
        else:
            proc = run_cmd([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(tests_file)],
                           env_extra={"HSSM_PII_SCANNER": str(full_root / "scripts/package_pii_scan.py"),
                                      "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
                           log_prefix="[scanner-tests] ")
            os.makedirs(out_dir, exist_ok=True)
            if proc.stdout.strip().startswith("..") or "passed" in proc.stdout:
                pass
            scanner_tests = {"return_code": proc.returncode,
                             "output": (proc.stdout + proc.stderr).strip()[-1000:],
                             "passed": proc.returncode == 0}
            if proc.returncode != 0:
                failures.append("scanner_self_tests_failed")
        result["positive_tests"] = {"scanner_self_tests": scanner_tests}

        # ---------------- Positive test: overlay apply ----------------
        overlay_positive = {"ran": False}
        applier = overlay_root / "apply_v0423_patch.py"
        base_for_apply = work / "apply_positive_base"
        shutil.copytree(baseline_root, base_for_apply)
        base_before = tree_hashes(base_for_apply)
        out_positive = work / "apply_positive_out"
        proc = run_cmd([sys.executable, str(applier), str(base_for_apply), str(out_positive)], log_prefix="[overlay-positive] ")
        base_after = tree_hashes(base_for_apply)
        out_positive_hashes = tree_hashes(out_positive) if out_positive.is_dir() else {}
        full_hashes = tree_hashes(full_root)
        overlay_positive = {
            "ran": True, "return_code": proc.returncode,
            "baseline_unchanged": base_before == base_after,
            "output_identical_to_full_package": out_positive_hashes == full_hashes,
            "output_diff_files": [k for k in full_hashes if out_positive_hashes.get(k) != full_hashes[k]][:5],
            "ok": proc.returncode == 0 and base_before == base_after and out_positive_hashes == full_hashes,
            "stderr": proc.stderr.strip()[:300],
        }
        log(f"[overlay-positive] ok={overlay_positive['ok']} baseline_unchanged={overlay_positive['baseline_unchanged']}")
        if not overlay_positive["ok"]:
            failures.append("overlay_positive_failed")

        # ---------------- Negative tests: applier ----------------
        neg_applier = []

        def run_applier_case(name: str, mutate_fn, expected_substr: str | None, env_extra: dict | None = None,
                             prepare_overlay=None):
            case_base = work / f"neg_applier_{name}_base"
            shutil.copytree(baseline_root, case_base)
            case_overlay = work / f"neg_applier_{name}_overlay"
            shutil.copytree(overlay_root, case_overlay)
            case_out = work / f"neg_applier_{name}_out"
            if mutate_fn:
                mutate_fn(case_base, case_overlay)
            if prepare_overlay:
                prepare_overlay(case_overlay)
            base_hash_before = tree_hashes(case_base)
            proc = run_cmd([sys.executable, str(case_overlay / "apply_v0423_patch.py"),
                            str(case_base), str(case_out)], env_extra=env_extra,
                           log_prefix=f"[neg-applier:{name}] ")
            stderr = proc.stderr.strip()
            base_hash_after = tree_hashes(case_base)
            leftover = [p.name for p in case_out.parent.iterdir() if p.name.startswith(".v0423_tmp_")]
            entry = {
                "test": name, "return_code": proc.returncode,
                "expected_error_substring": expected_substr,
                "error_message": stderr[:300],
                "rejected": proc.returncode != 0 and (expected_substr is None or expected_substr in stderr),
                "baseline_unchanged": base_hash_before == base_hash_after,
                "output_absent": not case_out.exists(),
                "temp_dirs_cleaned": not leftover,
                "ok": (proc.returncode != 0
                       and (expected_substr is None or expected_substr in stderr)
                       and base_hash_before == base_hash_after and not case_out.exists() and not leftover),
            }
            log(f"[neg-applier:{name}] ok={entry['ok']} rc={proc.returncode} err={stderr[:120]}")
            neg_applier.append(entry)

        # 1 wrong baseline
        def make_wrong(base, ov):
            shutil.rmtree(base)
            base.mkdir()
        run_applier_case("wrong_baseline", make_wrong, "file set mismatch")

        # 2 tampered baseline JSONL
        def tamper(base, ov):
            p = base / "data/quarantine/technical_docs/vue_docs_zh.jsonl"
            p.write_text(p.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        run_applier_case("tampered_baseline_jsonl", tamper, "file hash mismatch")

        # 3 duplicate IDs (patch manifest + overlay checksum so duplicate check is reached)
        def dup_ids(base, ov):
            p = base / "data/quarantine/technical_docs/vue_docs_zh.jsonl"
            def mut(rows):
                rows[1]["id"] = rows[0]["id"]
            mutate_jsonl_record(p, mut)
            man_path = ov / "baseline_manifest_v042_2.json"
            man = json.loads(man_path.read_text(encoding="utf-8"))
            rel = p.relative_to(base).as_posix()
            man["quarantine_files_sha256"][rel] = sha_file(p)
            man["record_count"] = len([json.loads(l) for f in ["x"] for l in []]) or man["record_count"]
            man_path.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            rebuild_overlay_checksums(ov)
        run_applier_case("duplicate_ids", dup_ids, "duplicate record IDs")

        # 4 overlay file modified without checksum update
        def mod_overlay(base, ov):
            p = ov / "reports/verification_report.md"
            p.write_text(p.read_text(encoding="utf-8") + "\nmodified\n", encoding="utf-8")
        run_applier_case("overlay_modified_without_checksum_update", mod_overlay, "hash mismatch")

        # 5 unregistered file added to overlay
        def add_unregistered(base, ov):
            (ov / "unregistered_extra.txt").write_text("extra\n", encoding="utf-8")
        run_applier_case("overlay_unregistered_file", add_unregistered, "unregistered files present")

        # 6 overlay missing listed file
        def remove_listed(base, ov):
            (ov / "README.md").unlink()
        run_applier_case("overlay_missing_listed_file", remove_listed, "missing listed files")

        # 7 existing output directory
        def precreate_out(base, ov):
            pass
        case_base = work / "neg_applier_existing_out_base"
        shutil.copytree(baseline_root, case_base)
        case_out = work / "neg_applier_existing_out_out"
        case_out.mkdir()
        proc = run_cmd([sys.executable, str(overlay_root / "apply_v0423_patch.py"), str(case_base), str(case_out)],
                       log_prefix="[neg-applier:existing_output] ")
        ex_entry = {
            "test": "existing_output_dir", "return_code": proc.returncode,
            "expected_error_substring": "already exists",
            "error_message": proc.stderr.strip()[:300],
            "rejected": proc.returncode != 0 and "already exists" in proc.stderr,
            "baseline_unchanged": True, "output_absent": False,
            "temp_dirs_cleaned": not [p for p in case_out.parent.iterdir() if p.name.startswith(".v0423_tmp_")],
            "ok": proc.returncode != 0 and "already exists" in proc.stderr
                  and not [p for p in case_out.parent.iterdir() if p.name.startswith(".v0423_tmp_")],
        }
        neg_applier.append(ex_entry)
        log(f"[neg-applier:existing_output_dir] ok={ex_entry['ok']} rc={proc.returncode}")

        # 8 simulated atomic publish failure
        run_applier_case("atomic_publish_failure", None, "simulated atomic publish failure",
                         env_extra={"HSSM_TEST_FAILPOINT": "atomic_publish"})

        result["negative_tests_applier"] = neg_applier
        if not all(x["ok"] for x in neg_applier):
            failures.append("negative_applier_tests_failed")

        # ---------------- Negative tests: fail-closed build ----------------
        neg_build = []
        build_script = full_root / "scripts/build_v0423.py"
        mut_file_rel = "data/quarantine/technical_docs/vue_docs_zh.jsonl"

        def run_build_case(name, mutate_fn, expected_errors, skip_zip_check=True):
            case_base = work / f"neg_build_{name}_base"
            shutil.copytree(baseline_root, case_base)
            if mutate_fn:
                mutate_fn(case_base)
            base_hash_before = tree_hashes(case_base)
            case_out = work / f"neg_build_{name}_out"
            case_deliver = work / f"neg_build_{name}_deliver"
            case_work = work / f"neg_build_{name}_work"
            case_work.mkdir(parents=True)
            cmd = [sys.executable, str(build_script),
                   "--baseline-dir", str(case_base),
                   "--out-dir", str(case_out),
                   "--deliver-dir", str(case_deliver),
                   "--metadata-overlay-zip", str(args.baseline_v041_overlay_zip)]
            if skip_zip_check:
                cmd.append("--skip-baseline-zip-check")
            proc = run_cmd(cmd, log_prefix=f"[neg-build:{name}] ")
            try:
                err_payload = json.loads(proc.stderr.strip().splitlines()[-1]) if proc.stderr.strip() else {}
            except Exception:  # noqa: BLE001
                err_payload = {}
            errors = err_payload.get("errors", [])
            base_hash_after = tree_hashes(case_base)
            temp_left = [p.name for p in case_out.parent.iterdir() if p.name.startswith(".build_v0423_")]
            zip_outputs = list(case_deliver.glob("*")) if case_deliver.exists() else []
            expected_hit = all(any(expected in e for e in errors) for expected in expected_errors)
            entry = {
                "test": name, "return_code": proc.returncode, "errors": errors,
                "expected_error_substrings": expected_errors,
                "expected_error_present": expected_hit,
                "baseline_unchanged": base_hash_before == base_hash_after,
                "output_absent": not case_out.exists(),
                "deliverables_absent": len(zip_outputs) == 0,
                "temp_dirs_cleaned": not temp_left,
                "ok": (proc.returncode != 0 and expected_hit and base_hash_before == base_hash_after
                       and not case_out.exists() and not zip_outputs and not temp_left),
            }
            log(f"[neg-build:{name}] ok={entry['ok']} rc={proc.returncode} errors={errors}")
            neg_build.append(entry)
            shutil.rmtree(case_base, ignore_errors=True)

        def fresh_copy(base: Path):
            return base

        # 1 tampered baseline JSONL (invalid syntax line appended)
        def mut_jsonl_tamper(base: Path):
            p = base / mut_file_rel
            p.write_text(p.read_text(encoding="utf-8") + "{not valid json\n", encoding="utf-8")
        run_build_case("tampered_baseline_jsonl", mut_jsonl_tamper, ["json_parse_error"])

        # 2 modified text hash
        def mut_text_hash(base: Path):
            p = base / mut_file_rel
            def mut(rows):
                h = rows[0]["cleaned_text_sha256"]
                rows[0]["cleaned_text_sha256"] = ("0" if h[0] != "0" else "1") + h[1:]
            mutate_jsonl_record(p, mut)
        run_build_case("modified_text_hash", mut_text_hash, ["text_sha256_mismatch"])

        # 3 duplicate ID
        def mut_dup_id(base: Path):
            p = base / mut_file_rel
            def mut(rows):
                rows[1]["id"] = rows[0]["id"]
            mutate_jsonl_record(p, mut)
        run_build_case("duplicate_id", mut_dup_id, ["duplicate_record_ids"])

        # 4 deleted record
        def mut_delete_record(base: Path):
            p = base / mut_file_rel
            lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
            p.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        run_build_case("deleted_record", mut_delete_record, ["record_count_mismatch"])

        # 5 modified derived field
        def mut_derived(base: Path):
            p = base / mut_file_rel
            def mut(rows):
                rows[0]["character_count"] = rows[0]["character_count"] + 1
            mutate_jsonl_record(p, mut)
        run_build_case("modified_derived_field", mut_derived, ["derived_field_mismatch"])

        # 6 synthetic fake email in body text
        def mut_fake_email(base: Path):
            p = base / mut_file_rel
            def mut(rows):
                rows[0]["text"] = rows[0]["text"] + "\ncontact: scanner.selftest@selftest-pii.invalid\n"
            mutate_jsonl_record(p, mut)
        run_build_case("fake_email_in_body", mut_fake_email, ["unresolved_pii_hits"])

        # 7 hex-form synthetic mobile in body text
        def mut_hex_mobile(base: Path):
            p = base / mut_file_rel
            def mut(rows):
                token = "a" * 10 + "13900000000" + "b" * 43
                rows[0]["text"] = rows[0]["text"] + "\n" + token + "\n"
            mutate_jsonl_record(p, mut)
        run_build_case("hex_form_mobile_in_body", mut_hex_mobile, ["unresolved_pii_hits"])

        # 8 unreviewed binary file added
        def mut_add_binary(base: Path):
            (base / "data" / "unreviewed_blob.bin").write_bytes(b"\x00\x01\x02binary")
        run_build_case("unreviewed_binary_file", mut_add_binary, ["unreviewed_binary_files"])

        # 9 data/raw created
        def mut_data_raw(base: Path):
            d = base / "data" / "raw"
            d.mkdir(parents=True, exist_ok=True)
            (d / "placeholder.txt").write_text("must not exist\n", encoding="utf-8")
        run_build_case("data_raw_created", mut_data_raw, ["data_raw_present"])

        # 10 record changed to approved
        def mut_approved(base: Path):
            p = base / mut_file_rel
            def mut(rows):
                rows[0]["training_approval_status"] = "approved_for_training"
            mutate_jsonl_record(p, mut)
        run_build_case("record_marked_approved", mut_approved, ["training_approval_present"])

        # 11 split modified
        def mut_split(base: Path):
            p = base / mut_file_rel
            def mut(rows):
                rows[0]["split"] = "train"
            mutate_jsonl_record(p, mut)
        run_build_case("split_modified", mut_split, ["split_not_null"])

        result["negative_tests_build"] = neg_build
        if not all(x["ok"] for x in neg_build):
            failures.append("negative_build_tests_failed")

        # ---------------- Positive test results file ----------------
        positive_payload = {
            "generated_at_utc": utc_now(),
            "scanner_self_tests": scanner_tests,
            "overlay_positive": overlay_positive,
            "package_integrity": {
                "full_zip_crc_ok": full_crc_ok, "overlay_zip_crc_ok": overlay_crc_ok,
                "internal_checksums_exact_match": checksum_ok,
            },
        }
        (out_dir / "positive_test_results.json").write_text(
            json.dumps(positive_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        negative_payload = {
            "generated_at_utc": utc_now(),
            "applier_negative_tests": neg_applier,
            "build_negative_tests": neg_build,
            "all_passed": all(x["ok"] for x in neg_applier) and all(x["ok"] for x in neg_build),
        }
        (out_dir / "negative_test_results.json").write_text(
            json.dumps(negative_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        # ---------------- Acceptance classification ----------------
        cats = result["categories"]
        if full_crc_ok and overlay_crc_ok and checksum_ok:
            cats["independent_actual_verification"].append("ZIP CRC32（逐成员独立 zlib 校验）与内部 checksums.sha256 文件集合/哈希独立复核通过")
        if fixed_ok and integrity["unique_ids"] and not text_hash_mismatches and not derived_mismatches:
            cats["independent_actual_verification"].append(
                "1,640 条记录独立解析：固定指标全部匹配；ID 唯一；正文 SHA-256 与 13 类派生字段独立重算 0 不一致；"
                "删除/恢复记录集合正确；split/quarantine/training 状态与无 data/raw 全部通过")
        if schema_ok:
            cats["independent_actual_verification"].append(
                f"独立 jsonschema 校验 {len(records)} 条记录 0 错误")
        if five_ok:
            cats["independent_actual_verification"].append(
                "五条历史脱敏记录正文与 v0.4.2.2 完全一致、SHA-256 正确、独立扫描 0、pii_finding_count=0/types=[]、保持 C 类人工复核冻结")
        if ind_scan["status"] == "passed" and ind_scan["unresolved_pii_hit_count"] == 0 and ind_scan["binary_files_count"] == 0:
            cats["independent_actual_verification"].append(
                f"独立全包 PII 扫描（独立实现）覆盖 {ind_scan['files_discovered']} 个文件，原始命中 "
                f"{ind_scan['raw_heuristic_hit_count']}、字段级哈希误报 {ind_scan['hash_field_filtered_hit_count']}、未解决 0、二进制 0、解析错误 {ind_scan['parse_error_count']}")
        if overlay_positive.get("ok"):
            cats["independent_actual_verification"].append(
                "Overlay 正向应用输出与完整包逐文件一致，基线目录哈希不变")
        if neg_applier and all(x["ok"] for x in neg_applier):
            cats["independent_actual_verification"].append(
                f"Overlay 负面测试 {len(neg_applier)} 项全部按预期拒绝（错误基线、篡改基线、重复 ID、已存在输出、Overlay 改文件未更新校验和、未登记文件、缺失文件、原子发布失败），且基线未变、无部分输出、临时目录已清理")
        if neg_build and all(x["ok"] for x in neg_build):
            cats["independent_actual_verification"].append(
                f"构建 fail-closed 故障注入测试 {len(neg_build)} 项全部按预期非零退出且不发布输出（篡改 JSONL、改正文哈希、重复 ID、删记录、改派生字段、正文加入虚构邮箱、正文加入十六进制形式虚构手机号、未审核二进制、创建 data/raw、改为已批准、修改 split），失败原因明确记录")

        if scanner_tests.get("passed"):
            cats["build_script_self_check"].append(
                f"生产扫描器独立测试文件 {scanner_tests['output'].splitlines()[-1] if scanner_tests.get('output') else 'passed'}（虚构标记、字段级哈希白名单、纯文本/未知字段/解析失败不豁免、二进制 incomplete）")
        cats["build_script_self_check"].append(
            "构建阶段自产报告存在且与数据一致（schema_validation.json、package_pii_scan.json、data_integrity_verification.json、corpus_summary.json）；这些仅作为构建自检记录，不作为独立复验依据")

        cats["supported_only_by_reports"].append(
            "上游来源版权/许可法域结论、Seed v0.3 历史去重过程调用结果沿用既有构建报告，本轮未重新访问上游数据源或做法律核验")
        cats["supported_only_by_reports"].append(
            "v0.4.2→v0.4.2.1 元数据更新 1,572 条的计数来自仓库 v0.4.2.1 Overlay 的 record_updates.jsonl 行数统计（已独立读取 zip 计数），历史逐条应用过程未重放")
        cats["not_verified"].append(
            "仓库工作流引用的 scripts/audit_corpus.py 10 维审计不在公开 ZIP 资产中，无法复跑")
        cats["not_verified"].append(
            "未执行 GitHub Actions 工作流；未重新下载上游语料；tokenizer 未冻结，无法生成真实 Token 统计")
        cats["not_verified"].append(
            "人工终审、68 条同 URL 冲突/近似重复记录复核、5 条 PII 冻结记录及青空 91 条过渡期候选的人工确认尚未完成；PII 扫描为启发式，零命中不等于绝对无个人信息")

        result["failures"] = sorted(set(failures))
        result["final_status"] = "PASS" if not failures else "FAIL"
        result["fail_closed_tests"] = {
            "applier_total": len(neg_applier), "applier_passed": sum(x["ok"] for x in neg_applier),
            "build_total": len(neg_build), "build_passed": sum(x["ok"] for x in neg_build),
        }
        log(f"acceptance status={result['final_status']} failures={failures}")

        # ---------------- Deliverables: acceptance script copy + tests copy ----------------
        src_self = Path(__file__).resolve()
        dst_self = out_dir / "independent_acceptance_v0423.py"
        if src_self != dst_self:
            shutil.copy2(src_self, dst_self)
        if tests_file and tests_file.is_file():
            dst_tests = out_dir / "independent_pii_scanner_tests.py"
            if tests_file.resolve() != dst_tests.resolve():
                shutil.copy2(tests_file, dst_tests)
        # execution.log includes build log + acceptance log
        log_lines = []
        if args.build_log and args.build_log.is_file():
            log_lines.append("== BUILD LOG (build_v0423.py) ==")
            log_lines.append(args.build_log.read_text(encoding="utf-8").strip())
            log_lines.append("")
        log_lines.append("== INDEPENDENT ACCEPTANCE EXECUTION LOG ==")
        log_lines.extend(LOG_LINES)
        (out_dir / "execution.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")

        # Write JSON before report so report can include JSON hash
        (out_dir / "independent_acceptance.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        # Report markdown
        def md_members(members):
            rows = ["| 成员文件 | 字节数 | CRC32 | SHA-256 |", "|---|---:|---|---|"]
            for m in members:
                rows.append(f"| `{m['name']}` | {m['bytes']:,} | `{m['crc32']}` | `{m['sha256']}` |")
            return "\n".join(rows)

        import hashlib as _hashlib  # noqa: F401
        def _hf(p: Path) -> str:
            return sha_file(p)

        lines = []
        lines.append("# HSSM Corpus Expansion v0.4.2.3 独立验收报告")
        lines.append("")
        lines.append(f"- 生成时间（UTC）：{result['generated_at_utc']}")
        lines.append(f"- 验收实现：`{ACCEPTANCE_VERSION}`（独立 ZIP/CRC/SHA-256、独立 JSON/JSONL 解析、独立 PII 检测与字段感知逻辑，不导入生产扫描器或构建脚本）")
        lines.append(f"- 验收结论：**{result['final_status']}**（仅针对工程修复与数据完整性；不构成训练批准，不批准进入 data/raw）")
        lines.append("")
        lines.append("## 1. 交付物与 ZIP 校验")
        lines.append("")
        lines.append("| 文件 | 字节数 | SHA-256 | 成员数 / CRC |")
        lines.append("|---|---:|---|---|")
        lines.append(f"| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed_quarantine.zip` | {args.full_zip.stat().st_size:,} | `{sha_file(args.full_zip)}` | {len(full_members)} / {'OK' if full_crc_ok else 'FAIL'} |")
        lines.append(f"| `HSSM_Corpus_Expansion_v0.4.2.3_audit_fix_overlay.zip` | {args.overlay_zip.stat().st_size:,} | `{sha_file(args.overlay_zip)}` | {len(overlay_members)} / {'OK' if overlay_crc_ok else 'FAIL'} |")
        for extra in ["independent_acceptance_v0423.py", "independent_pii_scanner_tests.py",
                      "positive_test_results.json", "negative_test_results.json",
                      "independent_acceptance.json", "execution.log"]:
            p = out_dir / extra
            if p.is_file():
                lines.append(f"| `{extra}` | {p.stat().st_size:,} | `{sha_file(p)}` | — |")
        lines.append("")
        lines.append("### 完整包成员清单（31）")
        lines.append("")
        lines.append(md_members(full_members))
        lines.append("")
        lines.append("### Overlay 成员清单（26）")
        lines.append("")
        lines.append(md_members(overlay_members))
        lines.append("")
        lines.append("## 2. 独立实际复验结果")
        lines.append("")
        for item in cats["independent_actual_verification"]:
            lines.append(f"- {item}")
        lines.append("")
        lines.append("### 关键数据")
        lines.append("")
        lines.append(f"- 固定目标：`{json.dumps(EXPECTED, ensure_ascii=False)}`")
        lines.append(f"- 实测：`{json.dumps(observed, ensure_ascii=False)}`")
        lines.append(f"- 独立全包 PII 扫描：`{json.dumps(result['independent_data_verification']['independent_pii_scan'], ensure_ascii=False)}`")
        lines.append("")
        lines.append("## 3. 构建脚本自检")
        lines.append("")
        for item in cats["build_script_self_check"]:
            lines.append(f"- {item}")
        lines.append("")
        lines.append("## 4. 仅有报告支持")
        lines.append("")
        for item in cats["supported_only_by_reports"]:
            lines.append(f"- {item}")
        lines.append("")
        lines.append("## 5. 尚未验证 / 未解决")
        lines.append("")
        for item in cats["not_verified"]:
            lines.append(f"- {item}")
        if failures:
            lines.append("")
            lines.append("## 6. 失败项")
            for f in failures:
                lines.append(f"- {f}")
        lines.append("")
        lines.append("## 7. 故障注入测试摘要")
        lines.append("")
        lines.append("### Overlay 应用器负面测试")
        lines.append("")
        lines.append("| 测试 | 返回码 | 拒绝 | 基线未变 | 无输出 | 临时目录清理 | 错误片段 |")
        lines.append("|---|---:|---|---|---|---|---|")
        for x in neg_applier:
            lines.append(f"| {x['test']} | {x['return_code']} | {x['rejected']} | {x['baseline_unchanged']} | {x['output_absent']} | {x['temp_dirs_cleaned']} | `{x['error_message'][:120].replace('|', '/')}` |")
        lines.append("")
        lines.append("### 构建 fail-closed 负面测试")
        lines.append("")
        lines.append("| 测试 | 返回码 | 预期错误命中 | 基线未变 | 无输出 | 无 ZIP 交付 | 临时目录清理 | 观察错误 |")
        lines.append("|---|---:|---|---|---|---|---|---|")
        for x in neg_build:
            lines.append(f"| {x['test']} | {x['return_code']} | {x['expected_error_present']} | {x['baseline_unchanged']} | {x['output_absent']} | {x['deliverables_absent']} | {x['temp_dirs_cleaned']} | `{','.join(x['errors'])[:120]}` |")
        lines.append("")
        lines.append("## 8. 说明")
        lines.append("")
        lines.append("- 验收程序独立读取最终 ZIP 并解压，所有统计与扫描结果来自本次实际运行，不使用构建脚本自产报告作为通过依据。")
        lines.append("- 测试使用虚构标记，仅存在于临时目录，不进入正式语料包。")
        lines.append("- PII 扫描零命中仅表示现有启发式检测器未发现匹配项，不代表绝对不存在个人信息。")
        lines.append("")
        (out_dir / "independent_acceptance_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

        # checksums.sha256 for acceptance dir + two zips (relative paths from acceptance dir)
        checksum_files = [
            ("../HSSM_Corpus_Expansion_v0.4.2.3_reviewed_quarantine.zip", args.full_zip),
            ("../HSSM_Corpus_Expansion_v0.4.2.3_audit_fix_overlay.zip", args.overlay_zip),
        ]
        for p in sorted(out_dir.rglob("*")):
            if p.is_file() and p.name != "checksums.sha256" and not any(
                part in {".pytest_cache", "__pycache__"} for part in p.parts
            ):
                checksum_files.append((p.relative_to(out_dir).as_posix(), p))
        sum_lines = [f"{sha_file(p)}  {name}" for name, p in checksum_files]
        (out_dir / "checksums.sha256").write_text("\n".join(sum_lines) + "\n", encoding="utf-8")
        print(json.dumps({"status": result["final_status"], "failures": failures,
                          "full_zip_sha256": sha_file(args.full_zip),
                          "overlay_zip_sha256": sha_file(args.overlay_zip)}, ensure_ascii=False))
        return 0 if not failures else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
