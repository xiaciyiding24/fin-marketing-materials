import pytest

from finmark.collectors_base import CollectResult
from finmark.collectors_web import WebCollector, extract_date
from finmark.collectors_rss import RssCollector
from finmark.collectors_search import SearchCollector
from finmark.http import FetchError, ERR_BLOCKED
from finmark.sources import Institution, ChannelSource


class FakeResp:
    def __init__(self, text):
        self.text = text
        self.status = 200
        self.content = text.encode()
        self.elapsed = 0


class FakeHttp:
    def __init__(self, mapping=None, fail_kind=None):
        self.mapping = mapping or {}
        self.fail_kind = fail_kind
        self.calls = []

    def get(self, url):
        self.calls.append(url)
        if self.fail_kind:
            raise FetchError(self.fail_kind, "boom", 403 if self.fail_kind == "blocked" else 0)
        for key, text in self.mapping.items():
            if key in url:
                return FakeResp(text)
        return FakeResp("<html><body></body></html>")


def make_inst(**ch_kw):
    ch = ChannelSource(channel="official_site",
                       start_urls=ch_kw.pop("start_urls", ["https://fund.com/news"]),
                       include_keywords=ch_kw.pop("include_keywords", []))
    return Institution(name="测试基金", type="fund", channels=[ch]), ch


HTML = """
<html><body>
<a href="/news/1">2026-08-20 新发债券基金火热认购中</a>
<a href="/news/2">基金小课堂：一图读懂定投</a>
<a href="/img/pic.png">图片</a>
<a href="https://other.com/x">外部链接不应采集进来</a>
<a href="javascript:void(0)">js链接</a>
<a href="/x">短</a>
</body></html>
"""


class TestWebCollector:
    def test_extract_date_formats(self):
        assert extract_date("2026-08-20 新发") == "2026-08-20"
        assert extract_date("2026年8月5日公告") == "2026-08-05"
        assert extract_date("2026/8/5") == "2026-08-05"
        assert extract_date("没有日期") == ""
        assert extract_date("2026-13-45") == ""

    def test_parse_links_filters(self):
        c = WebCollector(FakeHttp())
        links = c.parse_links(HTML, "https://fund.com/news")
        urls = [u for _, u in links]
        assert "https://fund.com/news/1" in urls
        assert "https://fund.com/news/2" in urls
        assert not any("other.com" in u for u in urls)   # 跨域剔除
        assert not any(u.endswith(".png") for u in urls)  # 静态资源剔除
        assert all(len(t) >= 6 for t, _ in links)         # 过短锚文本剔除

    def test_fetch_collects_with_date(self):
        inst, ch = make_inst()
        c = WebCollector(FakeHttp({"fund.com": HTML}))
        res = c.fetch(inst, ch)
        assert len(res.materials) == 2
        m1 = next(m for m in res.materials if m.url.endswith("/news/1"))
        assert m1.publish_date == "2026-08-20"
        assert m1.institution == "测试基金"
        assert m1.institution_type == "fund"

    def test_fetch_keyword_filter(self):
        inst, ch = make_inst(include_keywords=["投教", "小课堂"])
        c = WebCollector(FakeHttp({"fund.com": HTML}))
        res = c.fetch(inst, ch)
        assert len(res.materials) == 1
        assert "小课堂" in res.materials[0].title

    def test_fetch_error_isolated(self):
        inst, ch = make_inst()
        c = WebCollector(FakeHttp(fail_kind=ERR_BLOCKED))
        res = c.fetch(inst, ch)
        assert res.materials == []
        assert len(res.errors) == 1
        assert res.errors[0].kind == ERR_BLOCKED
        assert res.errors[0].institution == "测试基金"

    def test_max_links(self):
        many = "<html><body>" + "".join(
            f'<a href="/n/{i}">这是第{i}条测试新闻标题</a>' for i in range(30)
        ) + "</body></html>"
        inst, ch = make_inst()
        c = WebCollector(FakeHttp({"fund.com": many}), max_links=10)
        res = c.fetch(inst, ch)
        assert len(res.materials) == 10


RSS_XML = """<?xml version="1.0"?>
<rss version="2.0"><channel>
<item><title>投教专题：认识REITs</title><link>https://media.com/a1</link>
<pubDate>Wed, 20 Aug 2026 08:00:00 GMT</pubDate><description>摘要内容</description></item>
<item><title>新发基金一览</title><link>https://media.com/a2</link>
<pubDate>2026-08-21</pubDate></item>
</channel></rss>"""

ATOM_XML = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>品牌活动公告</title><link href="https://media.com/e1"/>
<published>2026-08-22T10:00:00Z</published><summary>活动摘要</summary></entry>
</feed>"""


class TestRssCollector:
    def _ch(self):
        return ChannelSource(channel="rss", collector="rss",
                             start_urls=["https://media.com/feed"])

    def test_parse_rss(self):
        c = RssCollector(FakeHttp({"media.com": RSS_XML}))
        res = c.fetch(Institution("某媒体", "media", []), self._ch())
        assert len(res.materials) == 2
        assert res.materials[0].publish_date == "2026-08-20"
        assert res.materials[0].summary == "摘要内容"

    def test_parse_atom(self):
        c = RssCollector(FakeHttp({"media.com": ATOM_XML}))
        res = c.fetch(Institution("某媒体", "media", []), self._ch())
        assert len(res.materials) == 1
        assert res.materials[0].publish_date == "2026-08-22"

    def test_bad_xml_reported(self):
        c = RssCollector(FakeHttp({"media.com": "not xml <<<"}))
        res = c.fetch(Institution("某媒体", "media", []), self._ch())
        assert res.materials == []
        assert res.errors[0].kind == "parse"

    def test_fetch_error(self):
        c = RssCollector(FakeHttp(fail_kind="timeout"))
        res = c.fetch(Institution("某媒体", "media", []), self._ch())
        assert res.errors[0].kind == "timeout"


SERP_HTML = """
<html><body>
<a href="https://www.bing.com/ck/a?u=...">必应内部链接</a>
<a href="https://fund.com/news/marketing-001">某基金投教基地宣传活动报道</a>
<a href="https://other.com/article">第三方媒体的相关报道文章</a>
<a href="https://fund.com/x">短</a>
</body></html>
"""


class TestSearchCollector:
    def _ch(self):
        return ChannelSource(channel="search", collector="search")

    def test_query_url(self):
        c = SearchCollector(FakeHttp(), engine="bing")
        url = c.build_query_url("易方达基金")
        assert url.startswith("https://www.bing.com/search?q=")
        assert "%E6%98%93" in url  # 中文被编码

    def test_parse_filters_engine_links(self):
        c = SearchCollector(FakeHttp({"bing.com": SERP_HTML}))
        res = c.fetch(Institution("易方达基金", "fund", []), self._ch())
        urls = [m.url for m in res.materials]
        assert not any("bing.com" in u for u in urls)
        assert "https://fund.com/news/marketing-001" in urls
        assert all(len(m.title) >= 6 for m in res.materials)

    def test_error(self):
        c = SearchCollector(FakeHttp(fail_kind=ERR_BLOCKED))
        res = c.fetch(Institution("A", "fund", []), self._ch())
        assert res.errors and res.materials == []
