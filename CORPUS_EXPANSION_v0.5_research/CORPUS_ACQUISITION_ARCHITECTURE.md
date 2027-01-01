# Astral-HSSM 语料采集与处理架构（Corpus Expansion v0.5 Phase 1）

> 目标：在**零云算力、单人开发、课余时间**的约束下，建立可持续、可复现、fail-closed 的采集流水线。本架构是 v0.4.2.3 已验证机制的推广，不是推翻重来。

## 1. 设计原则

1. **复用已验证组件**：`corpus_core.py`（normalize/PII/metrics/分级）、`validate_corpus.py`（Seed v0.3 Schema）、字段感知 `package_pii_scan.py`（v0.4.2.3）、fail-closed 构建器与加固 Overlay 应用器——全部保留，新源只是新增 collector。
2. **一切写入 quarantine**：`split=null`、`quarantine_unapproved`、0 自动批准，与 v0.4.x 完全一致。
3. **官方接口优先**：只用官方 FTP/API/dump/固定 commit 下载；不绕过任何访问控制、robots、付费墙或 ToS（ctext、arXiv 全文已在 LICENSE_AUDIT 中排除）。
4. **单人可维护**：每个 collector ≤200 行 Python + 标准库/requests；断点续传用"缓存目录 + 清单哈希"实现，不引入重型框架。

## 2. 流水线总览

```
official_source ──► collector_*.py ──► cache/<source>/ (原始文件+sha256)
                          │
                          ▼
                 cleaner_*.py (格式转换→normalize_text)
                          │
                          ▼
                 evaluate (char_metrics / PII / 去重 / 分级)
                          │
                          ▼
        data/quarantine/<family>/<source>.jsonl  (split=null)
                          │
        ┌─────────────────┼──────────────────┐
        ▼                 ▼                  ▼
  validate_corpus   package_pii_scan   cross-dedup(对全历史)
        │                 │                  │
        └────────► reports/*.json ◄─────────┘
                          │
                          ▼
              fail-closed build (任一门槛不过→非零退出)
                          │
                          ▼
            data-transfer 分支 ZIP + 独立验收脚本
```

## 3. Collector 设计规范（每个新源一个文件）

| 组件 | 要求 |
|---|---|
| 元数据记录 | 每条记录：`source_url`、固定 commit/版本、下载时间戳（UTC）、原始文件 SHA-256、许可证标识与证据 URL |
| 完整性校验 | 下载后立即算 SHA-256 并写 `cache/<source>/manifest.jsonl`；重跑时先对账，跳过已缓存 |
| 断点续传 | 按"清单驱动的批处理"：每批 N 条，处理进度写 `state.json`，崩溃后从最后一批恢复 |
| 格式转换 | XML/EPUB/PDF→纯文本：XML 用标准库解析；EPUB 用 zipfile+html.parser；PDF 仅用于 OpenStax（提取后必须人工抽查 5 页/册） |
| JSONL 标准化 | 沿用 Seed v0.3 Schema：`id/text/source/license/language/origin_type/split/cleaned_text_sha256` + `work_group_id`；对话类新增 `conversations[]` 顶层结构需先扩展 Schema 草案（v0.5.0 工作项） |
| 去重 | 精确哈希 + 8 字符 shingle MinHash（已有 `near_duplicate_pairs`）+ **跨全历史版本比对**（v0.4.2.1 的教训：必须与 Seed v0.3 及所有历史包交叉去重，URL 命中且相似度低者保留并标记冲突，不直接删除） |
| PII 检查 | `corpus_core.scan_pii` + 字段感知过滤（v0.4.2.3 规则）：白名单仅限已解析文件中的哈希字段；纯文本/未知字段一律保留命中 |
| 许可证记录 | `source_registry_addition.json` 每源一条：许可证、证据链接、法域边界、逐作品/逐子集证据指针（对 OpenStax 逐册、Stack Exchange 逐帖创建时间判定版本） |
| 人工审核入口 | `manual_review_queue.jsonl`：所有 C 类与 68 条式冲突记录在此登记，审核动作只改 `review_status`，永不改正文 |

## 4. 新增 Collector 清单（按优先级）

| 优先级 | Collector | 源 | 预估工作量 |
|---|---|---|---|
| P0 | `collector_openstax.py` | OpenStax PDF/EPUB 70 册 | 1 天（含 PDF 抽查） |
| P0 | `collector_gsm8k.py` | GitHub raw JSONL | 2 小时 |
| P0 | `collector_metamath.py` | set.mm 解析为定理/证明对 | 1–2 天 |
| P1 | `collector_mdn.py` | `mdn/content` 固定 commit tarball（React/Vue 管线改造） | 1 天 |
| P1 | `collector_oasst1.py` | HF 数据集卡下载（保留 toxicity/PII 标注字段） | 1 天 |
| P1 | `collector_dolly.py` | HF/GitHub JSONL | 半天 |
| P1 | `collector_standard_ebooks.py` | 逐书 GitHub tarball（复用 Gutenberg 清洗 + git 元数据） | 1–2 天 |
| P2 | `collector_stackexchange.py` | dump XML→JSONL + trap 行清洗 + 按创建时间定许可版本 | 2 天 |
| P2 | `collector_user_contrib.py` | 贡献者授权表驱动的自有语料录入（v1.4 格式升级） | 1 天 |

## 5. 构建与发布（沿用 v0.4.2.3 机制）

- 固定指标 fail-closed：记录数/字符数/分级分布/ID 唯一性/正文哈希/派生字段任一不符 → 非零退出。
- 全包字段感知 PII 扫描：状态必须 `passed`（含未审核二进制 = `incomplete` = 拒绝发布）。
- Overlay 应用器：基线 SHA-256 + 记录数 + 唯一 ID + 文本哈希摘要校验，临时目录构建 + Schema/PII 复验 + 原子发布；Overlay 自身 `*_SHA256SUMS.txt` 先行验证。
- 负面测试矩阵（篡改 JSONL/重复 ID/插入正文邮箱/十六进制手机号/未审核二进制/data/raw/批准状态/split 修改/Overlay 未登记文件/原子发布失败）作为常驻 pytest。
- 独立验收脚本与生产扫描器实现分离（v0.4.2.3 `independent_acceptance_v0423.py` 模式），防止同一逻辑错误同时污染两份报告。

## 6. 数据版本管理（对个人开发者可行的最小方案）

- **Git LFS 或纯 Git**：quarantine JSONL 直接进 `data-transfer` 分支（已验证 57MB 推送可行）；每轮一个版本化 ZIP + `checksums.sha256`。
- **不可变原则**：已发布的 ZIP 永不覆盖；修正只以新版本 + Overlay 补丁形式追加（v0.4→v0.4.2.3 的七轮审计证明该模式可审计、可回滚）。
- **变更日志**：`data/registry/source_registry_addition.json` 记录每次源的版本、commit、下载日期；`CHANGELOG.md` 一行一条。

## 7. 明确不做的事

- 不抓取 ctext.org、arXiv 全文、ShareGPT 类无许可镜像（LICENSE_AUDIT 排除项）。
- 不为绕过 HF/官网限速而做多 IP 轮询；HF rows 接口沿用 v0.4 的礼貌抽样参数。
- 不引入 Hadoop/Spark/向量数据库等重型依赖——单人维护成本 > 收益，当前数据规模（<1GB JSONL）Python 标准库足够。
