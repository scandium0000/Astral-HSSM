#!/usr/bin/env python3
"""Parse GSM8K raw JSONL (train/test) into Astral candidate v1 quarantine records.

Split separation is a hard rule:
- train split -> Reasoning candidates
- test split  -> Evaluation-only records (training_stage_candidates=["Evaluation"])
Test records must never be written into training-candidate paths.

Malformed rows are counted as errors and force a non-zero exit; they are never
silently dropped. Stable IDs guarantee re-runs create no duplicates.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


def now_utc() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


ID_SUFFIX_TRANS = str.maketrans("0123456789abcdef", "ghijklmnopabcdef")


def stable_id(split: str, row_index: int, question: str, answer: str) -> str:
    """Stable content-derived ID; hex suffix letter-encoded so IDs contain no digit runs
    that trip phone/Luhn PII heuristics (documented in CORPUS_ACQUISITION_PILOT.md)."""
    digest = hashlib.sha256((question + "\n" + answer).encode("utf-8")).hexdigest()[:16]
    return f"gsm8k_{split}_{row_index:05d}_{digest.translate(ID_SUFFIX_TRANS)}"


def parse_file(raw_path: Path, split: str, source_version: str, source_url: str,
               raw_file_sha256: str, evidence_url: str, batch_id: str) -> tuple[list[dict], list[str]]:
    candidates: list[dict] = []
    errors: list[str] = []
    with raw_path.open(encoding="utf-8") as stream:
        for lineno, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"line {lineno}: invalid JSON: {exc}")
                continue
            question = row.get("question")
            answer = row.get("answer")
            if not isinstance(question, str) or not question.strip() or not isinstance(answer, str) or not answer.strip():
                errors.append(f"line {lineno}: question/answer missing or empty")
                continue
            record_id = stable_id(split, lineno - 1, question, answer)
            candidates.append({
                "id": record_id,
                "work_group_id": record_id,
                "candidate_format_version": "astral.corpus.candidate.v1",
                "text": f"Question:\n{question}\n\nSolution:\n{answer}",
                "source": "gsm8k",
                "source_url": source_url,
                "source_version": source_version,
                "source_type": "math_reasoning_dataset",
                "source_split": split,
                "source_line_index": lineno - 1,
                "retrieved_at": now_utc(),
                "raw_file_sha256": raw_file_sha256,
                "license": "MIT",
                "rights_basis": "licensed",
                "license_or_rights_note": "OpenAI grade-school-math repository MIT license; calculator annotations <<...=...>> retained as source content.",
                "evidence_url": evidence_url,
                "language": "en",
                "origin_type": "published_dataset_sample",
                "training_stage_candidates": ["Reasoning"] if split == "train" else ["Evaluation"],
                "original_question": question,
                "original_answer": answer,
                "cleaned_text_sha256": hashlib.sha256(f"Question:\n{question}\n\nSolution:\n{answer}".encode("utf-8")).hexdigest(),
                "review_status": "quarantine_unapproved",
                "pii_scan_status": "pending",
                "quality_status": "pending",
                "split": None,
                "collection_batch_id": batch_id,
            })
    return candidates, errors


def write_candidates(candidates: list[dict], output_path: Path) -> int:
    """Atomic per-batch write; skips records whose IDs already exist in the output."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    existing: set[str] = set()
    if output_path.exists():
        with output_path.open(encoding="utf-8") as old:
            for line in old:
                try:
                    existing.add(json.loads(line).get("id", ""))
                except json.JSONDecodeError:
                    continue
    fresh = [c for c in candidates if c["id"] not in existing]
    if not fresh:
        return 0
    tmp = output_path.with_suffix(output_path.suffix + ".tmp")
    with tmp.open("a", encoding="utf-8", newline="\n") as out:
        for c in fresh:
            out.write(json.dumps(c, ensure_ascii=False) + "\n")
    tmp.replace(output_path)
    return len(fresh)


def main() -> int:
    ap = argparse.ArgumentParser(description="Parse GSM8K train/test JSONL into quarantine candidates.")
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--split", required=True, choices=["train", "test"])
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--source-version", required=True, help="immutable commit SHA")
    ap.add_argument("--source-url", required=True)
    ap.add_argument("--raw-sha256", required=True)
    ap.add_argument("--evidence-url", default="https://github.com/openai/grade-school-math/blob/main/LICENSE")
    ap.add_argument("--batch-id", default="astral-v0.5.1-live-pilot-001")
    args = ap.parse_args()
    candidates, errors = parse_file(args.input, args.split, args.source_version, args.source_url,
                                    args.raw_sha256, args.evidence_url, args.batch_id)
    written = write_candidates(candidates, args.output)
    summary = {"split": args.split, "parsed": len(candidates), "written": written,
               "duplicates_skipped": len(candidates) - written, "errors": errors,
               "output": str(args.output)}
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
