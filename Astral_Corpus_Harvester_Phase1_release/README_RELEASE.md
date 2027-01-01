# Astral Corpus Harvester Phase 1 — 干净发布集（data-transfer）

生成日期：2027-01-01。本目录是本地数据存储的**筛选后统一发布**：仅包含通过质量门槛且 PII 复扫干净的语料；完整未筛选数据保留在本地私有存储，不发布。

## 来源与许可（实时核验，7 源零漂移）

见 `reports/harvest_report.json` 与 `MANIFEST.json`（含精确 HF revision、52 个文件级 SHA-256、许可车道）。许可证白名单：MIT / Apache-2.0 / CC0 / CC-BY / CC BY-SA；无 NC/ND/未知/混合许可。

## 目录结构与车道（物理隔离，未合并）

| 车道 | 内容 | 行数（发布版） |
|---|---|---:|
| `normalized/train_candidate/` | GSM8K main+socratic train（MIT） | 14,841 |
| `normalized/train_candidate_sharealike/` | ARC train + JaQuAD train（CC BY-SA，勿与 MIT 池合并） | 34,871 |
| `normalized/validation_only_sharealike/` | ARC/JaQuAD validation（不可训练） | 4,763 |
| `normalized/eval_only/`、`eval_only_sharealike/` | 全部 test/评测数据（不可训练、不可合成） | 10,027 |
| `user_original_corpus_v1.4_revised150.jsonl` | 项目负责人原创 150 条（v1.4 修订版；license 仍为 pending_author_selection） | 145 |

## 本发布集相对本地完整存储的排除项

1. **unassigned_review 全部内容**（8,973 行）：YakugakuQA 未分类行（含 1,153 行图像未提取、双 Schema 交错、覆盖率 ~50%）与 2 条无文本元数据行 → 等待专用解析器与人工审阅。
2. **PII 命中行 485 行**：对全部待发布行逐行运行 `corpus_core.scan_pii`，命中行（邮箱/手机号/Luhn 形态）全部剔除，逐条记录于 `excluded_pii_rows_manifest.json`（指纹按文档化映射字母编码，可逆）。**本地存储保留未筛选完整数据。**
3. **v0.1.1 pilot 隔离区数据**（GSM8K/Dolly/MDN 候选，146 MB）：Dolly 含 56 处真实邮箱未解决命中 → 整体不发布；GSM8K 部分与本发布集重复。
4. **raw/ 原始文件**（45 MB）：可由 MANIFEST 中 pinned revision + allow_patterns 从官方源重取，避免冗余上传。
5. 仓库根目录的 `试题训练集_*.zip`（项目负责人自行上传）保持原样，不属于本发布集。

## 干净性验证（真实扫描器）

`reports/release_pii_scan.json`：使用仓库真实 `scripts/package_pii_scan.py` 字段感知扫描，17/17 文件、**0 原始启发式命中、0 未解决命中、0 解析错误、0 二进制**。

## 状态声明

- 全部记录仅采集/规范化，`_astral` 元数据保留源仓库、revision、许可、行指纹；**0 条训练批准，0 条 split 赋值**。
- ShareAlike（CC BY-SA）内容不得并入 Apache/MIT 发布管线；Belebele 维护者声明仅作评测。
- eval_only 车道不得用于训练/验证即训练/合成数据生成。
