# Astral-HSSM Corpus Expansion v0.5 Phase 1 — 综合研究结论（Corpus Research Summary）

> 调查日期：2027-01-01。范围：任务 A–E 全部完成于文档层面（调查、审查、评估、架构、路线图）；**未下载、未处理、未测试任何新数据；未修改任何 GitHub 仓库**。

## 1. 交付物清单

| 文件 | 内容 |
|---|---|
| `CORPUS_SOURCE_CATALOG.md` | 7 大领域、26 个候选源的目录（14 个已核验 / 8 个待核验 / 4 个排除或 UNKNOWN） |
| `CORPUS_LICENSE_AUDIT.md` | 五层分离审查（数据集许可/原始版权/ToS/训练授权/再分发），含方法论案例与 UNKNOWN 清单 |
| `CORPUS_QUALITY_MATRIX.md` | 15 个来源 × 10 维度的先验评估矩阵 + 四类能力缺口分析 |
| `CORPUS_ACQUISITION_ARCHITECTURE.md` | 基于 v0.4.2.3 已验证机制的采集架构 + 9 个新 collector 的优先级清单 |
| `CORPUS_EXPANSION_ROADMAP.md` | v0.5.0→v1.0 逐版本目标/交付物/风险/验收/工作量 |

## 2. 核心结论

### 2.1 最重要的发现：许可证干净且高价值的源恰好补齐 v0.4 的三大缺口

v0.4 复盘确认的结构问题是：文学占 93% 字符、推理语料为零、知识语料仅 2.45%。本轮核验出的"可直接进 quarantine"的 8 个源，恰好逐一对应缺口：

| 缺口 | 补位源 | 许可证 | 状态 |
|---|---|---|---|
| 知识 K | **OpenStax**（70 册教材） | CC BY 4.0（逐册版权页确认） | ✅ 已核验 |
| 知识 K / 任务 T | **MDN Web Docs** | CC BY-SA 2.5+ / 示例 CC0 | ✅ 已核验 |
| 推理 R | **GSM8K**（8.5K 分步数学） | MIT | ✅ 已核验 |
| 推理 R | **Metamath set.mm** | CC0（数据库） | ✅ 已核验 |
| 任务 T / 语言 B | **OASST1**（161K 多语言多轮） | Apache-2.0 | ✅ 已核验 |
| 任务 T | **dolly-15k**（15K 人写指令） | CC BY-SA 3.0 | ✅ 已核验 |
| 语言 B / 文学升级 | **Standard Ebooks** | 源文本美国 PD + 贡献 CC0 | ✅ 已核验 |
| 任务 T（带限制） | **No Robots** | CC BY-NC 4.0（非商业锁定） | ✅ 已核验 |

### 2.2 明确排除的源（防止未来误入）

- **ctext.org**：官方 FAQ 明确禁止自动化批量下载与未授权转载 → 永久排除采集。
- **arXiv 全文**：绝大多数仅非独占分发许可，官方 reuse 页明确不授权再使用 → 仅可筛选 CC 子集。
- **ShareGPT 类抓取数据**：无许可证 + ToS 冲突 → 永久排除。
- **Common Crawl**：单页版权广泛不确定 → 不作为采集目标。

### 2.3 与 Gutenberg 版权问题同构的新案例

**MATH 数据集**（Hendrycks et al.）：仓库 MIT 干净，但竞赛原题版权归 AMC/AIME 主办方——这与"Gutenberg 美国公有领域 ≠ 全球公有领域"是同一条原则（数据集许可 ≠ 原始作品版权）。处置：只进 quarantine 作 C 类候选，v0.7 给出书面决议。**WildChat** 则是反向案例：ODC-BY 许可证干净，但内容是 ChatGPT 输出，训练授权链条（OpenAI ToS）悬置——同样只作 C 类候选。

## 3. 优先级建议（下一轮实际开工顺序）

1. **v0.5.0（GSM8K + Metamath）**：工作量最小（各 ≤2 天）、许可证最干净、补最大能力缺口（推理）。GSM8K 仅 8.5K 条——不要因其体量小而低估价值。
2. **v0.5.1（OpenStax + MDN）**：PDF 抽查是唯一人工环节；MDN 清洗管线与 v0.4 的 React/Vue 清洗器同构，边际成本低。
3. **v0.5.2（OASST1 + dolly）**：对话 Schema 草案必须先定稿，否则会重蹈"哈希定义未文档化"的覆辙。
4. MATH / WildChat / FLAN / PubChem：全部保持暂缓，等待 UNKNOWN 清单逐项关闭。

## 4. 尚未解决的问题（UNKNOWN 汇总）

| # | 问题 | 状态 |
|---|---|---|
| 1 | MATH 竞赛原题版权归属与"改编是否构成衍生作品" | ❌ UNKNOWN，v0.7 决议 |
| 2 | OpenAI ToS 当前版本对输出训练竞争模型的表述 | ❌ 未核验 |
| 3 | FLAN Collection 逐子集许可证 | ❌ UNKNOWN，整体暂缓 |
| 4 | ProofWiki 许可证版本页 | ⚠️ 待核验 |
| 5 | Stack Exchange 2019-09 前帖子的 CC BY-SA 3.0 逐帖判定 | ⚠️ 已设计按创建时间判定的方案，未实测 |
| 6 | PubChem 字段级第三方限制 | ⚠️ 待核验 |
| 7 | user_original_corpus v1.3 时代哈希定义不可复现 | 已记录（上一任务发现），v0.6 文档化修复 |
| 8 | 对话类记录 Schema（`conversations[]`）尚未存在 | v0.5.0 工作项 |
| 9 | tokenizer 未冻结 → 所有 token 估算继续搁置 | 沿用既有决策 |

## 5. 执行合规声明

- 本轮**只读取了** GitHub 公开仓库与官方网页（检索核验许可证），**未修改** Astral-HSSM 仓库、未推送文件、未改分支、未批准任何训练数据。
- 所有候选数据（包括上述 8 个干净源）在下载后都只会进入 quarantine：`split=null`、`quarantine_unapproved`、0 自动批准。
- 本轮所有质量评分为**先验评估**（基于来源特性），下载后必须按 v0.4.2.3 的 `char_metrics`/PII/去重门槛实测复检。
- 本目录中的每个"已核验"标记均可通过文内证据链接复核；无法核验之处一律标注 UNKNOWN，未做任何猜测。
