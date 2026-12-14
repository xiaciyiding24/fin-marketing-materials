"""通用网页收集器：抓取起始页，扫描 <a> 链接，按关键词/同域过滤生成候选素材。"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from finmark.http import FetchError
from finmark.collectors_base import BaseCollector, CollectResult, SourceError

_DATE_RE = re.compile(r"(20\d{2})[-/年.](\d{1,2})[-/月.](\d{1,2})")
_SKIP_EXT = re.compile(r"\.(css|js|png|jpg|jpeg|gif|svg|ico|woff2?|ttf)(\?|$)", re.I)


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []          # [(href, text)]
        self._cur = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._cur = dict(attrs).get("href")
            self._buf = []

    def handle_data(self, data):
        if self._cur is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._cur is not None:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            self.links.append((self._cur, text))
            self._cur = None
            self._buf = []


def extract_date(text: str) -> str:
    m = _DATE_RE.search(text or "")
    if not m:
        return ""
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return ""
    return f"{y:04d}-{mo:02d}-{d:02d}"


def _strip_www(host: str) -> str:
    """只剥真正的 www. 前缀（含端口时剥到端口前）。"""
    name, sep, port = host.partition(":")
    if name.startswith("www."):
        name = name[4:]
    return name + sep + port


class WebCollector(BaseCollector):
    name = "web"

    def __init__(self, http, max_links: int = 50, min_title_len: int = 6):
        self.http = http
        self.max_links = max_links
        self.min_title_len = min_title_len

    def parse_links(self, html: str, base_url: str) -> list:
        p = _LinkParser()
        p.feed(html or "")
        # 注意：不能用 lstrip("www.")——lstrip 按字符集剥离，会把 w 开头主机名误剥（wexample.com → example.com）造成跨域误判
        base_host = _strip_www(urlsplit(base_url).netloc.lower())
        out = []
        for href, text in p.links:
            if not href or href.startswith(("javascript:", "#", "mailto:")):
                continue
            abs_url = urljoin(base_url, href)
            if _SKIP_EXT.search(abs_url):
                continue
            host = _strip_www(urlsplit(abs_url).netloc.lower())
            if base_host and host != base_host and not host.endswith("." + base_host):
                continue
            if len(text) < self.min_title_len:
                continue
            out.append((text, abs_url))
        return out

    def fetch(self, institution, channel_source) -> CollectResult:
        result = CollectResult()
        keywords = channel_source.include_keywords or []
        for start in channel_source.start_urls:
            try:
                resp = self.http.get(start)
            except FetchError as e:
                result.errors.append(SourceError(institution.name, channel_source.channel,
                                                 e.kind, str(e)[:200]))
                continue
            seen = set()
            n = 0
            for text, abs_url in self.parse_links(resp.text, start):
                if n >= self.max_links:
                    break
                if keywords and not any(kw in text for kw in keywords):
                    continue
                if abs_url in seen:
                    continue
                seen.add(abs_url)
                result.materials.append(self.make_material(
                    institution, channel_source, title=text, url=abs_url,
                    publish_date=extract_date(text)))
                n += 1
        return result
