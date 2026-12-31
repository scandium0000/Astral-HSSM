# 第一阶段：现有语料复核与过滤器审计摘要

> 完整 172 行报告与全部证据表见交付种子包 `reports/phase1_existing_corpus_audit.zh-CN.md`；本文件方便在 GitHub 网页快速审阅核心结论。

日期：2026-12-31  
状态：**复核完成；所有语料继续留在隔离区，未写入 `data/raw/`。**

## 1. 交接版本与 GitHub 实际状态不一致

复核时 `main` 最新提交为 `96182f60a9b777fb6a06b2caf601a737f2d75634`，根目录和 Actions 运行 #1–#5 都是 **Corpus Seed v0.2**。交接文档提到的 `HSSM Corpus Collect, Filter and Audit v0.3`、`quality-audit`、`filter_chinese_webtext2.py`、`filter_japanese_wikipedia.py` 当时并未上传到 GitHub。

Run `52914267080`（#5）确实成功并产出约 697 KB Artifact（SHA-256 摘要 `9165e531f517be24c9672e63bb6a60a550950fbc6082f0b28f55d72c84b9c239`），但原 Artifact ZIP 对未登录下载接口不可直接取得。因此本次直接下载 v0.2 种子包检查小说与脚本，并对固定版本 Common Corpus 默认配置分片 `common_corpus_1/subset_100_1.parquet` 用 HTTP Range 独立重跑。

## 2. Common Corpus 259 条精确重现与核心问题

- 默认分片实际只有 **69,907 行**（不足 100,000 扫描上限）。仓库原 v0.2 `canon_lang()` 遇到 Parquet 中的 `"English"` 全称会输出 `"english"`，**未修补的仓库原脚本扫描后产出 0 条**；加上语言全称映射后精确重现 **259 条**，证明 Run #5 运行的是未提交回仓库的补丁代码。
- 原始字符总量 **714,049**（规范化换行/空白后为 713,710）；<500 字 **229**、<1000 字 **238**、>10,000 字 **16**，与交接完全吻合。
- **229 条 VoxPopuli** 合计仅 82,122 原始字符（均值 358.6）；**30 条 CCC** 合计 631,927 字符（占 88.4% 字符量），带来导航残留和模板重复。
- 精确 SHA-256 重复为 0，但近似模板重复存在（OPENEI 页面形成最多 8 篇的近似簇；较低阈值探索中 4-gram Jaccard 最高达 0.839）。
- 原始标识 **0/259 是合法 HTTP URL**：229 个议会片段 opaque ID + 30 个无 scheme 裸域名。
- **重大许可冲突**：30 条被标 `CC0-1.0` 的 CCC 网页中，**11 条正文明确写有 Creative Commons Attribution 4.0 许可声明**。数据集行标签不能当作原网页最终授权。
- 交接的 `242 manual / 17 PII` 无法在没有 v0.3 脚本的情况下精确还原，且 PII 规则误报明显：紧电话正则 4 个命中全部是 ISSN＋年份（如 `1096-3642.2009`），宽泛数字规则 20 个命中多是 DOI/ISSN/年份。排除误报后本批只剩 **1 个机构作者联系邮箱**（本报告中不写出原始地址）。本次将 259 条**全部定为 C 类**。

## 3. 用户小说 130 章

- 130 章、357,101 字符、261,378 汉字；最小 1,815 / 中位 2,679.5 / 均值 2,747 / 最大 3,925 字符，CV 0.1386；无精确重复、无跨章长句大量复制、引号配对正常、PII 启发式命中 0。
- 全部标题采用“第 N 章 关于……这件事”模板；102/130 章中少于 20 字的短行占比超过一半，呈明显网文短段对白风格。
- 章末日志格式分叉：第 1–5 章无方括号样式，第 6–130 章（125 章）为 `【Astral 的观察日志...】` 方括号样式。
- 字段正确保留 `origin_type=human_authored_ai_assisted_edit` 和 `license=AUTHOR_CLAIMED_AUTHORIZED`（ChatGPT/Qwen/GLM 辅助修改，无逐章精确映射）。本次评级 **B 类 `quality_screen_pass_pending_rights_review`**。
- DOCX 原文件 SHA-256：`6da5fd80400feb064dd09b8a49b1f5730e25930232da6165f7d0309a30dfd1f4`；`core.xml` 有标题写“第 1—100 章”、`creator=OpenAI`、2013 时间戳等模板残留，同时 `subject/description` 明确写“文风统一修订”和“修正解释性旁白”。不能仅凭这些属性定作者归属，需作者权利确认，并注意公开仓库中原稿正公开可见。

## 4. 过滤器误判/漏判与工程缺陷（完整 15 项对照见 ZIP 报告）

1. v0.2 语言全称映射 bug 导致 Common Corpus 0 输出。
2. `datasets.load_dataset(streaming=True)` 枚举约一万个文件元数据导致 **OOM 退出码 137**；改用指定 Parquet 的 HTTP Range 批次读取解决。
3. 把非 URL `identifier` 直接写入 `source_url`；200 字门槛放进 229 条发言碎片；只做精确哈希去重漏掉近似模板。
4. 元数据 `CC0-1.0` 与原网页 `CC BY 4.0` 声明冲突未检测。
5. PII 把 ISSN/ISBN/DOI/包版本误判为电话、邮箱、信用卡，却漏掉新试采 ChineseWebText2 中 **6/100** 真实咨询/监督电话与手机号。
6. v0.2 工作流直接把 `data/quarantine/**/*.jsonl` 上传到 Actions Artifact，存在未脱敏文本公开下载面。
7. 旧 Common Pile / OASST 存在 `text` 与 `cleaned_text_sha256` 不一致、OASST `origin_type` 不在 Schema 枚举、缺少 `work_group_id`（对话树跨 train/val 泄漏风险）等问题。
8. ChineseWebText2 高分样本仍有论坛拼接、SEO 网盘广告和替换字符乱码；LLM-jp KAKEN README 说有 `meta` 但训练文件实际只有 `text`，且 GitLab API raw 返回 LFS 指针。
9. Aozora 按文本去重可能留下作者 meta 而删掉译者行，必须按官方 CSV 做作品级多角色核验；Wikibooks 官方转储是原始 wikitext 而非清洗正文。
