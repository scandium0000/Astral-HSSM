# HSSM Corpus Expansion v0.4.2.2 独立验收报告

- 生成时间（UTC）：2027-01-01T00:27:58.264725+00:00
- 结论：**PASS（仅针对本轮工程修复与数据完整性验收；不构成训练数据批准，不批准进入 data/raw）**

## 1. 交付物与校验和

| 交付物 | 字节数 | SHA-256 |
|---|---:|---|
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed_quarantine.zip` | 57,253,462 | `21a22f0377b09cdc87f16509e6dee386512aeb67adda4ac7d9dc7639838919d4` |
| `HSSM_Corpus_Expansion_v0.4.2.2_audit_fix_overlay.zip` | 136,002 | `7e8b1b9d4c2a3ca8aabf2837ad0b85ffa7915400ab10bf60e67142d65f3a06a3` |
| `independent_pii_scanner_tests.py` | 5,990 | `486c4f269a5a825b48fdf2856ab3f98a98cc913cd395dfc1c1d000d9fe89aace` |
| `independent_acceptance.json` | 25,569 | `d51a4ed3630c9bd7a7a9c9039fe81a673d052315c1d8ff4a77363c0fab791ec4` |
| `execution.log` | 10,673 | `2d2f5fcc5793227f393b61bba40a5a80ecbcc79d55f3ec50ddf311017b11f6f3` |
| `checksums.sha256` | 清单文件 | 见文件本体（覆盖除自身外的 6 个交付物） |
| 完整包成员数 | 31 | — |
| Overlay 成员数 | 26 | — |

### 完整包成员清单

| 成员文件 | 字节数 | SHA-256 |
|---|---:|---|
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/README.md` | 838 | `401c5f8a7ae158274d6bec8d925849a030de43f3126f649e34b9aec1babd5aaf` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/encyclopedia_sample/wikipedia_sample_zh_ja_en.jsonl` | 10,038,457 | `65b762900e0168dc6feaeab1e0fb970227866e002e43fc97290824d6abe95e09` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/public_domain_literature/aozora_bunko_public_domain.jsonl` | 22,105,170 | `4a22931845377110a06071832a93000f84922d9232850ea9e3b936ab0ba35d5c` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/public_domain_literature/gutenberg_curated_classics.jsonl` | 110,962,092 | `c003946b3abc9679da9223bf0e9edb987673c747406b3e1f6633124e0114e3db` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/technical_docs/react_docs_en.jsonl` | 1,590,759 | `9813ea8b9ab5582624c61567ebb3cd902504c4d1834ad25c115117c2ee310153` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/technical_docs/react_docs_ja.jsonl` | 646,285 | `daf704e5da7f9fa65ce18eea3e4320d17a7bfb079280399698f37345ad276d6d` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/technical_docs/react_docs_zh.jsonl` | 734,116 | `c6f55b8b1fb00c759a539794ab05f3b598266cddbb5102bbb4e3c6e7b50ae9f8` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/technical_docs/vue_docs_ja.jsonl` | 711,124 | `48857c70ac5588b51379d4f993a34945b64a1a60654d1ba23371b2d2c5be34a0` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/quarantine/technical_docs/vue_docs_zh.jsonl` | 563,972 | `a385a2ff29c5b0344a388c9704cfb9fa0ffb4a3a46e357640ebcd6efe1d79354` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/data/registry/source_registry_addition.json` | 13,304 | `9f535cfb56f3c553ee698ee6a59dfb74327b8a666ad09b19b98490e6a977c2a6` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/build_manifest.json` | 6,012 | `b7269937c9eb1748319a893c052ce1ccc0777bff10fb0653571d7b6fea665699` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/checksums.sha256` | 3,166 | `e984d367c11b00eaabe90dc50c33cd2e29fa27aaf33d417f2df9d2faf3b10615` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/corpus_summary.json` | 7,799 | `4b7b1f500593844bcc08620cbec28e741a3be8b75138c400494e9ac6dd29724f` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/cross_version_dedup.json` | 254,747 | `160d6f8e9d79079c6a8927f61eb6ffa31c2cd4f9153289c7e7edfd19017b780e` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/data_integrity_verification.json` | 5,230 | `ff9291af63b2fb3f5c127e046bd30e15e85b09cb99f98434bd820c66d1f2106c` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/distribution_by_language_domain.json` | 2,279 | `e492167de39fbaacc202c2e7f7782907e79d6e3141dec55996255f926c6df312` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/japanese_article_structure_audit_v031.json` | 233,340 | `485bba0f77784b6163107cc0b0b7a4b2089cd35985fe6a1fee31b82663a212fb` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/package_pii_scan.json` | 19,352 | `99587dc04e70e03466efa6344b5618b97a101b768976294f31772e2ead885fee` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/pii_hits_redacted_audit.jsonl` | 57,139 | `3408eacf4051d63a171fed2d418c9525dbf7486dd123c125f77cd3f98ccdcf42` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/quality_report.md` | 4,754 | `bac689f25852c6e51e5d77b8af6cfa1f63d15addf7f5a698d16ef4be89cca306` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/schema_validation.json` | 2,867 | `410482df22b55ce5896ea75472049340808c49b8742999dba28d64c8e372ab87` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/text_derived_fields_recompute.json` | 8,381 | `4cc6f31abb6b56db20d31ef7fe8521ee9a4f70070c86c52e01f490957bbfd714` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/v031_compatibility.json` | 1,796 | `91b423af56e0c5340352fc7ab81ae604ddb2650e0e46b707c6b618242f55695a` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/reports/verification_report.md` | 4,754 | `bac689f25852c6e51e5d77b8af6cfa1f63d15addf7f5a698d16ef4be89cca306` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/schemas/corpus_record.schema.json` | 2,718 | `08fc6dfed85d22516f798a829cf49fd50669de53b4d9040a3058cdfebc1d4590` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/scripts/apply_v0422_patch.py` | 8,510 | `a5d3f7f6e794981e1a970f152ea9e6735cb0512a480771aea6424817b900625c` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/scripts/audit_japanese_article_structure.py` | 16,057 | `884460f247a915de77ad76a5bbb004f6dbd059532f2b1a0cd6928bf2c03c5b25` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/scripts/build_v0422.py` | 30,535 | `6951568d1825b9a3b764eed60f70e3f33f12bfec113e1e0f8bdefc632fd53d7e` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/scripts/corpus_core.py` | 26,216 | `2bb7f45d4ee9287dcc303ee12cd955f6739a5b8b97b5916f7f18e17f523625e1` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/scripts/package_pii_scan.py` | 6,845 | `8f1945be44fda5e6803c385dafa927fab67e9a7930c8fbbe8f50f44777201035` |
| `HSSM_Corpus_Expansion_v0.4.2.2_reviewed/scripts/validate_corpus.py` | 4,168 | `e93fa1aea44178d7abb8b7d0007bb06b4c13bf0a067cd5b69c6afd73537bded6` |

### Overlay 成员清单

| 成员文件 | 字节数 | SHA-256 |
|---|---:|---|
| `v0.4.2.2_audit_fix_overlay/OVERLAY_SHA256SUMS.txt` | 2,433 | `4b88eada972d704b8691d6edf548617ebc77ed72364411f5afed6abaf4ca5e6b` |
| `v0.4.2.2_audit_fix_overlay/README.md` | 838 | `401c5f8a7ae158274d6bec8d925849a030de43f3126f649e34b9aec1babd5aaf` |
| `v0.4.2.2_audit_fix_overlay/README_APPLY.zh-CN.md` | 633 | `eb37ac0bd8108185afdba40238b2e3fafca198c71c13349ee09413654b058cc5` |
| `v0.4.2.2_audit_fix_overlay/apply_v0422_patch.py` | 8,510 | `a5d3f7f6e794981e1a970f152ea9e6735cb0512a480771aea6424817b900625c` |
| `v0.4.2.2_audit_fix_overlay/baseline_manifest_v042_1.json` | 1,491 | `a6caaaea216e022c0f1c4e8dc519630029ef26dd71203b4fa8de7e7ef124c91e` |
| `v0.4.2.2_audit_fix_overlay/data/registry/source_registry_addition.json` | 13,304 | `9f535cfb56f3c553ee698ee6a59dfb74327b8a666ad09b19b98490e6a977c2a6` |
| `v0.4.2.2_audit_fix_overlay/reports/build_manifest.json` | 6,012 | `b7269937c9eb1748319a893c052ce1ccc0777bff10fb0653571d7b6fea665699` |
| `v0.4.2.2_audit_fix_overlay/reports/checksums.sha256` | 3,166 | `e984d367c11b00eaabe90dc50c33cd2e29fa27aaf33d417f2df9d2faf3b10615` |
| `v0.4.2.2_audit_fix_overlay/reports/corpus_summary.json` | 7,799 | `4b7b1f500593844bcc08620cbec28e741a3be8b75138c400494e9ac6dd29724f` |
| `v0.4.2.2_audit_fix_overlay/reports/cross_version_dedup.json` | 254,747 | `160d6f8e9d79079c6a8927f61eb6ffa31c2cd4f9153289c7e7edfd19017b780e` |
| `v0.4.2.2_audit_fix_overlay/reports/data_integrity_verification.json` | 5,230 | `ff9291af63b2fb3f5c127e046bd30e15e85b09cb99f98434bd820c66d1f2106c` |
| `v0.4.2.2_audit_fix_overlay/reports/distribution_by_language_domain.json` | 2,279 | `e492167de39fbaacc202c2e7f7782907e79d6e3141dec55996255f926c6df312` |
| `v0.4.2.2_audit_fix_overlay/reports/japanese_article_structure_audit_v031.json` | 233,340 | `485bba0f77784b6163107cc0b0b7a4b2089cd35985fe6a1fee31b82663a212fb` |
| `v0.4.2.2_audit_fix_overlay/reports/package_pii_scan.json` | 19,352 | `99587dc04e70e03466efa6344b5618b97a101b768976294f31772e2ead885fee` |
| `v0.4.2.2_audit_fix_overlay/reports/pii_hits_redacted_audit.jsonl` | 57,139 | `3408eacf4051d63a171fed2d418c9525dbf7486dd123c125f77cd3f98ccdcf42` |
| `v0.4.2.2_audit_fix_overlay/reports/quality_report.md` | 4,754 | `bac689f25852c6e51e5d77b8af6cfa1f63d15addf7f5a698d16ef4be89cca306` |
| `v0.4.2.2_audit_fix_overlay/reports/schema_validation.json` | 2,867 | `410482df22b55ce5896ea75472049340808c49b8742999dba28d64c8e372ab87` |
| `v0.4.2.2_audit_fix_overlay/reports/text_derived_fields_recompute.json` | 8,381 | `4cc6f31abb6b56db20d31ef7fe8521ee9a4f70070c86c52e01f490957bbfd714` |
| `v0.4.2.2_audit_fix_overlay/reports/v031_compatibility.json` | 1,796 | `91b423af56e0c5340352fc7ab81ae604ddb2650e0e46b707c6b618242f55695a` |
| `v0.4.2.2_audit_fix_overlay/reports/verification_report.md` | 4,754 | `bac689f25852c6e51e5d77b8af6cfa1f63d15addf7f5a698d16ef4be89cca306` |
| `v0.4.2.2_audit_fix_overlay/scripts/apply_v0422_patch.py` | 8,510 | `a5d3f7f6e794981e1a970f152ea9e6735cb0512a480771aea6424817b900625c` |
| `v0.4.2.2_audit_fix_overlay/scripts/audit_japanese_article_structure.py` | 16,057 | `884460f247a915de77ad76a5bbb004f6dbd059532f2b1a0cd6928bf2c03c5b25` |
| `v0.4.2.2_audit_fix_overlay/scripts/build_v0422.py` | 30,535 | `6951568d1825b9a3b764eed60f70e3f33f12bfec113e1e0f8bdefc632fd53d7e` |
| `v0.4.2.2_audit_fix_overlay/scripts/corpus_core.py` | 26,216 | `2bb7f45d4ee9287dcc303ee12cd955f6739a5b8b97b5916f7f18e17f523625e1` |
| `v0.4.2.2_audit_fix_overlay/scripts/package_pii_scan.py` | 6,845 | `8f1945be44fda5e6803c385dafa927fab67e9a7930c8fbbe8f50f44777201035` |
| `v0.4.2.2_audit_fix_overlay/scripts/validate_corpus.py` | 4,168 | `e93fa1aea44178d7abb8b7d0007bb06b4c13bf0a067cd5b69c6afd73537bded6` |

## 2. 验收结果分类

### 独立复验通过

- ZIP CRC 校验通过：完整包 True，Overlay True；完整包内部 checksums 条目 30，不匹配 0
- 数据固定目标全部匹配：1,640 条 / 75,061,916 字符 / A 382 / C 1,258 / 删除 3 / 恢复 68 / 元数据更新 1,572 / 自动批准 0
- 数据文件与 v0.4.2.1 逐字节一致；全部 1,640 条记录正文、SHA-256 与 13 类派生字段独立重算 0 不一致；3 条精确重复保持删除且 68 条恢复记录正文哈希与 v0.4 原始包一致
- Schema 校验通过：1640 条，0 错误，0 警告
- 5 条历史脱敏记录：正文与 v0.4.2.1 一致、SHA-256 重算一致、脱敏后扫描 0、pii_finding_count=0/types=[]、保持 C 类人工复核冻结；@braintree 文档 2 条未被误判为邮箱
- 全包 PII 扫描真实执行：覆盖全部 31 个文件（0 二进制，0 排除项），原始启发式命中 22（全部为长十六进制哈希串误报），未解决命中 0
- 包内无敏感字符串列表/替换映射/掩码函数及符号替换联系信息残留；旧构建脚本已移除，仅保留干净脚本['apply_v0422_patch.py', 'audit_japanese_article_structure.py', 'build_v0422.py', 'corpus_core.py', 'package_pii_scan.py', 'validate_corpus.py']
- Seed v0.3.1 日文结构审计复跑成功（300 篇）；v0.3.1 补丁单元测试返回码 0
- Overlay 正向应用输出与完整 v0.4.2.2 包逐文件一致且基线不变；负面测试全部拒绝（错误基线、被篡改基线、重复 ID、已存在输出目录、记录数不符）且无临时目录残留

### 构建脚本自检通过

- 独立 PII 扫描器自检测试 7 项全部通过（虚构邮箱/电话/卡号/身份证、Python 脚本扫描、移除标记后通过、@braintree 不误报、十六进制误报分类、二进制文件单列）
- Overlay 应用器在临时目录发布前重新执行完整 Schema 校验与全包 PII 扫描（内置行为，正向测试通过）

### 仅有原构建报告支持

- 上游来源的版权/许可结论（Gutenberg 美国公有领域与欧盟 life+70 筛查、青空文库目录标记与 2018 过渡期评估、React/Vue CC BY 4.0、维基 CC BY-SA 归类）沿用既有构建报告，本轮未重新做法律核验
- Seed v0.3 基线去重结果（71 条命中分类与 3/49/19 处理）本轮以 v0.4.2.1 报告与 v0.4 原始包对照复核，未重新下载或重扫 Seed 全量原始数据
- v0.4.2→v0.4.2.1 的 1,572 条元数据更新计数来源于 v0.4.2.1 Overlay 的 record_updates.jsonl（已核对行数=1,572 且 1,640 条数据与 v0.4.2.1 逐字节一致），历史逐条应用过程未重放

### 未能复现

- 仓库工作流引用的 scripts/audit_corpus.py（10 维审计）不在公开 ZIP 资产中，无法复跑其逻辑
- 未执行 GitHub Actions 工作流，也未重新访问上游数据源验证原始下载内容
- Astral tokenizer 未冻结，无法产生真实 Token 统计

### 尚未解决的问题

- 全部 1,640 条仍为 quarantine_unapproved，未批准进入 data/raw 或训练；A 382 条仅为人工终审候选
- 68 条同 URL 恢复记录（49 条 same_source_url_content_conflict + 19 条 near duplicate）仍待人工比较清洗版本与上游来源
- 5 条历史 PII 记录继续 C 类人工复核冻结；PII 扫描为启发式，零命中不代表无剩余风险
- 青空文库 91 条 2018 过渡期候选（卒年 1951–1967）仍待人工确认；Gutenberg 非美/译者权利待逐作品复核
- 未合并 main、未接入训练工作流、未修改正式训练流程

## 3. 关键数据

- 固定目标：{"records": 1640, "total_characters": 75061916, "tier_A": 382, "tier_C": 1258, "deleted_exact_duplicates": 3, "restored_records": 68, "metadata_updates": 1572, "auto_approved": 0}
- 实测：{"records": 1640, "total_characters": 75061916, "tier_A": 382, "tier_C": 1258, "auto_approved": 0, "deleted_exact_duplicates": 3, "restored_records": 68, "deleted_absent": true, "restored_present": true, "restored_text_hash_match_v040_original": true, "metadata_updates": 1572}
- 全包 PII 扫描：{"status": "passed", "files_discovered": 31, "package_file_count": 31, "text_files_scanned": 31, "binary_files_count": 0, "raw_heuristic_hit_count": 22, "hex_token_filtered_hit_count": 22, "unresolved_pii_hit_count": 0, "scope_includes": ["data/quarantine", "data/registry", "reports", "scripts", "schemas", "README.md"], "no_extension_or_directory_exclusion": true}
- 五条历史记录复验：ok=True；@braintree 记录 2 条（未误报）

## 4. 说明

- v0.4.2.2 以 v0.4.2.1 为数据基线，数据文件逐字节未改；只更新脚本、测试（独立交付，不进入正式包）、报告、README 与版本元数据。
- 正式包中不包含测试文件；独立测试脚本仅在临时目录创建虚构 PII 标记进行自检。
- 详细结构化结果见 `independent_acceptance.json`，完整执行记录见 `execution.log`。

