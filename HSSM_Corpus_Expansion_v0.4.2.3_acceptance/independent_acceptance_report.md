# HSSM Corpus Expansion v0.4.2.3 独立验收报告

- 生成时间（UTC）：2027-01-01T01:22:50.435709+00:00
- 验收实现：`independent-acceptance-v0.4.2.3`（独立 ZIP/CRC/SHA-256、独立 JSON/JSONL 解析、独立 PII 检测与字段感知逻辑，不导入生产扫描器或构建脚本）
- 验收结论：**PASS**（仅针对工程修复与数据完整性；不构成训练批准，不批准进入 data/raw）

## 1. 交付物与 ZIP 校验

| 文件 | 字节数 | SHA-256 | 成员数 / CRC |
|---|---:|---|---|
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed_quarantine.zip` | 57,257,169 | `9e032e2d1fe914cbc09178e6157d0e8e66d03dc25bc1dd1f179d3e959accb966` | 31 / OK |
| `HSSM_Corpus_Expansion_v0.4.2.3_audit_fix_overlay.zip` | 141,099 | `0c499fb353384079006544957a220231efe9bc7a91b5fea0b79ac81a6c0fbe20` | 26 / OK |
| `independent_acceptance_v0423.py` | 59,902 | `88dbd2ed76c3089c5bf810817734bac08f96fbe5f925b0f865338bc252f8b804` | — |
| `independent_pii_scanner_tests.py` | 9,957 | `5cb36c226bb7529ef080d3e9b36b8792db74871290a11397d307720001e5c1b7` | — |
| `positive_test_results.json` | 592 | `11f2ecd9a45550f840ae713163b7ecea20d8908ef510c8e537d58846e452f65e` | — |
| `negative_test_results.json` | 7,991 | `1e7b10cb145221297c59d5fb88dd661d15bf90fb8f612bfa004697d5a7222cd4` | — |
| `independent_acceptance.json` | 34,248 | `88da49f7e9683afe57bb0b4bc786db177b13d797e323f57efa4146109abae362` | — |
| `execution.log` | 20,632 | `f7c043dd1535cacdd29fb6c97beec80cdbe24883deb8965aaed6ffcf817d584b` | — |

### 完整包成员清单（31）

| 成员文件 | 字节数 | CRC32 | SHA-256 |
|---|---:|---|---|
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/README.md` | 1,103 | `eef342fd` | `cd579410695f963630d97ad3f963734a251c372ddd76847473047250ca82b7e2` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/encyclopedia_sample/wikipedia_sample_zh_ja_en.jsonl` | 10,038,457 | `e58a5ef7` | `65b762900e0168dc6feaeab1e0fb970227866e002e43fc97290824d6abe95e09` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/public_domain_literature/aozora_bunko_public_domain.jsonl` | 22,105,170 | `7744320b` | `4a22931845377110a06071832a93000f84922d9232850ea9e3b936ab0ba35d5c` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/public_domain_literature/gutenberg_curated_classics.jsonl` | 110,962,092 | `f285ac82` | `c003946b3abc9679da9223bf0e9edb987673c747406b3e1f6633124e0114e3db` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/technical_docs/react_docs_en.jsonl` | 1,590,759 | `6f208820` | `9813ea8b9ab5582624c61567ebb3cd902504c4d1834ad25c115117c2ee310153` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/technical_docs/react_docs_ja.jsonl` | 646,285 | `f2df5ae2` | `daf704e5da7f9fa65ce18eea3e4320d17a7bfb079280399698f37345ad276d6d` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/technical_docs/react_docs_zh.jsonl` | 734,116 | `9990a944` | `c6f55b8b1fb00c759a539794ab05f3b598266cddbb5102bbb4e3c6e7b50ae9f8` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/technical_docs/vue_docs_ja.jsonl` | 711,124 | `d14bab4f` | `48857c70ac5588b51379d4f993a34945b64a1a60654d1ba23371b2d2c5be34a0` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/quarantine/technical_docs/vue_docs_zh.jsonl` | 563,972 | `9b5ddca0` | `a385a2ff29c5b0344a388c9704cfb9fa0ffb4a3a46e357640ebcd6efe1d79354` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/data/registry/source_registry_addition.json` | 13,457 | `881aaa0c` | `b44da70b52528ace0c0ac72724b573f20909c803f36b8e18cd78e1e5cf549570` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/build_manifest.json` | 5,658 | `141b8414` | `23b59dfb8fc139042b5a0aa81223d9cec9c5dd0974af23d09a03dc14a6b0b4fa` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/checksums.sha256` | 3,166 | `42be797a` | `0b11118b6a2791f1f68ad69d5568cb45bc58e4c02f9e4c381e9a8738146682ef` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/corpus_summary.json` | 6,631 | `09d86f33` | `a7217d994ad8403705fd063bf57204b643ccbf50737370a7ab5799a713f3b30b` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/cross_version_dedup.json` | 254,747 | `2d71c6de` | `160d6f8e9d79079c6a8927f61eb6ffa31c2cd4f9153289c7e7edfd19017b780e` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/data_integrity_verification.json` | 5,044 | `b388b9dd` | `eadf68d171aadab2d60b5ee34cd530111eb70f8a911cd1677cf0e1f76e92db93` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/distribution_by_language_domain.json` | 2,279 | `da61c4c0` | `e1fe23ad25b7fa2d778ba5bdd6f9e166c88a91e1fccc2f53977a334c1be036dc` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/japanese_article_structure_audit_v031.json` | 233,340 | `db8cce7c` | `485bba0f77784b6163107cc0b0b7a4b2089cd35985fe6a1fee31b82663a212fb` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/package_pii_scan.json` | 26,652 | `596085f7` | `e8c78caec602a418e6415d9f90478c717d999f8157b4834745ad30a77d87ae43` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/pii_hits_redacted_audit.jsonl` | 57,139 | `51f74a02` | `3408eacf4051d63a171fed2d418c9525dbf7486dd123c125f77cd3f98ccdcf42` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/quality_report.md` | 3,168 | `b64d8cce` | `bb654fd5e77965e7c97b8cc56d72ea936b5a0712fa28da2b43fb4b9713b01696` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/schema_validation.json` | 3,043 | `fbc0b081` | `e14ee4ee0a050896a40b6cb5d01b649cf38917fa19624cfd1e0bafb560912d66` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/text_derived_fields_recompute.json` | 8,625 | `4a7b7be9` | `d9fc180f68a7c8f5bb6f902e40d875a7f84d044e7ad8ec27ffd7d81bad54fa29` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/v031_compatibility.json` | 1,796 | `33230045` | `8b630d084a870cc46194250b20493917fe25282c5bd03e07f534c1efb91c7851` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/reports/verification_report.md` | 3,168 | `b64d8cce` | `bb654fd5e77965e7c97b8cc56d72ea936b5a0712fa28da2b43fb4b9713b01696` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/schemas/corpus_record.schema.json` | 2,718 | `3d0df27f` | `08fc6dfed85d22516f798a829cf49fd50669de53b4d9040a3058cdfebc1d4590` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/scripts/apply_v0423_patch.py` | 13,906 | `e2cca682` | `83c7b69009a39d4c9acd8600006403612a9a09c6ce9b9ac6ffa819adf25b9ec1` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/scripts/audit_japanese_article_structure.py` | 16,057 | `4ecfcf66` | `884460f247a915de77ad76a5bbb004f6dbd059532f2b1a0cd6928bf2c03c5b25` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/scripts/build_v0423.py` | 40,781 | `e43697e2` | `fa37b56f0e5d1189b93bddf499fe9439908eec3dd88c9f8abb2aa1955974a6b1` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/scripts/corpus_core.py` | 26,216 | `cd468399` | `2bb7f45d4ee9287dcc303ee12cd955f6739a5b8b97b5916f7f18e17f523625e1` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/scripts/package_pii_scan.py` | 15,858 | `b49b0ff7` | `a0d17604f8d4934e259a40e38b09bf321da74b7c1e18e572be4a251d9d684af9` |
| `HSSM_Corpus_Expansion_v0.4.2.3_reviewed/scripts/validate_corpus.py` | 4,168 | `6384b100` | `e93fa1aea44178d7abb8b7d0007bb06b4c13bf0a067cd5b69c6afd73537bded6` |

### Overlay 成员清单（26）

| 成员文件 | 字节数 | CRC32 | SHA-256 |
|---|---:|---|---|
| `v0.4.2.3_audit_fix_overlay/OVERLAY_SHA256SUMS.txt` | 2,433 | `4aec7bfe` | `23f759ee6f353552df77bacbefdef138d5997ef43f6c9a9fdade636a20c996ed` |
| `v0.4.2.3_audit_fix_overlay/README.md` | 1,103 | `eef342fd` | `cd579410695f963630d97ad3f963734a251c372ddd76847473047250ca82b7e2` |
| `v0.4.2.3_audit_fix_overlay/README_APPLY.zh-CN.md` | 494 | `140f101d` | `05c94bfead17efef27574746c8eda9a867cb2503b31bfc83590a24d06e72309c` |
| `v0.4.2.3_audit_fix_overlay/apply_v0423_patch.py` | 13,906 | `e2cca682` | `83c7b69009a39d4c9acd8600006403612a9a09c6ce9b9ac6ffa819adf25b9ec1` |
| `v0.4.2.3_audit_fix_overlay/baseline_manifest_v042_2.json` | 1,736 | `75315ea9` | `13277455e491743bfaaf47937cddacdab20e3db43f583f9ab6aa560faec8721f` |
| `v0.4.2.3_audit_fix_overlay/data/registry/source_registry_addition.json` | 13,457 | `881aaa0c` | `b44da70b52528ace0c0ac72724b573f20909c803f36b8e18cd78e1e5cf549570` |
| `v0.4.2.3_audit_fix_overlay/reports/build_manifest.json` | 5,658 | `141b8414` | `23b59dfb8fc139042b5a0aa81223d9cec9c5dd0974af23d09a03dc14a6b0b4fa` |
| `v0.4.2.3_audit_fix_overlay/reports/checksums.sha256` | 3,166 | `42be797a` | `0b11118b6a2791f1f68ad69d5568cb45bc58e4c02f9e4c381e9a8738146682ef` |
| `v0.4.2.3_audit_fix_overlay/reports/corpus_summary.json` | 6,631 | `09d86f33` | `a7217d994ad8403705fd063bf57204b643ccbf50737370a7ab5799a713f3b30b` |
| `v0.4.2.3_audit_fix_overlay/reports/cross_version_dedup.json` | 254,747 | `2d71c6de` | `160d6f8e9d79079c6a8927f61eb6ffa31c2cd4f9153289c7e7edfd19017b780e` |
| `v0.4.2.3_audit_fix_overlay/reports/data_integrity_verification.json` | 5,044 | `b388b9dd` | `eadf68d171aadab2d60b5ee34cd530111eb70f8a911cd1677cf0e1f76e92db93` |
| `v0.4.2.3_audit_fix_overlay/reports/distribution_by_language_domain.json` | 2,279 | `da61c4c0` | `e1fe23ad25b7fa2d778ba5bdd6f9e166c88a91e1fccc2f53977a334c1be036dc` |
| `v0.4.2.3_audit_fix_overlay/reports/japanese_article_structure_audit_v031.json` | 233,340 | `db8cce7c` | `485bba0f77784b6163107cc0b0b7a4b2089cd35985fe6a1fee31b82663a212fb` |
| `v0.4.2.3_audit_fix_overlay/reports/package_pii_scan.json` | 26,652 | `596085f7` | `e8c78caec602a418e6415d9f90478c717d999f8157b4834745ad30a77d87ae43` |
| `v0.4.2.3_audit_fix_overlay/reports/pii_hits_redacted_audit.jsonl` | 57,139 | `51f74a02` | `3408eacf4051d63a171fed2d418c9525dbf7486dd123c125f77cd3f98ccdcf42` |
| `v0.4.2.3_audit_fix_overlay/reports/quality_report.md` | 3,168 | `b64d8cce` | `bb654fd5e77965e7c97b8cc56d72ea936b5a0712fa28da2b43fb4b9713b01696` |
| `v0.4.2.3_audit_fix_overlay/reports/schema_validation.json` | 3,043 | `fbc0b081` | `e14ee4ee0a050896a40b6cb5d01b649cf38917fa19624cfd1e0bafb560912d66` |
| `v0.4.2.3_audit_fix_overlay/reports/text_derived_fields_recompute.json` | 8,625 | `4a7b7be9` | `d9fc180f68a7c8f5bb6f902e40d875a7f84d044e7ad8ec27ffd7d81bad54fa29` |
| `v0.4.2.3_audit_fix_overlay/reports/v031_compatibility.json` | 1,796 | `33230045` | `8b630d084a870cc46194250b20493917fe25282c5bd03e07f534c1efb91c7851` |
| `v0.4.2.3_audit_fix_overlay/reports/verification_report.md` | 3,168 | `b64d8cce` | `bb654fd5e77965e7c97b8cc56d72ea936b5a0712fa28da2b43fb4b9713b01696` |
| `v0.4.2.3_audit_fix_overlay/scripts/apply_v0423_patch.py` | 13,906 | `e2cca682` | `83c7b69009a39d4c9acd8600006403612a9a09c6ce9b9ac6ffa819adf25b9ec1` |
| `v0.4.2.3_audit_fix_overlay/scripts/audit_japanese_article_structure.py` | 16,057 | `4ecfcf66` | `884460f247a915de77ad76a5bbb004f6dbd059532f2b1a0cd6928bf2c03c5b25` |
| `v0.4.2.3_audit_fix_overlay/scripts/build_v0423.py` | 40,781 | `e43697e2` | `fa37b56f0e5d1189b93bddf499fe9439908eec3dd88c9f8abb2aa1955974a6b1` |
| `v0.4.2.3_audit_fix_overlay/scripts/corpus_core.py` | 26,216 | `cd468399` | `2bb7f45d4ee9287dcc303ee12cd955f6739a5b8b97b5916f7f18e17f523625e1` |
| `v0.4.2.3_audit_fix_overlay/scripts/package_pii_scan.py` | 15,858 | `b49b0ff7` | `a0d17604f8d4934e259a40e38b09bf321da74b7c1e18e572be4a251d9d684af9` |
| `v0.4.2.3_audit_fix_overlay/scripts/validate_corpus.py` | 4,168 | `6384b100` | `e93fa1aea44178d7abb8b7d0007bb06b4c13bf0a067cd5b69c6afd73537bded6` |

## 2. 独立实际复验结果

- ZIP CRC32（逐成员独立 zlib 校验）与内部 checksums.sha256 文件集合/哈希独立复核通过
- 1,640 条记录独立解析：固定指标全部匹配；ID 唯一；正文 SHA-256 与 13 类派生字段独立重算 0 不一致；删除/恢复记录集合正确；split/quarantine/training 状态与无 data/raw 全部通过
- 独立 jsonschema 校验 1640 条记录 0 错误
- 五条历史脱敏记录正文与 v0.4.2.2 完全一致、SHA-256 正确、独立扫描 0、pii_finding_count=0/types=[]、保持 C 类人工复核冻结
- 独立全包 PII 扫描（独立实现）覆盖 31 个文件，原始命中 22、字段级哈希误报 22、未解决 0、二进制 0、解析错误 0
- Overlay 正向应用输出与完整包逐文件一致，基线目录哈希不变
- Overlay 负面测试 8 项全部按预期拒绝（错误基线、篡改基线、重复 ID、已存在输出、Overlay 改文件未更新校验和、未登记文件、缺失文件、原子发布失败），且基线未变、无部分输出、临时目录已清理
- 构建 fail-closed 故障注入测试 11 项全部按预期非零退出且不发布输出（篡改 JSONL、改正文哈希、重复 ID、删记录、改派生字段、正文加入虚构邮箱、正文加入十六进制形式虚构手机号、未审核二进制、创建 data/raw、改为已批准、修改 split），失败原因明确记录

### 关键数据

- 固定目标：`{"records": 1640, "total_characters": 75061916, "tier_A": 382, "tier_C": 1258, "deleted_exact_duplicates": 3, "restored_records": 68, "metadata_updates": 1572, "auto_approved": 0}`
- 实测：`{"records": 1640, "total_characters": 75061916, "tier_A": 382, "tier_C": 1258, "auto_approved": 0, "metadata_updates": 1572, "deleted_exact_duplicates": 3, "restored_records": 68}`
- 独立全包 PII 扫描：`{"status": "passed", "files_discovered": 31, "text_files_scanned": 31, "binary_files_count": 0, "unreviewed_binary_files_count": 0, "parse_error_count": 0, "raw_heuristic_hit_count": 22, "raw_hits_by_type": {"luhn_card_number": 11, "mobile_phone": 11}, "hash_field_filtered_hit_count": 22, "hash_field_filtered_by_type": {"luhn_card_number": 11, "mobile_phone": 11}, "unresolved_pii_hit_count": 0, "unresolved_hits": []}`

## 3. 构建脚本自检

- 生产扫描器独立测试文件 17 passed in 0.16s（虚构标记、字段级哈希白名单、纯文本/未知字段/解析失败不豁免、二进制 incomplete）
- 构建阶段自产报告存在且与数据一致（schema_validation.json、package_pii_scan.json、data_integrity_verification.json、corpus_summary.json）；这些仅作为构建自检记录，不作为独立复验依据

## 4. 仅有报告支持

- 上游来源版权/许可法域结论、Seed v0.3 历史去重过程调用结果沿用既有构建报告，本轮未重新访问上游数据源或做法律核验
- v0.4.2→v0.4.2.1 元数据更新 1,572 条的计数来自仓库 v0.4.2.1 Overlay 的 record_updates.jsonl 行数统计（已独立读取 zip 计数），历史逐条应用过程未重放

## 5. 尚未验证 / 未解决

- 仓库工作流引用的 scripts/audit_corpus.py 10 维审计不在公开 ZIP 资产中，无法复跑
- 未执行 GitHub Actions 工作流；未重新下载上游语料；tokenizer 未冻结，无法生成真实 Token 统计
- 人工终审、68 条同 URL 冲突/近似重复记录复核、5 条 PII 冻结记录及青空 91 条过渡期候选的人工确认尚未完成；PII 扫描为启发式，零命中不等于绝对无个人信息

## 7. 故障注入测试摘要

### Overlay 应用器负面测试

| 测试 | 返回码 | 拒绝 | 基线未变 | 无输出 | 临时目录清理 | 错误片段 |
|---|---:|---|---|---|---|---|
| wrong_baseline | 1 | True | True | True | True | `ERROR: baseline quarantine file set mismatch` |
| tampered_baseline_jsonl | 1 | True | True | True | True | `ERROR: baseline file hash mismatch: data/quarantine/technical_docs/vue_docs_zh.jsonl` |
| duplicate_ids | 1 | True | True | True | True | `ERROR: baseline contains duplicate record IDs: ['vue_zh_docs_001565dbbd9e']` |
| overlay_modified_without_checksum_update | 1 | True | True | True | True | `ERROR: overlay integrity: hash mismatch: reports/verification_report.md` |
| overlay_unregistered_file | 1 | True | True | True | True | `ERROR: overlay integrity: unregistered files present: ['unregistered_extra.txt']` |
| overlay_missing_listed_file | 1 | True | True | True | True | `ERROR: overlay integrity: missing listed files: ['README.md']` |
| existing_output_dir | 1 | True | True | False | True | `ERROR: output directory already exists: /tmp/ind_accept_v0423_gue5mib2/neg_applier_existing_out_out` |
| atomic_publish_failure | 1 | True | True | True | True | `ERROR: unexpected failure, baseline untouched: RuntimeError: simulated atomic publish failure (test-only failpoint)` |

### 构建 fail-closed 负面测试

| 测试 | 返回码 | 预期错误命中 | 基线未变 | 无输出 | 无 ZIP 交付 | 临时目录清理 | 观察错误 |
|---|---:|---|---|---|---|---|---|
| tampered_baseline_jsonl | 1 | True | True | True | True | True | `json_parse_error` |
| modified_text_hash | 1 | True | True | True | True | True | `schema_validation_failed,text_sha256_mismatch` |
| duplicate_id | 1 | True | True | True | True | True | `duplicate_record_ids,schema_validation_failed` |
| deleted_record | 1 | True | True | True | True | True | `record_count_mismatch,tier_C_mismatch,total_characters_mismatch` |
| modified_derived_field | 1 | True | True | True | True | True | `derived_field_mismatch,total_characters_mismatch` |
| fake_email_in_body | 1 | True | True | True | True | True | `pii_scan_status_failed,schema_validation_failed,text_sha256_mismatch,unresolved_pii_hits` |
| hex_form_mobile_in_body | 1 | True | True | True | True | True | `pii_scan_status_failed,schema_validation_failed,text_sha256_mismatch,unresolved_pii_hits` |
| unreviewed_binary_file | 1 | True | True | True | True | True | `binary_files_present,pii_scan_status_incomplete,unreviewed_binary_files` |
| data_raw_created | 1 | True | True | True | True | True | `data_raw_present` |
| record_marked_approved | 1 | True | True | True | True | True | `training_approval_present` |
| split_modified | 1 | True | True | True | True | True | `schema_validation_failed,split_not_null` |

## 8. 说明

- 验收程序独立读取最终 ZIP 并解压，所有统计与扫描结果来自本次实际运行，不使用构建脚本自产报告作为通过依据。
- 测试使用虚构标记，仅存在于临时目录，不进入正式语料包。
- PII 扫描零命中仅表示现有启发式检测器未发现匹配项，不代表绝对不存在个人信息。

