#!/usr/bin/env python3
"""Inspect HSSM release ZIPs without extracting them."""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = (
    "HSSM_2_1_6_Pretraining_Freeze_RC1.zip",
    "HSSM_2_1_6_Pretraining_Freeze_RC1_PATCH.zip",
    "HSSM_Corpus_Seed_v0.2.zip",
)


def main() -> None:
    for name in PACKAGES:
        path = ROOT / name
        if not path.is_file():
            print(f"MISSING  {name}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with zipfile.ZipFile(path) as archive:
            files = [item for item in archive.infolist() if not item.is_dir()]
            unpacked = sum(item.file_size for item in files)
            print(f"{name}: files={len(files)}, unpacked_bytes={unpacked}, sha256={digest}")
            for item in files[:12]:
                print(f"  {item.file_size:>10}  {item.filename}")
            if len(files) > 12:
                print(f"  ... {len(files) - 12} more files")


if __name__ == "__main__":
    main()
