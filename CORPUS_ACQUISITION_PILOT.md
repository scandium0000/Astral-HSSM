# Astral-HSSM Corpus Acquisition Pilot — 集成版说明（v0.5.0 pilot / v0.1.1 修复+试采）

> 本文档由执行包 payload v0.1 的 `README_PILOT.md` 更新而来，路径与命令已对齐仓库真实结构。
> 集成提交：`data-transfer` 分支，采集器为采集前端，不替代 schema 校验、PII 扫描、跨版本去重、质量分级、fail-closed build/overlay 关卡。

## 仓库内真实路径

| 组件 | 路径 | 说明 |
|---|---|---|
| 核心库 | `scripts/corpus_core.py` | 与 v0.4.2.3 包内版本一致（normalize/PII/metrics），由 ZIP 提取散装入库 |
| Seed v0.3 校验器 | `scripts/validate_corpus.py` | 真实校验器（jsonschema Draft 2020-12 + 哈希/split/来源检查） |
| Schema | `schemas/corpus_record.schema.json` | Seed v0.3 语料记录 Schema |
| Web 爬虫 | `scripts/corpus_acquisition/collect_web.py` | 白名单 + robots + 限速 |
| 固定工件下载 | `scripts/corpus_acquisition/download_artifacts.py` | 仅注册 URL + SHA-256 pin + 断点续传 |
| 个人文档导入 | `scripts/corpus_acquisition/import_user_documents.py` | TXT/MD/RST/TEX/HTML/DOCX/文本型 PDF；扫描件报 `needs_ocr` |
| **Seed 适配器** | `scripts/corpus_acquisition/seed_adapter.py` | 候选记录 → Seed v0.3 记录（origin_type 映射、哈希重算、审批状态拒绝），并调用真实校验器 |
| 测试 | `tests/test_corpus_acquisition.py`、`tests/test_seed_adapter.py` | 全部离线、确定性 |
| 源注册表示例 | `config/sources.example.json` | 默认全部 `enabled=false` |
| 离线 CI | `.github/workflows/Corpus_Acquisition_Offline_Checks.yml` | 仅 `workflow_dispatch` 手动触发，只跑 compile + unittest，不联网 |

## 与既有流水线的关系（集成地图）

- 采集器输出 `astral.corpus.candidate.v1` 候选记录（`data/quarantine/...jsonl`，均在 `.gitignore` 忽略范围）。
- 候选记录**不直接**满足 Seed v0.3 Schema（如 `origin_type: web_document` 不在枚举内）——必须经 `seed_adapter.py` 转换；测试 `test_raw_candidate_fails_schema_but_adapted_record_passes` 同时证明"未放宽 Schema"。
- 适配后记录可直接通过真实 `scripts/validate_corpus.py`。
- **已记录的集成阻塞项（如实声明）**：包级 PII 扫描（`package_pii_scan.py`）与跨全历史去重是 fail-closed build 关卡组件，本轮仅集成采集前端与适配器，未执行真实构建；候选记录的 `pii_scan_status` 保持 `pending`，适配器只写 `pii_precheck_findings` 预检计数，不伪造 passed 报告。
- 个人数学资料导入路径 `data/quarantine/user_contributed/` 被 `.gitignore` 覆盖；**永不提交**用户上传文档或其提取文本。

## 使用命令（Python 3.10+，仅标准库；PDF 提取可选 `pymupdf`/`pypdf`）

```bash
# 复制注册表模板并本地编辑（该文件被 .gitignore 忽略，不会提交）
cp config/sources.example.json sources.local.json

# Web 采集：默认 dry-run，无网络请求
python3 -m scripts.corpus_acquisition.collect_web --config sources.local.json
# 受限试点采集（需先人工启用 source：enabled=true + collection_status=approved_for_pilot）
python3 -m scripts.corpus_acquisition.collect_web --config sources.local.json --collect --limit 25

# 固定工件下载（默认 dry-run；不自动解包归档）
python3 -m scripts.corpus_acquisition.download_artifacts --config sources.local.json

# 个人数学文档导入（本地/私有路径，产物不入库）
python3 -m scripts.corpus_acquisition.import_user_documents --input-dir incoming/personal_math

# 候选记录 → Seed v0.3 记录转换 + 真实校验器验证
python3 -m scripts.corpus_acquisition.seed_adapter --candidates data/quarantine/web/<source>.jsonl --output data/quarantine/web/<source>.seed.jsonl

# 离线测试与编译检查
python3 -m unittest discover -s tests -v
python3 -m compileall -q scripts tests
```

## 隔离区不变量（硬性）

- 所有采集/导入记录：`split=null`、`review_status=quarantine_unapproved`、`pii_scan_status=pending`、`quality_status=pending`。
- 无任何 `--approve` 开关；适配器对携带审批状态或非空 `split` 的候选直接抛错。
- 来源默认关闭；`rights_basis` ∈ `licensed/public_domain/tdm_assessed/explicit_permission`，`tdm_assessed` 不是通用许可标签。
- 爬虫：仅 HTTPS、主机白名单、robots fail-closed（404 除外）、限速、响应大小上限、拒绝 localhost/私网/带凭据 URL 与白名单外重定向，尊重 `noindex/noai/notrain` 等指令。
- 导入器：不做 OCR、不自动拆题（保留文档级上下文与 `work_group_id`）、重复文件按 SHA-256 跳过、嵌入图片仅标记待人工审阅。

## v0.1.1 修复与真实试采（2027-01-01）

P0 修复：
- `web_common.safe_url`：HTTPS-only + 仅默认端口 443（可显式扩展）+ 重定向/最终 URL 重复校验。
- `download_artifacts`：强制完整性模式（`expected_sha256` 预钉或 `pin_on_first_download` + 不可变 revision 首次原子钉定）；拒绝 main/master/latest/HEAD/develop 等可变 revision。
- `document_extractors`：DOCX 段落按 XML document order 遍历，公式在原位输出（不再追加段尾）；未知 OMML 结构显式标记 `[UNSUPPORTED_OMML:<tag>]` 并记录警告；DOCX zip 成员数/解压总量/单成员上限（zip bomb 防护）。
- `seed_adapter`：透传 `rights_note`、`source_split`、attribution/sharealike 注记与原始字段；`author_confirmation` 保持 null。
- 新增 source-specific 解析器：`gsm8k_parser.py`（train→Reasoning，test→Evaluation 强制分离）、`dolly_parser.py`（CC BY-SA 3.0 attribution/ShareAlike 注记）。
- 新增 `cross_dedup_check.py`（跨源精确去重 + 本地历史 + Seed v0.3 ZIP 历史比对 + 近重复抽样）与 `quarantine_invariants.py`（split/approval/quality/pii 状态硬校验）。
- 修复真实包级扫描器 `scripts/package_pii_scan.py` 的 `str.splitlines()` 缺陷（JSON 字符串内 Unicode 行分隔符会把合法记录截断 → 误报 parse_error；改按 `\n` 切分）。
- 记录 ID 后缀改用字母编码（hex→letters），消除 ID 字段的手机号/Luhn 启发式误报。

真实试采结果（全部进入本地 quarantine，不提交 Git）：
- GSM8K @ 归档提交 `3101c7d5...892c`：train 7,473 → `data/quarantine/reasoning/`；test 1,319 → `data/quarantine/evaluation/`（Evaluation-only）。
- Dolly-15k：**钉定文件下载被网络阻断**（CDN `cdn-lfs.hf.co` 对本出口 403 AccessDenied；预期 SHA `8419d2c5...68e4` 未核验成功）→ 改经官方 datasets-server rows API 摄取全部 15,011 条（重建 JSONL SHA-256 `98bf5f52...0046`），每条记录 `integrity_status` 如实标注 pinned 文件未核验。
- MDN：robots 检查通过，实抓 25 页成功（域名白名单 `developer.mozilla.org`、≥5s 限速）；LICENSE.md（SHA-256 `97a45d9a...4d89`）已本地存证。

PII 状态（诚实记录，不放行）：包级扫描 9 文件、0 解析错误、原始启发式命中 406、64 位哈希字段过滤 342、**未解决命中 64**（56 邮箱 + 8 Luhn，全部位于正文/original 字段——如 Dolly 数据自带联系邮箱与 GSM8K 数字串）。`pii_scan_status` 保持 `pending`，数据仅存于 quarantine，不进入任何训练批准流程。

## 后续（本轮不做）

- Dolly 钉定文件在网络恢复后重跑核验（`expected_sha256` 已在模板中）。
- 全历史跨版本去重已对 Seed v0.3 ZIP 执行（130 条历史记录、0 碰撞）；对 v0.4 expansion 包的完整历史去重待接入。
- 个人数学资料将另行上传，仅在私有工作区处理。
