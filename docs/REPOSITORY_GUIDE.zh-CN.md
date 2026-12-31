# Astral-HSSM 仓库结构与使用指南

## 1. 为什么目前保留根目录发布包

`.github/workflows/HSSM_Pretraining_Freeze.yml` 会在运行时检查根目录的：

- `HSSM_2_1_6_Pretraining_Freeze_RC1.zip`
- `HSSM_2_1_6_Pretraining_Freeze_RC1_PATCH.zip`

并将主包内容展开到 job 工作区、应用补丁后再执行测试和训练。语料工作流也直接检查 `HSSM_Corpus_Seed_v0.2.zip`。因此这三个文件既是归档包，也是当前 CI 的输入契约。

本整理分支不改变上述契约，避免在目录调整时破坏 `FREEZE_MANIFEST.json` 的 71 个锁定文件哈希。

## 2. 主发布包内部结构

展开 `HSSM_2_1_6_Pretraining_Freeze_RC1.zip` 后，根目录为 `HSSM_2_1_6_Pretraining_Freeze_RC1/`，主要内容包括：

- `hssm2/`：模型、SSM、注意力、分层记忆、状态管理、运行时选择与安全/溯源模块
- `ches/`：配套模块
- `scripts/`：语料构建、tokenizer、训练、冻结审计、参数审计和各类 benchmark
- `tests/`：契约、记忆、训练、导出与回归测试
- `freeze/`：冻结模型配置和 `FREEZE_MANIFEST.json`
- `docs/`：设计与验证文档
- `data/raw/`：正式预训练 JSONL 放置位置；包内默认只有说明文件，没有真实训练语料
- 根目录的 `HSSM216_*` 与 `DEV*` 文件：Dev10–Dev32 阶段 manifest、SHA-256 与验证摘要

主包内 `README.md` 和 `docs/` 同样属于冻结哈希锁定文件；本地修改后如需运行冻结检查，应区分“临时实验改动”和“重新发布的冻结版本”。

## 3. 本地展开工具

只查看包内容、大小和哈希：

```bash
python tools/inspect_packages.py
```

展开到独立目录并应用补丁（目标目录已存在时默认拒绝覆盖）：

```bash
python tools/bootstrap_rc1.py --output workspace
```

同时展开语料种子包：

```bash
python tools/bootstrap_rc1.py --output workspace --with-corpus
```

工具只写入指定 `--output` 目录，并拒绝 ZIP 内越界路径，避免直接解压到仓库根目录造成文件混杂。

## 4. 后续完全源码化的前置条件

如果希望把 `hssm2/`、`scripts/`、`tests/` 直接放到仓库根目录并移除 ZIP：

1. 修改 `HSSM_Pretraining_Freeze.yml`，去掉解压和补丁步骤（当前 GitHub 授权需具备 workflow 修改权限）。
2. 同步更新 `FREEZE_MANIFEST.json` 中被有意修改的 `README.md`、工作流文件哈希；模型源码和冻结配置哈希不应改变。
3. 处理语料种子包内的小说原稿公开性，再决定是否将 JSONL 迁入 `corpus_seed/`。
4. 在整理分支跑完冻结审计和测试后再合入 `main`。

## 5. 语料准入原则

`corpus_seed`（包内 `HSSM_Corpus_Seed_v0.2/`）严格区分四类池：

- `pretraining_text`：自然语言预训练正文
- `structured_facts_reserve`：结构化事实储备
- `sft_dialogue_reserve`：对话 SFT 储备，不自动混入基础预训练
- `distillation_reserve`：需单独核验教师条款与授权的蒸馏储备

远程试采结果全部写入 `data/quarantine/`。晋级到 `data/raw/` 前需要人工核验许可、原始出处、PII 与文本质量。
