#!/usr/bin/env python3
"""Collect capped non-synthetic reviewed OASST1 dialogue reserve (SFT only, quarantine)."""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from corpus_core import normalize_text, sha256_text, ensure_not_data_raw

ROOT = Path(__file__).resolve().parents[1]
DATASET = "OpenAssistant/oasst1"

def label_value(labels, name):
    if not isinstance(labels, dict): return None
    item = labels.get(name)
    return item.get("value") if isinstance(item, dict) else None

def inspect_row(row, languages, min_reviews=1, min_chars=20):
    text = str(row.get("text") or "").strip()
    lang = str(row.get("lang") or "").lower().split("-")[0]
    labels = row.get("labels") or {}
    reason = None
    if not text: reason = "empty_text"
    elif len(text) < min_chars: reason = "too_short"
    elif lang not in languages: reason = "language_not_selected"
    elif row.get("deleted") is not False: reason = "deleted_or_unknown_status"
    elif row.get("synthetic") is not False: reason = "synthetic_or_unknown_origin"
    elif row.get("review_result") is not True: reason = "not_positively_reviewed"
    elif int(row.get("review_count") or 0) < min_reviews: reason = "insufficient_reviews"
    elif label_value(labels, "spam") not in (0, 0.0): reason = "spam_or_unreviewed"
    elif label_value(labels, "pii") not in (0, 0.0): reason = "pii_or_unreviewed"
    if reason: return None, reason
    norm_text = normalize_text(text)
    digest = sha256_text(norm_text)
    return {
        "id": f"oasst1_{row.get('message_id') or digest[:20]}", "text": norm_text,
        "work_group_id": f"oasst_tree_{row.get('message_tree_id')}",
        "source": f"{DATASET}:{row.get('message_id')}", "source_url": "https://huggingface.co/datasets/OpenAssistant/oasst1",
        "license": "Apache-2.0", "license_url": "https://www.apache.org/licenses/LICENSE-2.0",
        "language": lang, "origin_type": "human_authored",
        "rights_basis": "dataset_card_declared_apache_2_0_license",
        "rights_verification_status": "dataset_level_license_reported_pending_repository_license_and_contributor_terms_review",
        "role": row.get("role"), "parent_id": row.get("parent_id"), "message_tree_id": row.get("message_tree_id"),
        "message_id": row.get("message_id"), "synthetic": False, "deleted": False,
        "cleaned_text_sha256": digest, "split": None, "quarantine_status": "quarantine_unapproved",
        "training_stage": "sft_dialogue_reserve_only_quarantined",
    }, None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=DATASET)
    ap.add_argument("--languages", default="en,zh,ja")
    ap.add_argument("--max-documents", type=int, default=20000)
    ap.add_argument("--max-scan-rows", type=int, default=150000)
    ap.add_argument("--min-reviews", type=int, default=1)
    ap.add_argument("--min-characters", type=int, default=20)
    ap.add_argument("--output", type=Path, default=ROOT / "data/quarantine/oasst1_dialogue_sft/oasst1_messages.jsonl")
    ap.add_argument("--manifest", type=Path, default=ROOT / "reports/oasst1_dialogue_manifest.json")
    args = ap.parse_args()
    ensure_not_data_raw(args.output); ensure_not_data_raw(args.manifest)
    from datasets import load_dataset
    languages = {x.strip().lower() for x in args.languages.split(",") if x.strip()}
    stream = load_dataset(args.dataset, split="train", streaming=True)
    args.output.parent.mkdir(parents=True, exist_ok=True); args.manifest.parent.mkdir(parents=True, exist_ok=True)
    seen, rejects, emitted = set(), Counter(), 0
    scanned = 0
    with args.output.open("w", encoding="utf-8") as out:
        for row in stream:
            scanned += 1
            rec, reason = inspect_row(row, languages, args.min_reviews, args.min_characters)
            if reason: rejects[reason] += 1
            elif rec["cleaned_text_sha256"] in seen: rejects["exact_duplicate"] += 1
            else:
                seen.add(rec["cleaned_text_sha256"])
                out.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
                emitted += 1
                if emitted >= args.max_documents: break
            if scanned >= args.max_scan_rows: break
    args.manifest.write_text(json.dumps({"created_at_utc": datetime.now(timezone.utc).isoformat(), "status": "quarantine_sft_reserve_pending_review",
        "rows_scanned": scanned, "messages_emitted": emitted, "rejection_counts": dict(rejects)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if emitted else 2

if __name__ == "__main__": sys.exit(main())
