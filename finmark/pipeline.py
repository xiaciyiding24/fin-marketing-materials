"""收集流水线：来源遍历 → 分类 → 去重 → 入库归档，失败隔离 + 断点状态。

v1.3.0 优化：来源级并行采集（ThreadPoolExecutor，workers 参数控制并发数）。
线程工作函数只做网络 fetch（不触碰 storage/stats/state 等共享状态），
去重与入库仍在主线程合并执行，保证写入确定性与线程安全。
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path

from .classify import classify_material
from .dedup import filter_new
from .models import Material
from .sources import SourceRegistry
from finmark.collectors___init__ import build_collectors


@dataclass
class RunStats:
    started_at: str = ""
    finished_at: str = ""
    sources_total: int = 0
    sources_ok: int = 0
    sources_failed: int = 0
    found: int = 0          # 采集到的候选条数
    new: int = 0            # 去重后新入库条数
    dup: int = 0            # 重复条数
    errors: list = field(default_factory=list)  # [{institution, channel, kind, message}]

    def to_dict(self):
        return asdict(self)


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Pipeline:
    def __init__(self, registry: SourceRegistry, collectors: dict, storage,
                 state_path=None):
        self.registry = registry
        self.collectors = collectors
        self.storage = storage
        self.state_path = Path(state_path) if state_path else Path(storage.root) / "state.json"

    # ---------------- 状态 ----------------
    def load_state(self) -> dict:
        if self.state_path.exists():
            try:
                return json.loads(self.state_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def save_state(self, state: dict):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2),
                                   encoding="utf-8")

    @staticmethod
    def source_key(institution, channel_source) -> str:
        return f"{institution.name}|{channel_source.channel}"

    # ---------------- 主流程 ----------------
    def _fetch_source(self, inst, ch):
        """采集单个来源（线程安全：只做网络 fetch，不触碰共享状态）。

        Returns: (key, inst, ch, result_or_None, error_list)
          error_list 为本源新增的统计错误条目（no_collector / exception）。
        """
        key = self.source_key(inst, ch)
        collector = self.collectors.get(ch.collector)
        if collector is None:
            return (key, inst, ch, None,
                    [{"institution": inst.name, "channel": ch.channel,
                      "kind": "no_collector",
                      "message": f"未注册的收集器: {ch.collector}"}])
        try:
            result = collector.fetch(inst, ch)
        except Exception as e:  # 失败隔离：单个来源异常不影响整体
            return (key, inst, ch, None,
                    [{"institution": inst.name, "channel": ch.channel,
                      "kind": "exception", "message": str(e)[:200]}])
        return (key, inst, ch, result, [])

    def run(self, types=None, names=None, limit_sources=None,
            classify: bool = True, save_meta: bool = True,
            workers: int = 4) -> RunStats:
        """执行采集流水线。

        v1.3.0: workers>1 时来源并行采集（网络 fetch 并发，入库主线程合并）；
        workers=1 退化为串行（与旧版行为一致）。
        """
        stats = RunStats(started_at=_now())
        state = self.load_state()
        per_source = state.setdefault("per_source", {})

        # 先构建任务清单（尊重 limit_sources 上限）
        tasks = []
        institutions = self.registry.institutions(types=types, names=names)
        for inst in institutions:
            for ch in inst.enabled_channels():
                if limit_sources is not None and len(tasks) >= limit_sources:
                    break
                tasks.append((inst, ch))
        stats.sources_total = len(tasks)

        def _merge(key, inst, ch, result, extra_errors):
            """主线程合并单源结果（storage 写入/统计/状态，保证线程安全）"""
            for e in extra_errors:
                stats.errors.append(e)
                stats.sources_failed += 1
                rec = per_source.setdefault(key, {})
                rec["fail_count"] = rec.get("fail_count", 0) + 1
            if result is None:
                return
            candidates = result.materials
            stats.found += len(candidates)
            if classify:
                for m in candidates:
                    mtype, form, tags = classify_material(m.title, m.summary, m.url)
                    m.material_type = mtype.value
                    m.material_form = form.value
                    m.tags = tags
            new, dup = filter_new(candidates, self.storage)
            stats.dup += dup
            for m in new:
                if self.storage.add(m):
                    stats.new += 1
                    if save_meta:
                        self.storage.save_meta(m)
            for e in result.errors:
                stats.errors.append({"institution": e.institution, "channel": e.channel,
                                     "kind": e.kind, "message": e.message})
            if result.errors:
                stats.sources_failed += 1
                rec = per_source.setdefault(key, {})
                rec["fail_count"] = rec.get("fail_count", 0) + 1
                rec["last_error"] = result.errors[0].message[:200]
            else:
                stats.sources_ok += 1
                per_source[key] = {"last_success": _now(), "fail_count": 0}

        workers = max(1, min(int(workers or 1), 8))
        if workers == 1 or len(tasks) <= 1:
            for inst, ch in tasks:
                key, inst2, ch2, result, errs = self._fetch_source(inst, ch)
                _merge(key, inst2, ch2, result, errs)
        else:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futures = {ex.submit(self._fetch_source, inst, ch): (inst, ch)
                           for inst, ch in tasks}
                for fut in as_completed(futures):
                    inst, ch = futures[fut]
                    try:
                        key, inst2, ch2, result, errs = fut.result()
                    except Exception as e:  # 兜底：线程内未捕获异常
                        key = self.source_key(inst, ch)
                        result, errs = None, [
                            {"institution": inst.name, "channel": ch.channel,
                             "kind": "exception", "message": str(e)[:200]}]
                    _merge(key, inst, ch, result, errs)

        stats.finished_at = _now()
        state["last_run"] = stats.to_dict()
        self.save_state(state)
        return stats
