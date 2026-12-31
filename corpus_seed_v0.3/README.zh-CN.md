# Astral / HSSM 语料种子包 v0.3（GitHub 源码目录版）

本目录 `corpus_seed_v0.3/` 是 PR #2 中的**解压后源码版**，方便在 GitHub 网页审阅和 checkout 后直接运行测试。

## 与完整 ZIP 包的关系

- 为避免重复上传原始语料，本目录**不包含** `data/quarantine/` 下的小说正文 JSONL，也不包含外部原始网页试采文本。
- 130 章小说隔离种子仍保存在仓库原有的 `HSSM_Corpus_Seed_v0.2.zip` 中；含全部脱敏审核副本、`data/registry/source_registry.json`（24 项完整 JSON）、`PACKAGE_MANIFEST.json` 和 `SHA256SUMS.txt` 的正式打包版是随任务交付的 **`HSSM_Corpus_Seed_v0.3.zip`**。
- 本目录 `data/registry/source_evaluation_table.csv` 是 24 个来源的统一评估表（包含交接要求的全部 16 个字段），可直接用表格工具或 CSV 解析器打开。

## 在 GitHub 源码目录直接验证单元测试

本目录运行单元测试**不需要**先准备小说 JSONL（测试使用离线夹具与临时目录）：

```bash
cd corpus_seed_v0.3
python -m pip install -r requirements.txt
PYTHONPATH=scripts python -m pytest -q -p no:cacheprovider tests
```

预期：`28 passed`。

如果要运行种子小说验证 `python scripts/validate_seed_corpus.py`，先从完整的 `HSSM_Corpus_Seed_v0.3.zip`（或原有 v0.2 包）取出 `data/quarantine/author_claimed_authorized/author_novel_chapters.jsonl` 放到相同相对路径，仍保持它在隔离区。

## 本地小规模试采示例

```bash
cd corpus_seed_v0.3
export PYTHONPATH=scripts

python scripts/filter_chinese_c4.py \
  --max-documents 50 --max-scan-rows 1000 --max-download-mb 48 \
  --output data/quarantine/local_c4_test/candidates.jsonl \
  --manifest reports/local_c4_manifest.json

python scripts/audit_corpus.py --input data/quarantine \
  --output-dir reports/redacted_quarantine --report-dir reports \
  --policy-a-source "reactjs/zh-hans.react.dev:src/content" \
  --policy-a-source "reactjs/ja.react.dev:src/content"

python scripts/validate_corpus.py --input data/quarantine \
  --output reports/schema_validation.json
```

采集器拒绝任何指向 `data/raw/` 的输出路径；请只把脱敏后的 `reports/` 分享给审核者。如需用 DOCX 重新生成小说种子，`clean_docx_to_candidate_jsonl.py` 额外需要 `pip install python-docx`。

## 安全边界

- 采集器不写 `data/raw/`，所有记录 `split=null`、`unapproved_quarantine`。
- `A` 类只表示值得优先人工终审，绝不是自动训练批准。
- 数据集卡许可证不等于上游每篇网页许可证。
- 完整主工作流替换文件见本分支 `corpus_v03_review/HSSM_Corpus_Collect_Clean.yml`（需仓库所有者替换 `.github/workflows/HSSM_Corpus_Collect_Clean.yml`，且与 ZIP 包一起部署，因为工作流默认解压 `HSSM_Corpus_Seed_v0.3.zip`）。
