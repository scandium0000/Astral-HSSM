#!/usr/bin/env python3
"""Parse databricks-dolly-15k raw JSONL into Astral candidate v1 quarantine records.

CC BY-SA 3.0 attribution and ShareAlike notes are carried on every record.
`instruction`, `context` and `response` are all preserved; empty context is
recorded explicitly rather than dropped. Malformed rows force a non-zero exit.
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


def build_text(instruction: str, context: str, response: str) -> str:
    parts = [f"Instruction:\n{instruction}"]
    if context:
        parts.append(f"Context:\n{context}")
    parts.append(f"Response:\n{response}")
    return "\n\n".join(parts)


ID_SUFFIX_TRANS = str.maketrans("0123456789abcdef", "ghijklmnopabcdef")


def stable_id(row_index: int, instruction: str, response: str) -> str:
    """Stable content-derived ID; hex suffix letter-encoded (no digit runs -> no
    phone/Luhn heuristic false positives on the id field)."""
    digest = hashlib.sha256((instruction + "\n" + response).encode("utf-8")).hexdigest()[:16]
    return f"dolly_sft_{row_index:05d}_{digest.translate(ID_SUFFIX_TRANS)}"


def parse_file(raw_path: Path, source_version: str, source_url: str, raw_file_sha256: str,
               evidence_url: str, batch_id: str) -> tuple[list[dict], list[str]]:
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
            instruction = row.get("instruction")
            response = row.get("response")
            if not isinstance(instruction, str) or not instruction.strip() or not isinstance(response, str) or not response.strip():
                errors.append(f"line {lineno}: instruction/response missing or empty")
                continue
            context = row.get("context")
            context = context if isinstance(context, str) else ""
            text = build_text(instruction, context, response)
            record_id = stable_id(lineno - 1, instruction, response)
            candidates.append({
                "id": record_id,
                "work_group_id": record_id,
                "candidate_format_version": "astral.corpus.candidate.v1",
                "text": text,
                "source": "databricks_dolly_15k",
                "source_url": source_url,
                "source_version": source_version,
                "source_type": "instruction_following_dataset",
                "retrieved_at": now_utc(),
                "raw_file_sha256": raw_file_sha256,
                "license": "CC-BY-SA-3.0",
                "rights_basis": "licensed",
                "license_or_rights_note": "Databricks databricks-dolly-15k under Creative Commons Attribution-ShareAlike 3.0 Unported; applies to this dataset source only. context field may contain Wikipedia text (CC BY-SA).",
                "evidence_url": evidence_url,
                "attribution_note": "Attribution required to Databricks, Inc. and dataset contributors; note modifications when redistributing adaptations.",
                "sharealike_note": "Adapted material must be distributed under CC BY-SA 3.0 (or a named compatible license).",
                "language": "en",
                "origin_type": "published_dataset_sample",
                "training_stage_candidates": ["SFT"],
                "original_instruction": instruction,
                "original_context": context,
                "original_response": response,
                "cleaned_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "review_status": "quarantine_unapproved",
                "pii_scan_status": "pending",
                "quality_status": "pending",
                "split": None,
                "collection_batch_id": batch_id,
            })
    return candidates, errors


def write_candidates(candidates: list[dict], output_path: Path) -> int:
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
    ap = argparse.ArgumentParser(description="Parse databricks-dolly-15k JSONL into quarantine candidates.")
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--source-version", required=True, help="immutable HF revision")
    ap.add_argument("--source-url", required=True)
    ap.add_argument("--raw-sha256", required=True)
    ap.add_argument("--evidence-url", default="https://huggingface.co/datasets/databricks/databricks-dolly-15k")
    ap.add_argument("--batch-id", default="astral-v0.5.1-live-pilot-001")
    args = ap.parse_args()
    candidates, errors = parse_file(args.input, args.source_version, args.source_url, args.raw_sha256, args.evidence_url, args.batch_id)
    written = write_candidates(candidates, args.output)
    summary = {"parsed": len(candidates), "written": written,
               "duplicates_skipped": len(candidates) - written, "errors": errors,
               "output": str(args.output)}
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
