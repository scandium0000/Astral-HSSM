#!/usr/bin/env python3
"""Write SHA-256 checksums for audit reports without touching raw quarantine data."""
from __future__ import annotations
import argparse, hashlib
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("reports"))
    ap.add_argument("--output", type=Path, default=Path("reports/REPORTS_SHA256SUMS.txt"))
    args = ap.parse_args()
    out = args.output.resolve()
    lines = []
    for p in sorted(args.root.rglob("*")):
        if not p.is_file() or p.resolve() == out or "__pycache__" in p.parts:
            continue
        lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.as_posix()}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
