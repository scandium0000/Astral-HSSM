#!/usr/bin/env python3
"""Multidimensional audit of quarantine JSONL with redacted-only review exports."""
from __future__ import annotations

import argparse
import collections
import json
import statistics
from pathlib import Path

from corpus_core import (
    VERSION, char_metrics, ensure_not_data_raw, evaluate_record, is_http_url,
    near_duplicate_pairs, redact_pii, scan_pii, sha256_text, utc_now, write_json,
)

ROOT = Path(__file__).resolve().parents[1]


def percentile(values: list[int], q: float) -> int:
    if not values:
        return 0
    s = sorted(values)
    return s[min(len(s) - 1, max(0, int(round((len(s) - 1) * q))))]


def proxy_scores(metrics: dict, lang: str, boiler_n: int, near_n: int, is_tech_doc: bool = False, is_speech_fragment: bool = False) -> dict:
    integrity = 5.0
    integrity -= min(3.0, metrics["mojibake_hit_count"] + metrics["replacement_char_count"])
    integrity -= 1.5 if (is_speech_fragment or metrics["ends_with_clause_connector"]) else 0
    integrity -= 1.0 if metrics["char_count"] < 500 else 0
    nat = 5.0
    if lang == "zh":
        nat -= max(0.0, ((0.15 if is_tech_doc else 0.45) - metrics["cjk_ratio"]) * 10)
    elif lang == "ja":
        nat -= max(0.0, (0.40 - (metrics["cjk_ratio"] + metrics["kana_ratio"])) * 8)
    else:
        nat -= max(0.0, (0.55 - metrics["ascii_alpha_ratio"]) * 8)
    nat -= min(2.0, metrics["mojibake_hit_count"] * 0.5)
    density = 4.5 - min(2.5, boiler_n * 0.9) - min(2.0, metrics["shingle_repeat_ratio"] * 4)
    density -= 1.2 if metrics["char_count"] < 500 else 0
    coherence = 4.0 - (1.5 if (is_speech_fragment or metrics["ends_with_clause_connector"]) else 0) - (0.6 if metrics["mean_paragraph_chars"] < 18 else 0)
    if metrics["sentence_count"] == 0 and metrics["char_count"] > 800:
        coherence -= 1.0
    clamp = lambda x: round(max(1.0, min(5.0, x)), 2)
    return {
        "1_text_integrity_score": clamp(integrity),
        "2_language_naturalness_proxy_score": clamp(nat),
        "3_information_density_score": clamp(density),
        "4_semantic_coherence_proxy_score": clamp(coherence),
        "note": "Scores 1-4 are heuristic screening proxies, not human fluency or factuality judgments.",
    }


def load_jsonl_files(inputs: list[Path]) -> list[tuple[Path, list[dict], list[str]]]:
    files: list[Path] = []
    for inp in inputs:
        if inp.is_dir():
            files.extend(sorted(p for p in inp.rglob("*.jsonl") if p.is_file()))
        elif inp.is_file() and inp.suffix == ".jsonl":
            files.append(inp)
    files = sorted(set(p.resolve() for p in files))
    groups = []
    for p in files:
        rows, errors = [], []
        for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                if isinstance(r, dict):
                    rows.append(r)
            except Exception as exc:
                errors.append(f"line {lineno}: {type(exc).__name__}")
        groups.append((p, rows, errors))
    return groups


def run_audit(inputs: list[Path], output_dir: Path, report_dir: Path,
              policy_a_sources: set[str] | None = None, near_threshold: float = 0.5) -> dict:
    policy_a_sources = policy_a_sources or set()
    output_dir = ensure_not_data_raw(output_dir)
    report_dir = ensure_not_data_raw(report_dir)
    if "quarantine" in output_dir.parts:
        raise ValueError(f"Audit export directory must not be inside raw data/quarantine: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    for stale in output_dir.glob("*.jsonl"):
        stale.unlink()
    groups = load_jsonl_files(inputs)
    all_hashes: dict[str, tuple[int, int]] = {}
    summary_groups = []
    sample_bank = []
    global_tiers = collections.Counter()
    global_status = collections.Counter()
    total_records = 0

    for group_idx, (path, rows, parse_errors) in enumerate(groups):
        texts = [str(r.get("text", "")) for r in rows]
        near_pairs, clusters = near_duplicate_pairs(texts, threshold=near_threshold)
        max_sim: dict[int, float] = collections.defaultdict(float)
        for a, b, sim in near_pairs:
            max_sim[a] = max(max_sim[a], sim); max_sim[b] = max(max_sim[b], sim)

        rel_name = f"{group_idx:02d}_{path.parent.name}_{path.stem}.jsonl"
        out_path = output_dir / rel_name
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tier_counts, status_counts = collections.Counter(), collections.Counter()
        pii_types, domain_counts, collection_counts = collections.Counter(), collections.Counter(), collections.Counter()
        lens, cjk_ratios, kana_ratios = [], [], []
        url_ok = boiler_n = trunc_n = moji_n = exact_n = near_doc_n = 0
        dim_sums = collections.defaultdict(float)
        examples = []

        with out_path.open("w", encoding="utf-8", newline="\n") as out:
            for i, rec in enumerate(rows):
                raw_text = str(rec.get("text", ""))
                norm_sha = sha256_text(" ".join(raw_text.split()))
                exact_dup = norm_sha in all_hashes
                if exact_dup:
                    exact_n += 1
                else:
                    all_hashes[norm_sha] = (group_idx, i)

                lang = str(rec.get("language") or "")
                metrics = char_metrics(raw_text, lang)
                findings = scan_pii(raw_text)
                redacted_text, red_types = redact_pii(raw_text)
                for rt in red_types:
                    pii_types[rt] += 1
                near_cluster_size = len(clusters.get(i, []))
                if near_cluster_size > 1:
                    near_doc_n += 1
                ds_label = str(rec.get("source_dataset") or rec.get("source") or "")
                policy_flag = ds_label in policy_a_sources
                tier, qstatus, reasons = evaluate_record(rec, metrics, findings, exact_dup, near_cluster_size, policy_flag)
                if metrics["mean_paragraph_chars"] < 22 and rec.get("origin_type") == "human_authored_ai_assisted_edit":
                    reasons.append("short_paragraph_dialogue_driven_style_note")
                is_tech_doc = rec.get("training_pool") == "technical_docs_text" or rec.get("content_domain") == "technical_documentation"
                is_speech_frag = rec.get("collection") == "VoxPopuli"
                scores = proxy_scores(metrics, lang, len(metrics["boilerplate_phrases"]), near_cluster_size, is_tech_doc, is_speech_frag)
                dims = {
                    "1_文本完整性": scores["1_text_integrity_score"],
                    "2_语言自然度": scores["2_language_naturalness_proxy_score"],
                    "3_信息密度": scores["3_information_density_score"],
                    "4_语义连贯性代理分": scores["4_semantic_coherence_proxy_score"],
                    "5_领域覆盖": rec.get("content_domain") or rec.get("collection") or "unclassified",
                    "6_重复率": {"exact_duplicate": exact_dup, "near_cluster_size": near_cluster_size, "max_near_jaccard_5gram": round(max_sim.get(i, 0.0), 4)},
                    "7_事实可靠性": "not_automatically_fact_checked_source_context_only",
                    "8_隐私风险": ("pattern_detected_redacted_in_audit_copy" if findings else "no_heuristic_hit_not_full_pii_certification"),
                    "9_来源可追溯性": ("http_source_url_and_pinned_revision" if is_http_url(rec.get("source_url")) else "missing_or_non_http_document_source_url"),
                    "10_许可证风险": ("author_self_attestation_rights_review_pending" if tier == "B" else ("source_specific_scope_verified_machine_checks_only" if rec.get("verified_license_scope") is True else "license_scope_or_upstream_rights_unresolved")),
                }
                for k in ("1_文本完整性", "2_语言自然度", "3_信息密度", "4_语义连贯性代理分"):
                    dim_sums[k] += dims[k]

                out_rec = dict(rec)
                out_rec.update({
                    "text": redacted_text, "cleaned_text_sha256": sha256_text(redacted_text),
                    "pre_redaction_normalized_text_sha256": norm_sha, "audit_input_file": str(path),
                    "audit_input_row": i + 1, "audit_copy_only": True, "pii_redaction_count": len(findings),
                    "pii_redaction_types": red_types, "eligibility_tier": tier, "quality_status": qstatus,
                    "review_reasons": reasons, "quality_dimensions": dims, "text_metrics": metrics,
                    "quality_screen_scores": scores, "training_approval_status": "unapproved_quarantine",
                    "quarantine_status": "quarantine_audit_copy_unapproved", "split": None,
                })
                out.write(json.dumps(out_rec, ensure_ascii=False, sort_keys=True) + "\n")

                tier_counts[tier] += 1; status_counts[qstatus] += 1
                global_tiers[tier] += 1; global_status[qstatus] += 1; total_records += 1
                lens.append(len(raw_text)); cjk_ratios.append(metrics["cjk_ratio"]); kana_ratios.append(metrics["kana_ratio"])
                url_ok += int(is_http_url(rec.get("source_url")))
                boiler_n += int(bool(metrics["boilerplate_phrases"]))
                trunc_n += int(not metrics["proper_ending"])
                moji_n += int(metrics["mojibake_hit_count"] > 0 or metrics["replacement_char_count"] > 0)
                domain_counts[str(dims["5_领域覆盖"])] += 1
                if rec.get("collection"):
                    collection_counts[str(rec["collection"])] += 1
                if i in {0, len(rows) // 4, len(rows) // 2, (3 * len(rows)) // 4, len(rows) - 1} or findings or near_cluster_size > 1:
                    examples.append({"record_id": rec.get("id"), "chapter_number": rec.get("chapter_number"),
                        "eligibility_tier": tier, "quality_status": qstatus, "reasons": reasons[:6],
                        "source_url": rec.get("source_url"), "license": rec.get("license"), "text_excerpt_redacted": redacted_text[:420]})

        n = max(1, len(rows))
        near_pair_count_in_group = sum(1 for a, b, _ in near_pairs)
        dup_rate = min(1.0, (exact_n + near_doc_n) / n)
        avg_dim = {k: round(v / n, 2) for k, v in dim_sums.items()}
        summary_groups.append({
            "input_file": str(path), "audit_copy_file": str(out_path), "records": len(rows), "parse_errors": parse_errors,
            "char_total": sum(lens), "char_mean": round(statistics.mean(lens), 1) if lens else 0,
            "char_median": statistics.median(lens) if lens else 0, "char_p10": percentile(lens, 0.1), "char_p90": percentile(lens, 0.9),
            "char_min": min(lens) if lens else 0, "char_max": max(lens) if lens else 0,
            "cjk_ratio_mean": round(statistics.mean(cjk_ratios), 4) if cjk_ratios else None,
            "kana_ratio_mean": round(statistics.mean(kana_ratios), 4) if kana_ratios else None,
            "exact_duplicate_records": exact_n, "near_duplicate_pairs_threshold_0_5": near_pair_count_in_group,
            "records_in_near_duplicate_clusters": near_doc_n, "combined_exact_or_near_duplicate_rate": round(dup_rate, 4),
            "documents_with_boilerplate_phrases": boiler_n, "documents_without_sentence_end_punctuation": trunc_n,
            "documents_with_mojibake_markers": moji_n,
            "documents_with_raw_pii_pattern_hits": sum(1 for r in rows if scan_pii(str(r.get("text", "")))),
            "pii_redaction_types_record_counts": dict(pii_types), "http_source_url_records": url_ok,
            "eligibility_tier_counts": dict(tier_counts), "quality_status_counts": dict(status_counts),
            "mean_dimension_scores_1_to_4": avg_dim, "domain_distribution": dict(domain_counts), "collection_distribution": dict(collection_counts),
        })
        sample_bank.append({"input_file": str(path), "samples": examples[:24]})

    overall = {
        "generated_at_utc": utc_now(), "audit_version": VERSION, "inputs": [str(p) for p in inputs],
        "total_records_audited": total_records, "total_eligibility_tier_counts": dict(global_tiers),
        "total_quality_status_counts": dict(global_status),
        "eligibility_tier_meaning": {
            "A": "Machine-checkable source-specific scope criteria passed; human final approval STILL required and data remains in quarantine.",
            "B": "User original / author-claimed authorized data with recorded AI assistance; rights review required.",
            "C": "Manual review needed (traceability, upstream license, share-alike, quality, or PII scope).",
            "D": "Rejected/quarantined by severe quality, encoding, template or duplication checks."
        },
        "privacy_export_policy": "Exported audit copies have email/phone/validated-ID/Luhn patterns redacted. Raw input JSONL is never written to reports/.",
        "limitations": ["PII patterns are heuristic.", "Scores are screening proxies.", "No automated factual verification.", "A/B/C/D never moves files into data/raw."],
        "groups": summary_groups,
    }
    write_json(report_dir / "quality_audit_summary.json", overall)
    write_json(report_dir / "manual_review_samples.json", sample_bank)
    write_markdown_report(overall, report_dir / "data_quality_audit_report.zh-CN.md")
    return overall


def write_markdown_report(data: dict, path: Path) -> None:
    lines = [
        "# HSSM 语料质量审核报告（Corpus Seed v0.3）", "",
        f"- 生成时间（UTC）：`{data['generated_at_utc']}`",
        f"- 审核记录总数：**{data['total_records_audited']}**",
        f"- 总体分级分布：`{json.dumps(data['total_eligibility_tier_counts'], ensure_ascii=False)}`",
        f"- 总体质量状态：`{json.dumps(data['total_quality_status_counts'], ensure_ascii=False)}`", "",
        "> A 类仅表示机器可核验条件满足、值得人工终审；所有数据仍在 quarantine。导出副本已做启发式 PII 脱敏。", "",
        "| 输入来源 | 条数 | 总字符 | 平均/P50/P90 字符 | 精确/近似重复率 | 正文URL HTTP | PII模式命中 | 分层 A/B/C/D |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: | --- |",
    ]
    for g in data["groups"]:
        tc = g["eligibility_tier_counts"]
        lines.append(f"| `{g['input_file']}` | {g['records']} | {g['char_total']:,} | {g['char_mean']:.0f} / {g['char_median']:.0f} / {g['char_p90']} | {g['combined_exact_or_near_duplicate_rate']:.2%} | {g['http_source_url_records']}/{g['records']} | {g['documents_with_raw_pii_pattern_hits']} | {tc.get('A',0)}/{tc.get('B',0)}/{tc.get('C',0)}/{tc.get('D',0)} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, action="append", required=True)
    ap.add_argument("--output-dir", type=Path, default=ROOT / "reports/redacted_quarantine")
    ap.add_argument("--report-dir", type=Path, default=ROOT / "reports")
    ap.add_argument("--policy-a-source", action="append", default=[])
    args = ap.parse_args()
    data = run_audit(args.input, args.output_dir, args.report_dir, set(args.policy_a_source))
    print(json.dumps({"records": data["total_records_audited"], "tiers": data["total_eligibility_tier_counts"], "status": data["total_quality_status_counts"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
