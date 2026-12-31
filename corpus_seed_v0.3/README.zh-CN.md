# Astral / HSSM 语料种子包 v0.3（GitHub 源码目录版）

本目录 `corpus_seed_v0.3/` 是 PR #2 中的**解压后源码版**，方便在 GitHub 网页审阅和 checkout 后直接运行测试。已从 GitHub 分支重新下载本目录并实测：**21 个脚本、28 项 pytest 全部通过**。

## 与完整 ZIP 包的关系

- 为避免重复上传原始语料，本目录**不包含** `data/quarantine/` 下的小说正文 JSONL，也不包含外部原始网页试采文本或脱敏样本 JSONL。
- 完整的 `source_registry.json`（24 项）、`source_evaluation_table.csv` 和 `source_evaluation_table.json`、完整五阶段长报告、脱敏审核副本、`PACKAGE_MANIFEST.json` 与 `SHA256SUMS.txt` 均在随任务交付的 **`HSSM_Corpus_Seed_v0.3.zip`** 中。本目录 `data/registry/SOURCES_README.md` 也有说明。
- 本目录的 2 份 JSON Schema 和 `requirements.txt` 已就位；如需把 CSV 转成 JSON 校验，Schema 文件路径为 `schemas/data_source_evaluation.schema.json`。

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

## 与二进制 ZIP 和新工作流部署的关系

当前 GitHub MCP 写入工具只支持原样文本内容（不接受 base64 二进制参数），且 OAuth 授权没有 `workflow` 修改权限。因此：

- **已上传**：PR #2 分支上的完整源码目录 `corpus_seed_v0.3/`（文本脚本、Schema、测试、说明）以及 `corpus_v03_review/` 中的报告和待替换 YAML。
- **未直接以二进制形式出现在 Git 工作树**：根目录 `HSSM_Corpus_Seed_v0.3.zip`，以及 `.github/workflows/HSSM_Corpus_Collect_Clean.yml` 的替换。

如需让现有/新工作流直接找到根目录 ZIP，推荐下载 **`HSSM_Corpus_v0.3_Repo_Overlay.zip`** 解压到本地仓库根目录后提交（里面目标路径已完全对齐）：

```bash
git checkout main && git pull
git checkout -b chore/deploy-corpus-seed-v0.3
# 将 Overlay ZIP 内容解压覆盖到当前仓库根目录
git add HSSM_Corpus_Seed_v0.3.zip .github/workflows/HSSM_Corpus_Collect_Clean.yml README.md
git commit -m "chore(corpus): deploy Corpus Seed v0.3 package and single audit workflow"
git push -u origin chore/deploy-corpus-seed-v0.3
```

随后通过 PR 合入并在 GitHub Actions 首次运行 `validate-seed`。

## 安全边界

- 采集器不写 `data/raw/`，所有记录 `split=null`、`unapproved_quarantine`。
- `A` 类只表示值得优先人工终审，绝不是自动训练批准。
- 数据集卡许可证不等于上游每篇网页许可证。
