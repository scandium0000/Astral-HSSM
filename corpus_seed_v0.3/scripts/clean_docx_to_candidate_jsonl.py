#!/usr/bin/env python3
"""Extract chapter-level QUARANTINE records from a user-supplied DOCX."""
from __future__ import annotations
import argparse, hashlib, json, re, sys, unicodedata
from pathlib import Path
from datetime import datetime, timezone
from docx import Document

CHAPTER_RE = re.compile(r"^第\s*([一二三四五六七八九十百零〇\d]+)章(?:\s+|$)")
ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None)

def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def clean_paragraph(s: str) -> str:
    s = unicodedata.normalize("NFC", s).translate(ZERO_WIDTH).replace("\r", "").replace("\u00a0", " ")
    return re.sub(r"[\t ]+", " ", s).strip()

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("docx", type=Path)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--models", default="ChatGPT,Qwen,GLM")
    args = ap.parse_args()
    if not args.docx.is_file() or "data/raw" in str(args.output):
        raise SystemExit("Input DOCX missing or output points to data/raw")
    doc = Document(str(args.docx))
    core = doc.core_properties
    source_hash = sha256_file(args.docx)
    chapters, current_title, current_no, current_body = [], None, None, []
    def flush():
        nonlocal current_title, current_no, current_body
        if current_title is None: return
        body = "\n\n".join(x for x in current_body if x)
        text = (current_title if not body else current_title + "\n\n" + body).strip()
        chapters.append({"no": current_no, "title": current_title, "text": text,
                         "sha": hashlib.sha256(text.encode()).hexdigest(),
                         "paras": 1 + sum(1 for x in current_body if x)})
        current_title, current_no, current_body = None, None, []
    for p in [clean_paragraph(p.text) for p in doc.paragraphs]:
        if not p: continue
        m = CHAPTER_RE.match(p)
        if m:
            flush(); current_title, current_no, current_body = p, m.group(1), []
        elif current_title is not None:
            current_body.append(p)
    flush()
    if len(chapters) != 130:
        raise SystemExit(f"Expected 130 chapter headings, found {len(chapters)}")
    models = list(dict.fromkeys(x.strip() for x in args.models.split(",") if x.strip()))
    records = []
    for c in chapters:
        records.append({"id": f"author_novel_ch{c['no']}_{c['sha'][:16]}", "text": c["text"],
            "source": f"user_uploaded_docx:{args.docx.name}#chapter={c['no']}", "license": "AUTHOR_CLAIMED_AUTHORIZED",
            "language": "zh", "origin_type": "human_authored_ai_assisted_edit", "rights_basis": "author_self_attestation",
            "rights_verification_status": "self_attested_not_independently_verified", "author_confirmation": True,
            "ai_assistance": {"models_assisted": models, "assistance_type": ["partial_editing", "revision"],
                              "extent": "partial; exact chapter/model mapping not supplied"},
            "work_group_id": f"author_novel_{source_hash[:16]}", "chapter_number": c["no"], "chapter_title": c["title"],
            "source_file_sha256": source_hash, "cleaned_text_sha256": c["sha"], "character_count": len(c["text"]),
            "split": None, "quarantine_status": "quarantine_unapproved"})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records), encoding="utf-8")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({"created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "candidate_quarantined_not_approved", "source_sha256": source_hash,
        "core_properties": {"title": core.title, "author": core.author, "subject": core.subject},
        "output_records": len(records)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0

if __name__ == "__main__":
    sys.exit(main())
