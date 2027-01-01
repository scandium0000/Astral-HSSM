# Astral-HSSM 全球候选语料源目录（Corpus Expansion v0.5 Phase 1）

> 调查日期：2027-01-01。调查者：Astral 数据工程研究助手（AI）。
> 状态标记：`✅ 已核验` = 本轮或此前轮次通过官方页面/官方仓库直接核验；`⚠️ 待核验` = 存在官方来源但许可证/条款细节尚未逐条核验；`❌ UNKNOWN` = 无法确认，不得猜测。
> 核心原则重申：公开可下载 ≠ 获得训练许可；数据集许可证 ≠ 原始作品版权；本目录不含任何已下载或已处理的声明——本轮仅完成调查与规划。

---

## 1. 英文通用知识与教育

| # | 来源 | 发布机构 | 语言 | 内容 | 格式/下载 | 许可证（状态） | 证据链接 |
|---|---|---|---|---|---|---|---|
| 1.1 | Wikipedia（含 Simple English） | Wikimedia Foundation | en/zh/ja 等 | 百科条目 | HF `wikimedia/wikipedia`（20231101 快照，v0.4 已接入）/ API | 文本 CC BY-SA 4.0（共享约束，署名逐页要求）⚠️ 条款细节沿用 v0.4 结论 | https://dumps.wikimedia.org / https://huggingface.co/datasets/wikimedia/wikipedia |
| 1.2 | OpenStax 教科书 | Rice University | en | 大学预科/本科教材（物理、数学、统计、经济、化学、生物等 70+ 册） | 官网 PDF/EPUB/网页，免费直接下载 | **CC BY 4.0**（版权页逐册声明）✅ 本轮核验 2 册；署名格式在版权页有明确模板；商标与封面不受许可覆盖 | https://openstax.org / 版权页样例 https://assets.openstax.org/oscms-prodcms/media/documents/IntroductionToSociology2e-OP_tbTLqMj.pdf |
| 1.3 | Wikibooks / Wikisource | Wikimedia 社区 | en/zh 等 | 开放教材 / 公有领域原文库 | API + dumps | CC BY-SA（站点默认）⚠️ 逐作品核对原文版权 | https://www.wikibooks.org / https://wikisource.org |
| 1.4 | 斯坦福哲学百科（SEP） | Stanford University | en | 学术哲学条目 | 网页 | 各条目版权声明不一，多数保留版权 ❌ 批量采集许可 UNKNOWN | https://plato.stanford.edu |

**结论**：OpenStax 是本域最高优先级新增源——CC BY 4.0 明确、篇幅大、质量高（同行评议）、署名模板现成，且与 v0.4 中"技术文档占 2.45%"的短板互补。

---

## 2. 数学、逻辑、证明与推理

| # | 来源 | 发布机构 | 语言 | 内容 | 格式/下载 | 许可证（状态） | 证据链接 |
|---|---|---|---|---|---|---|---|
| 2.1 | GSM8K | OpenAI | en | 8.5K 小学数学应用题（7.5K 训练 + 1K 测试），含解题步骤 | GitHub JSONL | **MIT**（仓库 LICENSE，2021-08 提交 b0bb162 可见全文）✅ | https://github.com/openai/grade-school-math |
| 2.2 | MATH 数据集（Hendrycks et al. 2021） | UC Berkeley 等 | en | 12,500 道竞赛数学题 + 分步解答 | GitHub / HF 镜像 | 仓库代码 **MIT** ✅；**题目源自 AMC/AIME 等竞赛，竞赛题版权归属主办方 → 训练授权 ❌ UNKNOWN，需按题目逐条评估或仅使用其重写/衍生部分** | https://github.com/hendrycks/math |
| 2.3 | AMPS 预训练数学集 | 同上 | en | 大规模合成数学辅助集 | 由 hendrycks/math README 链接分发 | 数据集本体许可证 ⚠️ 待核验 | https://github.com/hendrycks/math |
| 2.4 | Metamath 证明数据库 | Norman Megill / David A. Wheeler | en（形式化） | set.mm 等形式化数学证明库（数理逻辑、集合论、代数、分析） | 官网下载 .mm 文件 | **数据库 CC0 公有领域**（peano.mm 例外为 GPL）；网站页 FDL/CC BY 双许可 ✅ | http://at.metamath.org/copyright.html |
| 2.5 | ProofWiki | 社区 | en | 数学定义与证明 wiki | MediaWiki API | 站点声明为 CC BY-SA 类 ⚠️ 具体版本页待核验 | https://proofwiki.org |
| 2.6 | FLAN Collection（子集：思维链、多任务模板） | Google Research | en | 指令/CoT 混合集 | google-research/FLAN 仓库脚本生成 | **仓库代码 Apache-2.0** ✅；**数据集由数十个上游数据集混合而成，逐子集许可不一 → 使用前必须逐子集核验，❌ 整体 UNKNOWN** | https://github.com/google-research/FLAN |

**结论**：GSM8K 与 Metamath 是"许可证干净"的推理语料首选；MATH 数据集存在竞赛题版权悬置（与 Gutenberg 类似的美/欧法域问题），只可作为 C 类候选进入 quarantine 并等待逐题核验或以 CC 许可替代品替代。

---

## 3. 计算机科学、算法与软件工程

| # | 来源 | 发布机构 | 语言 | 内容 | 格式/下载 | 许可证（状态） | 证据链接 |
|---|---|---|---|---|---|---|---|
| 3.1 | MDN Web Docs | Mozilla | en/zh/ja 等 | Web API/HTML/CSS/JS 参考与指南 | GitHub `mdn/content` 仓库 | **文档 CC BY-SA 2.5+**；**2010-08-20 后代码示例 CC0**（官方许可页明确）✅ | https://developer.mozilla.org/zh-CN/docs/MDN/Writing_guidelines/Attrib_copyright_license |
| 3.2 | Stack Exchange / Stack Overflow 数据转储 | Stack Exchange Inc. | en | 问答对（含数学、编程、科学各分站） | 官方 quarterly dump（现经个人 profile 下载） | **CC BY-SA 4.0**（2019-09 起，官方 meta 公告；署名强制；商用被劝导走合作通道——个人非商业项目可正常下载）✅ 注意：dump 中存在官方故意插入的"陷阱行"（2025 年社区发现），必须清洗 | https://meta.stackexchange.com/questions/333089 / https://meta.stackexchange.com/revisions/401324/3 |
| 3.3 | Rosetta Code | 社区 | en + 多语言代码 | 同一任务多语言实现（多语言代码习语对照） | MediaWiki API/dump | **GFDL 1.3**（官方声明页）✅；GFDL 对语料再分发的负担需评估，与 CC BY-SA 不自动兼容 | https://www.rosettacode.org/wiki/Rosetta_Code:General_disclaimer |
| 3.4 | React / Vue 官方文档 | Meta / Vue 社区+官方翻译组 | en/zh/ja | 前端框架文档 | GitHub 固定 commit tarball | **CC BY 4.0**（LICENSE-DOCS.md / LICENSE，v0.4 已接入并核验）✅ | reactjs/*, vuejs-translations/* 仓库 |
| 3.5 | The Algorithms | 社区 | 多语言代码 | 经典算法实现 | GitHub | 代码 MIT ⚠️（按仓库逐个核验） | https://github.com/TheAlgorithms |
| 3.6 | GitHub 开源代码 | 各作者 | 多语言 | — | — | **逐仓库许可证核验**；Apache/MIT/BSD 代码可训，GPL/AGPL 有传染条款问题；仅凭"公开仓库"不构成训练授权 | — |

---

## 4. 自然科学与工程技术

| # | 来源 | 发布机构 | 语言 | 内容 | 格式/下载 | 许可证（状态） | 证据链接 |
|---|---|---|---|---|---|---|---|
| 4.1 | OpenStax（见 1.2，跨域：物理/化学/生物/工程） | Rice University | en | 理工教材 | 同 1.2 | CC BY 4.0 ✅ | 同 1.2 |
| 4.2 | PubChem | NCBI / NIH | en | 化合物属性、安全、文献摘要（文本部分） | 官方 FTP / PUG-REST 批量接口（官方支持 bulk） | 免费开放、官方鼓励下载 ✅（开放性）；**逐字段许可证与第三方数据限制 ⚠️ 待核验（PubChem 数据政策要求署名，部分子集受提交方约束）** | https://pubchem.ncbi.nlm.nih.gov/docs/downloads |
| 4.3 | arXiv | Cornell University | en | 学术论文 | OAI-PMH 元数据；全文 PDF | **多数全文仅"非独占分发许可"，不授权再分发或训练使用**（官方 reuse 页）✅ → 全文仅可按逐篇许可证筛选 CC 标记的子集；元数据可有限使用；批量 API 需 ≥3s 间隔 | https://info.arxiv.org/help/license/reuse.html / https://info.arxiv.org/help/ir.html |
| 4.4 | 美国联邦政府作品（NASA/DOE/USDA/NOAA 教材与科普） | 美国政府 | en | 科普与工程文档 | 各机构官网 | 美国联邦政府作品通常属公有领域（17 U.S.C. §105）✅ 原则明确；**逐页确认无第三方版权内容后可用** | 如 https://www.nasa.gov / https://energy.gov |
| 4.5 | Common Crawl WET | Common Crawl Foundation | en/多语 | 网页正文提取 | S3/HTTP 官方档案 | 数据集可获取 ✅；**单页内容版权各异，训练使用存在广泛版权不确定性 → 低优先级，仅作背景调查** | https://commoncrawl.org/get-started |

---

## 5. 多轮对话、任务执行、工具调用

| # | 来源 | 发布机构 | 语言 | 内容 | 格式/下载 | 许可证（状态） | 证据链接 |
|---|---|---|---|---|---|---|---|
| 5.1 | OpenAssistant Conversations（OASST1） | LAION-AI 社区 | 35 语言（含 zh/ja） | 161,443 条人写消息、461,292 条质量评分、10K+ 会话树（含偏好排序） | HF `OpenAssistant/oasst1` / `oasst2` | HF 数据集卡 **Apache-2.0** ✅（本轮核验 metadata）；论文 arXiv:2304.07327 | https://huggingface.co/datasets/OpenAssistant/oasst1 |
| 5.2 | databricks-dolly-15k | Databricks | en | 15,087 条人写指令-回答（8 类行为） | HF / GitHub | **CC BY-SA 3.0**（官方博客与仓库 README 明确"可用于任何目的，包括商业"）✅ 注意 context 字段含 Wikipedia 文本（CC BY-SA） | https://databricks.com/blog/2023/04/12/dolly-first-open-commercially-viable-instruction-tuned-llm |
| 5.3 | WildChat-1M | Allen Institute for AI | 68 语言 | 100 万条真实用户-ChatGPT 对话（已去毒、Presidio 去 PII） | HF `allenai/WildChat-1M` | **ODC-BY**（2024-06-26 起追溯适用）✅ 许可证本身宽松；**但内容是 ChatGPT 输出，OpenAI 服务条款对竞争性模型训练的限制仍悬置 ❌ 风险 UNKNOWN**（与 Alpaca 类数据的同样问题，Databricks 官方博客明确指出该类数据"污染"问题） | https://huggingface.co/datasets/allenai/WildChat-1M |
| 5.4 | No Robots | Hugging Face | en | 10,000 条人写指令演示（非模型生成） | HF `HuggingFaceH4/no_robots` | **CC BY-NC 4.0** ✅（HF 卡）——**非商业限制**；Astral 为非商业个人项目可考虑，但衍生模型发布条款受限 | https://huggingface.co/datasets/HuggingFaceH4/no_robots |
| 5.5 | FLAN Collection（见 2.6） | Google Research | en | 指令微调混合集 | 见 2.6 | 逐子集核验，整体 UNKNOWN | 见 2.6 |
| 5.6 | ShareGPT 系抓取数据 | 第三方镜像 | 多语 | 用户抓取的 ChatGPT 对话 | — | **无许可证、来源 ToS 冲突 → 排除** ❌ | — |
| 5.7 | 工具调用类（ToolBench/API-Bank 等） | 学术团队 | en | API 调用轨迹 | HF | 逐个核验 ❌ 本轮未核验，列入 v0.6 待办 | — |
| 5.8 | 用户原创语料（Astral 自有） | 项目负责人本人 | zh/en | user_original_corpus v1.4（150 条，quarantine） | 本地 | 作者自有人工创作；license 字段 `pending_author_selection` | 仓库 `data-transfer` 分支 |

---

## 6. 文学、叙事与语言表达

| # | 来源 | 发布机构 | 语言 | 内容 | 格式/下载 | 许可证（状态） | 证据链接 |
|---|---|---|---|---|---|---|---|
| 6.1 | Project Gutenberg | Gutenberg 基金会 | en/zh/ja | 1929 年前出版物（v0.4 已接入 160 部） | HTTPS 直下 | 美国公有领域 ✅（沿用 v0.4 逐作品证据与法域边界结论） | https://www.gutenberg.org |
| 6.2 | 青空文库 | 社区 | ja | 日本公有领域作品（v0.4 已接入 277 篇 + 91 条过渡期候选） | 官方 CSV/ZIP | 版权届满/权利人同意两类需区分（沿用 v0.4.2 结论）✅ | https://www.aozora.gr.jp |
| 6.3 | Standard Ebooks | 志愿者项目 | en | 公有领域经典**专业级校对重排版**（Git 管理、语义标注、错误率远低于 Gutenberg 粗校对） | GitHub 逐书仓库 / 官网 EPUB | **源文本美国公有领域；制作贡献 CC0**（每书 LICENSE.md 明确）✅ | https://standardebooks.org / 样例 https://github.com/standardebooks/john-dewey_the-public-and-its-problems |
| 6.4 | 中国哲学书电子化计划（ctext.org） | Donald Sturgeon | zh（文言） | 先秦两汉古籍数字版 | 网页（需登录下载纯文本插件） | **内容受版权保护、明确禁止自动化批量下载与未经书面许可转载**（FAQ 官方页）✅ → **不得采集；仅可在引用合理数量的前提下人工使用** | https://ctext.org/faq |
| 6.5 | LibriVox | 志愿者 | 多语 | 公有领域图书有声读物 | 官网 | 音频 CC0/公共领域 ⚠️（文本价值低，仅列表） | https://librivox.org |

---

## 7. 用户原创及明确授权数据

- **user_original_corpus v1.4**（150 条，傲娇人格对话，P01–P08）：已完成 v1.3→v1.4 执行真实性修订（26 条重写）；全部 `quarantine`、`license=pending_author_selection`。这是"领域 7"的种子集，也是最需要作者本人持续扩充的类别。
- **建议的授权采集机制**：为 Astral 建立一个"贡献者授权表"模板（每条记录对应作者声明 + 许可证选择 + 时间戳），供本人与未来志愿者使用，避免重蹈 v1.3 时代哈希定义未文档化的覆辙。

---

## 数据源统计

| 状态 | 数量 |
|---|---|
| ✅ 本轮/前轮已核验许可证 | 14 |
| ⚠️ 待核验细节 | 8 |
| ❌ UNKNOWN / 排除 | 4（SEP、ShareGPT、arXiv 全文、ctext 采集） |

**本目录唯一成果指标不是数据源数量，而是"许可证干净且可自动获取"的来源清单：目前为 OpenStax、GSM8K、Metamath、OASST1、dolly-15k、MDN、Standard Ebooks、Stack Exchange（个人非商业）8 个，其中 4 个已在 v0.4/v1.4 之外从未进入 Astral 流水线。**
