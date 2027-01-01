#!/usr/bin/env python3
"""Scan quarantine JSONL files for hard invariant violations.

Checks every record: split must be null, review_status must be
quarantine_unapproved, training_approval_status must be null/absent,
quality_status must be pending (unless explicitly recorded otherwise with a
review trail), pii_scan_status must be pending unless a real package scan has
passed. Returns non-zero on any violation.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def scan_files(inputs: list[Path]) -> dict:
    files = []
    for p in inputs:
        if p.is_dir():
            files.extend(sorted(x for x in p.rglob("*.jsonl") if x.is_file()))
        elif p.is_file():
            files.append(p)
    total = 0
    violations = []
    for path in files:
        with path.open(encoding="utf-8") as stream:
            for lineno, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                total += 1
                try:
                    r = json.loads(line)
                except json.JSONDecodeError as exc:
                    violations.append({"file": str(path), "line": lineno, "check": "json", "detail": str(exc)})
                    continue
                if r.get("split") is not None:
                    violations.append({"file": str(path), "line": lineno, "check": "split_null", "detail": repr(r.get("split"))})
                if r.get("review_status") != "quarantine_unapproved":
                    violations.append({"file": str(path), "line": lineno, "check": "review_status", "detail": repr(r.get("review_status"))})
                approval = r.get("training_approval_status")
                if approval not in (None, "not_approved_quarantine_only"):
                    violations.append({"file": str(path), "line": lineno, "check": "no_training_approval", "detail": repr(approval)})
                if r.get("quality_status") not in ("pending", None):
                    violations.append({"file": str(path), "line": lineno, "check": "quality_pending", "detail": repr(r.get("quality_status"))})
                if r.get("pii_scan_status") not in ("pending", "incomplete", None):
                    violations.append({"file": str(path), "line": lineno, "check": "pii_pending", "detail": repr(r.get("pii_scan_status"))})
    return {"files": [str(p) for p in files], "records_scanned": total, "violation_count": len(violations), "violations": violations[:100]}


def main() -> int:
    ap = argparse.ArgumentParser(description="Check quarantine invariants over JSONL files/directories.")
    ap.add_argument("inputs", nargs="+", type=Path)
    ap.add_argument("--output", type=Path, help="Optional JSON report path")
    args = ap.parse_args()
    report = scan_files(args.inputs)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("files", "records_scanned", "violation_count")}, ensure_ascii=False))
    return 0 if report["violation_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
