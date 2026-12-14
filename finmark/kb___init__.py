"""知识库维护子系统：渲染（render）→ 适配器（adapters）→ 同步引擎（sync）。

- render:   Storage → bundle（素材卡/机构档案/MOC/关联关系，Obsidian 双链约定）
- adapters: 10 类目标写入（markdown/obsidian/json/csv/ima/dify/notion/yuque/siyuan/flomo）
- sync:     目标登记（kb_state.json）+ 失败隔离同步 + 幂等映射
- ima_client / kb_http: 腾讯 ima OpenAPI 客户端与零依赖 HTTP 工具
"""
from finmark import kb_adapters as adapters, kb_render as render, kb_sync as sync  # noqa: F401
