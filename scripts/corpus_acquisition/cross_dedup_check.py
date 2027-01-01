#!/usr/bin/env python3
"""Cross-source exact dedup + optional near-duplicate scan for acquisition outputs.

Scope handled explicitly (never silently claimed):
- same-run cross-source exact-hash collisions (this run's JSONL inputs);
- local historical acquisition outputs (--historical-dir);
- Seed v0.3 / historical corpus (--historical-zip: extracted in a private cache,
  never committed). If no historical data is available, the historical scope is
  reported as NOT_RUN_BLOCKED_MISSING_HISTORICAL_DATA instead of "passed".
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from corpus_core import near_duplicate_pairs  # noqa: E402


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as stream:
        for lineno, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def collect_files(inputs: list[Path]) -> list[Path]:
    out: list[Path] = []
    for p in inputs:
        if p.is_dir():
            out.extend(sorted(x for x in p.rglob("*.jsonl") if x.is_file()))
        elif p.is_file():
            out.append(p)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Exact cross-source dedup with explicit historical scope.")
    ap.add_argument("--inputs", nargs="+", type=Path, required=True, help="This run's candidate JSONL files/dirs")
    ap.add_argument("--historical-dir", type=Path, default=None, help="Local historical acquisition outputs")
    ap.add_argument("--historical-zip", type=Path, default=None, help="Repo ZIP containing historical quarantine JSONL")
    ap.add_argument("--historical-zip-member-prefix", default="", help="Member path prefix filter inside the ZIP")
    ap.add_argument("--near-duplicate-threshold", type=float, default=0.6)
    ap.add_argument("--near-duplicate-max-docs", type=int, default=5000)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()

    run_files = collect_files(args.inputs)
    run_hashes: dict[str, list[tuple[str, str]]] = collections.defaultdict(list)
    run_texts: list[tuple[str, str]] = []
    total = 0
    annotated_dupes = 0
    for path in run_files:
        for row in load_jsonl(path):
            total += 1
            # Records already annotated as upstream duplicates (with a pointer to the
            # first occurrence) are excluded from new collision findings; the
            # annotation itself is reported.
            if row.get("upstream_exact_duplicate_of"):
                annotated_dupes += 1
                continue
            h = row.get("cleaned_text_sha256")
            if h:
                run_hashes[h].append((row.get("id", ""), path.name))
                run_texts.append((row.get("id", ""), row.get("text", "")))
    collisions = {h: locs for h, locs in run_hashes.items() if len(locs) > 1}

    historical_hits: list[dict] = []
    historical_status = "NOT_RUN_BLOCKED_MISSING_HISTORICAL_DATA"
    hist_hashes: set[str] = set()
    historical_record_count = 0
    sources: list[Path] = []
    tmp: tempfile.TemporaryDirectory | None = None
    try:
        if args.historical_dir and args.historical_dir.is_dir():
            sources.extend(collect_files([args.historical_dir]))
            historical_status = "local_dir"
        elif args.historical_zip and args.historical_zip.is_file():
            tmp = tempfile.TemporaryDirectory(prefix="hist_dedup_")
            with zipfile.ZipFile(args.historical_zip) as zf:
                for member in zf.namelist():
                    if member.endswith(".jsonl") and args.historical_zip_member_prefix in member:
                        target = Path(tmp.name) / member.replace("/", "_")
                        target.write_bytes(zf.read(member))
                        sources.append(target)
            historical_status = f"zip:{args.historical_zip.name}"
        if sources:
            for path in sources:
                for row in load_jsonl(path):
                    historical_record_count += 1
                    for key in ("cleaned_text_sha256", "pre_redaction_normalized_text_sha256"):
                        v = row.get(key)
                        if v:
                            hist_hashes.add(v)
        else:
            historical_status = "NOT_RUN_BLOCKED_MISSING_HISTORICAL_DATA"
        if hist_hashes:
            for h, locs in run_hashes.items():
                if h in hist_hashes:
                    historical_hits.append({"hash": h, "records": locs})
            historical_status = f"{historical_status}; compared {historical_record_count} historical records"
    finally:
        if tmp is not None:
            tmp.cleanup()

    near_pairs: list[dict] = []
    near_scope = f"up to {args.near_duplicate_max_docs} docs per run"
    if run_texts:
        ids = [i for i, _ in run_texts[:args.near_duplicate_max_docs]]
        texts = [t for _, t in run_texts[:args.near_duplicate_max_docs]]
        pairs, _clusters = near_duplicate_pairs(texts, threshold=args.near_duplicate_threshold, max_docs=args.near_duplicate_max_docs)
        near_pairs = [{"id_a": ids[a], "id_b": ids[b], "jaccard": round(j, 4)} for a, b, j in pairs]

    report: dict[str, Any] = {
        "run_record_count": total,
        "annotated_upstream_duplicate_count": annotated_dupes,
        "run_files": [str(p) for p in run_files],
        "exact_collision_count": len(collisions),
        "exact_collisions": {h: locs for h, locs in list(collisions.items())[:50]},
        "near_duplicate_pair_count": len(near_pairs),
        "near_duplicate_scope": near_scope,
        "near_duplicate_pairs_sample": near_pairs[:50],
        "historical_scope_status": historical_status,
        "historical_exact_hit_count": len(historical_hits),
        "historical_hits_sample": historical_hits[:50],
        "status": "PASSED" if not collisions and not historical_hits else "COLLISIONS_FOUND",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("run_record_count", "exact_collision_count",
                                            "annotated_upstream_duplicate_count", "near_duplicate_pair_count",
                                            "historical_scope_status", "historical_exact_hit_count",
                                            "status")}, ensure_ascii=False))
    return 0 if report["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
