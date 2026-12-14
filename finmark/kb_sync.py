"""知识库同步引擎：目标管理 + bundle 构建 + 失败隔离。

状态文件 <存储根>/kb_state.json：
  targets:    [{'name','type','path','options','created'}...]
  sync_state: {目标名: {notes/docs/memos/pages: {key: {hash,...}}}}（联网适配器幂等映射）
  last_sync:  日期

程序化入口（CLI `kb` 子命令调用）：
  add_target / remove_target / list_targets
  run_sync(targets, bundle, sync_maps)  # 逐目标同步（失败隔离）
  sync(storage, target=...)             # 一站式：bundle + 同步 + 状态落盘
"""
from __future__ import annotations

import datetime
import json

from finmark import kb_adapters as adapters, kb_render as render

STATE_FILE = "kb_state.json"


def _today() -> str:
    return datetime.date.today().isoformat()


def _state_path(storage):
    return storage.root / STATE_FILE


def load_state(storage) -> dict:
    p = _state_path(storage)
    if not p.exists():
        return {"targets": [], "sync_state": {}, "last_sync": ""}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, ValueError):
        return {"targets": [], "sync_state": {}, "last_sync": ""}
    if not isinstance(data, dict):
        return {"targets": [], "sync_state": {}, "last_sync": ""}
    data.setdefault("targets", [])
    data.setdefault("sync_state", {})
    return data


def save_state(storage, state: dict) -> None:
    _state_path(storage).write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- 目标管理
def add_target(storage, name: str, type_: str, path: str = "",
               options: dict | None = None) -> dict:
    name = str(name or "").strip()
    if not name:
        return {"success": False, "error": "目标名称不能为空"}
    if type_ not in adapters.TARGET_TYPES:
        return {"success": False,
                "error": f"未知类型 {type_}，支持：{'/'.join(adapters.TARGET_TYPES)}"}
    if type_ not in adapters.NET_TYPES and not path:
        return {"success": False, "error": f"{type_} 目标需要 path（目录）"}
    st = load_state(storage)
    if any(t["name"] == name for t in st["targets"]):
        return {"success": False, "error": f"目标 {name} 已存在（remove-target 后可重建）"}
    st["targets"].append({"name": name, "type": type_, "path": path or "",
                          "options": dict(options or {}), "created": _today()})
    save_state(storage, st)
    return {"success": True, "target": st["targets"][-1], "total": len(st["targets"])}


def remove_target(storage, name: str) -> dict:
    st = load_state(storage)
    before = len(st["targets"])
    st["targets"] = [t for t in st["targets"] if t["name"] != name]
    st["sync_state"].pop(name, None)
    if len(st["targets"]) == before:
        return {"success": False, "error": f"未找到目标 {name}"}
    save_state(storage, st)
    return {"success": True, "removed": name, "total": len(st["targets"])}


def list_targets(storage) -> list:
    out = []
    for t in load_state(storage)["targets"]:
        out.append({"name": t["name"], "type": t["type"],
                    "path": t.get("path") or "", "options": t.get("options") or {},
                    "created": t.get("created", ""),
                    "net": t["type"] in adapters.NET_TYPES})
    return out


def status(storage) -> dict:
    st = load_state(storage)
    return {"targets": list_targets(storage),
            "last_sync": st.get("last_sync") or "",
            "synced_keys": sum(len(v.get(kind) or {})
                               for v in (st.get("sync_state") or {}).values()
                               for kind in ("notes", "docs", "pages", "memos"))}


# ---------------------------------------------------------------- 同步
def run_sync(targets: list, bundle: dict,
             sync_maps: dict) -> tuple[list, list, dict]:
    """逐目标同步（失败隔离）。返回 (成功名, 失败名, {目标名: 写入明细})。"""
    ok, failed, details = [], [], {}
    for t in targets:
        try:
            files = adapters.sync_target(t, bundle, sync_maps)
        except Exception as e:  # noqa: BLE001 - 失败隔离：单目标失败不拖垮其它目标
            failed.append(t["name"])
            details[t["name"]] = [f"❌ {type(e).__name__}: {e}"]
            continue
        ok.append(t["name"])
        details[t["name"]] = [str(f) for f in files]
    return ok, failed, details


def sync(storage, target: str = "", max_cards: int = 300,
         targets_override: list | None = None) -> dict:
    """一站式同步：build_bundle → 逐目标写入 → 状态落盘。

    targets_override 供测试/临时目标注入；正常走 kb_state.json 里登记的目标。
    """
    if targets_override is None:
        st = load_state(storage)
        all_targets = st["targets"]
        if not all_targets:
            return {"success": False,
                    "error": "还没有知识库目标，先 kb add-target 登记目标（类型支持 "
                             + "/".join(adapters.TARGET_TYPES) + "）"}
        targets = [t for t in all_targets if not target or t["name"] == target]
        if not targets:
            return {"success": False, "error": f"未找到目标 {target}"}
    else:
        targets = [t for t in targets_override if not target or t["name"] == target]
        if not targets:
            return {"success": False, "error": f"未找到目标 {target}"}
    bundle = render.build_bundle(storage, max_cards=max_cards)
    if not bundle:
        return {"success": False, "error": "没有可写入的内容（存储中没有 ok 状态的素材）"}
    st = load_state(storage)
    sync_maps = st.setdefault("sync_state", {})
    ok, failed, details = run_sync(targets, bundle, sync_maps)
    if ok:
        st["last_sync"] = _today()
    save_state(storage, st)
    return {"success": bool(ok), "ok": ok, "failed": failed, "details": details,
            "total_cards": len(bundle.get("cards", [])),
            "total_institutions": len(bundle.get("institutions", []))}
