"""来源注册表：加载/校验 config/sources.yaml。"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .models import InstitutionType, Channel

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config" / "sources.yaml"


@dataclass
class ChannelSource:
    channel: str                 # Channel.value
    collector: str = "web"       # web / rss / search
    enabled: bool = True
    start_urls: list = field(default_factory=list)
    include_keywords: list = field(default_factory=list)
    note: str = ""


@dataclass
class Institution:
    name: str
    type: str                    # InstitutionType.value
    channels: list = field(default_factory=list)  # list[ChannelSource]

    def enabled_channels(self):
        return [c for c in self.channels if c.enabled]


class SourceRegistry:
    def __init__(self, institutions: list):
        self._institutions = institutions

    @classmethod
    def from_dict(cls, data: dict) -> "SourceRegistry":
        raw = (data or {}).get("institutions") or []
        institutions = []
        for item in raw:
            channels = [ChannelSource(**c) for c in (item.get("channels") or [])]
            institutions.append(Institution(name=item["name"], type=item["type"], channels=channels))
        reg = cls(institutions)
        reg.validate()
        return reg

    @classmethod
    def load(cls, path=None) -> "SourceRegistry":
        path = Path(path or DEFAULT_CONFIG)
        if not path.exists():
            raise FileNotFoundError(f"来源注册表不存在: {path}")
        return cls.from_dict(yaml.safe_load(path.read_text(encoding="utf-8")) or {})

    @classmethod
    def load_merged(cls, path=None, user_path=None) -> "SourceRegistry":
        """内置注册表 + 用户维护名单合并。

        用户文件（config/user_sources.yaml）结构：
          disable: [机构名...]          # 停用内置或用户机构
          institutions: [{name,type,channels...}]  # 新增；同名覆盖内置
        """
        base_path = Path(path or DEFAULT_CONFIG)
        if not base_path.exists():
            raise FileNotFoundError(f"来源注册表不存在: {base_path}")
        base = yaml.safe_load(base_path.read_text(encoding="utf-8")) or {}
        base_insts = {i["name"]: i for i in base.get("institutions") or []}
        disabled = set()
        user_file = Path(user_path) if user_path else Path(DEFAULT_CONFIG).parent / "user_sources.yaml"
        if user_path != "__skip__" and user_file.exists():
            user = yaml.safe_load(user_file.read_text(encoding="utf-8")) or {}
            disabled = set(user.get("disable") or [])
            for item in user.get("institutions") or []:
                base_insts[item["name"]] = item  # 同名覆盖内置
        merged = [i for name, i in base_insts.items() if name not in disabled]
        return cls.from_dict({"institutions": merged})

    def validate(self):
        names = set()
        valid_types = {t.value for t in InstitutionType}
        valid_channels = {c.value for c in Channel}
        for inst in self._institutions:
            if not inst.name:
                raise ValueError("机构名称不能为空")
            if inst.name in names:
                raise ValueError(f"机构名称重复: {inst.name}")
            names.add(inst.name)
            if inst.type not in valid_types:
                raise ValueError(f"{inst.name}: 未知机构类型 {inst.type}")
            for ch in inst.channels:
                if ch.channel not in valid_channels:
                    raise ValueError(f"{inst.name}: 未知渠道 {ch.channel}")
                if ch.collector not in ("web", "rss", "search"):
                    raise ValueError(f"{inst.name}: 未知收集器 {ch.collector}")

    def institutions(self, types=None, names=None) -> list:
        out = self._institutions
        if types:
            out = [i for i in out if i.type in set(types)]
        if names:
            out = [i for i in out if i.name in set(names)]
        return list(out)

    def by_type(self) -> dict:
        d = {}
        for i in self._institutions:
            d.setdefault(i.type, []).append(i)
        return d

    def count(self, type: str = None) -> int:
        if type is None:
            return len(self._institutions)
        return sum(1 for i in self._institutions if i.type == type)

    def enabled_source_count(self) -> int:
        return sum(len(i.enabled_channels()) for i in self._institutions)

    def names(self, type: str = None) -> list:
        return [i.name for i in self.institutions(types=[type] if type else None)]
