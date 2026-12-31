from __future__ import annotations
import hashlib, json, re, shutil, tempfile, zipfile
from pathlib import Path

ROOT = Path.cwd()
BASE_ZIP = ROOT / 'HSSM_2_1_6_Pretraining_Freeze_RC1.zip'
PATCH_ZIP = ROOT / 'HSSM_2_1_6_Pretraining_Freeze_RC1_PATCH.zip'
CORPUS_ZIP = ROOT / 'HSSM_Corpus_Seed_v0.2.zip'

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

with tempfile.TemporaryDirectory(prefix='hssm-clean-') as td:
    tmp = Path(td)
    with zipfile.ZipFile(BASE_ZIP) as z:
        z.extractall(tmp / 'base')
    roots = list((tmp / 'base').rglob('pyproject.toml'))
    assert len(roots) == 1, roots
    src = roots[0].parent
    with zipfile.ZipFile(PATCH_ZIP) as z:
        for info in z.infolist():
            if not info.is_dir():
                target = src / info.filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(info))

    history = src / 'docs' / 'dev-history'
    history.mkdir(parents=True, exist_ok=True)
    for item in list(src.iterdir()):
        if item.name.startswith('HSSM216_') or item.name.startswith('DEV'):
            target_dir = history / 'manifests' if item.name.startswith('HSSM216_') else history
            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(target_dir / item.name))
    (history / 'README.md').write_text(
        '# 历史开发记录\n\n'
        '这里归档 RC1 源码快照中的 Dev 清单、验证摘要与阶段报告。\n\n'
        '为减少仓库噪声，原快照 `reports/` 下约 5.7 MB 的历史运行报告未展开到当前工作树；'
        '需要追溯时可从整理前提交 `96182f60a9b777fb6a06b2caf601a737f2d75634` 中的原始 ZIP 获取。\n',
        encoding='utf-8'
    )

    for item in src.iterdir():
        if item.name in {'.github', 'reports'}:
            continue
        dest = ROOT / item.name
        if item.is_dir():
            shutil.copytree(item, dest, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dest)

    with zipfile.ZipFile(CORPUS_ZIP) as z:
        z.extractall(tmp / 'corpus')
    csrc = tmp / 'corpus' / 'HSSM_Corpus_Seed_v0.2'
    cdest = ROOT / 'corpus_seed'
    def ignore(_dir, names):
        return {n for n in names if n in {'__pycache__', '.pytest_cache', 'source_original'} or n.endswith('.pyc')}
    shutil.copytree(csrc, cdest, dirs_exist_ok=True, ignore=ignore)

for name in (BASE_ZIP.name, PATCH_ZIP.name, CORPUS_ZIP.name):
    p = ROOT / name
    if p.exists():
        p.unlink()

wf_path = ROOT / '.github/workflows/HSSM_Pretraining_Freeze.yml'
wf = wf_path.read_text(encoding='utf-8')
wf, n = re.subn(r'      - name: Expand the freeze source archive.*?(?=      - name:)', '', wf, flags=re.S)
assert n == 2, f'expected 2 extraction blocks, removed {n}'
wf_path.write_text(wf, encoding='utf-8')

cwf_path = ROOT / '.github/workflows/HSSM_Corpus_Collect_Clean.yml'
cwf = cwf_path.read_text(encoding='utf-8').replace('HSSM_Corpus_Seed_v0.2', 'corpus_seed')
cwf, n = re.subn(r'      - name: Extract corpus seed package\n.*?(?=      - name:)', '', cwf, flags=re.S)
assert n == 1, f'expected 1 corpus extraction block, removed {n}'
cwf_path.write_text(cwf, encoding='utf-8')

(ROOT / 'README.md').write_text('''# Astral-HSSM

HSSM 2.1.6 预训练冻结候选版（RC1）与配套语料采集/清洗工具。

> 当前状态：模型源码与配置已冻结，但**尚未完成真实语料预训练**，也不是预训练权重发布。128K 上下文为设计目标，RC1 训练流程当前只开放 512–4096 tokens。

## 模型概况

- 目标参数量：`1,495,810,051`（随机初始化，不使用第三方预训练权重）
- 32 层：24 层 SSM + 8 层滑动窗口注意力；隐藏维度 2048，16 头
- 分层记忆注入层：8、16、24；词表：SentencePiece BPE 65,536
- 冻结配置：`freeze/hssm2_1p5b_pretraining_freeze.json`
- 哈希与配置锁：`freeze/FREEZE_MANIFEST.json`

## 目录结构

- `hssm2/`、`ches/`：模型、记忆、状态与运行时实现
- `scripts/`：数据准备、冻结审计、训练、导出与评测脚本
- `tests/`：单元测试、契约测试与训练导出测试
- `freeze/`：冻结配置与源码哈希清单
- `docs/`：设计与验证文档；历史 Dev 清单归档于 `docs/dev-history/`
- `corpus_seed/`：语料来源登记、许可过滤、隔离区与本地测试
- `data/raw/`：通过审核后供正式预训练使用的 JSONL 目录

## 本地验证

环境需 Python 3.11 及冻结依赖（见 `requirements.txt`）：

```bash
pip install --no-deps -e .
python -m scripts.check_pretraining_freeze --manifest freeze/FREEZE_MANIFEST.json
python corpus_seed/scripts/validate_seed_corpus.py
pytest -q
```

## GitHub Actions

1. **HSSM 2.1.6 Pretraining Freeze RC1**
   - `validate-only`：在 CPU runner 上执行冻结哈希、测试和 1.5B 参数量审计。
   - `real-data-pretrain`：在带 `hssm-gpu` 标签的 self-hosted runner 上运行。要求单张 NVIDIA GPU（显存 ≥80 GB、空闲 ≥70 GB、BF16、CUDA 版 PyTorch 2.10.0），并配置 secret `HSSM_CHECKPOINT_HMAC_KEY`。
2. **HSSM Corpus Collect and Clean v0.2**
   - 校验 `corpus_seed/`，或试采 Common Corpus / Common Pile / OASST1。
   - 采集结果只写入 `corpus_seed/data/quarantine/` 并上传为 Actions artifact，不会自动进入 `data/raw/`。

## 正式语料契约

`data/raw/*.jsonl` 每行需包含 `text`（或 `content`）、`source`、`license`（或 `license_id`）和 `language`。默认许可白名单为 `CC0-1.0`；CC-BY 记录还需 `title`、`creator`、`license_url`。只有经过人工权利与质量复核的语料才应复制到 `data/raw/`。

## 权利与公开性提醒

`corpus_seed/data/quarantine/` 中保留了 130 章用户小说候选 JSONL，其权利标记为 `AUTHOR_CLAIMED_AUTHORIZED`（作者自述授权，未经独立核验），默认不得直接用于正式预训练。本仓库目前为公开仓库；若不希望该文本公开，请将仓库设为 Private，并注意旧 Git 提交历史仍可能保留原稿。
''', encoding='utf-8')

manifest_path = ROOT / 'freeze/FREEZE_MANIFEST.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
for rel in ['.github/workflows/HSSM_Pretraining_Freeze.yml', 'README.md']:
    manifest['locked_source_sha256'][rel] = sha256(ROOT / rel)
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

with (ROOT / '.gitignore').open('a', encoding='utf-8') as f:
    f.write('\n__pycache__/\n.pytest_cache/\n*.egg-info/\nartifacts/\nruns/\n')

(ROOT / '.github/workflows/repo-cleanup-runner.yml').unlink()
Path(__file__).unlink()
print('Repository cleanup transform completed.')
