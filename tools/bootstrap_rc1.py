#!/usr/bin/env python3
"""Safely extract HSSM RC1 source and apply its test patch outside tracked inputs."""
from __future__ import annotations

import argparse
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "HSSM_2_1_6_Pretraining_Freeze_RC1.zip"
PATCH = ROOT / "HSSM_2_1_6_Pretraining_Freeze_RC1_PATCH.zip"
CORPUS = ROOT / "HSSM_Corpus_Seed_v0.2.zip"
ALLOWED_PATCH = {
    "tests/test_dev23_benchmarks.py",
    "tests/test_dev29_memory_capacity_control.py",
}


def safe_extract(archive: zipfile.ZipFile, destination: Path) -> None:
    dest = destination.resolve()
    for member in archive.infolist():
        target = (dest / member.filename).resolve()
        if target != dest and dest not in target.parents:
            raise RuntimeError(f"Unsafe archive path: {member.filename}")
    archive.extractall(dest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "workspace",
                        help="Destination parent directory (default: ./workspace)")
    parser.add_argument("--with-corpus", action="store_true",
                        help="Also extract HSSM_Corpus_Seed_v0.2.zip")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Refusing to write into non-empty directory: {output}")
    output.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="hssm-bootstrap-") as temporary:
        stage = Path(temporary)
        with zipfile.ZipFile(BASE) as archive:
            safe_extract(archive, stage)
        roots = [p.parent for p in stage.rglob("pyproject.toml")]
        if len(roots) != 1:
            raise RuntimeError(f"Expected exactly one pyproject.toml, found {len(roots)}")
        with zipfile.ZipFile(PATCH) as archive:
            names = {item.filename for item in archive.infolist() if not item.is_dir()}
            if names != ALLOWED_PATCH:
                raise RuntimeError(f"Unexpected patch contents: {sorted(names)}")
            safe_extract(archive, roots[0])
        destination = output / roots[0].name
        shutil.move(str(roots[0]), str(destination))
        if args.with_corpus:
            with zipfile.ZipFile(CORPUS) as archive:
                safe_extract(archive, output)

    print(f"RC1 source ready: {destination}")
    print(f"Run freeze audit: cd {destination} && python -m scripts.check_pretraining_freeze")


if __name__ == "__main__":
    main()
