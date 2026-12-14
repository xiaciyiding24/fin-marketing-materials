"""收集器注册表。"""
from __future__ import annotations

from finmark.collectors_base import BaseCollector, CollectResult, SourceError
from finmark.collectors_web import WebCollector
from finmark.collectors_rss import RssCollector
from finmark.collectors_search import SearchCollector


def build_collectors(http, **kwargs) -> dict:
    """按 collector 名称构建实例。kwargs 可覆盖默认参数（max_links 等）。"""
    return {
        "web": WebCollector(http, max_links=kwargs.get("max_links", 50)),
        "rss": RssCollector(http, max_items=kwargs.get("max_items", 50)),
        "search": SearchCollector(http, engine=kwargs.get("engine", "bing"),
                                  max_results=kwargs.get("max_results", 20)),
    }


__all__ = ["BaseCollector", "CollectResult", "SourceError", "WebCollector",
           "RssCollector", "SearchCollector", "build_collectors"]
