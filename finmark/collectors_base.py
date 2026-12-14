"""收集器基类。"""
from __future__ import annotations

from dataclasses import dataclass, field

from finmark.models import Material


@dataclass
class SourceError:
    institution: str
    channel: str
    kind: str
    message: str


@dataclass
class CollectResult:
    materials: list = field(default_factory=list)   # list[Material]
    errors: list = field(default_factory=list)      # list[SourceError]


class BaseCollector:
    """收集器接口：fetch(institution, channel_source) -> CollectResult"""

    name = "base"

    def fetch(self, institution, channel_source) -> CollectResult:
        raise NotImplementedError

    def make_material(self, institution, channel_source, title, url,
                      publish_date="", summary="") -> Material:
        return Material(
            title=(title or "").strip() or "(无标题)",
            url=url,
            institution=institution.name,
            institution_type=institution.type,
            channel=channel_source.channel,
            publish_date=publish_date,
            summary=(summary or "").strip(),
        )
