"""HTTP 客户端：UA 池、按域配速、重试退避、错误分类。"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import requests

UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0",
]

# 错误分类口径
ERR_TIMEOUT = "timeout"
ERR_CONNECTION = "connection"
ERR_HTTP_4XX = "http_4xx"
ERR_HTTP_5XX = "http_5xx"
ERR_BLOCKED = "blocked"      # 403/418/461 等反爬
ERR_PARSE = "parse"


class FetchError(Exception):
    def __init__(self, kind: str, message: str, status: int = 0):
        super().__init__(message)
        self.kind = kind
        self.status = status


@dataclass
class FetchResult:
    url: str
    status: int
    content: bytes
    text: str
    elapsed: float = 0.0


def classify_http_error(status: int) -> str:
    if status in (401, 403, 418, 461):
        return ERR_BLOCKED
    if 400 <= status < 500:
        return ERR_HTTP_4XX
    return ERR_HTTP_5XX


class HttpClient:
    """带 UA 轮换、按域配速与有限重试的 requests 封装。

    sleeper 可注入（测试用 time.sleep 替身），retries=0 表示不重试。
    """

    RETRYABLE = {ERR_TIMEOUT, ERR_CONNECTION, ERR_HTTP_5XX, ERR_BLOCKED}

    def __init__(self, session=None, min_interval: float = 2.0, retries: int = 2,
                 timeout: float = 15.0, ua_pool=None, sleeper=time.sleep,
                 backoff: float = 1.5):
        self.session = session or requests.Session()
        self.min_interval = min_interval
        self.retries = retries
        self.timeout = timeout
        self.ua_pool = list(ua_pool or UA_POOL)
        self.sleep = sleeper
        self.backoff = backoff
        self._last_hit: dict = {}
        self._ua_idx = 0
        # v1.4.0: 来源并行采集时，HttpClient 被多线程共享；按域加锁保证
        # 同一域的 2s 配速在并发下依然生效，不同域互不阻塞。
        self._host_locks: dict = {}
        self._host_locks_guard = threading.Lock()
        self._ua_lock = threading.Lock()

    def _host_lock(self, host: str) -> threading.Lock:
        with self._host_locks_guard:
            lock = self._host_locks.get(host)
            if lock is None:
                lock = threading.Lock()
                self._host_locks[host] = lock
            return lock

    def _next_ua(self) -> str:
        with self._ua_lock:
            ua = self.ua_pool[self._ua_idx % len(self.ua_pool)]
            self._ua_idx += 1
        return ua

    def _pace(self, host: str):
        with self._host_lock(host):
            last = self._last_hit.get(host)
            if last is not None:
                wait = self.min_interval - (time.monotonic() - last)
                if wait > 0:
                    self.sleep(wait)
            self._last_hit[host] = time.monotonic()

    def get(self, url: str) -> FetchResult:
        host = urlsplit(url).netloc
        last_err: FetchError | None = None
        for attempt in range(self.retries + 1):
            self._pace(host)
            t0 = time.monotonic()
            try:
                resp = self.session.get(
                    url,
                    headers={"User-Agent": self._next_ua(),
                             "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                             "Accept-Language": "zh-CN,zh;q=0.9"},
                    timeout=self.timeout,
                )
            except requests.Timeout as e:
                last_err = FetchError(ERR_TIMEOUT, str(e))
            except requests.ConnectionError as e:
                last_err = FetchError(ERR_CONNECTION, str(e))
            except requests.RequestException as e:
                raise FetchError(ERR_CONNECTION, str(e)) from e
            else:
                if resp.status_code == 200:
                    resp.encoding = resp.apparent_encoding or resp.encoding
                    return FetchResult(url=url, status=200, content=resp.content,
                                       text=resp.text, elapsed=time.monotonic() - t0)
                kind = classify_http_error(resp.status_code)
                last_err = FetchError(kind, f"HTTP {resp.status_code}", resp.status_code)
            if last_err.kind not in self.RETRYABLE or attempt >= self.retries:
                break
            self.sleep(self.backoff * (attempt + 1))
        raise last_err
