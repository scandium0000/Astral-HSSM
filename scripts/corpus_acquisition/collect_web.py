#!/usr/bin/env python3
"""Collect allowlisted public-web pages into Astral-HSSM quarantine. Python 3.10+."""
from __future__ import annotations

import argparse
import json
import re
import sys
import sqlite3
import urllib.parse
from collections import deque
from pathlib import Path
from typing import Any

from .web_common import Extractor, SKIP_EXTENSIONS, extract_links, safe_url, sha256_bytes, sha256_text, utc_now
from .web_fetch import WebFetcher


class Collector:
    def __init__(self, config: dict[str, Any], out_dir: Path, cache_dir: Path, limit_override: int | None):
        self.config = config
        self.global_cfg = config.get("global", {})
        self.out_dir, self.cache_dir = out_dir, cache_dir
        self.limit_override = limit_override
        self.fetcher = WebFetcher(self.global_cfg)
        out_dir.mkdir(parents=True, exist_ok=True)
        cache_dir.mkdir(parents=True, exist_ok=True)

    def crawl_source(self, source: dict[str, Any]) -> dict[str, Any]:
        source_id = source["source_id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", source_id):
            raise ValueError(f"Invalid source_id: {source_id!r}")
        hosts = {h.lower().strip().lstrip(".") for h in source.get("allowed_domains", []) if h.strip()}
        if not hosts:
            raise ValueError(f"{source_id}: allowed_domains is empty")
        if source.get("collection_status") != "approved_for_pilot":
            return {"source_id": source_id, "status": "skipped", "reason": "collection_status is not approved_for_pilot"}
        if source.get("rights_basis") not in {"licensed", "public_domain", "tdm_assessed", "explicit_permission"}:
            return {"source_id": source_id, "status": "skipped", "reason": "rights_basis missing or unrecognized"}
        if not source.get("license_or_rights_note") or not source.get("evidence_url"):
            return {"source_id": source_id, "status": "skipped", "reason": "rights note and evidence URL are required"}

        max_pages = self.limit_override or int(source.get("max_pages", self.global_cfg.get("max_pages_per_source", 100)))
        max_depth = int(source.get("max_depth", self.global_cfg.get("max_depth", 2)))
        min_chars = int(source.get("min_text_chars", self.global_cfg.get("min_text_chars", 300)))
        max_links = int(source.get("max_links_per_page", self.global_cfg.get("max_links_per_page", 200)))
        seeds = list(source.get("seed_urls", []))
        for sitemap in source.get("sitemap_urls", []):
            try:
                seeds.extend(self.fetcher.sitemap_urls(sitemap, hosts, max_pages))
            except Exception as exc:
                print(f"[WARN] {source_id}: sitemap skipped: {exc}", file=sys.stderr)
        queue = deque((url, 0) for url in seeds)
        seen: set[str] = set()
        out_path = self.out_dir / f"{source_id}.jsonl"
        source_cache = self.cache_dir / source_id
        snapshot_dir = source_cache / "snapshots"
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = source_cache / "manifest.jsonl"
        index_path = self.cache_dir / "exact_dedup.sqlite3"
        db = sqlite3.connect(index_path)
        db.execute("CREATE TABLE IF NOT EXISTS exact_hashes (text_hash TEXT PRIMARY KEY, record_id TEXT NOT NULL, source_url TEXT NOT NULL)")
        # Index older pilot outputs once per run so reruns and sources share exact-hash deduplication.
        for existing_file in self.out_dir.glob("*.jsonl"):
            try:
                with existing_file.open("r", encoding="utf-8") as old_stream:
                    for line in old_stream:
                        try:
                            old = json.loads(line)
                            if old.get("cleaned_text_sha256") and old.get("id") and old.get("source_url"):
                                db.execute("INSERT OR IGNORE INTO exact_hashes VALUES (?, ?, ?)", (old["cleaned_text_sha256"], old["id"], old["source_url"]))
                        except (json.JSONDecodeError, TypeError):
                            continue
                db.commit()
            except OSError:
                pass
        fetched = written = skipped = duplicates = 0

        with out_path.open("a", encoding="utf-8", newline="\n") as out, manifest_path.open("a", encoding="utf-8", newline="\n") as manifest:
            while queue and fetched < max_pages:
                candidate, depth = queue.popleft()
                url = safe_url(candidate, hosts)
                if not url or url in seen:
                    continue
                seen.add(url)
                path = urllib.parse.urlsplit(url).path.lower()
                if any(path.endswith(ext) for ext in SKIP_EXTENSIONS) or not self.fetcher.robots_allowed(url, hosts):
                    skipped += 1
                    continue
                try:
                    body, ctype, headers, final_url = self.fetcher.get_bytes(url, hosts)
                    fetched += 1
                except Exception as exc:
                    skipped += 1
                    print(f"[WARN] {source_id}: {url}: {exc}", file=sys.stderr)
                    continue
                if ctype not in {"text/html", "application/xhtml+xml", "text/plain"}:
                    skipped += 1
                    continue
                raw_hash = sha256_bytes(body)
                snapshot = snapshot_dir / f"{raw_hash}.bin"
                if not snapshot.exists():
                    snapshot.write_bytes(body)
                parser = None
                if ctype == "text/plain":
                    text = body.decode(headers.get_content_charset() or "utf-8", "replace").strip()
                    title, language, directives, canonical = "", "und", [], None
                else:
                    parser = Extractor()
                    parser.feed(body.decode(headers.get_content_charset() or "utf-8", "replace"))
                    title, text, language, directives, canonical = parser.result()
                directives = {x.strip().lower() for x in directives if x.strip()}
                for value in headers.get_all("X-Robots-Tag", []):
                    directives.update(x.strip().lower() for x in value.split(",") if x.strip())
                if directives.intersection({"noindex", "none", "noarchive", "noai", "notrain", "no-training", "ai-train=no"}) or len(text) < min_chars:
                    skipped += 1
                    continue
                if canonical:
                    candidate_canonical = safe_url(urllib.parse.urljoin(final_url, canonical), hosts)
                    if candidate_canonical:
                        final_url = candidate_canonical
                text_hash = sha256_text(text)
                record_id = "web_" + sha256_text(source_id + "\n" + final_url + "\n" + text_hash)[:24]
                duplicate = db.execute("SELECT record_id, source_url FROM exact_hashes WHERE text_hash = ?", (text_hash,)).fetchone()
                if duplicate:
                    manifest.write(json.dumps({"source_id": source_id, "url": final_url, "retrieved_at": utc_now(), "raw_sha256": raw_hash, "snapshot": str(snapshot), "outcome": "exact_duplicate_skipped", "duplicate_of": duplicate[0], "duplicate_source_url": duplicate[1]}, ensure_ascii=False) + "\n")
                    duplicates += 1
                    continue
                record = {
                    "id": record_id, "work_group_id": record_id, "candidate_format_version": "astral.corpus.candidate.v1",
                    "text": text, "title": title, "source": source_id,
                    "source_url": final_url, "source_version": source.get("source_version", "live-web-collection"),
                    "source_type": source.get("source_type", "public_web"), "license": source.get("license_label", "UNKNOWN"),
                    "rights_basis": source["rights_basis"], "license_or_rights_note": source["license_or_rights_note"],
                    "evidence_url": source["evidence_url"], "language": language or "und", "origin_type": "web_document",
                    "training_stage_candidates": source.get("training_stage_candidates", ["Base"]),
                    "retrieved_at": utc_now(), "raw_sha256": raw_hash, "cleaned_text_sha256": text_hash,
                    "content_type": ctype, "review_status": "quarantine_unapproved", "pii_scan_status": "pending",
                    "quality_status": "pending", "split": None,
                    "collection_batch_id": self.config.get("batch_id", "local-pilot"),
                }
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                db.execute("INSERT OR IGNORE INTO exact_hashes VALUES (?, ?, ?)", (text_hash, record_id, final_url))
                db.commit()
                manifest.write(json.dumps({"source_id": source_id, "url": final_url, "retrieved_at": record["retrieved_at"], "raw_sha256": raw_hash, "snapshot": str(snapshot), "content_type": ctype, "outcome": "written"}, ensure_ascii=False) + "\n")
                written += 1
                if depth < max_depth and parser is not None and "nofollow" not in directives:
                    links = extract_links(body, headers.get_content_charset() or "utf-8", final_url, hosts, max_links)
                    for link in links[:max_links]:
                        if link not in seen:
                            queue.append((link, depth + 1))
        db.close()
        return {"source_id": source_id, "status": "completed", "fetched": fetched, "written": written, "duplicates": duplicates, "skipped": skipped, "output": str(out_path)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Collect allowlisted public-web pages into Astral quarantine.")
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--output-dir", type=Path, default=Path("data/quarantine/web"))
    ap.add_argument("--cache-dir", type=Path, default=Path("data/cache/web"))
    ap.add_argument("--limit", type=int, help="Override max pages per source")
    ap.add_argument("--collect", action="store_true", help="Make network requests; default is dry-run")
    args = ap.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[ERROR] Cannot read config: {exc}", file=sys.stderr)
        return 2
    sources = [s for s in config.get("sources", []) if s.get("enabled", False)]
    if not sources:
        print("No enabled sources. Nothing to do.")
        return 0
    if not args.collect:
        print("DRY RUN — no network requests will be made.")
        for source in sources:
            print(f"- {source.get('source_id')}: {source.get('collection_status')} / {source.get('rights_basis')} / seeds={len(source.get('seed_urls', []))}")
        print("Review each source record, then pass --collect to start a pilot.")
        return 0
    collector = Collector(config, args.output_dir, args.cache_dir, args.limit)
    results = []
    for source in sources:
        try:
            result = collector.crawl_source(source)
        except Exception as exc:
            result = {"source_id": source.get("source_id", "unknown"), "status": "error", "reason": str(exc)}
        results.append(result)
        print(json.dumps(result, ensure_ascii=False))
    report = {
        "created_at": utc_now(), "batch_id": config.get("batch_id", "local-pilot"),
        "source_registry_snapshot": sources, "results": results,
    }
    (args.output_dir / "collection_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if any(x["status"] == "error" for x in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
