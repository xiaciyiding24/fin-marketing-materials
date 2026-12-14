"""v1.4.0 回归测试：全局参数后置、并发配速线程安全、一键流程分析落盘。"""
import json
import threading

import finmark
from finmark.cli import build_parser, main
from finmark.http import HttpClient
from finmark import http as http_mod
from finmark.models import Material
from finmark.storage import Storage


class _Resp:
    status_code = 200
    text = "ok"
    content = b"ok"
    encoding = "utf-8"
    apparent_encoding = "utf-8"


class _ThreadSafeSession:
    def __init__(self, n):
        self._responses = [_Resp() for _ in range(n)]
        self._lock = threading.Lock()

    def get(self, url, **kw):
        with self._lock:
            return self._responses.pop()


class TestGlobalArgsAfterSubcommand:
    def test_parser_accepts_out_after_subcommand(self):
        args = build_parser().parse_args(
            ["all", "--out", "custom_out", "--config", "custom.yaml"])
        assert args.out == "custom_out"
        assert args.config == "custom.yaml"

    def test_report_with_out_after_subcommand(self, tmp_path):
        out = tmp_path / "out"
        s = Storage(out)
        s.add(Material(title="新发基金", url="https://x.com/1", institution="甲",
                       institution_type="fund", channel="official_site"))
        s.close()
        assert main(["report", "--out", str(out)]) == 0
        assert (out / "金融营销素材分析报告.docx").exists()


class TestConcurrentPacing:
    def test_same_host_pacing_is_thread_safe(self, monkeypatch):
        sleeps = []
        monkeypatch.setattr(http_mod.time, "monotonic", lambda: 1000.0)
        client = HttpClient(session=_ThreadSafeSession(8),
                            sleeper=lambda t: sleeps.append(t), min_interval=5.0)
        barrier = threading.Barrier(8)

        def work():
            barrier.wait()
            client.get("https://x.com/a")

        threads = [threading.Thread(target=work) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # 8 次同域请求：第一次不等待，其余 7 次各等待 5s（按域串行）
        assert len(sleeps) == 7
        assert all(abs(t - 5.0) < 1e-6 for t in sleeps)


class TestAllWritesAnalysis:
    def test_all_persists_analysis_json(self, tmp_path):
        out = tmp_path / "out"
        s = Storage(out)
        s.add(Material(title="投教课堂", url="https://x.com/edu", institution="甲",
                       institution_type="fund", channel="official_site",
                       publish_date="2026-09-01"))
        s.close()
        # limit-sources=0 禁用网络采集，仅验证后处理链路
        assert main(["all", "--out", str(out), "--limit-sources", "0"]) == 0
        data = json.loads((out / "analysis.json").read_text(encoding="utf-8"))
        assert "overview" in data and data["overview"]["total"] == 1
        assert (out / "金融营销素材分析报告.docx").exists()
        assert (out / "金融营销素材交付包.zip").exists()


def test_version_bumped():
    assert finmark.__version__ == "1.4.0"
