"""机构名单维护：用户自定义名单（config/user_sources.yaml）的增删启停。

内置 sources.yaml 不直接改，用户维护写入 user_sources.yaml：
  disable: [机构名...]                      # 停用（内置或用户机构均可）
  institutions: [{name, type, channels}]    # 新增机构；同名覆盖内置
"""
from __future__ import annotations

from pathlib import Path

import yaml

from .models import InstitutionType, Channel
from .sources import DEFAULT_CONFIG, SourceRegistry

DEFAULT_USER_CONFIG = Path(DEFAULT_CONFIG).parent / "user_sources.yaml"

_VALID_TYPES = {t.value for t in InstitutionType}
_VALID_CHANNELS = {c.value for c in Channel}
_VALID_COLLECTORS = ("web", "rss", "search")


def load_user(path=None) -> dict:
    p = Path(path or DEFAULT_USER_CONFIG)
    if not p.exists():
        return {"disable": [], "institutions": []}
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    data.setdefault("disable", [])
    data.setdefault("institutions", [])
    return data


def save_user(data: dict, path=None) -> str:
    p = Path(path or DEFAULT_USER_CONFIG)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                 encoding="utf-8")
    return str(p)


def _validate_entry(name: str, type_: str, channels: list) -> str:
    if not name or not name.strip():
        return "机构名称不能为空"
    if type_ not in _VALID_TYPES:
        return f"未知机构类型 {type_}，支持：{'/'.join(sorted(_VALID_TYPES))}"
    for ch in channels:
        if ch.get("channel") not in _VALID_CHANNELS:
            return f"未知渠道 {ch.get('channel')}"
        if ch.get("collector", "web") not in _VALID_COLLECTORS:
            return f"未知收集器 {ch.get('collector')}"
        if not ch.get("start_urls") and ch.get("collector", "web") in ("web", "rss"):
            return "web/rss 渠道必须提供 start_urls"
    return ""


def add_institution(name: str, type_: str, url: str, channel: str = "official_site",
                    keywords=None, collector: str = "web", path=None) -> dict:
    """新增（或同名覆盖）一家机构。返回 {'success': bool, ...}。"""
    ch = {"channel": channel, "collector": collector, "enabled": True,
          "start_urls": [url] if url else [], "include_keywords": list(keywords or [])}
    err = _validate_entry(name, type_, [ch])
    if err:
        return {"success": False, "error": err}
    data = load_user(path)
    entry = {"name": name.strip(), "type": type_, "channels": [ch]}
    replaced = False
    for i, item in enumerate(data["institutions"]):
        if item.get("name") == entry["name"]:
            data["institutions"][i] = entry
            replaced = True
            break
    if not replaced:
        data["institutions"].append(entry)
    # 若在停用名单里，新增视为重新启用
    if entry["name"] in data["disable"]:
        data["disable"].remove(entry["name"])
    save_user(data, path)
    return {"success": True, "name": entry["name"], "action": "replaced" if replaced else "added",
            "user_config": str(path or DEFAULT_USER_CONFIG)}


def remove_institution(name: str, path=None) -> dict:
    """移除机构：用户机构直接删条目；内置机构加入 disable（等效停用）。"""
    data = load_user(path)
    for i, item in enumerate(data["institutions"]):
        if item.get("name") == name:
            data["institutions"].pop(i)
            save_user(data, path)
            return {"success": True, "name": name, "action": "removed_user_entry"}
    if name not in data["disable"]:
        data["disable"].append(name)
        save_user(data, path)
    return {"success": True, "name": name, "action": "disabled_builtin"}


def set_enabled(name: str, enabled: bool, path=None) -> dict:
    data = load_user(path)
    if enabled:
        if name in data["disable"]:
            data["disable"].remove(name)
            save_user(data, path)
        return {"success": True, "name": name, "enabled": True}
    if name not in data["disable"]:
        data["disable"].append(name)
        save_user(data, path)
    return {"success": True, "name": name, "enabled": False}


def list_status(path=None, user_path=None) -> list:
    """返回 [(name, type, origin, enabled)]：origin ∈ builtin/user。"""
    reg = SourceRegistry.load(path)
    builtin_names = set(reg.names())
    data = load_user(user_path)
    user_names = {i["name"] for i in data["institutions"]}
    disabled = set(data["disable"])
    merged = SourceRegistry.load_merged(path, user_path)
    out = []
    for inst in merged.institutions():
        origin = "user" if inst.name in user_names and inst.name not in builtin_names else \
                 ("override" if inst.name in user_names else "builtin")
        out.append((inst.name, inst.type, origin, True))
    for name in sorted(disabled):
        t = next((i["type"] for i in data["institutions"] if i["name"] == name), None) or \
            next((i.type for i in reg.institutions() if i.name == name), "?")
        out.append((name, t, "disabled", False))
    return out
