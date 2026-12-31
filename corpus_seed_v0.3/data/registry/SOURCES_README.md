# 来源登记表位置说明

完整的 24 项统一来源登记表 JSON（`source_registry.json`）与 `source_evaluation_table.csv` 位于完整交付包 `HSSM_Corpus_Seed_v0.3.zip` 内：

- `data/registry/source_registry.json`：24 个来源的完整结构化字段（16 项标准字段 + 固定 revision、文件结构、试采指标、A 类策略标记和数据池）。
- `reports/source_evaluation_table.csv` 与 `source_evaluation_table.json`：只含交接要求的 16 个标准字段，便于直接打开审阅。

完整 JSON 包含大量中文长字段，没有拆散硬塞进 Git 文本提交以免截断；本目录已有 Schema（`schemas/data_source_evaluation.schema.json`），可直接校验 CSV/JSON 转换后的条目。
