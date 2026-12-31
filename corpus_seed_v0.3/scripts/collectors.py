#!/usr/bin/env python3
"""Bounded streaming collectors for HSSM Corpus Seed v0.3.

Every collector enforces max_documents, max_scan_rows and max_download_bytes,
writes only quarantine JSONL, and emits a reproducible manifest.
"""
from __future__ import annotations

import argparse
import bz2
import collections
import csv
import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import quote
import xml.etree.ElementTree as ET

import requests

from corpus_core import (
    BudgetExceeded, BoundedReader, VERSION, canonical_language, canonical_license,
    char_metrics, ensure_not_data_raw, is_http_url, iter_gz_jsonl_url,
    iter_parquet_batches_range, iter_zst_jsonl_url, license_url, make_session,
    normalize_text, sha256_text, utc_now, write_json,
)

ROOT = Path(__file__).resolve().parents[1]

PINNED = {
    "common-corpus": "41a168bb09f9f77ab1161c1ad2dd6c82b0172d0b",
    "chinese-webtext2": "9b647306646e5ddd85cc239870fc39bfb60e9531",
    "chinese-c4": "4083a8159b907eaa2c1bb87b1891e14fdf0ad5cf",
    "wikipedia-zh": "b04c8d1ceb2f5cd4588862100d08de323dccfbaa",
    "wikipedia-ja": "b04c8d1ceb2f5cd4588862100d08de323dccfbaa",
    "wikisource-zh": "f31a033f5f3d2107b3e864e578710df104a00baa",
    "wikisource-ja": "f31a033f5f3d2107b3e864e578710df104a00baa",
    "aozora-clean": "42a9c9c0f1d67e6a5554d9bea4201973dc9b049c",
    "fineweb2-ja": "af9c13333eb981300149d5ca60a8e9d659b276b9",
    "fineweb2-zh": "af9c13333eb981300149d5ca60a8e9d659b276b9",
    "llm-jp-kaken": "e928f19330f5271b29f382fe5a01245dec7d57c2",
    "react-zh-docs": "337378d3566cadf2b525fa665533edba867a1975",
    "react-ja-docs": "d58449a339c0e06fb735380d321c4d2164471033",
}

DATASET_PAGES = {
    "common-corpus": "https://huggingface.co/datasets/PleIAs/common_corpus",
    "chinese-webtext2": "https://huggingface.co/datasets/CASIA-LM/ChineseWebText2.0",
    "chinese-c4": "https://huggingface.co/datasets/shjwudp/chinese-c4",
    "wikipedia-zh": "https://huggingface.co/datasets/wikimedia/wikipedia",
    "wikipedia-ja": "https://huggingface.co/datasets/wikimedia/wikipedia",
    "wikisource-zh": "https://huggingface.co/datasets/wikimedia/wikisource",
    "wikisource-ja": "https://huggingface.co/datasets/wikimedia/wikisource",
    "aozora-clean": "https://huggingface.co/datasets/globis-university/aozorabunko-clean",
    "fineweb2-ja": "https://huggingface.co/datasets/HuggingFaceFW/fineweb-2",
    "fineweb2-zh": "https://huggingface.co/datasets/HuggingFaceFW/fineweb-2",
    "llm-jp-kaken": "https://gitlab.llm-jp.nii.ac.jp/datasets/llm-jp-corpus-v3",
    "react-zh-docs": "https://github.com/reactjs/zh-hans.react.dev",
    "react-ja-docs": "https://github.com/reactjs/ja.react.dev",
    "chinese-wikibooks-dump": "https://zh.wikibooks.org/",
}

SOURCE_NAMES = {
    "common-corpus": "PleIAs/common_corpus",
    "chinese-webtext2": "CASIA-LM/ChineseWebText2.0",
    "chinese-c4": "shjwudp/chinese-c4",
    "wikipedia-zh": "wikimedia/wikipedia:20231101.zh",
    "wikipedia-ja": "wikimedia/wikipedia:20231101.ja",
    "wikisource-zh": "wikimedia/wikisource:20231201.zh",
    "wikisource-ja": "wikimedia/wikisource:20231201.ja",
    "aozora-clean": "globis-university/aozorabunko-clean",
    "fineweb2-ja": "HuggingFaceFW/fineweb-2:jpn_Jpan",
    "fineweb2-zh": "HuggingFaceFW/fineweb-2:cmn_Hani",
    "llm-jp-kaken": "llm-jp-corpus-v3:ja/kaken (train only)",
    "react-zh-docs": "reactjs/zh-hans.react.dev:src/content",
    "react-ja-docs": "reactjs/ja.react.dev:src/content",
    "chinese-wikibooks-dump": "zh.wikibooks.org latest official dump",
}

DEFAULT_PATHS = {
    "common-corpus": "common_corpus_1/subset_100_1.parquet",
    "wikipedia-zh": "20231101.zh/train-00000-of-00006.parquet",
    "wikipedia-ja": "20231101.ja/train-00000-of-00015.parquet",
    "wikisource-zh": "20231201.zh/train-00000-of-00011.parquet",
    "wikisource-ja": "20231201.ja/train-00000-of-00001.parquet",
    "fineweb2-ja": "data/jpn_Jpan/train/000_00000.parquet",
    "fineweb2-zh": "data/cmn_Hani/train/000_00000.parquet",
}


def hf_url(base: str, repo: str, kind: str, revision: str, path: str) -> str:
    return f"{base.rstrip('/')}/datasets/{repo}/{kind}/{revision}/{quote(path, safe='/')}"


def base_record(source: str, revision: str, row_index: int, text: str, language: str,
                license_id: str, source_url: str | None, **extra) -> dict:
    norm = normalize_text(text)
    group_id = extra.pop("work_group_id", None) or f"{source}_{sha256_text((source_url if is_http_url(source_url) else norm))[:24]}"
    rec = {
        "id": extra.pop("id", f"{source.replace('-', '_')}_{sha256_text(norm)[:20]}"),
        "text": norm, "source": SOURCE_NAMES[source], "source_dataset": SOURCE_NAMES[source],
        "dataset_page": DATASET_PAGES[source], "dataset_revision": revision,
        "source_file": extra.pop("source_file", None), "source_row_index": row_index,
        "source_url": source_url if is_http_url(source_url) else None, "license": license_id,
        "license_url": extra.pop("license_url", license_url(license_id)), "language": language,
        "origin_type": extra.pop("origin_type", "third_party_published_text"),
        "rights_basis": extra.pop("rights_basis", "dataset_metadata_pending_scope_review"),
        "rights_verification_status": extra.pop("rights_verification_status", "unverified_scope_quarantined"),
        "license_scope": extra.pop("license_scope", "dataset_card_only_upstream_unverified"),
        "verified_license_scope": extra.pop("verified_license_scope", False),
        "title": extra.pop("title", None), "creator": extra.pop("creator", None),
        "attribution_text": extra.pop("attribution_text", None), "work_group_id": group_id,
        "training_pool": extra.pop("training_pool", "pretraining_text"),
        "content_domain": extra.pop("content_domain", "general_text"),
        "split": None, "cleaned_text_sha256": sha256_text(norm), "token_count": None,
        "token_count_note": "Not estimated before a versioned HSSM tokenizer exists; character and source metrics recorded.",
        "pipeline_version": f"corpus-seed-{VERSION}", "quarantine_status": "quarantine_unapproved",
    }
    rec.update(extra)
    return rec


def inspect_chinese_webtext2(row: dict, opts: dict) -> tuple[dict | None, str | None]:
    text = normalize_text(row.get("text", ""))
    metrics = char_metrics(text, "zh")
    tox = row.get("toxicity") or {}
    q = row.get("quality_score")
    tscore = tox.get("score") if isinstance(tox, dict) else None
    reason = None
    if not text: reason = "empty_text"
    elif q is None or float(q) < opts["quality_threshold"]: reason = "quality_score_below_threshold"
    elif tox.get("label") != 0 or tscore is None or float(tscore) > opts["toxicity_threshold"]: reason = "toxicity_label_or_score_gate"
    elif len(text) < opts["min_characters"]: reason = "too_short"
    elif metrics["cjk_char_count"] < opts["min_cjk"]: reason = "insufficient_cjk"
    elif metrics["replacement_char_count"] > 0: reason = "unicode_replacement_character"
    elif re.search(r"网盘下载|点击下载|加微信|兼职刷单|博彩|成人视频", text): reason = "commercial_spam_or_seo_pattern"
    if reason:
        return None, reason
    return base_record(
        "chinese-webtext2", opts["revision"], opts["_row_index"], text, "zh", "Apache-2.0", None,
        source_file=opts["source_file"], dataset_card_license="Apache-2.0",
        license_scope="dataset_card_only_upstream_unverified_no_url_field",
        rights_basis="apache_2_0_dataset_tag_not_verified_for_upstream_webpages",
        quality_score_upstream=q, domain_labels=row.get("domain"), toxicity_scores=tox,
        quality_filters_applied={"quality_threshold": opts["quality_threshold"], "toxicity_score_max": opts["toxicity_threshold"]},
    ), None


def build_aozora_exclusion_sets(catalog_csv: Path | None) -> tuple[set[str], str | None]:
    if catalog_csv is None:
        return set(), None
    good, bad = set(), set()
    import hashlib
    digest = hashlib.sha256(catalog_csv.read_bytes()).hexdigest()
    with catalog_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            wid = str(row.get("作品ID", "")).strip().zfill(6)
            role = str(row.get("役割フラグ", "")).strip()
            if row.get("作品著作権フラグ") == "なし" and row.get("人物著作権フラグ") == "なし" and role == "著者":
                good.add(wid)
            else:
                bad.add(wid)
    good -= bad
    return good, digest


def inspect_aozora(row: dict, opts: dict) -> tuple[dict | None, str | None]:
    meta = row.get("meta") or {}
    text = normalize_text(row.get("text", ""))
    wid = str(meta.get("作品ID", "")).strip().zfill(6)
    card_url = meta.get("図書カードURL")
    catalog_ok = bool(opts.get("catalog_supplied"))
    verified = catalog_ok and wid in opts["aozora_allowed_work_ids"]
    has_translator_risk = catalog_ok and not verified
    reason = None
    if not text: reason = "empty_text"
    elif meta.get("作品著作権フラグ") != "なし" or meta.get("人物著作権フラグ") != "なし": reason = "aozora_copyright_flag_not_clear"
    elif meta.get("役割フラグ") != "著者": reason = "non_author_role_row"
    elif has_translator_risk and catalog_ok: reason = "work_has_translator_or_unclear_contributor_in_official_catalog"
    elif not opts.get("include_old_script", False) and meta.get("文字遣い種別") != "新字新仮名": reason = "non_modern_script_variant"
    elif len(text) < opts["min_characters"]: reason = "too_short"
    elif "［＃" in text or "※［" in text: reason = "aozora_note_markup_residue"
    if reason:
        return None, reason
    creator = (str(meta.get("姓", "")) + str(meta.get("名", ""))).strip() or None
    title = meta.get("作品名")
    return base_record(
        "aozora-clean", opts["revision"], opts["_row_index"], text, "ja",
        "Public Domain (Japan)" if verified else "Public Domain (Japan) / dataset CC BY 4.0 scope unverified",
        card_url, license_url="https://www.aozora.gr.jp/guide/" if verified else "https://creativecommons.org/licenses/by/4.0/",
        dataset_card_license="CC BY 4.0",
        license_scope="japan_public_domain_all_catalog_roles_clear" if verified else "aozora_official_contributor_csv_not_supplied_translation_rights_unresolved",
        verified_license_scope=verified,
        rights_basis="aozora_copyright_flags_and_official_multi_role_catalog" if verified else "partial_aozora_flags_in_dedup_dataset_only",
        origin_type="public_domain_text", title=title, creator=creator,
        attribution_text=f"{title or '無題'} / {creator or '著者不詳'} / 青空文庫 {card_url}" + ("（清瞭・青空文庫公開データのCC BY 4.0クレジット併記）" if not verified else "（青空文庫クレジット）"),
        source_text_url=meta.get("XHTML/HTMLファイルURL"), work_id=wid, work_group_id=f"aozora_work_{wid}",
        script_style=meta.get("文字遣い種別"), catalog_csv_sha256=opts.get("catalog_csv_sha256"),
        content_domain="literature",
        meta_provenance_subset={k: meta.get(k) for k in ("初出", "底本名1", "底本出版社名1", "底本初版発行年1", "入力者", "校正者", "生年月日", "没年月日")},
    ), None


def load_repo_zip(url: str, max_bytes: int, session: requests.Session) -> bytes:
    resp = session.get(url, stream=True, timeout=(20, 90))
    resp.raise_for_status()
    reader = BoundedReader(resp.raw, max_bytes)
    chunks = []
    try:
        while True:
            b = reader.read(1024 * 1024)
            if not b:
                break
            chunks.append(b)
    except BudgetExceeded as exc:
        raise RuntimeError(f"Repository archive exceeds byte budget: {exc}") from exc
    finally:
        resp.close()
    return b"".join(chunks)


def strip_frontmatter(md: str) -> tuple[str, str | None]:
    title = None
    m = re.match(r"\A---\n(.*?)\n---\n", md, flags=re.S)
    if m:
        tm = re.search(r"^title:\s*['\"]?(.+?)['\"]?\s*$", m.group(1), flags=re.M)
        if tm:
            title = tm.group(1)
        md = md[m.end():]
    if not title:
        hm = re.search(r"^#\s+(.+)$", md, flags=re.M)
        title = hm.group(1).strip() if hm else None
    md = re.sub(r"^(?:import|export)\s+.*$", "", md, flags=re.M)
    md = re.sub(r"^\s*</?(?:Intro|YouWillLearn|Steps|FullWidth)\s*>\s*$", "", md, flags=re.M)
    md = re.sub(r"\{/\*.*?\*/\}", "", md, flags=re.S)
    return md.strip(), title


def run_collect(source: str, output: Path, manifest_path: Path, *,
                max_documents: int = 100, max_scan_rows: int = 10000,
                max_download_mb: int = 128, hf_base_url: str = "https://huggingface.co",
                languages: str = "en,zh,ja", allow_licenses: str = "CC0-1.0,CC BY 4.0",
                shard_index: int = 0, quality_threshold: float = 0.90,
                toxicity_threshold: float = 0.01, min_characters: int = 200,
                min_cjk: int = 80, revision: str | None = None,
                catalog_csv: Path | None = None, include_old_script: bool = False) -> dict:
    if max_documents < 1 or max_scan_rows < 1 or max_download_mb < 1:
        raise SystemExit("max-documents, max-scan-rows and max-download-mb must be positive")
    output = ensure_not_data_raw(output)
    manifest_path = ensure_not_data_raw(manifest_path)
    revision = revision or PINNED.get(source) or ""
    max_bytes = int(max_download_mb) * 1024 * 1024
    source_file, network_bytes, stop_reason = None, 0, None
    rejects, seen = collections.Counter(), set()
    emitted = scanned = 0
    stream_stats: dict[str, Any] = {}
    opts = {
        "revision": revision, "quality_threshold": quality_threshold, "toxicity_threshold": toxicity_threshold,
        "min_characters": min_characters, "min_cjk": min_cjk, "_row_index": 0, "source_file": None,
        "include_old_script": include_old_script,
    }
    aozora_allowed_work_ids, catalog_csv_sha256 = set(), None
    if source == "aozora-clean":
        aozora_allowed_work_ids, catalog_csv_sha256 = build_aozora_exclusion_sets(catalog_csv)
    opts.update(aozora_allowed_work_ids=aozora_allowed_work_ids, catalog_csv_sha256=catalog_csv_sha256, catalog_supplied=catalog_csv is not None)

    session = make_session()
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with output.open("w", encoding="utf-8", newline="\n") as out:
            def emit(rec: dict) -> bool:
                nonlocal emitted
                h = rec["cleaned_text_sha256"]
                if h in seen:
                    rejects["exact_duplicate"] += 1
                    return False
                seen.add(h)
                out.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
                emitted += 1
                return emitted >= max_documents

            if source in {"common-corpus", "wikipedia-zh", "wikipedia-ja", "wikisource-zh", "wikisource-ja", "fineweb2-ja", "fineweb2-zh"}:
                repo = ("PleIAs/common_corpus" if source == "common-corpus" else
                        "wikimedia/wikipedia" if source.startswith("wikipedia") else
                        "wikimedia/wikisource" if source.startswith("wikisource") else "HuggingFaceFW/fineweb-2")
                default_path = DEFAULT_PATHS[source]
                if shard_index and source in DEFAULT_PATHS:
                    if "of-" in default_path:
                        default_path = re.sub(r"train-\d{5}-of-", f"train-{shard_index:05d}-of-", default_path)
                    elif "/" in default_path:
                        default_path = re.sub(r"/\d+_\d+\.parquet$", f"/{shard_index:03d}_00000.parquet", default_path)
                source_file = default_path
                opts["source_file"] = source_file
                url = hf_url(hf_base_url, repo, "resolve", revision, source_file)
                try:
                    for batch_rows, bytes_so_far in iter_parquet_batches_range(url, max_bytes, batch_size=100 if source != "common-corpus" else 500, block_size=2 * 1024 * 1024):
                        network_bytes = max(network_bytes, bytes_so_far)
                        for row in batch_rows:
                            scanned += 1
                            opts["_row_index"] = scanned
                            if scanned > max_scan_rows:
                                stop_reason = "max_scan_rows"; break
                            text = normalize_text(row.get("text", ""))
                            reason, rec = None, None
                            if source == "common-corpus":
                                lang, lic = canonical_language(row.get("language")), canonical_license(row.get("license"))
                                langs = {canonical_language(x) for x in languages.split(",") if x.strip()}
                                allowed = {canonical_license(x) for x in allow_licenses.split(",") if x.strip()}
                                if lang not in langs: reason = "language_not_selected"
                                elif lic not in allowed: reason = "license_not_on_allowlist_or_missing"
                                elif not row.get("identifier"): reason = "missing_source_identifier"
                                elif lic == "CC BY 4.0" and not (row.get("title") and row.get("creator")): reason = "cc_by_missing_attribution_metadata"
                                elif len(text) < 200: reason = "too_short"
                                elif len(text) > 500000: reason = "too_long"
                                else:
                                    ident = str(row.get("identifier"))
                                    rec = base_record(source, revision, scanned, text, lang, lic, ident if is_http_url(ident) else None,
                                        source_file=source_file, source_identifier=ident,
                                        source_url_candidate=("https://" + ident) if not is_http_url(ident) and "." in ident and " " not in ident else None,
                                        source_url_field_type=("http_url" if is_http_url(ident) else ("bare_domain_identifier" if "." in ident and " " not in ident else "opaque_collection_id")),
                                        collection=row.get("collection"), open_type=row.get("open_type"),
                                        title=row.get("title") if str(row.get("title") or "") != "None" else None,
                                        creator=row.get("creator") if str(row.get("creator") or "") != "None" else None,
                                        source_date=str(row.get("date") or ""), source_token_count=row.get("token_count"),
                                        license_scope="common_corpus_document_metadata_upstream_collection_unverified",
                                        rights_basis="common_corpus_per_row_license_field_requires_collection_audit")
                            elif source.startswith("wikipedia") or source.startswith("wikisource"):
                                lang = "ja" if source.endswith("-ja") else "zh"
                                url_val = row.get("url")
                                label = "CC BY-SA 4.0 / GFDL (project terms; dataset card lists CC BY-SA 3.0 and GFDL)"
                                rec = base_record(source, revision, scanned, text, lang, label, url_val,
                                    source_file=source_file, title=row.get("title"), page_id=str(row.get("id")),
                                    work_group_id=f"{source}_page_{row.get('id')}",
                                    creator="Japanese Wikipedia contributors" if source.endswith("-ja") else "Wikipedia contributors",
                                    license_scope="share_alike_and_project_terms_version_review_required", verified_license_scope=False,
                                    rights_basis="wikimedia_project_terms_not_dataset_card_tag_alone",
                                    attribution_text=f"{row.get('title')}, Wikimedia project, {url_val}, 詳細な変更履歴と貢献者は同ページ履歴を参照",
                                    content_domain="encyclopedia" if source.startswith("wikipedia") else "classical_or_digitized_books",
                                    upstream_min_length_chars=min_characters)
                            else:
                                lang = "ja" if source.endswith("-ja") else "zh"
                                if len(text) < 300: reason = "too_short"
                                elif float(row.get("language_score") or 0) < 0.65: reason = "fasttext_language_score_below_0_65"
                                else:
                                    rec = base_record(source, revision, scanned, text, lang, "ODC-BY-1.0", row.get("url"),
                                        source_file=source_file, source_identifier=row.get("id"), source_date=row.get("date"),
                                        language_score=row.get("language_score"), minhash_cluster_size=row.get("minhash_cluster_size"),
                                        license_scope="odc_by_dataset_database_only_plus_common_crawl_tos_and_upstream_web_copyright",
                                        rights_basis="odc_by_covers_database_selection_not_necessarily_upstream_web_text", content_domain="web_crawl")
                            if source.startswith("wikipedia") or source.startswith("wikisource"):
                                lang_ratio = char_metrics(text, lang)["cjk_ratio"] + char_metrics(text, lang)["kana_ratio"]
                                if len(text) < min_characters: reason = "too_short"
                                elif lang_ratio < 0.35: reason = "script_ratio_mismatch"
                            if reason:
                                rejects[reason] += 1
                            elif emit(rec):
                                stop_reason = "max_documents"; break
                        if stop_reason:
                            break
                except BudgetExceeded as exc:
                    stop_reason = "max_download_bytes"
                    stream_stats["budget_message"] = str(exc)

            elif source in {"chinese-webtext2", "chinese-c4", "aozora-clean", "llm-jp-kaken"}:
                if source == "chinese-webtext2":
                    source_file = f"ChineseWebText2.0/part-{shard_index + 1:04d}.jsonl.gz"
                    url = hf_url(hf_base_url, "CASIA-LM/ChineseWebText2.0", "resolve", revision, source_file)
                    it = iter_gz_jsonl_url(url, max_bytes, max_scan_rows, session, stream_stats)
                elif source == "chinese-c4":
                    source_file = f"data/chinese-c4-{shard_index:04d}-of-0096.jsonl.zst"
                    url = hf_url(hf_base_url, "shjwudp/chinese-c4", "resolve", revision, source_file)
                    it = iter_zst_jsonl_url(url, max_bytes, max_scan_rows, session, stream_stats)
                elif source == "aozora-clean":
                    source_file = "aozorabunko-dedupe-clean.jsonl.gz"
                    url = hf_url(hf_base_url, "globis-university/aozorabunko-clean", "resolve", revision, source_file)
                    it = iter_gz_jsonl_url(url, max_bytes, max_scan_rows, session, stream_stats)
                else:
                    source_file = "ja/kaken/kaken-v1-train.jsonl.gz"
                    url = f"https://gitlab.llm-jp.nii.ac.jp/datasets/llm-jp-corpus-v3/-/raw/{revision}/{source_file}"
                    it = iter_gz_jsonl_url(url, max_bytes, max_scan_rows, session, stream_stats)
                opts["source_file"] = source_file
                for row in it:
                    scanned += 1
                    opts["_row_index"] = scanned
                    reason, rec = None, None
                    if source == "chinese-webtext2":
                        rec, reason = inspect_chinese_webtext2(row, opts)
                    elif source == "chinese-c4":
                        text = normalize_text(row.get("text", ""))
                        m = char_metrics(text, "zh")
                        if m["cjk_char_count"] < min_cjk or len(text) < min_characters: reason = "cjk_or_length_below_threshold"
                        elif row.get("content_language") and not str(row.get("content_language")).startswith("zho"): reason = "content_language_not_zho"
                        else:
                            rec = base_record(source, revision, scanned, text, "zh", "CC BY 4.0", row.get("url"),
                                source_file=source_file, dataset_card_license="CC BY 4.0", source_timestamp=row.get("timestamp"),
                                content_language_reported=row.get("content_language"),
                                license_scope="dataset_card_only_common_crawl_upstream_web_copyright_unverified",
                                rights_basis="cc_by_4_0_dataset_label_not_verified_per_crawled_webpage", content_domain="web_crawl")
                    elif source == "aozora-clean":
                        rec, reason = inspect_aozora(row, opts)
                    else:
                        text = normalize_text(row.get("text", ""))
                        m = char_metrics(text, "ja")
                        if len(text) < 300 or (m["cjk_ratio"] + m["kana_ratio"]) < 0.4: reason = "kaken_length_or_script_gate"
                        else:
                            rec = base_record(source, revision, scanned, text, "ja", "CC BY 4.0", None,
                                source_file=source_file, dataset_card_license="CC BY 4.0",
                                license_scope="dataset_card_cc_by_4_0_but_row_has_only_text_and_no_project_url; pre2015_report_exceptions",
                                rights_basis="llm_jp_readme_kaken_license_with_missing_row_level_provenance",
                                content_domain="research_abstracts", upstream_field_warning="Row keys were only text; README promised meta with document id/url")
                    if reason:
                        rejects[reason] += 1
                    elif emit(rec):
                        stop_reason = "max_documents"; break
                network_bytes = stream_stats.get("compressed_bytes_read", 0)
                stop_reason = stop_reason or stream_stats.get("stop_reason") or "unknown"

            elif source in {"react-zh-docs", "react-ja-docs"}:
                source_file = "repository_markdown_documents"
                repo_name = "reactjs/ja.react.dev" if source == "react-ja-docs" else "reactjs/zh-hans.react.dev"
                lang_code = "ja" if source == "react-ja-docs" else "zh"
                raw_zip = load_repo_zip(f"https://codeload.github.com/{repo_name}/zip/{revision}", max_bytes, session)
                network_bytes = len(raw_zip)
                z = zipfile.ZipFile(io.BytesIO(raw_zip))
                lic_names = [n for n in z.namelist() if n.endswith("/LICENSE-DOCS.md") and "/node_modules/" not in n]
                if len(lic_names) != 1:
                    raise RuntimeError(f"Expected exactly one LICENSE-DOCS.md, got {lic_names}")
                if "Attribution 4.0 International" not in z.read(lic_names[0]).decode("utf-8", errors="replace")[:500]:
                    raise RuntimeError("LICENSE-DOCS.md header is not the expected CC BY 4.0 text")
                prefix = lic_names[0][:-len("LICENSE-DOCS.md")]
                candidates = []
                for n in sorted(z.namelist()):
                    if n.startswith(prefix + "src/content/") and (n.endswith(".md") or n.endswith(".mdx")):
                        rel = n[len(prefix):]
                        if not any(part in rel for part in ("__tests__", "eslint-local-rules", "/fixtures/")):
                            candidates.append((n, rel))
                for n, rel in candidates:
                    scanned += 1
                    if scanned > max_scan_rows:
                        stop_reason = "max_scan_rows"; break
                    md, title = strip_frontmatter(z.read(n).decode("utf-8", errors="replace"))
                    m = char_metrics(md, "zh")
                    reason = None
                    ja_ratio = (m["cjk_char_count"] + m["hiragana_count"] + m["katakana_count"]) / max(1, len(md))
                    if len(md) < 600: reason = "too_short_after_stripping_frontmatter"
                    elif source == "react-zh-docs" and m["cjk_char_count"] < 200: reason = "insufficient_chinese_prose"
                    elif source == "react-ja-docs" and (ja_ratio < 0.35 or m["kana_ratio"] < 0.05): reason = "insufficient_natural_japanese_prose"
                    elif m["code_fence_char_ratio"] > 0.35: reason = "code_block_dominant_document_keep_code_separate"
                    if reason:
                        rejects[reason] += 1
                    else:
                        source_url = f"https://github.com/{repo_name}/blob/{revision}/{rel}"
                        creator_str = "React 日本語ドキュメント翻訳者および貢献者（履歴を参照）" if source == "react-ja-docs" else "React 中文文档译者及仓库贡献者（完整名单见文件历史）"
                        attr_str = (f"{title or Path(rel).stem} — React 日本語ドキュメント (CC BY 4.0)、出典: {source_url}（プレーンテキスト化のため編集）" if source == "react-ja-docs" else f"{title or Path(rel).stem} — React 中文文档 (CC BY 4.0)，来源：{source_url}，已进行纯文本清理")
                        rec = base_record(source, revision, scanned, md, lang_code, "CC BY 4.0", source_url,
                            source_file=rel, dataset_card_license=None,
                            license_scope="explicit_repository_content_license_cc_by_4_0_in_LICENSE_DOCS_MD_excluding_images",
                            verified_license_scope=True, license_url="https://creativecommons.org/licenses/by/4.0/",
                            rights_basis="explicit_LICENSE_DOCS_MD_scope_text_except_images_excluded",
                            title=title or Path(rel).stem, creator=creator_str, attribution_text=attr_str,
                            work_group_id=f"{source}_{rel}", training_pool="technical_docs_text", content_domain="technical_documentation")
                        if emit(rec):
                            stop_reason = "max_documents"; break

            elif source == "chinese-wikibooks-dump":
                source_file = "zhwikibooks-latest-pages-articles.xml.bz2"
                url = f"https://dumps.wikimedia.org/zhwikibooks/latest/{source_file}"
                resp = session.get(url, stream=True, timeout=(20, 90))
                resp.raise_for_status()
                reader = BoundedReader(resp.raw, max_bytes)
                bzf = bz2.BZ2File(reader)
                try:
                    try:
                        for _event, elem in ET.iterparse(bzf, events=("end",)):
                            if not elem.tag.endswith("page"):
                                continue
                            def child_text(local):
                                for ch in elem:
                                    if ch.tag.endswith(local):
                                        return ch.text or ""
                                return ""
                            ns, title, pid = child_text("ns"), child_text("title"), child_text("id")
                            rev_id, text_raw, ts = None, "", None
                            for ch in elem:
                                if ch.tag.endswith("revision"):
                                    for g in ch:
                                        if g.tag.endswith("id"): rev_id = g.text
                                        elif g.tag.endswith("text"): text_raw = g.text or ""
                                        elif g.tag.endswith("timestamp"): ts = g.text
                            has_redirect = any(c.tag.endswith("redirect") for c in elem)
                            elem.clear()
                            scanned += 1
                            if ns != "0" or has_redirect:
                                rejects["non_article_namespace_or_redirect"] += 1
                            else:
                                text = normalize_text(text_raw)
                                m = char_metrics(text, "zh")
                                if len(text) < 1200 or m["cjk_char_count"] < 300:
                                    rejects["too_short_or_non_chinese_dump_entry"] += 1
                                else:
                                    page_url = f"https://zh.wikibooks.org/w/index.php?oldid={rev_id}" if rev_id else f"https://zh.wikibooks.org/wiki/{quote(title)}"
                                    rec = base_record(source, revision or "latest-dump-at-run-time", scanned, text, "zh",
                                        "CC BY-SA 4.0 / GFDL (project terms review)", page_url, source_file=source_file,
                                        title=title, page_id=pid, revision_id=rev_id, source_timestamp=ts,
                                        work_group_id=f"zhwikibooks_page_{pid}", creator="中文维基教科书贡献者（具体版本历史见来源 URL）",
                                        license_scope="share_alike_gfdl_project_terms_and_page_level_review_required", verified_license_scope=False,
                                        content_domain="open_textbook_or_course_text",
                                        attribution_text=f"{title}，中文维基教科书，{page_url}（按项目条款及页面历史标注）")
                                    if emit(rec):
                                        stop_reason = "max_documents"; break
                            if stop_reason or scanned >= max_scan_rows or reader.bytes_read >= max_bytes:
                                stop_reason = stop_reason or ("max_scan_rows" if scanned >= max_scan_rows else "max_download_bytes")
                                break
                    except BudgetExceeded:
                        stop_reason = "max_download_bytes"
                    except (EOFError, OSError) as exc:
                        stop_reason = "stream_budget_or_block_boundary_close"
                        stream_stats["stream_note"] = type(exc).__name__
                finally:
                    network_bytes = reader.bytes_read
                    try:
                        bzf.close()
                    except Exception:
                        pass
                    resp.close()
            else:
                raise ValueError(f"Unknown source: {source}")
    finally:
        session.close()

    if not stop_reason and source in DEFAULT_PATHS:
        stop_reason = "source_exhausted_default_shard"
    manifest = {
        "created_at_utc": utc_now(), "pipeline_version": f"corpus-seed-{VERSION}",
        "collector": source, "dataset_source": SOURCE_NAMES.get(source, source),
        "dataset_page": DATASET_PAGES.get(source, "https://dumps.wikimedia.org/zhwikibooks/"),
        "revision_pinned": revision or None, "source_file": source_file,
        "hf_base_url_used": hf_base_url if source not in {"react-zh-docs", "react-ja-docs", "llm-jp-kaken", "chinese-wikibooks-dump"} else None,
        "limits": {"max_documents": max_documents, "max_scan_rows": max_scan_rows, "max_download_mb": max_download_mb},
        "rows_scanned_emitted_or_rejected_records": scanned, "documents_emitted": emitted,
        "network_bytes_read": network_bytes, "stop_reason": stop_reason or "max_documents_or_completed",
        "stream_stats": stream_stats, "rejection_counts": dict(rejects), "output_file": str(output),
        "output_file_sha256": __import__("hashlib").sha256(output.read_bytes()).hexdigest(),
        "all_records_quarantine_unapproved": True, "writes_to_data_raw": False, "catalog_csv_sha256": catalog_csv_sha256,
        "caveats": ["Collector success is not legal authorization or final quality approval.",
                    "All emitted documents remain in quarantine with split=null and unapproved status."],
    }
    write_json(manifest_path, manifest)
    return manifest


def cli_main(default_source: str | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=list(SOURCE_NAMES) + ["chinese-wikibooks-dump"], default=default_source)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--max-documents", type=int, default=100)
    ap.add_argument("--max-scan-rows", type=int, default=10000)
    ap.add_argument("--max-download-mb", type=int, default=128)
    ap.add_argument("--hf-base-url", default="https://huggingface.co")
    ap.add_argument("--languages", default="en,zh,ja")
    ap.add_argument("--allow-licenses", default="CC0-1.0,CC BY 4.0")
    ap.add_argument("--shard-index", type=int, default=0)
    ap.add_argument("--quality-threshold", type=float, default=0.90)
    ap.add_argument("--toxicity-threshold", type=float, default=0.01)
    ap.add_argument("--min-characters", type=int, default=200)
    ap.add_argument("--min-cjk", type=int, default=80)
    ap.add_argument("--revision")
    ap.add_argument("--catalog-csv", type=Path)
    ap.add_argument("--include-old-script", action="store_true")
    args = ap.parse_args()
    if not args.source:
        ap.error("--source is required")
    m = run_collect(args.source, args.output, args.manifest,
        max_documents=args.max_documents, max_scan_rows=args.max_scan_rows,
        max_download_mb=args.max_download_mb, hf_base_url=args.hf_base_url,
        languages=args.languages, allow_licenses=args.allow_licenses, shard_index=args.shard_index,
        quality_threshold=args.quality_threshold, toxicity_threshold=args.toxicity_threshold,
        min_characters=args.min_characters, min_cjk=args.min_cjk, revision=args.revision,
        catalog_csv=args.catalog_csv, include_old_script=args.include_old_script)
    print(json.dumps({"collector": m["collector"], "emitted": m["documents_emitted"], "scanned": m["rows_scanned_emitted_or_rejected_records"], "stop_reason": m["stop_reason"], "rejects": m["rejection_counts"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli_main())
