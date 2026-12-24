# fin-marketing-materials

<a id="top"></a>

![封面：金融营销素材档案馆 — Finance Marketing Materials Collector](assets/cover.png)

> **中文** · 金融营销素材收集：95 家机构、9 类来源，按类型 × 形式 × 渠道三维分类去重，输出 Word 报告与 ZIP 素材包
>
> **English** · Finance marketing collateral collector: 95 institutions, 9 source types, three-way classification and dedupe, Word reports and ZIP asset packs

**Start here / 从这里开始** · [⚡ Quickstart / 30 秒上手](#quickstart) · [English](#english) · [Download ZIP / 下载](https://github.com/xiaciyiding24/fin-marketing-materials/releases/latest/download/fin-marketing-materials.zip) · [All 29 Skills / 全部合集](https://github.com/xiaciyiding24/xiaciyiding24)

**中文** · [⚡ 30 秒上手](#quickstart) · [English ↓](#english) · [下载 ZIP](https://github.com/xiaciyiding24/fin-marketing-materials/releases/latest/download/fin-marketing-materials.zip)

<a id="quickstart"></a>
## ⚡ 30 秒上手 · 30-second quickstart

**让 Agent 自己装（推荐）**：把仓库链接发给支持 `SKILL.md` 的 Agent（Claude Code / Codex / WorkBuddy 等），然后直接说：

> 帮我安装这个 Skill：https://github.com/xiaciyiding24/fin-marketing-materials 。阅读 SKILL.md，安装依赖，先采集前 5 家来源，生成一份 Word 分析报告和 ZIP 素材包。

**Install with your agent** — send the repo URL to a `SKILL.md`-compatible agent and say:

> Install this skill: https://github.com/xiaciyiding24/fin-marketing-materials. Read SKILL.md, install its dependencies, and run a 5-source sample to produce a Word report and a ZIP delivery package.

[![Download ZIP](https://img.shields.io/badge/Download_ZIP-2ea44f?style=for-the-badge&logo=github&logoColor=white)](https://github.com/xiaciyiding24/fin-marketing-materials/releases/latest/download/fin-marketing-materials.zip) [![All Skills](https://img.shields.io/badge/All_Skills-0969da?style=for-the-badge&logo=github&logoColor=white)](https://github.com/xiaciyiding24/xiaciyiding24)

⭐ [喜欢就点个 Star / Star this repo](https://github.com/xiaciyiding24/fin-marketing-materials/stargazers) — 你的 Star 会帮助更多人发现这个 Skill。/ Your star helps more people discover it.

**手动安装**：下载仓库或 Release ZIP 后，在仓库根目录执行：

```bash
# 一条命令安装（推荐，自动识别 SKILL.md）/ one-command install via skills CLI
npx skills@latest add xiaciyiding24/fin-marketing-materials
# 或者 / or clone the repo
git clone https://github.com/xiaciyiding24/fin-marketing-materials.git
cd fin-marketing-materials
python -m pip install -r requirements.txt
python scripts/run_collection.py collect --limit-sources 5 --out output
```

**环境 / Requires**：Python 3 + pip（`requests`、`PyYAML`、`matplotlib`、`python-docx`、`Pillow`，见 `requirements.txt`）· 可联网环境 · 运行产物写入 `output/`，已由 `.gitignore` 忽略。 · [完整说明 / Docs ↓](#english) · [回到顶部 / Top ↑](#top)

---

## 它能做什么

- **95 家机构、9 类来源**：内置 `config/sources.yaml` 覆盖公募基金 20、理财子 15、银行 15、保险 10、第三方投教 10、券商资管 5、财经媒体 10、监管/协会 6、平台渠道 4。用户可新增、覆盖、停用或删除名单，无需改代码。
- **三维自动分类**：素材按 **类型 × 形式 × 渠道** 归档——产品营销 / 品牌营销 / 投教宣传 / 活动运营；图文 / 海报 / 视频 / 直播 / H5 / 长图 / 音频 / 文档；以及官网、公众号、微博、抖音、B 站、雪球、天天基金等渠道。
- **工程化采集**：UA 轮换、按域 2 秒配速、重试退避、错误分类、单源失败隔离、断点状态；URL 归一化指纹 + 内容哈希双重去重。
- **拿来就能用的交付物**：`analysis.json`、图文并茂的 Word 分析报告（趋势 / 来源 / 形式 / 类型结构 / 重点发现 / 明细 / 合规说明）、`素材明细.csv`，以及一键打包的 `ZIP` 素材交付包。
- **知识库同步**：可登记并同步到 markdown、Obsidian、json、csv、ima、dify、Notion、语雀、思源笔记、flomo 共 10 类目标；自动生成 `[[机构-x]]`、`[[类型-x]]`、`[[形式-x]]`、`[[渠道-x]]`、`[[MOC-总索引]]` 关联与 `relations.json`；幂等写入，单目标失败隔离。
- **会回查的营销情报**：每条素材保留原始链接、来源机构和发布信息，便于回到原文核对与合规使用。

## 常用命令

```bash
# 一键：采集 → 分析 → Word 报告 → ZIP 交付包
python scripts/run_collection.py all --out output

# 小范围试跑：前 5 家来源
python scripts/run_collection.py collect --limit-sources 5 --out output

# 只采集公募基金和理财子
python scripts/run_collection.py collect --types fund wmc --out output

# 已有数据时：只重新生成分析 / Word 报告 / ZIP 交付包
python scripts/run_collection.py analyze --out output
python scripts/run_collection.py report --out output
python scripts/run_collection.py package --out output
```

> v1.4.0 起 `--out` / `--config` 全局参数写在子命令前后均可；`all` 一键流程会同时落盘 `analysis.json`。

### 输出目录

```text
output/
├── index.db                    # SQLite 素材索引（可检索）
├── state.json                  # 断点状态与上次运行统计
├── kb_state.json               # 知识库目标登记与幂等映射（kb 子命令产生）
├── materials/<机构类型>/<机构>/<YYYY-MM>/*.json   # 素材元数据归档
├── charts/*.png                # 报告图表
├── analysis.json               # 分析结果
├── 金融营销素材分析报告.docx     # 图文并茂 Word 报告
└── 金融营销素材交付包.zip        # 素材+CSV+报告 交付包
```

## 机构名单维护（sources 子命令）

内置 `config/sources.yaml` 不直接改；用户维护写入 `config/user_sources.yaml`（同名覆盖内置，停用即时生效，采集 / 分析 / 交付全链路生效）：

```bash
python scripts/run_collection.py sources list
python scripts/run_collection.py sources add --name 某银行 --type bank --url https://www.example.com/licai/ --keywords 理财 投教
python scripts/run_collection.py sources disable --name 某机构
python scripts/run_collection.py sources enable --name 某机构
python scripts/run_collection.py sources remove --name 某机构
```

机构类型：`fund` / `wmc` / `bank` / `insurance` / `broker_am` / `edu_platform` / `media` / `regulator` / `platform`。

采集器：`web` 通用网页扫描、`rss` RSS/Atom、`search` 搜索发现（默认关闭）；微信公众号 / 抖音等需要登录或 JS 渲染的渠道在配置中默认停用，可按来源要求接入。

## 知识库同步（kb 子命令）

```bash
# 本地目录型
python scripts/run_collection.py kb add-target --name 我的vault --type obsidian --path D:/ObsidianVault/金融素材

# 联网型目标（凭证只走环境变量）
python scripts/run_collection.py kb add-target --name ima笔记 --type ima --option notebook_id=xxx
python scripts/run_collection.py kb add-target --name dify库 --type dify --option dataset_id=xxx
python scripts/run_collection.py kb push --out output
python scripts/run_collection.py kb status --out output
```

支持目标：`markdown` / `obsidian` / `json` / `csv` / `ima` / `dify` / `notion` / `yuque` / `siyuan` / `flomo`。所需环境变量：`IMA_OPENAPI_CLIENTID` / `IMA_OPENAPI_APIKEY`、`DIFY_API_KEY`、`NOTION_TOKEN`、`YUQUE_TOKEN`、`SIYUAN_TOKEN`（可选）、`FLOMO_WEBHOOK`。详见 `SKILL.md`。

## 关键口径与合规

- **去重**：URL 归一化去除 `utm_*` / `spm` / `from` 等跟踪参数后取指纹，并与标题 / 摘要内容哈希双重校验；重复不计入统计。
- **分类与日期**：关键词打分，标题权重 2、摘要权重 1；标题 / 摘要命中 6 位基金代码是产品营销强信号（+5）；常见发布日期格式自动抽取，缺失时归档到 `unknown`。
- **合规**：素材著作权归原发布机构所有，仅用于内部研究、竞品分析与投教研究；遵循 robots 协议与 2s/域 限速，不绕过登录墙，不二次分发原始素材包。

## 测试

```bash
python -m pip install -r requirements.txt
python -m pytest -q --disable-warnings
# 或 python runtests.py
```

如果这个 Skill 帮你节省了收集和整理素材的时间，欢迎点个 ⭐ Star，或到 [Skill Hub](https://github.com/xiaciyiding24/xiaciyiding24) 看看其它投研、数据与增长工具；也欢迎[提交一个素材来源或功能需求](https://github.com/xiaciyiding24/xiaciyiding24/issues/new?template=skill-request.yml)。

---

## English

**Financial marketing content is scattered across fund sites, bank pages, insurer campaigns and investor-education portals. Fin Marketing Materials turns that maze into one structured, searchable archive.** It collects public marketing collateral, classifies every item along type × format × channel, de-duplicates and stores it, then builds a sourced Word report and a ready-to-share ZIP. It also pushes cards and cross-links to local or hosted knowledge bases.

### What you get

- **95 built-in organizations across 9 categories** — 20 mutual funds, 15 wealth-management subsidiaries, 15 banks, 10 insurers, 10 investor-education platforms, 5 broker asset managers, 10 financial media outlets, 6 regulators/associations and 4 platforms. Extend or override the registry in user configuration without editing code.
- **3D classification** — 4 marketing types (product, brand, investor education, activity), 8 named formats (article, poster, video, live stream, H5, long image, audio, document) and 13 channels. Each item keeps its institution, source URL and publication metadata.
- **Production-oriented collection** — rotating user agents, a 2-second per-domain rate limit, retries with backoff, typed errors, single-source isolation, resumable state, and dual de-duplication by normalized URL plus content hash.
- **Deliverables that are ready to use** — `analysis.json`, an illustrated Word analysis report (trends, sources, formats, type mix, key findings, detail and compliance note), a CSV of materials, charts, and a ZIP delivery pack.
- **10 knowledge-base targets** — local markdown, Obsidian, JSON and CSV exports, plus ima, Dify, Notion, Yuque, SiYuan and flomo. Generated Obsidian links include institution, type, format, channel and an MOC index; `relations.json` provides the same graph for other tools. Writes are idempotent and failures are isolated per target.

### Quick start

Send the repository URL to a `SKILL.md`-compatible agent and ask: “Install this skill, read SKILL.md, install its dependencies and run a 5-source sample to produce a Word report and a ZIP package.” Or run it directly:

```bash
git clone https://github.com/xiaciyiding24/fin-marketing-materials.git
cd fin-marketing-materials
python -m pip install -r requirements.txt

# Full workflow: collect → analyze → Word report → ZIP delivery
python scripts/run_collection.py all --out output

# Smaller smoke run
python scripts/run_collection.py collect --limit-sources 5 --out output
```

**Requirements:** Python 3 and the packages in `requirements.txt` (`requests`, `PyYAML`, `matplotlib`, `python-docx`, `Pillow`); network access for collection. Outputs are written under `output/` and ignored by git. A successful run writes `index.db`, `state.json`, `analysis.json`, charts, `金融营销素材分析报告.docx` and `金融营销素材交付包.zip`.

### Common commands

```bash
python scripts/run_collection.py collect --types fund wmc --out output
python scripts/run_collection.py analyze --out output
python scripts/run_collection.py report --out output
python scripts/run_collection.py package --out output
```

Since v1.4.0, global `--out` / `--config` options can be placed before or after the subcommand, and `all` also saves `analysis.json`.

### Maintain the source registry

```bash
python scripts/run_collection.py sources list
python scripts/run_collection.py sources add --name "Example Bank" --type bank --url https://www.example.com/ --keywords wealth education
python scripts/run_collection.py sources disable --name "Example Bank"
python scripts/run_collection.py sources enable --name "Example Bank"
python scripts/run_collection.py sources remove --name "Example Bank"
```

Allowed institution types are `fund`, `wmc`, `bank`, `insurance`, `broker_am`, `edu_platform`, `media`, `regulator` and `platform`. Registered collectors: general web scanning, RSS/Atom and optional search discovery. Channels that need login or JavaScript rendering (such as WeChat and Douyin) are disabled by default; collect them with an authorised browser workflow and add the resulting links as appropriate.

### Sync to a knowledge base

```bash
python scripts/run_collection.py kb add-target --name my-vault --type obsidian --path D:/ObsidianVault/fin-materials
python scripts/run_collection.py kb add-target --name ima-notes --type ima --option notebook_id=xxx
python scripts/run_collection.py kb add-target --name dify-kb --type dify --option dataset_id=xxx
python scripts/run_collection.py kb push --out output
python scripts/run_collection.py kb status --out output
```

Targets: `markdown`, `obsidian`, `json`, `csv`, `ima`, `dify`, `notion`, `yuque`, `siyuan` and `flomo`. Credentials come from environment variables only (`IMA_OPENAPI_CLIENTID` / `IMA_OPENAPI_APIKEY`, `DIFY_API_KEY`, `NOTION_TOKEN`, `YUQUE_TOKEN`, optional `SIYUAN_TOKEN`, `FLOMO_WEBHOOK`). See `SKILL.md` for target-specific options.

### Compliance and tests

Materials remain the property of the original publisher and are intended for internal research, competitive analysis and investor-education research only. The collectors respect robots settings, use a 2-second per-domain pacing and do not bypass login walls; do not redistribute the source archive.

```bash
python -m pytest -q --disable-warnings
```

Found a useful public source or a missing workflow? [Request a skill or suggest a source](https://github.com/xiaciyiding24/xiaciyiding24/issues/new?template=skill-request.yml). Explore the other open-source agent skills in the [Skill Hub](https://github.com/xiaciyiding24/xiaciyiding24).

<p align="right"><sub><a href="#top">↑ 中文 / Back to top</a></sub></p>

---



## 使用边界 / Usage boundaries

- **中文**：请先阅读 `SKILL.md` 与仓库内的 `references/`；核验输入、来源、假设与输出，再用于实际决策。涉及外部发送、提交、付款、投资或隐私数据时，最终操作由用户确认。
- **English**: Read `SKILL.md` and the repository references first. Verify inputs, sources, assumptions and outputs before acting. For external messages, submissions, payments, investments or private data, the user should make the final decision.

## License / 许可

MIT License © 2026 xiaciyiding24 · 可自由使用、复制、修改、合并、发布、分发、再许可及销售，须保留版权与许可声明。见 [LICENSE](LICENSE)。

<p align="right"><sub><a href="#top">↑ 中文 / Back to top</a></sub></p>
