# 测试与验证报告

日期：2026-12-31  
测试环境：Linux sandbox，Python 3.12（生产工作流固定 Python 3.11），PyArrow、requests、fsspec、zstandard、jsonschema、pytest。

## 1. 自动化单元测试

执行 `PYTHONPATH=scripts python3 -m pytest -q -p no:cacheprovider tests`：**28 passed**（覆盖新旧脚本）。

覆盖语言全称映射、许可证规范化、`data/raw` 写入拒绝、HTTP URL 校验、ISSN/ISBN/DOI/包版本/RFC 示例域名等 PII 误报回归、真实联系方式脱敏、近似模板聚类、百科参考资料结尾与技术文档 CJK 阈值、A/B/C/D 分级、ChineseWebText2 毒性/乱码门槛、Aozora 官方 CSV 作品级译者排除、离线采集上限与 `split=null`、审计目录陈旧副本清理和 v0.2 遗留过滤测试。

## 2. JSONL Schema、哈希与种子验证

- 14 组外部试采原始 staging JSONL + 130 章小说种子：共 **1,019 条**，Draft 2020-12 Schema、`sha256(text)`、`split=null`、HTTP URL、ID 唯一、非 `data/raw` 路径、`work_group_id` 检查全部通过：**0 错误、0 警告**。
- 随包自包含检查：`data/quarantine/`（130 条小说）+ `reports/redacted_quarantine/`（1,019 条脱敏副本，含同一小说副本）共 **1,149 行**，0 错误、0 警告。
- 小说种子：130 条、357,101 字符、261,378 汉字，同一 `work_group_id`，权利状态为作者自述授权未经独立核验。

## 3. 工作流与全新解压验证

- 新 YAML 通过 YAML 解析；只维护原路径的一个主 job；显式安装 `fsspec`；上传前断言 `data/raw` 无 JSONL；Artifact 只上传 `reports/`。
- 从全新解压的 `HSSM_Corpus_Seed_v0.3.zip` 运行 `sha256sum -c`：全部通过；重跑 pytest：`28 passed`；重跑自包含 Schema：1,149 行 0 错误 0 警告。
- 压缩包内不含原始 DOCX、不含 `data/raw` 文件。

## 4. 实测发现的环境事件

1. 原 v0.2 `load_dataset` 在 Common Corpus 因枚举约一万个分片元数据 OOM（退出码 137）；HTTP Range 指定分片读取解决。
2. 原 v0.2 `canon_lang` 遇到 `"English"` 全称导致 0 输出；语言映射修补后重现 259 条。
3. 青空官网 CSV 在沙箱下载超时；本地 Aozora 试采保守定 C，官方 CSV 严格逻辑用模拟 CSV 单测验证。
4. GitLab API raw 返回 135 字节 LFS 指针；改用 `/-/raw/<commit>/<path>` 正确流式读取 gzip。
5. 第一轮 PII 与截断规则对 ISBN、包版本、维基参考文献列表有误报，逐条检查后修规则并加了回归测试。
