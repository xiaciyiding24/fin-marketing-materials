"""搜索发现收集器：用搜索引擎 site: 查询发现机构营销素材页（默认关闭，易触发风控）。"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import quote_plus, urlsplit

from finmark.http import FetchError
from finmark.collectors_base import BaseCollector, CollectResult, SourceError

ENGINES = {
    "bing": "https://www.bing.com/search?q={q}&count=20",
    "baidu": "https://www.baidu.com/s?wd={q}",
}

_RESULT_URL = re.compile(r'href="(https?://[^"]+)"')


class _SerpParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self._cur = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            d = dict(attrs)
            href = d.get("href", "")
            if href.startswith("http"):
                self._cur = href
                self._buf = []

    def handle_data(self, data):
        if self._cur is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._cur is not None:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if text:
                self.links.append((text, self._cur))
            self._cur = None
            self._buf = []


class SearchCollector(BaseCollector):
    name = "search"
    _ENGINE_HOSTS = ("bing.com", "baidu.com", "sogou.com", "so.com", "google.com")

    def __init__(self, http, engine: str = "bing", max_results: int = 20,
                 query_template: str = "{name} 投教 OR 营销 OR 活动"):
        self.http = http
        self.engine = engine
        self.max_results = max_results
        self.query_template = query_template

    def build_query_url(self, institution_name: str) -> str:
        q = quote_plus(self.query_template.format(name=institution_name))
        return ENGINES[self.engine].format(q=q)

    def parse_serp(self, html: str) -> list:
        p = _SerpParser()
        p.feed(html or "")
        out = []
        for text, url in p.links:
            host = urlsplit(url).netloc.lower()
            if any(eh in host for eh in self._ENGINE_HOSTS):
                continue
            out.append((text, url))
        return out

    def fetch(self, institution, channel_source) -> CollectResult:
        result = CollectResult()
        try:
            resp = self.http.get(self.build_query_url(institution.name))
        except FetchError as e:
            result.errors.append(SourceError(institution.name, channel_source.channel,
                                             e.kind, str(e)[:200]))
            return result
        seen = set()
        for text, url in self.parse_serp(resp.text)[: self.max_results]:
            if url in seen or len(text) < 6:
                continue
            seen.add(url)
            result.materials.append(self.make_material(
                institution, channel_source, title=text, url=url))
        return result
