"""零依赖 HTTP JSON 工具（ima/dify/notion/语雀/思源/flomo 适配器共用）。

只用标准库 http.client，不用 urllib.request——后者会把自定义请求头键名
capitalize（ima-openapi-clientid → Ima-openapi-clientid），ima 服务端按
原样小写校验头键名。测试通过 monkeypatch post_json/put_json/get_json 离线模拟。
"""
from __future__ import annotations

import http.client
import json
from urllib.parse import urlsplit

DEFAULT_TIMEOUT = 30


class HttpError(Exception):
    def __init__(self, status, text):
        self.status = status
        super().__init__(f"HTTP {status}: {str(text)[:300]}")


def split_url(url):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"仅支持 http/https 绝对 URL：{url}")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    return parts.scheme, parts.hostname, port, path


def _request(method, url, body_bytes, headers, timeout):
    scheme, host, port, path = split_url(url)
    cls = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    conn = cls(host, port, timeout=timeout)
    try:
        conn.request(method, path, body=body_bytes, headers=headers)
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


def _decode(data):
    text = data.decode("utf-8", "replace")
    try:
        return json.loads(text)
    except ValueError:
        return text


def post_json(url, body=None, headers=None, timeout=DEFAULT_TIMEOUT):
    payload = body if isinstance(body, (bytes, bytearray)) else \
        json.dumps(body or {}, ensure_ascii=False).encode("utf-8")
    hdrs = {"Content-Type": "application/json; charset=utf-8"}
    hdrs.update(headers or {})
    status, data = _request("POST", url, bytes(payload), hdrs, timeout)
    if status >= 400:
        raise HttpError(status, data.decode("utf-8", "replace"))
    return status, _decode(data)


def put_json(url, body=None, headers=None, timeout=DEFAULT_TIMEOUT):
    payload = body if isinstance(body, (bytes, bytearray)) else \
        json.dumps(body or {}, ensure_ascii=False).encode("utf-8")
    hdrs = {"Content-Type": "application/json; charset=utf-8"}
    hdrs.update(headers or {})
    status, data = _request("PUT", url, bytes(payload), hdrs, timeout)
    if status >= 400:
        raise HttpError(status, data.decode("utf-8", "replace"))
    return status, _decode(data)


def get_json(url, headers=None, timeout=DEFAULT_TIMEOUT):
    status, data = _request("GET", url, None, dict(headers or {}), timeout)
    if status >= 400:
        raise HttpError(status, data.decode("utf-8", "replace"))
    return status, _decode(data)
