# Corpus Seed v0.3 审阅说明

本目录用于在 GitHub 网页直接 Review 三份核心报告与更新后的工作流 YAML。

完整工程交付物（由本次任务单独提供，不在本分支重复上传原始隔离文本）：

- `HSSM_Corpus_Seed_v0.3.zip`：21 个脚本、Schema、28 项测试、24 项来源登记表（JSON + CSV）、完整五阶段报告、SHA-256 清单和脱敏审核副本。
- `HSSM_Corpus_v0.3_Repo_Overlay.zip`：解压/上传到仓库根目录即可放入 `HSSM_Corpus_Seed_v0.3.zip`、根 README，并替换 `.github/workflows/HSSM_Corpus_Collect_Clean.yml`。

## 部署步骤

1. 先审阅 `HSSM_Corpus_Collect_Clean.yml`，再把它上传替换 `.github/workflows/HSSM_Corpus_Collect_Clean.yml`（保持文件名不变，只维护这一个主语料工作流）。
2. 将完整 ZIP 中的 `HSSM_Corpus_Seed_v0.3.zip` 上传到仓库根目录。首次运行前暂时保留旧 `HSSM_Corpus_Seed_v0.2.zip`。
3. 手动运行新工作流，第一次 mode 选 `validate-seed`（内部会同时跑 28 项 pytest 测试、脱敏审核、Schema 检查和 `data/raw` 为空断言）。
4. 通过后再删除旧 v0.2 ZIP，按需运行 `quality-audit` 或小规模试采模式。

## 为什么不把新 YAML 直接放在 `.github/workflows/` 提交

当前 GitHub MCP OAuth 授权没有 `workflow` 修改权限（推送新 workflow 文件会被拒绝）。本分支放在 `corpus_v03_review/` 供审阅；完整 Overlay ZIP 中的目标路径已经是 `.github/workflows/HSSM_Corpus_Collect_Clean.yml`，仓库所有者可直接替换。

## 隐私与公开仓库提醒

- 本分支和本 PR 不上传未脱敏的 Common Corpus / 中文网页 / 日文网页原始试采 JSONL。
- 新工作流只上传 `reports/`（语料文本来自 `reports/redacted_quarantine/` 脱敏审核副本），并在上传前断言采集器没有写入 `data/raw`。
- 仓库目前为 Public，旧 `HSSM_Corpus_Seed_v0.2.zip` 包含小说原始 DOCX 与正文 JSONL。若不希望公开，请将仓库设为 Private；仅删当前文件不会清除 Git 历史。
