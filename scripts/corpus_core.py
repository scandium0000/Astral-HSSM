#!/usr/bin/env python3
"""Shared, dependency-light helpers for HSSM Corpus Seed v0.3.

Safety contract: collectors only write quarantine records. No helper in this module
will accept a destination inside a data/raw directory.
"""
from __future__ import annotations

import collections
import gzip
import hashlib
import json
import math
import re
import unicodedata
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote, urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

VERSION = "0.3.0"
DATASET_LICENSE_URLS = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "ODC-BY-1.0": "https://opendatacommons.org/licenses/by/1-0/",
    "Apache-2.0": "https://www.apache.org/licenses/LICENSE-2.0",
}

LANG_MAP = {
    "en": "en", "eng": "en", "english": "en",
    "zh": "zh", "zho": "zh", "chi": "zh", "chinese": "zh", "cmn": "zh", "zh-cn": "zh", "zh-hans": "zh",
    "ja": "ja", "jpn": "ja", "japanese": "ja",
    "fr": "fr", "french": "fr", "de": "de", "german": "de", "es": "es", "spanish": "es",
}
LANG_ALIASES_LICENSE = {
    "cc0": "CC0-1.0", "cc010": "CC0-1.0", "cc0 1.0": "CC0-1.0",
    "cc0-1.0": "CC0-1.0", "cc0-10": "CC0-1.0", "publicdomainzero10": "CC0-1.0",
    "ccby4": "CC BY 4.0", "ccby40": "CC BY 4.0", "cc by 4.0": "CC BY 4.0", "cc-by-4.0": "CC BY 4.0",
    "ccby30": "CC BY 3.0", "cc-by-3.0": "CC BY 3.0",
    "ccby-sa40": "CC BY-SA 4.0", "cc-by-sa-4.0": "CC BY-SA 4.0", "cc by-sa 4.0": "CC BY-SA 4.0",
    "ccby-sa30": "CC BY-SA 3.0", "cc-by-sa-3.0": "CC BY-SA 3.0",
    "odc-by": "ODC-BY-1.0", "odc by 1.0": "ODC-BY-1.0", "odc-by-1.0": "ODC-BY-1.0",
    "apache2": "Apache-2.0", "apache-2.0": "Apache-2.0", "apache license 2.0": "Apache-2.0",
    "mit": "MIT", "mit license": "MIT",
    "public domain": "Public Domain", "public domain mark": "Public Domain",
}

EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,63}")
CN_MOBILE_RE = re.compile(r"(?<!\d)(?:\+86[- ]?)?1[3-9]\d{9}(?!\d)")
INTL_PHONE_RE = re.compile(r"(?<!\d)\+\d{1,3}[- ]\d{1,4}[- ]\d{3,4}[- ]\d{3,4}(?!\d)")
LANDLINE_RE = re.compile(r"(?<![\w/-])(?:\+86[- ]?)?0\d{2,3}-\d{7,8}(?!\d)")
CN_ID_RE = re.compile(r"(?<!\d)\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)")
MOJIBAKE_RE = re.compile(r"\ufffd|锟斤拷|Ã[\x80-\xbfA-Za-z]|â€[\x80-\xbf\"“”]?")
HTML_TAG_RE = re.compile(r"</?[A-Za-z][^>]{0,120}>")
HTTP_URL_RE = re.compile(r"https?://[^\s<>\"'）】]+")

BOILERPLATE_PHRASES = (
    "skip to main content", "skip to content", "advertisement", "cookie policy",
    "点击这里", "关注我们", "更多精彩", "上一篇", "下一篇",
    "関連記事", "カテゴリ", "目次", "トップへ戻る",
)

ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_not_data_raw(path: str | Path) -> Path:
    resolved = Path(path).resolve()
    parts = resolved.parts
    for i in range(len(parts) - 1):
        if parts[i] == "data" and parts[i + 1] == "raw":
            raise ValueError(f"Refusing to write to data/raw: {resolved}")
    return resolved


def canonical_language(value: Any) -> str:
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    raw = str(value or "").strip().lower().replace("_", "-")
    if raw in LANG_MAP:
        return LANG_MAP[raw]
    base = raw.split("-")[0]
    return LANG_MAP.get(raw, LANG_MAP.get(base, base))


def canonical_license(value: Any) -> str:
    raw = str(value or "").strip()
    lower = raw.lower().rstrip("/")
    if "creativecommons.org/publicdomain/zero/" in lower:
        return "CC0-1.0"
    if "creativecommons.org/licenses/by-sa/4.0" in lower:
        return "CC BY-SA 4.0"
    if "creativecommons.org/licenses/by-sa/3.0" in lower:
        return "CC BY-SA 3.0"
    if "creativecommons.org/licenses/by/4.0" in lower:
        return "CC BY 4.0"
    compact = re.sub(r"[^a-z0-9. -]", "", lower).strip()
    if lower in LANG_ALIASES_LICENSE:
        return LANG_ALIASES_LICENSE[lower]
    if compact in LANG_ALIASES_LICENSE:
        return LANG_ALIASES_LICENSE[compact]
    key = re.sub(r"[^a-z0-9]+", "", lower)
    aliases_compact = {"cc010": "CC0-1.0", "ccby40": "CC BY 4.0", "ccby40": "CC BY 4.0", "ccby40": "CC BY 4.0",
                       "ccby40": "CC BY 4.0", "ccby40": "CC BY 4.0", "ccby4": "CC BY 4.0",
                       "apache20": "Apache-2.0", "odcby10": "ODC-BY-1.0"}
    return aliases_compact.get(key, raw)


def license_url(license_id: str) -> str | None:
    return DATASET_LICENSE_URLS.get(canonical_license(license_id))


def is_http_url(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        u = urlsplit(value)
        return u.scheme in {"http", "https"} and bool(u.hostname) and "." in u.hostname
    except ValueError:
        return False


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text or ""))
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text = ZERO_WIDTH_RE.sub("", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()


def make_session() -> requests.Session:
    s = requests.Session()
    retry = Retry(total=3, connect=3, read=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.mount("http://", HTTPAdapter(max_retries=retry))
    s.headers.update({"User-Agent": f"Astral-HSSM-Corpus-Seed/{VERSION} (small quarantine pilot)"})
    return s


class BudgetExceeded(RuntimeError):
    pass


class BoundedReader:
    """File-like wrapper that enforces a maximum number of bytes read from the network."""
    def __init__(self, raw: Any, max_bytes: int):
        self.raw = raw
        self.max_bytes = int(max_bytes)
        self.bytes_read = 0

    def read(self, size: int = -1) -> bytes:
        if self.bytes_read >= self.max_bytes:
            raise BudgetExceeded(f"network byte budget reached: {self.max_bytes}")
        chunk = self.raw.read(size)
        self.bytes_read += len(chunk)
        if self.bytes_read > self.max_bytes:
            raise BudgetExceeded(f"network byte budget exceeded: {self.bytes_read} > {self.max_bytes}")
        return chunk

    def seek(self, offset: int, whence: int = 0):
        return self.raw.seek(offset, whence)

    def tell(self):
        return self.raw.tell()

    def seekable(self):
        return True

    def readable(self):
        return True

    @property
    def closed(self):
        return bool(getattr(self.raw, "closed", False))

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def close(self):
        return self.raw.close()


def iter_gz_jsonl_url(url: str, max_download_bytes: int, max_scan_rows: int,
                      session: requests.Session | None = None, stats: dict | None = None):
    s = session or make_session()
    stats = stats if stats is not None else {}
    stats.update(compressed_bytes_read=0, decompressed_bytes_read=0, malformed_json_rows=0, stop_reason=None)
    resp = s.get(url, stream=True, timeout=(20, 90))
    resp.raise_for_status()
    reader = BoundedReader(resp.raw, max_download_bytes)
    gz = gzip.GzipFile(fileobj=reader)
    rows = 0
    try:
        while rows < max_scan_rows:
            try:
                line = gz.readline()
            except BudgetExceeded as exc:
                stats["stop_reason"] = "max_download_bytes"
                stats["budget_message"] = str(exc)
                break
            except (EOFError, OSError, zlib.error) as exc:
                # Early close of a streaming gzip response can surface as a partial trailer read.
                if rows > 0:
                    stats["stop_reason"] = "stream_end_or_budget_close"
                    stats["stream_note"] = type(exc).__name__
                    break
                raise
            if not line:
                stats["stop_reason"] = "eof"
                break
            stats["decompressed_bytes_read"] += len(line)
            rows += 1
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    yield item
            except (json.JSONDecodeError, UnicodeDecodeError):
                stats["malformed_json_rows"] += 1
        if stats["stop_reason"] is None and rows >= max_scan_rows:
            stats["stop_reason"] = "max_scan_rows"
    finally:
        stats["compressed_bytes_read"] = reader.bytes_read
        try:
            gz.close()
        except Exception:
            pass
        resp.close()


def iter_zst_jsonl_url(url: str, max_download_bytes: int, max_scan_rows: int,
                       session: requests.Session | None = None, stats: dict | None = None):
    import zstandard
    s = session or make_session()
    stats = stats if stats is not None else {}
    stats.update(compressed_bytes_read=0, decompressed_bytes_read=0, malformed_json_rows=0, stop_reason=None)
    resp = s.get(url, stream=True, timeout=(20, 90))
    resp.raise_for_status()
    reader = BoundedReader(resp.raw, max_download_bytes)
    dctx = zstandard.ZstdDecompressor()
    rows = 0
    try:
        with dctx.stream_reader(reader) as zr:
            pending = b""
            while rows < max_scan_rows:
                try:
                    chunk = zr.read(256 * 1024)
                except BudgetExceeded as exc:
                    stats["stop_reason"] = "max_download_bytes"
                    stats["budget_message"] = str(exc)
                    break
                except zstandard.ZstdError as exc:
                    if rows > 0:
                        stats["stop_reason"] = "stream_end_or_budget_close"
                        stats["stream_note"] = str(exc)[:200]
                        break
                    raise
                if not chunk:
                    if pending.strip():
                        rows += 1
                        try:
                            item = json.loads(pending)
                            if isinstance(item, dict):
                                yield item
                        except Exception:
                            stats["malformed_json_rows"] += 1
                    stats["stop_reason"] = "eof"
                    break
                stats["decompressed_bytes_read"] += len(chunk)
                lines = (pending + chunk).split(b"\n")
                pending = lines.pop()
                for raw_line in lines:
                    rows += 1
                    if rows > max_scan_rows:
                        break
                    try:
                        item = json.loads(raw_line)
                        if isinstance(item, dict):
                            yield item
                    except Exception:
                        stats["malformed_json_rows"] += 1
                    if rows >= max_scan_rows:
                        break
            if stats["stop_reason"] is None and rows >= max_scan_rows:
                stats["stop_reason"] = "max_scan_rows"
    finally:
        stats["compressed_bytes_read"] = reader.bytes_read
        resp.close()


def iter_parquet_batches_range(url: str, max_download_bytes: int, batch_size: int = 100,
                               block_size: int = 2 * 1024 * 1024):
    """Yield (row_dicts, bytes_read_so_far) from selected Parquet files using HTTP Range.

    Avoids datasets.load_dataset repository-wide sibling enumeration, which can OOM
    on datasets with >10,000 Parquet files.
    """
    import fsspec
    import pyarrow.parquet as pq

    opened = fsspec.open(url, "rb", block_size=block_size)
    raw = opened.open()
    reader = BoundedReader(raw, max_download_bytes)
    try:
        pf = pq.ParquetFile(reader)
        for batch in pf.iter_batches(batch_size=batch_size, use_threads=False):
            yield batch.to_pylist(), reader.bytes_read
            if reader.bytes_read >= max_download_bytes:
                break
    finally:
        try:
            reader.close()
        except Exception:
            pass


def luhn_valid(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not (13 <= len(digits) <= 19):
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2:
            d *= 2
            total += d - 9 if d > 9 else d
        else:
            total += d
    return total % 10 == 0


def cn_id_checksum_valid(value: str) -> bool:
    if not re.fullmatch(r"\d{17}[\dXx]", value):
        return False
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check = "10X98765432"
    return check[sum(int(value[i]) * weights[i] for i in range(17)) % 11] == value[-1].upper()


def scan_pii(text: str) -> list[dict]:
    findings = []
    occupied: list[tuple[int, int]] = []

    def overlaps(span):
        return any(not (span[1] <= a or span[0] >= b) for a, b in occupied)

    for m in EMAIL_RE.finditer(text):
        domain = m.group(0).split("@", 1)[1].lower()
        if domain in {"example.com", "example.org", "example.net"}:
            continue
        occupied.append(m.span())
        kind = "institutional_or_public_email" if domain.endswith((".org", ".edu", ".gov", ".ac.jp", ".ac.cn")) else "email_contact"
        findings.append({"type": kind, "span": list(m.span()), "action": "redact_in_audit_copy"})
    for pattern, label in ((CN_MOBILE_RE, "mobile_phone"), (INTL_PHONE_RE, "international_phone"),
                           (LANDLINE_RE, "formatted_landline")):
        for m in pattern.finditer(text):
            context = text[max(0, m.start() - 24):min(len(text), m.end() + 8)]
            if re.search(r"10\.\d{4,9}/|\/s-$", context, re.I):
                continue
            if overlaps(m.span()):
                continue
            occupied.append(m.span())
            findings.append({"type": label, "span": list(m.span()), "action": "redact_in_audit_copy"})
    for m in CN_ID_RE.finditer(text):
        if cn_id_checksum_valid(m.group(0)) and not overlaps(m.span()):
            occupied.append(m.span())
            findings.append({"type": "cn_resident_id_checksum_valid", "span": list(m.span()), "action": "redact_in_audit_copy"})
    for m in re.finditer(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)", text):
        raw = m.group(0)
        compact = re.sub(r"\D", "", raw)
        if luhn_valid(raw) and not overlaps(m.span()):
            context = text[max(0, m.start() - 24):min(len(text), m.end() + 12)]
            compact = re.sub(r"\D", "", raw)
            if re.search(r"10\.\d{4,9}/|issn|isbn", context, re.I) or compact.startswith(("978", "979")):
                continue
            if len(compact) >= 18 and (" " not in raw and "-" not in raw):
                continue
            occupied.append(m.span())
            findings.append({"type": "luhn_card_number", "span": list(m.span()), "action": "redact_in_audit_copy"})
    findings.sort(key=lambda x: x["span"][0])
    return findings


def redact_pii(text: str) -> tuple[str, list[str]]:
    findings = scan_pii(text)
    if not findings:
        return text, []
    chars = list(text)
    types = []
    for f in reversed(findings):
        a, b = f["span"]
        repl = "[REDACTED_EMAIL]" if "email" in f["type"] else "[REDACTED_NUMBER]"
        chars[a:b] = list(repl)
        types.append(f["type"])
    return "".join(chars), sorted(set(types))


def char_metrics(text: str, language: str = "") -> dict:
    n = max(1, len(text))
    cjk = sum(0x4E00 <= ord(c) <= 0x9FFF for c in text)
    hira = sum(0x3040 <= ord(c) <= 0x309F for c in text)
    kata = sum(0x30A0 <= ord(c) <= 0x30FF for c in text)
    latin = sum(("a" <= c.lower() <= "z") for c in text)
    alnum = sum(c.isalnum() for c in text)
    paras = [p.strip() for p in text.splitlines() if p.strip()]
    sents = [s.strip() for s in re.split(r"[。！？!?]+|(?<=[.!?])\s+", text) if s.strip()]
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    line_counts = collections.Counter(lines)
    max_line_count = max(line_counts.values(), default=0)
    max_line_share = (max_line_count / max(1, len(lines))) if max_line_count >= 2 else 0.0
    # 8-char shingle repetition proxy (sampling stride keeps long books cheap).
    shingles = [text[i:i + 8] for i in range(0, max(0, len(text) - 7), 4)]
    shingle_repeat_ratio = 1.0 - len(set(shingles)) / len(shingles) if shingles else 0.0
    fence_chars = sum(len(m.group(0)) for m in re.finditer(r"```.*?```", text, flags=re.S))
    non_code = re.sub(r"```.*?```", "", text, flags=re.S)
    non_code = re.sub(r"`[^`\n]*`", "", non_code)
    markup_outside_code = len(HTML_TAG_RE.findall(non_code))
    low = text.lower()
    boiler = [p for p in BOILERPLATE_PHRASES if p in low]
    moji = len(MOJIBAKE_RE.findall(text))
    end_punct = tuple(".!?。！？…””’)'」』；;】》")
    return {
        "char_count": len(text),
        "cjk_char_count": cjk,
        "cjk_ratio": round(cjk / n, 4),
        "hiragana_count": hira,
        "katakana_count": kata,
        "kana_ratio": round((hira + kata) / n, 4),
        "ascii_alpha_ratio": round(latin / n, 4),
        "alnum_ratio": round(alnum / n, 4),
        "paragraph_count": len(paras),
        "mean_paragraph_chars": round(statistics_mean(len(p) for p in paras), 1),
        "sentence_count": len(sents),
        "mean_sentence_chars": round(statistics_mean(len(s) for s in sents), 1),
        "proper_ending": text.rstrip().endswith(end_punct),
        "ends_with_clause_connector": bool(re.search(r"(?:[,，、;；:：]\s*|\b(?:and|or|the|of|to|in|with)\s*|[的和与及或])$", text.rstrip(), flags=re.I)),
        "copyright_notice_present": bool(re.search(r"copyright|all rights reserved|著作権|版权所有", text, flags=re.I)),
        "replacement_char_count": text.count("\ufffd"),
        "mojibake_hit_count": moji,
        "html_tag_count": len(HTML_TAG_RE.findall(text)),
        "markup_outside_code_count": markup_outside_code,
        "boilerplate_phrases": boiler,
        "max_repeated_line_share": round(max_line_share, 4),
        "shingle_repeat_ratio": round(shingle_repeat_ratio, 4),
        "code_fence_char_ratio": round(fence_chars / n, 4),
    }


def statistics_mean(values: Iterable[int]) -> float:
    vals = list(values)
    return sum(vals) / len(vals) if vals else 0.0


def shingles_set(text: str, n: int = 5) -> set[int]:
    norm = re.sub(r"\s+", " ", text.lower())
    return {int.from_bytes(hashlib.blake2b(norm[i:i + n].encode("utf-8"), digest_size=8).digest(), "big")
            for i in range(max(0, len(norm) - n + 1))}


def near_duplicate_pairs(texts: list[str], threshold: float = 0.5, max_docs: int = 5000) -> tuple[list[tuple[int, int, float]], dict[int, list[int]]]:
    """Minhash LSH candidate generation + exact Jaccard confirmation.

    Returns (near pairs with Jaccard>=threshold, clusters of connected docs).
    Exact duplicates are handled separately by SHA-256.
    """
    n = min(len(texts), max_docs)
    sets = [shingles_set(t[:200000]) for t in texts[:n]]
    index: dict[tuple[int, int], list[int]] = collections.defaultdict(list)
    # Deterministic bottom-32 minhash signatures.
    sigs = []
    for s in sets:
        vals = sorted(s)[:32]
        sigs.append(vals)
        for pos, val in enumerate(vals):
            index[(pos, val)].append(len(sigs) - 1)
    cand: set[tuple[int, int]] = set()
    for ids in index.values():
        if len(ids) > 100:  # generic boilerplate shingle, not a useful candidate key
            continue
        for a_pos, a in enumerate(ids):
            for b in ids[a_pos + 1:]:
                cand.add((a, b) if a < b else (b, a))
    pairs = []
    adj: dict[int, set[int]] = collections.defaultdict(set)
    for a, b in sorted(cand):
        if not sets[a] or not sets[b]:
            continue
        jac = len(sets[a] & sets[b]) / len(sets[a] | sets[b])
        if jac >= threshold:
            pairs.append((a, b, round(jac, 4)))
            adj[a].add(b); adj[b].add(a)
    seen, clusters = set(), {}
    for start in sorted(adj):
        if start in seen:
            continue
        stack, comp = [start], []
        seen.add(start)
        while stack:
            cur = stack.pop(); comp.append(cur)
            for nxt in adj[cur]:
                if nxt not in seen:
                    seen.add(nxt); stack.append(nxt)
        for i in comp:
            clusters[i] = sorted(comp)
    return pairs, clusters


def evaluate_record(rec: dict, metrics: dict, pii_findings: list, exact_duplicate: bool,
                    near_cluster_size: int, policy_a_review_candidate: bool = False) -> tuple[str, str, list[str]]:
    """Return (eligibility tier A/B/C/D, quality_status, review_reasons)."""
    reasons: list[str] = []
    text = rec.get("text", "")
    lang = rec.get("language", "")
    is_author = rec.get("license") == "AUTHOR_CLAIMED_AUTHORIZED" or rec.get("origin_type") == "human_authored_ai_assisted_edit"

    if exact_duplicate:
        reasons.append("exact_duplicate")
        return "D", "quality_reject_duplicate", reasons
    if metrics["mojibake_hit_count"] >= 3 or metrics["replacement_char_count"] >= 3:
        reasons.append("severe_mojibake_or_encoding_damage")
        return "D", "quality_reject_encoding", reasons
    if metrics["shingle_repeat_ratio"] >= 0.65 or metrics["max_repeated_line_share"] >= 0.4:
        reasons.append("severe_internal_repetition_or_template")
        return "D", "quality_reject_repetition", reasons

    if is_author:
        if metrics["cjk_ratio"] < 0.3 or metrics["char_count"] < 800:
            reasons.append("novel_language_or_length_anomaly")
            return "C", "manual_review", reasons
        if pii_findings:
            reasons.append("contact_or_pii_pattern_found_redacted_in_audit_copy")
        return "B", "quality_screen_pass_pending_rights_review", reasons or ["author_self_attestation_and_ai_assist_scope_recorded"]

    if len(metrics["boilerplate_phrases"]) >= 2:
        reasons.append("web_boilerplate_navigation_residue")
    is_tech_doc = rec.get("training_pool") == "technical_docs_text" or rec.get("content_domain") == "technical_documentation"
    if rec.get("collection") == "VoxPopuli" and not metrics["proper_ending"]:
        reasons.append("speech_fragment_without_terminal_punctuation")
    elif metrics["ends_with_clause_connector"]:
        reasons.append("possible_truncated_ending")
    if metrics["char_count"] < 500:
        reasons.append("short_fragment_lt_500_chars")
    if lang == "zh" and not is_tech_doc and metrics["cjk_ratio"] < 0.45:
        reasons.append("low_chinese_cjk_ratio")
    elif lang == "zh" and is_tech_doc and metrics["cjk_ratio"] < 0.12:
        reasons.append("very_low_chinese_ratio_even_for_technical_doc")
    if lang == "ja" and (metrics["cjk_ratio"] + metrics["kana_ratio"]) < 0.45:
        reasons.append("low_japanese_script_ratio")
    if near_cluster_size > 1:
        reasons.append(f"near_duplicate_template_cluster_size_{near_cluster_size}")
    if pii_findings:
        reasons.append("pii_pattern_requires_review_even_if_audit_copy_redacted")

    license_scope = str(rec.get("license_scope", "")).lower()
    unresolved_license = (rec.get("verified_license_scope") is not True or
                          any(k in license_scope for k in ("dataset_card_only", "unresolved", "mixed", "upstream_unverified", "share_alike")))
    if unresolved_license:
        reasons.append("license_scope_or_upstream_rights_not_fully_verified")
    if not is_http_url(rec.get("source_url")):
        reasons.append("missing_verifiable_http_source_url")
    if not rec.get("creator") and rec.get("verified_license_scope") is True and str(rec.get("license", "")).startswith("CC BY"):
        reasons.append("cc_by_attribution_creator_missing")

    severe_quality = ("web_boilerplate_navigation_residue" in reasons and len(metrics["boilerplate_phrases"]) >= 3) or (
        len(reasons) >= 5 and metrics["char_count"] < 1000)
    if severe_quality:
        return "D", "quality_reject_template_or_fragment", reasons

    # A is only a review-priority class for pre-cleared license scope sources; it is never auto-approval.
    script_a_ok = ((metrics["cjk_ratio"] + metrics["kana_ratio"]) >= 0.45 if lang == "ja" else metrics["cjk_ratio"] >= 0.25)
    a_tech_markup_ok = (not is_tech_doc) or (script_a_ok and metrics.get("markup_outside_code_count", 999) <= 20)
    if not reasons and a_tech_markup_ok and policy_a_review_candidate and rec.get("verified_license_scope") is True and is_http_url(rec.get("source_url")):
        return "A", "candidate_for_human_final_approval_not_in_data_raw", ["meets_machine_checks_for_source_specific_policy; still unapproved in quarantine"]
    # Pure technical/quality note on otherwise clear scope should not force rejection to D, but stays C.
    return "C", "manual_review", reasons or ["manual_sample_and_rights_review_required"]


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def wiki_oldid_url(base_wiki: str, revision_id: Any) -> str:
    return f"{base_wiki}/w/index.php?oldid={revision_id}" if revision_id else base_wiki
