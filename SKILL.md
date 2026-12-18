---
name: fin-marketing-materials
version: 1.4.0
display_name: 金融营销素材收集
display_name_en: Fin Marketing Materials
description_zh: "金融营销宣传物料收集整理：覆盖公募基金/理财子/银行/保险/券商资管/第三方投教平台的产品与投教素材，自动分类（类型×形式×渠道）去重归档，生成图文并茂 Word 报告与 zip 交付包并同步知识库。"
description_en: "Collector and organizer for finance marketing collateral across mutual funds, wealth managers, banks, insurers, broker AM arms and investor-education platforms: auto-classification (type x format x channel), dedup archiving, illustrated Word reports, zip deliverables and knowledge-base sync."
description: 金融营销宣传物料收集整理。覆盖公募基金、理财子、银行、保险公司、券商资管、第三方投教平台、财经媒体、监管/协会投教与平台渠道，采集产品营销、品牌营销、投教宣传素材，自动分类（类型×形式×渠道）、去重归档，生成趋势/来源/形式分析的图文并茂 Word 报告与 zip 交付包，并可同步到 ima/dify/Obsidian 等知识库建立关联关系；机构名单支持用户自行维护。当用户需要收集整理金融机构营销素材、做竞品营销分析、投教内容调研、交付素材包+分析报告或沉淀到知识库时使用。
license: MIT
author: "Skill of Me"
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch
---

# fin-marketing-materials 金融营销素材收集整理

## 能力概览

- **来源覆盖**：config/sources.yaml 内置 95 家机构（20 公募基金 + 15 理财子 + 15 银行 + 10 保险 + 10 第三方投教平台 + 5 券商资管 + 10 财经媒体 + 6 监管/协会投教 + 4 平台渠道），YAML 配置化扩展，加机构只改配置不改代码；用户名单 `config/user_sources.yaml` 支持增删启停、同名覆盖内置
- **三维分类**：素材类型（产品营销/品牌营销/投教宣传/活动运营）× 投放形式（图文/海报/视频/直播/H5/长图/音频/文档）× 渠道（官网/公众号/微博/抖音/雪球/天天基金等 13 类）
- **采集工程化**：UA 轮换、按域 2s 配速、重试退避、错误分类（timeout/blocked/http_4xx/http_5xx/parse）、单源失败隔离、URL 指纹+内容哈希双重去重、断点状态 state.json
- **交付物**：`素材明细.csv`（Excel 可读）+ 图文并茂 Word 分析报告（趋势/来源/形式/类型结构/重点发现/明细/合规说明）+ zip 交付包
- **知识库维护**：一键同步到 Obsidian/markdown/json/csv（本地）与 ima/dify/notion/语雀/思源/flomo（联网）共 10 类目标；自动建立关联关系——Obsidian 双链（[[机构-x]]/[[类型-x]]/[[形式-x]]/[[渠道-x]]/MOC 总索引）+ relations.json 结构化导出；幂等写入（未变跳过、变了更新），单目标失败隔离

## 快速使用

```bash
# 一键全流程：采集 → 分析 → Word 报告 → zip 交付包
python scripts/run_collection.py all --out output

# 小范围试运行（前 5 个来源，验证网络与解析）
python scripts/run_collection.py collect --limit-sources 5 --out output

# 只采集公募基金和理财子；银行/保险/投教平台同理（bank/insurance/edu_platform）
python scripts/run_collection.py collect --types fund wmc --out output

# 已有数据时：重新生成报告 / 只打包
python scripts/run_collection.py report --out output
python scripts/run_collection.py package --out output
```

> v1.4.0 起 `--out` / `--config` 写在子命令前后均可解析；`all` 流程会同时落盘 `analysis.json`。

输出目录结构：

```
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

内置 `config/sources.yaml` 不直接改，用户维护写入 `config/user_sources.yaml`（同名覆盖内置，disable 可停用任意机构；采集/分析/交付全链路自动生效）：

```bash
python scripts/run_collection.py sources list                          # 全部机构及启用状态
python scripts/run_collection.py sources add --name 某银行 --type bank \
    --url https://www.example.com/licai/ --keywords 理财 投教            # 新增/覆盖
python scripts/run_collection.py sources disable --name 某机构          # 停用（不进采集）
python scripts/run_collection.py sources enable --name 某机构           # 重新启用
python scripts/run_collection.py sources remove --name 某机构           # 用户机构删除/内置转停用
```

机构类型：`fund 公募基金 / wmc 理财子 / bank 银行 / insurance 保险公司 / broker_am 券商资管 / edu_platform 第三方投教平台 / media 财经媒体 / regulator 监管协会 / platform 平台渠道`。

手工编辑 `config/sources.yaml` 亦可，在 `institutions:` 下追加：

```yaml
  - name: 某基金公司
    type: fund                      # 见上方类型表
    channels:
      - {channel: official_site, collector: web, enabled: true,
         start_urls: ["https://www.example.com/news"], include_keywords: ["投教", "活动"]}
```

- `collector: web` 通用网页链接扫描（同域 + 关键词过滤 + 锚文本日期抽取），无需选择器配置
- `collector: rss` 适用于提供 RSS/Atom 的媒体
- `collector: search` 搜索引擎发现（bing/baidu），易触发风控，默认 `enabled: false`
- 微信公众号/抖音等需登录或 JS 渲染的渠道：配置里以 `enabled: false + note` 标注，建议配合 browser-use 插件另行抓取后把链接补进 sources.yaml

## 知识库同步（kb 子命令）

```bash
# 登记目标（本地目录型）
python scripts/run_collection.py kb add-target --name 我的vault --type obsidian --path D:/ObsidianVault/金融素材
python scripts/run_collection.py kb add-target --name 备份 --type markdown --path output/kb

# 登记目标（联网型，凭证走环境变量）
python scripts/run_collection.py kb add-target --name ima笔记 --type ima --option notebook_id=xxx
python scripts/run_collection.py kb add-target --name dify库 --type dify --option dataset_id=xxx

python scripts/run_collection.py kb list-targets          # 查看已登记目标
python scripts/run_collection.py kb push --out output     # 同步到全部目标（--target 名单独推）
python scripts/run_collection.py kb status --out output   # 上次同步时间与已写入篇数
```

目标类型与凭证：

| 类型 | 说明 | 所需凭证/选项 |
| --- | --- | --- |
| markdown / obsidian | 本地目录树：素材卡/机构/MOC/relations.json | `--path 目录` |
| json / csv | 单文件 bundle 导出 / 关联关系表 | `--path 目录` |
| ima | 腾讯 ima 个人笔记（可挂知识库） | `IMA_OPENAPI_CLIENTID`/`IMA_OPENAPI_APIKEY`；option: notebook_id、kb_id、max_docs |
| dify | Dify 数据集 create/update-by-text | `DIFY_API_KEY`；option: dataset_id 或 dataset |
| notion | Notion database 页面 | `NOTION_TOKEN`；option: database_id |
| yuque | 语雀知识库文档 | `YUQUE_TOKEN`；option: repo=用户名/知识库 |
| siyuan | 思源笔记（本地 API） | option: notebook；可选 SIYUAN_TOKEN |
| flomo | flomo webhook（只推总索引防刷屏） | `FLOMO_WEBHOOK` 或 option: webhook |

关联关系约定（Obsidian 双链，其它库退化为文字交叉引用）：每篇素材卡带 `[[机构-x]]`、`[[类型-x]]`、`[[形式-x]]`、`[[渠道-x]]` 链接并返回 `[[MOC-总索引]]`；机构档案含结构概览与素材清单；按类型/渠道生成 MOC 交叉索引；relations.json 提供结构化导出供程序消费。

幂等口径：本地目录型整覆写；ima 无更新接口，内容变更时追加「🔄 更新」段（历史可追溯）；dify/语雀/思源按内容哈希原地更新，未变跳过；单目标失败不影响其它目标。

## 关键口径

- **去重**：URL 归一化（去 utm/spm/from 等跟踪参数）取指纹 + 标题摘要内容哈希，双保险；重复不计入统计
- **分类**：关键词打分，标题权重 2、摘要权重 1；标题/摘要命中 6 位基金代码计产品营销强信号（+5）；同分优先级 产品>投教>活动>品牌
- **日期**：锚文本/正文中的 `2026-09-01`、`2026年9月1日` 等格式自动抽取为 publish_date，缺失时归档到 unknown 目录
- **环比**：近 30 天 vs 前 30 天按 publish_date 统计

## 合规红线

素材著作权归原发布机构所有，交付物仅供内部研究与竞品分析；采集遵循 robots 协议与 2s/域 配速，禁止绕过登录墙、禁止并发轰炸、禁止对外二次分发原始素材包。

## 测试

```bash
python runtests.py        # 系统 Python 跑 pytest，禁 pyc 落盘
```
