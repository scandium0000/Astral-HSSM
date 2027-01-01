#!/usr/bin/env python3
"""Download explicitly registered public dataset artifacts into a local raw cache.

No archive extraction is performed. Every artifact remains quarantined until a
separate parser, quality gate, PII scan, deduplication pass and human review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any


from .artifact_support import RedirectGuard, file_sha256, now_utc, robots_permit, validate_url


def download_one(item: dict[str, Any], cache_root: Path, user_agent: str, robot_token: str, min_delay: float) -> dict[str, Any]:
    sid = item["source_id"]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", sid):
        raise ValueError(f"Invalid source_id: {sid!r}")
    if item.get("collection_status") != "approved_for_pilot":
        return {"source_id": sid, "status": "skipped", "reason": "collection_status is not approved_for_pilot"}
    if item.get("rights_basis") not in {"licensed", "public_domain", "tdm_assessed", "explicit_permission"}:
        return {"source_id": sid, "status": "skipped", "reason": "rights_basis missing or unrecognized"}
    for key in ("license_or_rights_note", "evidence_url", "url", "filename"):
        if not item.get(key):
            return {"source_id": sid, "status": "skipped", "reason": f"missing required field: {key}"}
    hosts = {str(x).lower().strip().lstrip(".") for x in item.get("allowed_domains", [])}
    url = validate_url(item["url"], hosts)
    out_dir = cache_root / sid
    out_dir.mkdir(parents=True, exist_ok=True)
    final_path = out_dir / Path(item["filename"]).name
    part_path = final_path.with_suffix(final_path.suffix + ".part")
    manifest_path = out_dir / "manifest.json"
    expected = item.get("expected_sha256")
    if expected and (len(expected) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in expected)):
        raise ValueError("expected_sha256 must be a 64-character hexadecimal SHA-256")
    if final_path.exists():
        digest = file_sha256(final_path)
        try:
            old_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_hash = old_manifest.get("sha256")
            same_source = old_manifest.get("url") == url and old_manifest.get("source_version") == item.get("source_version", "unspecified")
        except Exception:
            manifest_hash = None
            same_source = False
        if same_source and manifest_hash and digest.lower() == manifest_hash.lower() and (not expected or digest.lower() == expected.lower()):
            return {"source_id": sid, "status": "cached", "sha256": digest, "path": str(final_path)}
        final_path.unlink()
    max_bytes = int(item.get("max_bytes", 1_000_000_000))
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    part_meta = part_path.with_suffix(part_path.suffix + ".json")
    if part_path.exists():
        try:
            previous = json.loads(part_meta.read_text(encoding="utf-8"))
            if previous.get("url") != url or previous.get("source_version") != item.get("source_version", "unspecified") or part_path.stat().st_size > max_bytes:
                part_path.unlink(missing_ok=True)
        except Exception:
            part_path.unlink(missing_ok=True)
    offset = part_path.stat().st_size if part_path.exists() else 0
    headers = {"User-Agent": user_agent, "Accept": "application/octet-stream, */*"}
    if offset:
        headers["Range"] = f"bytes={offset}-"
    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(RedirectGuard(hosts))
    time.sleep(max(0.0, min_delay))
    if not robots_permit(url, hosts, user_agent, robot_token, opener):
        return {"source_id": sid, "status": "skipped", "reason": "robots.txt could not be verified or disallows this URL"}
    time.sleep(max(0.0, min_delay))
    part_meta.write_text(json.dumps({"url": url, "source_version": item.get("source_version", "unspecified")}), encoding="utf-8")
    try:
        with opener.open(req, timeout=int(item.get("timeout_seconds", 60))) as response:
            status = getattr(response, "status", 200)
            content_range = response.headers.get("Content-Range", "")
            if offset and status == 206 and not content_range.startswith(f"bytes {offset}-"):
                part_path.unlink(missing_ok=True)
                part_meta.unlink(missing_ok=True)
                raise ValueError("Server returned a mismatched Content-Range; partial file discarded")
            if offset and status != 206:
                offset = 0
            mode = "ab" if offset and status == 206 else "wb"
            total = offset
            digest = hashlib.sha256()
            if offset:
                with part_path.open("rb") as existing:
                    for chunk in iter(lambda: existing.read(1024 * 1024), b""):
                        digest.update(chunk)
            with part_path.open(mode) as stream:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > max_bytes:
                        part_path.unlink(missing_ok=True)
                        raise ValueError(f"Download exceeded max_bytes={max_bytes}")
                    digest.update(chunk)
                    stream.write(chunk)
            actual = digest.hexdigest()
            if expected and actual.lower() != expected.lower():
                part_path.unlink(missing_ok=True)
                raise ValueError(f"SHA-256 mismatch: expected {expected}, got {actual}")
            part_path.replace(final_path)
            part_meta.unlink(missing_ok=True)
            manifest = {
                "source_id": sid, "url": url, "filename": final_path.name,
                "downloaded_at": now_utc(), "size_bytes": total,
                "sha256": actual, "expected_sha256": expected,
                "source_version": item.get("source_version", "unspecified"),
                "license": item.get("license_label", "UNKNOWN"),
                "rights_basis": item["rights_basis"],
                "license_or_rights_note": item["license_or_rights_note"],
                "evidence_url": item["evidence_url"],
                "review_status": "quarantine_unapproved",
            }
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return {"source_id": sid, "status": "downloaded", "size_bytes": total, "sha256": actual, "path": str(final_path)}
    except Exception:
        # Preserve .part for a future Range resume; do not mark the artifact complete.
        raise


def main() -> int:
    ap = argparse.ArgumentParser(description="Download allowlisted, registered source artifacts.")
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--cache-dir", type=Path, default=Path("data/cache/artifacts"))
    ap.add_argument("--collect", action="store_true", help="Actually download; default is dry-run")
    ap.add_argument("--delay", type=float, default=5.0)
    args = ap.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[ERROR] Cannot read config: {exc}", file=sys.stderr)
        return 2
    items = [x for x in config.get("artifacts", []) if x.get("enabled", False)]
    if not items:
        print("No enabled artifact entries. Nothing to do.")
        return 0
    if not args.collect:
        print("DRY RUN — no downloads will be made.")
        for item in items:
            print(f"- {item.get('source_id')}: {item.get('collection_status')} / {item.get('rights_basis')} / {item.get('url')}")
        return 0
    results = []
    for item in items:
        try:
            global_cfg = config.get("global", {})
            result = download_one(item, args.cache_dir, global_cfg.get("user_agent", "AstralCorpusBot/0.1"), global_cfg.get("robots_token", "AstralCorpusBot"), args.delay)
        except Exception as exc:
            result = {"source_id": item.get("source_id", "unknown"), "status": "error", "reason": str(exc)}
        results.append(result)
        print(json.dumps(result, ensure_ascii=False))
    report = {"created_at": now_utc(), "results": results}
    args.cache_dir.mkdir(parents=True, exist_ok=True)
    (args.cache_dir / "download_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if any(x["status"] == "error" for x in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
