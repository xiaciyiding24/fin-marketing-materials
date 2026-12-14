import requests
import pytest

from finmark.http import (HttpClient, FetchError, classify_http_error,
                          ERR_TIMEOUT, ERR_CONNECTION, ERR_HTTP_4XX,
                          ERR_HTTP_5XX, ERR_BLOCKED)


class FakeResp:
    def __init__(self, status=200, text="ok"):
        self.status_code = status
        self.text = text
        self.content = text.encode()
        self.encoding = "utf-8"
        self.apparent_encoding = "utf-8"


class FakeSession:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def get(self, url, **kw):
        self.calls.append(url)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def no_sleep():
    return lambda *_: None


class TestErrorClassification:
    def test_403_is_blocked(self):
        assert classify_http_error(403) == ERR_BLOCKED

    def test_404_is_4xx(self):
        assert classify_http_error(404) == ERR_HTTP_4XX

    def test_500_is_5xx(self):
        assert classify_http_error(503) == ERR_HTTP_5XX

    def test_429_not_blocked(self):
        assert classify_http_error(429) == ERR_HTTP_4XX


class TestHttpClient:
    def test_success(self, no_sleep):
        s = FakeSession([FakeResp(200, "hello")])
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0)
        r = c.get("https://x.com/a")
        assert r.text == "hello"
        assert r.status == 200

    def test_retry_on_5xx_then_success(self, no_sleep):
        s = FakeSession([FakeResp(500), FakeResp(200, "fine")])
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0, retries=2)
        r = c.get("https://x.com/a")
        assert r.text == "fine"
        assert len(s.calls) == 2

    def test_no_retry_on_404(self, no_sleep):
        s = FakeSession([FakeResp(404), FakeResp(200)])
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0, retries=2)
        with pytest.raises(FetchError) as ei:
            c.get("https://x.com/a")
        assert ei.value.kind == ERR_HTTP_4XX
        assert len(s.calls) == 1

    def test_retry_exhausted_raises(self, no_sleep):
        s = FakeSession([FakeResp(500)] * 3)
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0, retries=2)
        with pytest.raises(FetchError) as ei:
            c.get("https://x.com/a")
        assert ei.value.kind == ERR_HTTP_5XX
        assert len(s.calls) == 3

    def test_timeout_retried(self, no_sleep):
        s = FakeSession([requests.Timeout("t"), FakeResp(200, "ok")])
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0, retries=1)
        assert c.get("https://x.com/a").text == "ok"

    def test_connection_error_kind(self, no_sleep):
        s = FakeSession([requests.ConnectionError("refused")])
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0, retries=0)
        with pytest.raises(FetchError) as ei:
            c.get("https://x.com/a")
        assert ei.value.kind == ERR_CONNECTION

    def test_timeout_kind_when_exhausted(self, no_sleep):
        s = FakeSession([requests.Timeout("t"), requests.Timeout("t")])
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0, retries=1)
        with pytest.raises(FetchError) as ei:
            c.get("https://x.com/a")
        assert ei.value.kind == ERR_TIMEOUT

    def test_ua_rotation(self, no_sleep):
        s = FakeSession([FakeResp(200)] * 3)
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0,
                       ua_pool=["UA1", "UA2"])
        c.get("https://x.com/1")
        c.get("https://x.com/2")
        c.get("https://x.com/3")
        assert c._ua_idx == 3  # 轮换前进

    def test_pacing_same_host(self):
        sleeps = []
        s = FakeSession([FakeResp(200)] * 2)
        c = HttpClient(session=s, sleeper=lambda t: sleeps.append(t), min_interval=5.0)
        c.get("https://x.com/1")
        c.get("https://x.com/2")
        assert len(sleeps) >= 1 and all(0 <= t <= 5.0 for t in sleeps)

    def test_no_pacing_across_hosts(self, no_sleep):
        s = FakeSession([FakeResp(200)] * 2)
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=60)
        c.get("https://a.com/1")
        c.get("https://b.com/1")  # 不同域不触发等待
        assert len(c._last_hit) == 2

    def test_blocked_retried_with_backoff(self, no_sleep):
        s = FakeSession([FakeResp(403), FakeResp(200, "ok")])
        c = HttpClient(session=s, sleeper=no_sleep, min_interval=0, retries=1)
        assert c.get("https://x.com/a").text == "ok"
