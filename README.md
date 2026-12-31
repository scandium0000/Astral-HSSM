# Astral-HSSM

HSSM 2.1.6 预训练冻结候选版（RC1）与配套语料采集、许可过滤工具。

> **当前状态**：模型源码与配置处于预训练冻结候选阶段，**尚未完成真实语料预训练**，也不是已训练模型权重发布。128K 上下文是设计目标，当前 RC1 工作流只开放 512–4096 tokens。

## 仓库入口

仓库当前保留 3 个发布包作为 GitHub Actions 的直接输入；它们的路径被现有工作流引用，请勿随意移动或改名：

| 文件 | 作用 |
| --- | --- |
| `HSSM_2_1_6_Pretraining_Freeze_RC1.zip` | HSSM 1.5B 模型源码、冻结配置、训练/评测脚本、测试和历史验证材料 |
| `HSSM_2_1_6_Pretraining_Freeze_RC1_PATCH.zip` | RC1 的两个测试文件补丁，由工作流在展开主包后应用 |
| `HSSM_Corpus_Seed_v0.2.zip` | 语料来源登记、许可过滤、隔离区、测试与来源评估报告 |

在 GitHub 网页上想直接阅读代码，或在本地开发而不想手工解压时，可查看 [仓库结构与使用指南](docs/REPOSITORY_GUIDE.zh-CN.md)，或使用 `tools/bootstrap_rc1.py` 一键展开并应用补丁。

## 模型概况

- 目标参数量：`1,495,810,051`；随机初始化，不使用第三方预训练权重
- 32 层：24 层 SSM + 8 层滑动窗口注意力；隐藏维度 2048，16 头
- 分层记忆注入层：8、16、24；SentencePiece BPE 词表 65,536
- 冻结配置：`freeze/hssm2_1p5b_pretraining_freeze.json`（位于主发布包内）
- 冻结锁：主发布包内的 `freeze/FREEZE_MANIFEST.json`

## 快速开始

在本机或开发机上把 RC1 源码安全展开到 `workspace/`（不会改动发布包）：

```bash
python tools/inspect_packages.py
python tools/bootstrap_rc1.py --output workspace

cd workspace/HSSM_2_1_6_Pretraining_Freeze_RC1
python -m pip install --no-deps -e .
python -m scripts.check_pretraining_freeze --manifest freeze/FREEZE_MANIFEST.json
```

## GitHub Actions

- **HSSM 2.1.6 Pretraining Freeze RC1**
  - `validate-only`：在 CPU runner 上检查冻结哈希、完整测试和精确 1.5B 参数量。
  - `real-data-pretrain`：在带 `hssm-gpu` 标签的 self-hosted runner 上训练。要求单张 NVIDIA GPU（总显存 ≥80 GB、空闲 ≥70 GB、BF16、CUDA 版 PyTorch 2.10.0），并配置 secret `HSSM_CHECKPOINT_HMAC_KEY`。
- **HSSM Corpus Collect and Clean v0.2**
  - 校验种子包，或试采 Common Corpus、Common Pile、OASST1。
  - 输出只进入隔离区并作为 Actions artifact 上传，**不会自动写入正式训练目录 `data/raw/`**。

## 数据与权利提醒

- 正式训练要求 `data/raw/*.jsonl` 具备 `text`（或 `content`）、`source`、`license`（或 `license_id`）和 `language`；默认许可白名单为 `CC0-1.0`。
- 语料种子包内保留了 130 章中文小说候选 JSONL，许可标记为 `AUTHOR_CLAIMED_AUTHORIZED`（作者自述授权，未经独立核验）。它目前处于隔离区，且体量不足以单独满足默认 1000 万训练 token 门槛。
- **本仓库为公开仓库**，语料种子包内也包含小说原始 DOCX。若不希望原稿公开，请将仓库设为 Private；仅删除当前文件不会清除 Git 历史中的副本。
