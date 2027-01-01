# Astral-HSSM 语料许可证与训练授权审查（Corpus Expansion v0.5 Phase 1）

> 调查日期：2027-01-01。所有结论区分五层：①数据集许可证 ②原始作品版权 ③网站服务条款 ④机器学习训练授权 ⑤再分发权限。
> 标记：✅ 证据充分；⚠️ 部分核验；❌ UNKNOWN（不得猜测）。

## 审查总表

| 来源 | ①数据集许可证 | ②原始作品版权 | ③网站/服务条款 | ④训练授权 | ⑤再分发 | 综合判定 |
|---|---|---|---|---|---|---|
| OpenStax | CC BY 4.0（逐册版权页）✅ | 教材原文为 Rice University 委托创作；含少量引用图需注意 | 免费提供，无采集禁令 ✅ | CC BY 4.0 不限用途 ✅ | 允许，须逐页署名模板 ✅ | **A 级可用** |
| GSM8K | MIT ✅ | 题目由 OpenAI 雇作者原创 ✅ | GitHub 无额外条款 ✅ | MIT 不限用途 ✅ | 允许，保留版权声明 ✅ | **A 级可用** |
| Metamath 数据库 | CC0（数据库）/ GPL（peano.mm 例外）✅ | 贡献者被要求以公有领域贡献 ✅ | 官网明确 ✅ | CC0 明确 ✅ | 明确 ✅ | **A 级可用（排除 peano.mm）** |
| OASST1 | HF 卡 Apache-2.0 ✅ | 志愿者按站点条款授权发布 ⚠️（个体会话中或含引用内容） | open-assistant.io 已归档，无活跃条款冲突 ✅ | Apache-2.0 明确 ✅ | 允许 ✅ | **A- 级可用（含 PII/毒性字段需沿用官方标注）** |
| databricks-dolly-15k | CC BY-SA 3.0 ✅ | 人工原创 ✅；context 字段 = Wikipedia 文本（CC BY-SA）⚠️ | 无 ✅ | 明确"任何目的" ✅ | 允许，SA 传染适用再分发版本 ⚠️ | **A- 级可用**（训练授权明确；若分发语料包需注意 SA） |
| MDN | 文档 CC BY-SA 2.5+；示例 CC0 ✅ | Mozilla 与社区作者 | 官方许可页无采集禁令 ✅ | CC 授权涵盖训练 ✅ | SA 义务 ⚠️ | **B+ 级可用**（SA 语料整体再分发时需保持许可链） |
| Standard Ebooks | CC0（贡献）✅ | 美国公有领域；**法域边界与 Gutenberg 相同** ⚠️ | 官网鼓励下载 ✅ | 明确 ✅ | 明确 ✅ | **B+ 级可用**（按 v0.4 同等法域规则逐书核验卒年） |
| Stack Exchange dump | CC BY-SA 4.0 ✅ | 用户贡献（转储时一并授权）⚠️ 2019 年前内容为 CC BY-SA 3.0，逐帖版本需按创建时间判定 | 2023 起下载经 profile；商用被劝导走合作通道——**个人非商业项目不在限制之列** ✅ | CC 授权涵盖 ✅ | 署名强制 + SA ⚠️ | **B 级可用（个人非商业）** |
| MATH（Hendrycks） | 仓库 MIT ✅（代码与加载器） | **竞赛原题版权归 AMC/AIME 主办方** ❌ UNKNOWN | GitHub 无额外条款 ✅ | 数据集本体训练授权 ❌ UNKNOWN | ❌ UNKNOWN | **C 级候选，仅 quarantine**；与 Gutenberg 版权问题同构，需逐题核验或弃用 |
| WildChat-1M | ODC-BY ✅ | ChatGPT 生成 + 真实用户输入（PII 已脱敏）⚠️ | **OpenAI ToS 对竞争模型训练的限制悬置** ❌ UNKNOWN（Databricks 官方博客将此类数据定性为"污染"） | ❌ UNKNOWN | ODC-BY 允许再分发 ✅ | **C 级候选**：许可证干净但内容版权链条不干净 |
| No Robots | CC BY-NC 4.0 ✅ | 人写原创 ✅ | 无 ✅ | **非商业限制**——Astral 非商业可用，但衍生模型不可商用 ⚠️ | NC 传染 ⚠️ | **B 级可用（锁定非商业）** |
| FLAN Collection | 仓库代码 Apache-2.0 ✅；**数据集本体 ❌ 逐子集 UNKNOWN** | 上游数十个数据集混合 ❌ | — | ❌ UNKNOWN | ❌ | **暂缓**，除非逐子集核验（v0.6 待办） |
| Wikipedia | CC BY-SA 4.0 ✅（沿用 v0.4） | 贡献者授权 Wikimedia ✅ | 逐页署名义务 ⚠️ | ✅ | SA + 署名清单义务 ⚠️ | **B 级（沿用 v0.4 C 类处理）** |
| Gutenberg | 美国公有领域 ✅（沿用 v0.4 逐作品证据） | 法域边界：EU life+70 逐作品核验 ⚠️ | 站点无训练禁令 ✅ | ✅（限已核验作品） | ✅ | 沿用 v0.4 结论 |
| 青空文库 | 版权届满/权利人同意两类 ✅（沿用 v0.4.2） | 91 条 1951–1967 过渡期候选待人工确认 ⚠️ | 官方未禁止 ✅ | ✅（限核验作品） | ✅ | 沿用 v0.4.2 结论 |
| ctext.org | 无开放许可 ❌ | 内容受版权保护 ✅（官方 FAQ） | **明确禁止自动化批量下载与未经书面许可转载** ✅ | ❌ 无授权 | ❌ | **排除采集**；仅允许"引用合理数量"的人工参考 |
| arXiv 全文 | 多数 = 非独占分发许可，不授权再使用 ✅（官方 reuse 页） | 作者保留版权 ✅ | API ToU 限制批量 ❌（≥3s 间隔，>1000 篇需联系） | 多数 ❌ UNKNOWN | 仅 CC 标记子集 ⚠️ | **排除全文批量抓取**；可筛选 OAI-PMH 中 CC 许可子集 |
| PubChem | 开放下载 ✅；字段级许可 ⚠️ 待核验 | 部分来自第三方提交方 ❌ | 官方支持 bulk ✅ | ⚠️ | ⚠️ | 低优先级，仅文本描述性字段可考虑 |
| Common Crawl WET | 可获取 ✅；单页版权 ❌ 广泛不确定 | ❌ | robots 遵循 ✅ | ❌ 广泛不确定 | ❌ | 低优先级，仅作背景调查 |
| ShareGPT 系 | 无许可 ❌ | OpenAI ToS 冲突 ❌ | ❌ | ❌ | ❌ | **永久排除** |

## 五层分离的关键案例（审查方法论示例）

1. **dolly-15k**：数据集许可证是 CC BY-SA 3.0（①✅），但其 context 字段嵌入 Wikipedia 文本——原始作品版权属于 Wikimedia 贡献者（②），若把 context 作为独立文本再分发，SA 义务随文本而非仅随数据集走（⑤）。
2. **MATH 数据集**：仓库 MIT（①）不改变竞赛题主办方对原题的版权（②），MIT 只覆盖搬运格式与解法标注（④ 部分成立）。这与"Apache-2.0 项目不能推断第三方语料可 Apache-2.0"是同一条原则。
3. **WildChat**：ODC-BY（①⑤干净）≠ 训练授权干净（④），因为内容本身是另一家模型厂商的输出（②③悬置）。

## 尚未确认的风险清单

- MATH 数据集中竞赛原题的版权归属与"竞赛题改编是否构成衍生作品"——❌ UNKNOWN
- OpenAI ToS 在 2026–2027 年对"用其输出训练竞争模型"条款的最新表述——❌ UNKNOWN（未核验当前版本 ToS）
- OASST1 个体会话内嵌入的第三方引用文本——⚠️ 按记录抽样核验
- Stack Exchange 2019-09 之前帖子的 CC BY-SA 3.0 归属——⚠️ 按创建时间字段判定
- PubChem 描述字段第三方来源——⚠️ 待核验
- ProofWiki 具体许可证版本页——⚠️ 待核验
- FLAN 各子数据集许可——❌ UNKNOWN（整体暂缓）

> 结论：本轮新增"许可证干净"可进入 quarantine 的源为 **8 个**（OpenStax、GSM8K、Metamath、OASST1、dolly-15k、MDN、Standard Ebooks、Stack Exchange 个人非商业）；MATH、WildChat、No Robots 为**带已知限制的 C/B 级候选**；FLAN、PubChem、Common Crawl 暂缓；ctext、arXiv 全文、ShareGPT **排除**。
