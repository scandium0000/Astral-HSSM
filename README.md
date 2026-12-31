# Astral-HSSM

HSSM 2.1.6 随机初始化混合架构（SSM + Sliding Window Attention + Hierarchical Memory）模型与配套语料工程。

## 当前仓库状态

- `HSSM_2_1_6_Pretraining_Freeze_RC1.zip`（及补丁包）：模型 RC1 冻结源码与配置，**尚未完成真实语料预训练**。
- `.github/workflows/HSSM_Pretraining_Freeze.yml`：RC1 冻结验证与真实语料训练工作流（默认 `validate-only`）。
- `.github/workflows/HSSM_Corpus_Collect_Clean.yml`：当前 main 上的语料工作流仍为 v0.2。
- `corpus_v03_review/`：Corpus Seed v0.3 审核报告与待替换工作流（审阅目录，不自动触发 Actions）。完整可运行的 `HSSM_Corpus_Seed_v0.3.zip`、来源登记 CSV/JSON、21 个脚本与脱敏审核副本随本次任务交付包提供，本 PR 不重复上传原始隔离语料。

## 语料安全原则

- 所有采集器只写隔离区，绝不写 `data/raw/`。
- 数据集仓库许可证不等于上游每篇文本许可证；CC0/CC BY/CC BY-SA/ODC-BY 等标签都要核对适用范围。
- 用户原创与 AI 辅助修改小说登记为 `AUTHOR_CLAIMED_AUTHORIZED`，不得伪装为 CC0；第三方模型蒸馏数据独立记录教师与条款。
- 模型使用第三方模型蒸馏数据时仍可能传递教师知识，需如实披露。
