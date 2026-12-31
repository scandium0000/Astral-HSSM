from __future__ import annotations
import csv
import json
from pathlib import Path

import pytest

import corpus_core as cc
import collectors as col
from validate_corpus import validate_files


def valid_text_zh(n=1200):
    topics = ["版本记录", "输入样本", "权限边界", "异常处理", "供电监测", "数据校验", "设备校准", "结果归档", "接口测试", "风险评估"]
    parts = [f"在实验室第{i}项检查中，研究人员围绕{topics[i % len(topics)]}整理独立观察记录，并核对样本编号与测量条件。" for i in range(200)]
    return "".join(parts)[:n] + "。"


def valid_text_ja(n=1200):
    topics = ["測定条件", "校正手順", "資料管理", "電源確認", "結果検証", "安全確認", "標本記録", "再現試験"]
    parts = [f"研究記録の第{i}節では、{topics[i % len(topics)]}を詳しく確認し、担当者ごとの観測値を比較して差異の理由を検討する。" for i in range(200)]
    return "".join(parts)[:n] + "。"


def base_cand(**kw):
    d = {
        "id": "x1", "text": valid_text_zh(), "source": "test", "source_dataset": "test",
        "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "language": "zh", "origin_type": "third_party_published_text", "source_url": "https://example.com/doc/1",
        "creator": "Example Authors", "title": "Example", "verified_license_scope": True,
        "license_scope": "verified_explicit_license_scope", "split": None,
        "cleaned_text_sha256": cc.sha256_text(valid_text_zh()),
    }
    d.update(kw)
    return d


def test_language_full_name_mapping_fixes_v02_bug():
    assert cc.canonical_language("English") == "en"
    assert cc.canonical_language("Japanese") == "ja"
    assert cc.canonical_language("Chinese") == "zh"
    assert cc.canonical_language("zh-CN") == "zh"


def test_license_url_and_labels():
    assert cc.canonical_license("https://creativecommons.org/licenses/by/4.0/") == "CC BY 4.0"
    assert cc.canonical_license("MIT License") == "MIT"
    assert cc.license_url("CC BY 4.0").startswith("https://creativecommons.org/")


def test_safe_output_refuses_data_raw(tmp_path):
    with pytest.raises(ValueError):
        cc.ensure_not_data_raw(tmp_path / "data/raw/train.jsonl")
    ok = cc.ensure_not_data_raw(tmp_path / "data/quarantine/x.jsonl")
    assert "quarantine" in str(ok)


def test_url_strict_http_and_bare_domain():
    assert cc.is_http_url("https://example.com/a")
    assert not cc.is_http_url("en.openei.org/wiki/Test")
    assert not cc.is_http_url("20200411-COMMITTEE-ID")


def test_issn_year_is_not_phone_false_positive():
    text = "Journal citation 1096-3642.2009 and 1600-0447.2010 and 1525-1497.2001."
    assert not [f for f in cc.scan_pii(text) if "phone" in f["type"]]


def test_email_is_flagged_and_redacted():
    text = "联系作者：someone@university-lab.ac.jp，谢谢。"
    f = cc.scan_pii(text)
    assert f and "email" in f[0]["type"]
    red, kinds = cc.redact_pii(text)
    assert "someone@university-lab.ac.jp" not in red and any("email" in k for k in kinds)


def test_cn_id_checksum_and_luhn_context():
    body = "11010519491231002"
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check = "10X98765432"[sum(int(body[i]) * weights[i] for i in range(17)) % 11]
    valid_id = body + check
    assert cc.cn_id_checksum_valid(valid_id)
    assert any(x["type"].startswith("cn_resident_id") for x in cc.scan_pii("证件 " + valid_id))
    assert not cc.scan_pii("DOI 10.1234/9780306406157 reference")
    assert cc.luhn_valid("4111111111111111")


def test_formatted_international_phone_redacted():
    red, _ = cc.redact_pii("Office tel +1-202-555-0142 for public inquiries.")
    assert "[REDACTED_NUMBER]" in red


def test_char_metrics_catches_boilerplate_mojibake_code():
    m = cc.char_metrics("Skip to main content\nAdvertisement\n这是一段含乱码�的文字。" * 20, "zh")
    assert m["boilerplate_phrases"] and m["mojibake_hit_count"] > 0


def test_near_duplicate_templates_detected():
    t1 = "From Open Energy Information\nThis city resource profile describes local electricity generation, transmission and municipal energy planning in detail.\n" * 8
    t2 = t1.replace("This city", "Another city")
    pairs, clusters = cc.near_duplicate_pairs([t1, t2, valid_text_zh()], threshold=0.5)
    assert len(pairs) >= 1 and clusters[0] == [0, 1]


def test_eligibility_A_requires_scope_and_policy_but_unapproved():
    rec = base_cand()
    m = cc.char_metrics(rec["text"], "zh")
    tier, status, _ = cc.evaluate_record(rec, m, [], False, 1, policy_a_review_candidate=True)
    assert tier == "A" and "not_in_data_raw" in status


def test_eligibility_B_for_author_self_attestation():
    rec = base_cand(license="AUTHOR_CLAIMED_AUTHORIZED", origin_type="human_authored_ai_assisted_edit")
    tier, status, _ = cc.evaluate_record(rec, cc.char_metrics(rec["text"], "zh"), [], False, 1)
    assert tier == "B" and status == "quality_screen_pass_pending_rights_review"


def test_eligibility_D_for_exact_duplicate_and_encoding():
    rec = base_cand()
    tier, _, _ = cc.evaluate_record(rec, cc.char_metrics(rec["text"], "zh"), [], True, 1)
    assert tier == "D"


def test_cwt2_rejects_high_toxicity_label_and_replacement_char():
    opts = {"quality_threshold": 0.9, "toxicity_threshold": 0.01, "min_characters": 200, "min_cjk": 80,
            "revision": "abc", "_row_index": 1, "source_file": "part.gz"}
    good = {"text": valid_text_zh(), "quality_score": 0.95, "toxicity": {"label": 0, "score": 0.001}, "domain": {"single_label": "science"}}
    rec, reason = col.inspect_chinese_webtext2(good, opts)
    assert rec is not None and reason is None and rec["source_url"] is None and rec["verified_license_scope"] is False
    bad_tox = dict(good, toxicity={"label": 1, "score": 0.001})
    assert col.inspect_chinese_webtext2(bad_tox, opts)[1] == "toxicity_label_or_score_gate"
    bad_char = dict(good, text=valid_text_zh()[:100] + "曹\ufffdS" + valid_text_zh()[:200])
    assert col.inspect_chinese_webtext2(bad_char, opts)[1] == "unicode_replacement_character"


def test_aozora_without_official_catalog_never_verified():
    meta = {"作品ID": "059898", "作品名": "テスト", "作品著作権フラグ": "なし", "人物著作権フラグ": "なし",
            "役割フラグ": "著者", "文字遣い種別": "新字新仮名", "図書カードURL": "https://www.aozora.gr.jp/cards/1/card2.html"}
    opts = {"revision": "abc", "_row_index": 1, "source_file": "a.gz", "min_characters": 500,
            "catalog_supplied": False, "aozora_allowed_work_ids": set(), "catalog_csv_sha256": None, "include_old_script": False}
    rec, reason = col.inspect_aozora({"text": valid_text_ja(2000), "meta": meta}, opts)
    assert rec is not None and reason is None and rec["verified_license_scope"] is False


def test_aozora_official_catalog_rejects_whole_work_with_translator(tmp_path):
    p = tmp_path / "catalog.csv"
    rows = [
        {"作品ID": "000001", "役割フラグ": "著者", "作品著作権フラグ": "なし", "人物著作権フラグ": "なし"},
        {"作品ID": "000001", "役割フラグ": "翻訳者", "作品著作権フラグ": "なし", "人物著作権フラグ": "なし"},
        {"作品ID": "000002", "役割フラグ": "著者", "作品著作権フラグ": "なし", "人物著作権フラグ": "なし"},
    ]
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    allowed, digest = col.build_aozora_exclusion_sets(p)
    assert allowed == {"000002"} and len(digest) == 64


def test_collector_offline_common_corpus_respects_limits(tmp_path, monkeypatch):
    rows = []
    for i in range(10):
        txt = ("This is a sufficiently long synthetic parliament speech sentence for offline unit testing purposes. " * 8) + f"Unique paragraph {i}."
        rows.append({"identifier": f"example.org/doc/{i}", "subset": 1, "language": "English", "license": "CC0-1.0", "collection": "VoxPopuli", "text": txt})
    monkeypatch.setattr(col, "iter_parquet_batches_range", lambda url, maxb, batch_size, block_size: [(rows, 12345)])
    out = tmp_path / "data/quarantine/cc/test.jsonl"
    man = tmp_path / "reports/cc_manifest.json"
    m = col.run_collect("common-corpus", out, man, max_documents=3, max_scan_rows=10, max_download_mb=10)
    written = [json.loads(l) for l in out.read_text().splitlines()]
    assert m["documents_emitted"] == 3 and len(written) == 3 and m["stop_reason"] == "max_documents"
    assert all(r["split"] is None and r["source_url"] is None and r["source_url_candidate"].startswith("https://") for r in written)


def test_schema_validation_accepts_valid_and_rejects_split(tmp_path):
    rec = base_cand()
    p = tmp_path / "data/quarantine/sample.jsonl"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(rec, ensure_ascii=False) + "\n")
    rep = validate_files([p])
    assert rep["status"] == "passed", rep
    rec["split"] = "train"
    p.write_text(json.dumps(rec, ensure_ascii=False) + "\n")
    rep2 = validate_files([p])
    assert rep2["status"] == "failed"


def test_schema_rejects_non_http_source_url(tmp_path):
    rec = base_cand(source_url="bare.example.com/x")
    p = tmp_path / "data/quarantine/bad.jsonl"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(rec, ensure_ascii=False) + "\n")
    assert validate_files([p])["status"] == "failed"


def test_oasst_origin_type_now_matches_schema():
    import importlib.util
    p = Path(__file__).resolve().parents[1] / "scripts/filter_oasst1_dialogue.py"
    spec = importlib.util.spec_from_file_location("oasst", p)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    row = {"text": "An answer with enough words to pass minimum text length.", "lang": "en", "deleted": False,
           "synthetic": False, "review_result": True, "review_count": 2, "labels": {"spam": {"value": 0}, "pii": {"value": 0}},
           "message_id": "m1", "message_tree_id": "t1", "role": "assistant"}
    rec, reason = mod.inspect_row(row, {"en"})
    assert reason is None and rec["origin_type"] == "human_authored"


def test_audit_writes_only_redacted_copies(tmp_path):
    from audit_corpus import run_audit
    raw = tmp_path / "raw_stage.jsonl"
    rec = base_cand(text="作者邮箱 contact-me@research-institute.org 。" + valid_text_zh())
    rec["cleaned_text_sha256"] = cc.sha256_text(rec["text"])
    raw.write_text(json.dumps(rec, ensure_ascii=False) + "\n")
    out_dir, rep_dir = tmp_path / "redacted", tmp_path / "reports"
    summary = run_audit([raw], out_dir, rep_dir)
    assert summary["total_records_audited"] == 1
    exported = json.loads(next(out_dir.glob("*.jsonl")).read_text().splitlines()[0])
    assert "contact-me@research-institute.org" not in exported["text"] and exported["pii_redaction_count"] >= 1
    assert not (tmp_path / "data/raw").exists()


def test_version_email_isbn_luhn_and_doi_landline_false_positives():
    assert not cc.scan_pii("从 `@vitejs/plugin-react@6.0.0` 开始")
    assert not cc.scan_pii("見城悌二，1990年。ISBN 978-4314005364。")
    assert not cc.scan_pii("https://doi.org/10.1055/s-0032-1319207")
    assert not cc.scan_pii("联系邮箱 email@example.com 或 firstname.lastname@example.org")
    assert cc.char_metrics("正文介绍。\n```html\n<div>代码里的标签</div>\n```", "zh")["markup_outside_code_count"] == 0


def test_wikipedia_bibliography_ending_and_tech_doc_cjk_are_not_false_rejected():
    wiki_text = "".join(f"第{i}の参考文献：学術出版社{i}、独立した書誌情報と注釈。\n" for i in range(60)) + "関連項目と外部リンク集"
    rec = base_cand(text=wiki_text, source_url="https://ja.wikipedia.org/wiki/Test", language="ja", license="CC BY-SA", verified_license_scope=False)
    rec["cleaned_text_sha256"] = cc.sha256_text(wiki_text)
    tier, status, reasons = cc.evaluate_record(rec, cc.char_metrics(wiki_text, "ja"), [], False, 1, False)
    assert "possible_truncated_ending" not in reasons and tier != "D"
    tech_text = ("Use React hooks and versioned APIs in Chinese technical explanations with code identifiers. " * 20) + ("中文说明" * 60) + "结束。"
    t2 = base_cand(text=tech_text, training_pool="technical_docs_text", content_domain="technical_documentation")
    t2["cleaned_text_sha256"] = cc.sha256_text(tech_text)
    _, _, r2 = cc.evaluate_record(t2, cc.char_metrics(tech_text, "zh"), [], False, 1, True)
    assert "low_chinese_cjk_ratio" not in r2


def test_audit_removes_stale_exports_and_refuses_raw_quarantine_output(tmp_path):
    from audit_corpus import run_audit
    raw = tmp_path / "stage.jsonl"
    rec = base_cand()
    raw.write_text(json.dumps(rec, ensure_ascii=False) + "\n")
    out_dir = tmp_path / "exports"
    out_dir.mkdir()
    (out_dir / "99_old.jsonl").write_text("stale")
    run_audit([raw], out_dir, tmp_path / "rep")
    assert not (out_dir / "99_old.jsonl").exists() and len(list(out_dir.glob("*.jsonl"))) == 1
    with pytest.raises(ValueError):
        run_audit([raw], tmp_path / "data/quarantine", tmp_path / "rep2")
