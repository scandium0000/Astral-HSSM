# Astral-HSSM Corpus Acquisition Pilot — 集成版说明（v0.5.0 pilot）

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

## 后续（本轮不做）

- 用真实 `package_pii_scan.py` + 跨全历史去重跑一次 fail-closed 构建（待有实际候选数据时）。
- 个人数学资料将另行上传，仅在私有工作区处理。
