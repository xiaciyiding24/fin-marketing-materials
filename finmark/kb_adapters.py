"""知识库写入适配器：markdown / obsidian / json / csv / ima / dify / notion / yuque / siyuan / flomo。

联网适配器统一行为：
  - 幂等：写入映射存 sync_state[目标名]，重复 sync 不产生重复内容
    （ima 变更=追加更新段；dify/yuque/siyuan 原地更新；本地类型整覆写）；
  - 失败隔离：由 sync.run_sync 保证，单目标异常不拖垮其它目标。
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from finmark import kb_kb_http as kb_http
from finmark.kb_render import doc_items
from finmark.storage import safe_filename

TARGET_TYPES = ["markdown", "obsidian", "json", "csv",
                "ima", "dify", "notion", "yuque", "siyuan", "flomo"]
NET_TYPES = ("ima", "dify", "notion", "yuque", "siyuan", "flomo")


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def _net_state(target: dict, sync_maps) -> dict:
    maps = sync_maps if sync_maps is not None else {}
    return maps.setdefault(target.get("name") or "?", {})


def _write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- 本地文件型
def sync_markdown(target: dict, bundle: dict, wikilinks: bool = False) -> list:
    """markdown / obsidian 共用：写目录树（整覆写，幂等天然成立）。
    目录：素材卡/<机构>/<卡>.md、机构/<机构>.md、MOC/*.md、relations.json。"""
    root = Path(target["path"])
    written = []
    for c in bundle.get("cards", []):
        p = root / "素材卡" / safe_filename(c.get("institution") or "未分类", 40) / \
            (safe_filename(c["title"], 90) + ".md")
        _write_text(p, c["md"])
        written.append(str(p))
    for d in bundle.get("institutions", []):
        p = root / "机构" / (safe_filename(d["title"], 80) + ".md")
        _write_text(p, d["md"])
        written.append(str(p))
    for d in bundle.get("mocs", []):
        p = root / "MOC" / (safe_filename(d["title"], 80) + ".md")
        _write_text(p, d["md"])
        written.append(str(p))
    if bundle.get("relations") is not None:
        p = root / "relations.json"
        _write_text(p, json.dumps(bundle["relations"], ensure_ascii=False, indent=1))
        written.append(str(p))
    return written


def sync_json(target: dict, bundle: dict) -> list:
    root = Path(target["path"])
    p = root / "kb_bundle.json"
    _write_text(p, json.dumps(bundle, ensure_ascii=False, indent=1))
    return [str(p)]


def sync_csv(target: dict, bundle: dict) -> list:
    import csv
    root = Path(target["path"])
    root.mkdir(parents=True, exist_ok=True)
    written = []
    for name, rows, headers in [
        ("relations_institution.csv",
         [{"institution": k, "card": c}
          for k, cards in (bundle.get("relations", {}).get("institution") or {}).items()
          for c in cards],
         ["institution", "card"]),
    ]:
        p = root / name
        with open(p, "w", encoding="utf-8-sig", newline="") as fp:
            w = csv.DictWriter(fp, fieldnames=headers)
            w.writeheader()
            w.writerows(rows)
        written.append(str(p))
    return written


# ---------------------------------------------------------------- 联网型
def sync_ima(target: dict, bundle: dict, sync_maps=None) -> list:
    """腾讯 ima：写入个人笔记（官方 OpenAPI）。options.notebook_id 指定笔记夹；
    options.kb_id 指向可添加的知识库时，写入后尝试挂载（失败不中断）。
    options.max_docs 限制单轮写入篇数（默认 60，防刷屏/限频）。"""
    from finmark import kb_ima_client as ima_client
    client = ima_client.ImaClient()
    opts = target.get("options") or {}
    max_docs = int(opts.get("max_docs", 60))
    sm = _net_state(target, sync_maps).setdefault("notes", {})
    out = []
    items = doc_items(bundle)
    for key, title, md in items[:max_docs]:
        action, nid, h = client.write_note(title, md, sm.get(key),
                                           folder_id=opts.get("notebook_id") or None)
        sm[key] = {"note_id": nid, "hash": h, "title": title}
        out.append(f"{action}: {title}")
    if len(items) > max_docs:
        out.append(f"⚠️ 共 {len(items)} 篇，本轮按 max_docs={max_docs} 写入，余下下轮继续")
    if opts.get("kb_id"):
        for key, title, _md in items[:max_docs]:
            try:
                client.add_note_to_kb(sm[key]["note_id"], title, opts["kb_id"])
            except ima_client.ImaError as e:
                out.append(f"⚠️ 挂到知识库失败（{title}）：{e.msg}")
                break
    return out


def sync_dify(target: dict, bundle: dict, sync_maps=None) -> list:
    """Dify 知识库（Dataset API）：DIFY_API_KEY + options.dataset_id
    （或 options.dataset=数据集名自动检索）。未变跳过；变了 update-by-text 原地更新。"""
    api_key = os.environ.get("DIFY_API_KEY")
    if not api_key:
        raise RuntimeError("dify 目标需要：环境变量 DIFY_API_KEY"
                           "（Dify 控制台 → 知识库 → API → 数据集 API Key）。")
    base = (os.environ.get("DIFY_BASE_URL") or "https://api.dify.ai/v1").rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"}
    opts = target.get("options") or {}
    dataset_id = opts.get("dataset_id")
    if not dataset_id and opts.get("dataset"):
        _status, obj = kb_http.get_json(f"{base}/datasets?page=1&limit=100", headers)
        for ds in (obj.get("data") or []) if isinstance(obj, dict) else []:
            if ds.get("name") == opts["dataset"]:
                dataset_id = ds.get("id")
                break
        if not dataset_id:
            raise RuntimeError(f"Dify 中未找到数据集「{opts['dataset']}」")
    if not dataset_id:
        raise RuntimeError("dify 目标需要 options.dataset_id 或 options.dataset")

    sm = _net_state(target, sync_maps).setdefault("docs", {})
    out = []
    max_docs = int(opts.get("max_docs", 100))
    for key, title, md in doc_items(bundle)[:max_docs]:
        h = _md5(md)
        rec = sm.get(key) or {}
        if rec.get("doc_id") and rec.get("hash") == h:
            out.append(f"unchanged: {title}")
            continue
        body = {"name": title[:200], "text": md,
                "indexing_technique": opts.get("indexing_technique", "high_quality"),
                "process_rule": {"mode": "automatic"}}
        if rec.get("doc_id"):
            _status, obj = kb_http.post_json(
                f"{base}/datasets/{dataset_id}/documents/{rec['doc_id']}/update-by-text",
                body, headers, timeout=60)
            action = "updated"
        else:
            _status, obj = kb_http.post_json(
                f"{base}/datasets/{dataset_id}/document/create-by-text",
                body, headers, timeout=60)
            action = "created"
        doc = (obj.get("document") or {}) if isinstance(obj, dict) else {}
        doc_id = doc.get("id") or rec.get("doc_id")
        if not doc_id:
            raise RuntimeError(f"dify 写入未返回 document id（{title}）：{str(obj)[:200]}")
        sm[key] = {"doc_id": doc_id, "hash": h, "title": title}
        out.append(f"{action}: {title}")
    return out


def sync_notion(target: dict, bundle: dict, sync_maps=None) -> list:
    token = os.environ.get("NOTION_TOKEN")
    db_id = (target.get("options") or {}).get("database_id")
    if not token or not db_id:
        raise RuntimeError("notion 目标需要：环境变量 NOTION_TOKEN + options.database_id")
    headers = {"Authorization": f"Bearer {token}", "Notion-Version": "2022-06-28"}
    sm = _net_state(target, sync_maps).setdefault("pages", {})
    out = []
    for key, title, md in doc_items(bundle):
        h = _md5(md)
        if (sm.get(key) or {}).get("hash") == h:
            out.append(f"unchanged: {title}")
            continue
        payload = {"parent": {"database_id": db_id},
                   "properties": {"标题": {"title": [{"text": {"content": title[:1900]}}]},
                                  "摘要": {"rich_text": [{"text": {"content": md[:1800]}}]}}}
        status, obj = kb_http.post_json("https://api.notion.com/v1/pages",
                                        payload, headers, timeout=30)
        if status in (200, 201) and isinstance(obj, dict):
            sm[key] = {"page_id": obj.get("id", ""), "hash": h, "title": title}
            out.append(f"created: {title}")
        else:
            raise RuntimeError(f"notion 写入失败（{title}）：HTTP {status}")
    return out


def sync_yuque(target: dict, bundle: dict, sync_maps=None) -> list:
    from urllib.parse import quote
    token = os.environ.get("YUQUE_TOKEN")
    repo = (target.get("options") or {}).get("repo")
    if not token or not repo:
        raise RuntimeError("yuque 目标需要：环境变量 YUQUE_TOKEN + options.repo=用户名/知识库")
    base = "https://www.yuque.com/api/v2"
    headers = {"X-Auth-Token": token}
    sm = _net_state(target, sync_maps).setdefault("docs", {})
    out = []
    for key, title, md in doc_items(bundle):
        rec = sm.get(key) or {}
        h = _md5(md)
        if rec.get("slug") and rec.get("hash") == h:
            out.append(f"unchanged: {title}")
            continue
        if rec.get("slug"):
            slug = rec["slug"]
            kb_http.put_json(f"{base}/repos/{quote(repo, safe='')}/docs/{slug}",
                             {"title": title, "body": md, "private": True}, headers)
            action = "updated"
        else:
            slug = "finmark-" + _md5(key)[:10]
            _status, obj = kb_http.post_json(
                f"{base}/repos/{quote(repo, safe='')}/docs",
                {"title": title, "slug": slug, "format": "markdown", "body": md,
                 "private": True}, headers)
            slug = (obj.get("data") or {}).get("slug") or slug if isinstance(obj, dict) else slug
            action = "created"
        sm[key] = {"slug": slug, "hash": h, "title": title}
        out.append(f"{action}: {title}")
    return out


def sync_siyuan(target: dict, bundle: dict, sync_maps=None) -> list:
    opts = target.get("options") or {}
    endpoint = (opts.get("endpoint") or os.environ.get("SIYUAN_ENDPOINT")
                or "http://127.0.0.1:6806").rstrip("/")
    notebook = opts.get("notebook")
    if not notebook:
        raise RuntimeError("siyuan 目标需要 options.notebook=笔记本ID")
    headers = {}
    token = opts.get("token") or os.environ.get("SIYUAN_TOKEN")
    if token:
        headers["Authorization"] = f"Token {token}"

    def post(path, body):
        _status, obj = kb_http.post_json(endpoint + path, body, headers, timeout=15)
        if not isinstance(obj, dict) or obj.get("code") not in (0, None):
            msg = obj.get("msg") if isinstance(obj, dict) else str(obj)[:200]
            raise RuntimeError(f"思源 {path} 失败：{msg}")
        return obj.get("data")

    sm = _net_state(target, sync_maps).setdefault("docs", {})
    out = []
    for key, title, md in doc_items(bundle):
        sub = "机构" if key.startswith("inst:") else \
              ("MOC" if key.startswith("moc:") else "素材卡")
        path_ = f"/金融营销素材/{sub}/{safe_filename(title, 80)}.md"
        rec = sm.get(key) or {}
        h = _md5(md)
        if rec.get("doc_id") and rec.get("hash") == h:
            out.append(f"unchanged: {title}")
            continue
        doc_id = rec.get("doc_id")
        action = "created"
        if doc_id:
            try:
                post("/api/block/updateBlock", {"id": doc_id, "dataType": "markdown", "data": md})
                action = "updated"
            except RuntimeError:
                doc_id, action = None, "recreated"
        if not doc_id:
            doc_id = post("/api/filetree/createDocWithMd",
                          {"notebook": notebook, "path": path_, "markdown": md})
        sm[key] = {"doc_id": doc_id, "hash": h, "path": path_}
        out.append(f"{action}: {title}")
    return out


def sync_flomo(target: dict, bundle: dict, sync_maps=None) -> list:
    """flomo webhook（Pro）：只推总索引卡片（防刷屏）。"""
    webhook = (target.get("options") or {}).get("webhook") or os.environ.get("FLOMO_WEBHOOK")
    if not webhook:
        raise RuntimeError("flomo 目标需要：环境变量 FLOMO_WEBHOOK 或 options.webhook")
    sm = _net_state(target, sync_maps).setdefault("memos", {})
    out = []
    for d in bundle.get("mocs", []):
        if d["key"] != "moc:main":
            continue
        h = _md5(d["md"])
        if (sm.get(d["key"]) or {}).get("hash") == h:
            out.append(f"unchanged: {d['title']}")
            continue
        content = "#金融营销素材\n\n" + d["md"]
        if len(content) > 8000:
            content = content[:8000] + "\n\n…（已截断，全文见知识库）"
        _status, obj = kb_http.post_json(webhook, {"content": content}, timeout=15)
        code = obj.get("code") if isinstance(obj, dict) else -1
        if code != 0:
            msg = obj.get("message") if isinstance(obj, dict) else str(obj)[:200]
            raise RuntimeError(f"flomo 写入失败：{msg}")
        sm[d["key"]] = {"hash": h, "title": d["title"]}
        out.append(f"sent: {d['title']}")
    return out or ["skip: 无总索引"]


# ---------------------------------------------------------------- 注册表
def sync_target(target: dict, bundle: dict, sync_maps=None) -> list:
    t = target.get("type")
    if t in ("markdown", "obsidian"):
        return sync_markdown(target, bundle, wikilinks=(t == "obsidian"))
    if t == "json":
        return sync_json(target, bundle)
    if t == "csv":
        return sync_csv(target, bundle)
    if t == "ima":
        return sync_ima(target, bundle, sync_maps)
    if t == "dify":
        return sync_dify(target, bundle, sync_maps)
    if t == "notion":
        return sync_notion(target, bundle, sync_maps)
    if t == "yuque":
        return sync_yuque(target, bundle, sync_maps)
    if t == "siyuan":
        return sync_siyuan(target, bundle, sync_maps)
    if t == "flomo":
        return sync_flomo(target, bundle, sync_maps)
    raise RuntimeError(f"未知目标类型 {t}，支持：{'/'.join(TARGET_TYPES)}")
