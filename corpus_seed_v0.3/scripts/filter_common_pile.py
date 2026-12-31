#!/usr/bin/env python3
"""Capped, provenance-preserving Common Pile DPI pilot (quarantine only)."""
from __future__ import annotations
import argparse, json, sys
from corpus_core import normalize_text, sha256_text, ensure_not_data_raw
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = "common-pile/data_provenance_initiative_filtered"

def _strings(value):
    if value is None: return []
    if isinstance(value, (list, tuple, set)): return [str(x).strip() for x in value if str(x).strip()]
    return [str(value).strip()] if str(value).strip() else []

def canonical_license(value: str) -> str:
    s, low = value.strip(), value.strip().lower()
    if "creativecommons.org/publicdomain/zero/1.0" in low or low in {"cc0", "cc0-1.0", "cc0 1.0"}: return "CC0-1.0"
    if "creativecommons.org/licenses/by/4.0" in low or low in {"cc by 4.0", "cc-by-4.0"}: return "CC-BY-4.0"
    if "apache" in low and "2" in low: return "Apache-2.0"
    if "mit license" in low or low == "mit": return "MIT"
    if "public domain" in low: return "PUBLIC-DOMAIN-REQUIRES_JURISDICTION_REVIEW"
    return s

def first_nonempty(mapping, keys):
    if not isinstance(mapping, dict): return None
    for k in keys:
        v = mapping.get(k)
        if v not in (None, "", [], {}): return v
    return None

def extract_metadata(row):
    m = row.get("metadata") or {}
    if not isinstance(m, dict): m = {}
    raw_licenses = _strings(m.get("license"))
    if not raw_licenses and row.get("license"): raw_licenses = _strings(row.get("license"))
    return m, raw_licenses

def inspect_row(row, allowed, min_chars=300, max_chars=500000):
    text = str(row.get("text") or "").strip()
    meta, raw_licenses = extract_metadata(row)
    canonical = sorted({canonical_license(x) for x in raw_licenses})
    source_url = first_nonempty(meta, ["url", "source_url", "original_url"]) or row.get("url")
    lic_url = first_nonempty(meta, ["license_url", "licence_url"])
    dataset_id = first_nonempty(meta, ["dataset_id", "source_dataset", "collection"]) or row.get("id")
    lang = first_nonempty(meta, ["language", "languages"]) or "English"
    if isinstance(lang, list): lang = lang[0] if lang else ""
    lang = str(lang).lower()
    if lang.startswith("english") or lang == "en": lang = "en"
    reason = None
    if not text: reason = "empty_text"
    elif len(text) < min_chars: reason = "too_short"
    elif len(text) > max_chars: reason = "too_long"
    elif len(canonical) != 1: reason = "missing_or_ambiguous_document_license"
    elif canonical[0] not in allowed: reason = "license_not_allowlisted"
    elif not source_url: reason = "missing_original_source_url"
    elif canonical[0] not in {"CC0-1.0", "PUBLIC-DOMAIN-REQUIRES_JURISDICTION_REVIEW"} and not lic_url: reason = "missing_license_url"
    elif row.get("synthetic") is True or meta.get("synthetic") is True: reason = "model_generated_or_synthetic_flagged"
    if reason: return None, reason
    normalized = normalize_text(text)
    digest = sha256_text(normalized)
    return {
        "id": f"common_pile_{digest[:20]}", "text": normalized, "source": f"{DATASET}:{dataset_id}",
        "source_url": str(source_url), "license": canonical[0], "license_raw": raw_licenses,
        "license_url": str(lic_url) if lic_url else None, "source_dataset_card_url": f"https://huggingface.co/datasets/{DATASET}",
        "language": lang, "origin_type": "third_party_published_text",
        "work_group_id": f"common_pile_url_{sha256_text(str(source_url))[:20]}", "quarantine_status": "quarantine_unapproved",
        "rights_basis": "per_record_metadata_license_and_source_url",
        "rights_verification_status": "dataset_audit_metadata_passed_pending_manual_source_and_license_review",
        "dataset_id": str(dataset_id) if dataset_id else None, "cleaned_text_sha256": digest, "split": None,
    }, None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=DATASET)
    ap.add_argument("--allow-licenses", default="CC0-1.0,Apache-2.0,MIT")
    ap.add_argument("--max-documents", type=int, default=500)
    ap.add_argument("--max-scan-rows", type=int, default=100000)
    ap.add_argument("--min-characters", type=int, default=300)
    ap.add_argument("--max-characters", type=int, default=500000)
    ap.add_argument("--output", type=Path, default=ROOT / "data/quarantine/common_pile_pilot/common_pile_pilot.jsonl")
    ap.add_argument("--manifest", type=Path, default=ROOT / "reports/common_pile_pilot_manifest.json")
    args = ap.parse_args()
    ensure_not_data_raw(args.output); ensure_not_data_raw(args.manifest)
    try:
        from datasets import load_dataset
    except ImportError as e:
        raise SystemExit("Install dependencies: pip install 'datasets>=3,<5'") from e
    allowed = {canonical_license(x) for x in args.allow_licenses.split(",") if x.strip()}
    stream = load_dataset(args.dataset, split="train", streaming=True)
    args.output.parent.mkdir(parents=True, exist_ok=True); args.manifest.parent.mkdir(parents=True, exist_ok=True)
    seen, rejects, emitted = set(), Counter(), 0
    scanned = 0
    with args.output.open("w", encoding="utf-8") as out:
        for row in stream:
            scanned += 1
            rec, reason = inspect_row(row, allowed, args.min_characters, args.max_characters)
            if reason: rejects[reason] += 1
            elif rec["cleaned_text_sha256"] in seen: rejects["exact_duplicate"] += 1
            else:
                seen.add(rec["cleaned_text_sha256"])
                out.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
                emitted += 1
                if emitted >= args.max_documents: break
            if scanned >= args.max_scan_rows: break
    args.manifest.write_text(json.dumps({"created_at_utc": datetime.now(timezone.utc).isoformat(), "status": "quarantine_pilot_pending_manual_review",
        "rows_scanned": scanned, "documents_emitted": emitted, "rejection_counts": dict(rejects)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if emitted else 2

if __name__ == "__main__": sys.exit(main())
