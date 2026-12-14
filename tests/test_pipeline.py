import json

import pytest

from finmark.collectors_base import BaseCollector, CollectResult, SourceError
from finmark.models import Material
from finmark.pipeline import Pipeline
from finmark.sources import Institution, ChannelSource, SourceRegistry
from finmark.storage import Storage


class FakeCollector(BaseCollector):
    name = "web"

    def __init__(self, materials=None, errors=None, boom=False):
        self.materials = materials or []
        self.errors = errors or []
        self.boom = boom
        self.calls = 0

    def fetch(self, institution, channel_source):
        self.calls += 1
        if self.boom:
            raise RuntimeError("炸了")
        ms = []
        for title, url in self.materials:
            ms.append(self.make_material(institution, channel_source, title, url))
        return CollectResult(materials=ms,
                             errors=[SourceError(institution.name, channel_source.channel,
                                                 k, m) for k, m in self.errors])


def make_registry(channels=None):
    ch = channels if channels is not None else [ChannelSource(channel="official_site")]
    return SourceRegistry([Institution("测试基金", "fund", ch)])


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path / "out")
    yield s
    s.close()


class TestPipelineRun:
    def test_basic_collect_classify_store(self, storage, tmp_path):
        col = FakeCollector([("新发债券基金 006646 认购中", "https://x.com/1"),
                             ("基金小课堂开讲", "https://x.com/2")])
        pipe = Pipeline(make_registry(), {"web": col}, storage,
                        tmp_path / "state.json")
        stats = pipe.run()
        assert stats.sources_total == 1
        assert stats.sources_ok == 1
        assert stats.found == 2 and stats.new == 2 and stats.dup == 0
        ms = storage.query(limit=10)
        by_title = {m.title: m for m in ms}
        assert by_title["新发债券基金 006646 认购中"].material_type == "product"
        assert by_title["基金小课堂开讲"].material_type == "edu"
        # 元数据归档落盘
        assert all(m.local_path for m in ms)

    def test_dedup_on_second_run(self, storage, tmp_path):
        col = FakeCollector([("标题甲新闻", "https://x.com/1")])
        pipe = Pipeline(make_registry(), {"web": col}, storage, tmp_path / "state.json")
        pipe.run()
        stats2 = pipe.run()
        assert stats2.new == 0 and stats2.dup == 1
        assert storage.count() == 1

    def test_failure_isolation(self, storage, tmp_path):
        ok = FakeCollector([("标题甲新闻", "https://x.com/1")])
        boom = FakeCollector(boom=True)
        chans = [ChannelSource(channel="official_site", collector="web"),
                 ChannelSource(channel="wechat", collector="search")]
        pipe = Pipeline(make_registry(chans), {"web": ok, "search": boom}, storage,
                        tmp_path / "state.json")
        stats = pipe.run()
        assert stats.sources_total == 2
        assert stats.sources_failed == 1
        assert stats.sources_ok == 1
        assert stats.new == 1

    def test_collector_reported_errors(self, storage, tmp_path):
        col = FakeCollector([], errors=[("blocked", "403")])
        pipe = Pipeline(make_registry(), {"web": col}, storage, tmp_path / "state.json")
        stats = pipe.run()
        assert stats.sources_failed == 1
        assert stats.errors[0]["kind"] == "blocked"
        state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
        assert state["per_source"]["测试基金|official_site"]["fail_count"] == 1

    def test_state_records_success(self, storage, tmp_path):
        col = FakeCollector([("标题甲新闻", "https://x.com/1")])
        pipe = Pipeline(make_registry(), {"web": col}, storage, tmp_path / "state.json")
        pipe.run()
        state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
        rec = state["per_source"]["测试基金|official_site"]
        assert rec["fail_count"] == 0 and "last_success" in rec
        assert state["last_run"]["new"] == 1

    def test_unknown_collector_counted(self, storage, tmp_path):
        ch = ChannelSource(channel="official_site", collector="ghost")
        reg = SourceRegistry([Institution("A", "fund", [ch])])
        pipe = Pipeline(reg, {}, storage, tmp_path / "state.json")
        stats = pipe.run()
        assert stats.sources_failed == 1
        assert stats.errors[0]["kind"] == "no_collector"

    def test_limit_sources(self, storage, tmp_path):
        col = FakeCollector([("标题甲新闻", "https://x.com/1")])
        reg = SourceRegistry([Institution("甲", "fund", [ChannelSource(channel="official_site")]),
                              Institution("乙", "fund", [ChannelSource(channel="official_site")])])
        pipe = Pipeline(reg, {"web": col}, storage, tmp_path / "state.json")
        stats = pipe.run(limit_sources=1)
        assert stats.sources_total == 1

    def test_skip_classify(self, storage, tmp_path):
        col = FakeCollector([("新发基金", "https://x.com/1")])
        pipe = Pipeline(make_registry(), {"web": col}, storage, tmp_path / "state.json")
        pipe.run(classify=False)
        m = storage.query()[0]
        assert m.material_type == "other"  # 未分类保持默认

    def test_save_meta_disabled(self, storage, tmp_path):
        col = FakeCollector([("标题甲新闻", "https://x.com/1")])
        pipe = Pipeline(make_registry(), {"web": col}, storage, tmp_path / "state.json")
        pipe.run(save_meta=False)
        assert storage.query()[0].local_path == ""
