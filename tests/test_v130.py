"""v1.3.0 回归测试：目录扁平化（collectors_*/kb_* 平铺）+ 来源并行采集。"""
import json

import pytest

from finmark.collectors_base import BaseCollector, CollectResult
from finmark.collectors_web import WebCollector  # noqa: F401  扁平化导入路径守卫
from finmark.collectors_rss import RssCollector  # noqa: F401
from finmark.collectors_search import SearchCollector  # noqa: F401
from finmark import kb_adapters, kb_render, kb_sync, kb_kb_http  # noqa: F401  扁平化导入路径守卫
from finmark.models import Material  # noqa: F401
from finmark.pipeline import Pipeline
from finmark.sources import Institution, ChannelSource, SourceRegistry
from finmark.storage import Storage
from finmark import __version__


class SlowCollector(BaseCollector):
    """模拟网络延迟的收集器：fetch 休眠 delay 秒后返回素材。"""
    name = "web"

    def __init__(self, delay=0.05):
        self.delay = delay

    def fetch(self, institution, channel_source):
        import time
        time.sleep(self.delay)
        m = self.make_material(institution, channel_source,
                               f"{institution.name} 新发基金素材",
                               f"https://x.com/{institution.name}")
        return CollectResult(materials=[m], errors=[])


def make_registry(names):
    chans = [ChannelSource(channel="official_site")]
    return SourceRegistry([Institution(n, "fund", chans) for n in names])


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path / "out")
    yield s
    s.close()


class TestParallelPipeline:
    def _many_sources(self):
        return [f"机构{i:02d}" for i in range(12)]

    def test_parallel_collect_stats_consistent(self, storage, tmp_path):
        pipe = Pipeline(make_registry(self._many_sources()),
                        {"web": SlowCollector()}, storage, tmp_path / "state.json")
        stats = pipe.run(workers=4)
        assert stats.sources_total == 12
        assert stats.sources_ok == 12
        assert stats.sources_failed == 0
        assert stats.found == 12 and stats.new == 12
        assert storage.count() == 12

    def test_parallel_matches_sequential_result(self, storage, tmp_path):
        """并行与串行的入库结果一致（合并逻辑确定性）。"""
        reg = make_registry(self._many_sources())
        col = SlowCollector()
        pipe_p = Pipeline(reg, {"web": col}, storage, tmp_path / "state_p.json")
        s_p = pipe_p.run(workers=4)

        storage2 = Storage(tmp_path / "out2")
        try:
            pipe_s = Pipeline(reg, {"web": SlowCollector()}, storage2,
                              tmp_path / "state_s.json")
            s_s = pipe_s.run(workers=1)
        finally:
            storage2.close()
        assert (s_p.sources_ok, s_p.new, s_p.dup) == (s_s.sources_ok, s_s.new, s_s.dup)

    def test_parallel_failure_isolation(self, storage, tmp_path):
        class FlakyCollector(SlowCollector):
            def fetch(self, institution, channel_source):
                if institution.name.endswith("5"):
                    raise RuntimeError("网络异常")
                return super().fetch(institution, channel_source)

        names = self._many_sources()
        pipe = Pipeline(make_registry(names), {"web": FlakyCollector(delay=0.01)},
                        storage, tmp_path / "state.json")
        stats = pipe.run(workers=4)
        assert stats.sources_total == 12
        assert stats.sources_failed == 1  # 仅 机构05
        assert stats.sources_ok == 11
        assert storage.count() == 11
        assert any(e["kind"] == "exception" for e in stats.errors)

    def test_limit_sources_respected_in_parallel(self, storage, tmp_path):
        pipe = Pipeline(make_registry(self._many_sources()),
                        {"web": SlowCollector(delay=0.01)}, storage,
                        tmp_path / "state.json")
        stats = pipe.run(limit_sources=3, workers=4)
        assert stats.sources_total == 3
        assert storage.count() == 3

    def test_workers_out_of_range_clamped(self, storage, tmp_path):
        pipe = Pipeline(make_registry(["甲", "乙"]), {"web": SlowCollector(delay=0.01)},
                        storage, tmp_path / "state.json")
        stats = pipe.run(workers=99)   # 超上限 → 钳到 8
        assert stats.sources_ok == 2
        stats2 = pipe.run(workers=0)   # 非法 → 钳到 1（串行）
        assert stats2.sources_ok == 2 and stats2.dup == 2


def test_version_bumped():
    assert __version__ == "1.4.0"
