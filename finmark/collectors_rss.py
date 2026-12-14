"""RSS/Atom 收集器。"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from finmark.http import FetchError
from finmark.collectors_base import BaseCollector, CollectResult, SourceError


def _text(elem, *names) -> str:
    for n in names:
        for child in elem.iter():
            tag = child.tag.split("}")[-1]
            if tag == n and child.text:
                return child.text.strip()
    return ""


def _parse_date(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        return parsedate_to_datetime(raw).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        pass
    m = re.search(r"(20\d{2})-(\d{1,2})-(\d{1,2})", raw)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return ""


class RssCollector(BaseCollector):
    name = "rss"

    def __init__(self, http, max_items: int = 50):
        self.http = http
        self.max_items = max_items

    def parse_feed(self, xml_text: str) -> list:
        """返回 [(title, link, date, summary)]，兼容 RSS2 与 Atom。"""
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as e:
            raise ValueError(f"XML 解析失败: {e}") from e
        items = []
        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            if tag == "item":
                title = _text(elem, "title")
                link = _text(elem, "link")
                date = _parse_date(_text(elem, "pubDate", "date", "published"))
                summary = _text(elem, "description")
                if title and link:
                    items.append((title, link, date, summary))
            elif tag == "entry":
                title = _text(elem, "title")
                link = ""
                for child in elem.iter():
                    if child.tag.split("}")[-1] == "link" and child.get("href"):
                        link = child.get("href")
                        break
                date = _parse_date(_text(elem, "published", "updated"))
                summary = _text(elem, "summary", "content")
                if title and link:
                    items.append((title, link, date, summary))
        return items

    def fetch(self, institution, channel_source) -> CollectResult:
        result = CollectResult()
        for feed_url in channel_source.start_urls:
            try:
                resp = self.http.get(feed_url)
                items = self.parse_feed(resp.text)
            except FetchError as e:
                result.errors.append(SourceError(institution.name, channel_source.channel,
                                                 e.kind, str(e)[:200]))
                continue
            except ValueError as e:
                result.errors.append(SourceError(institution.name, channel_source.channel,
                                                 "parse", str(e)[:200]))
                continue
            for title, link, date, summary in items[: self.max_items]:
                result.materials.append(self.make_material(
                    institution, channel_source, title=title, url=link,
                    publish_date=date, summary=summary[:200]))
        return result
