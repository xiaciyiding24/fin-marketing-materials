import pytest

from finmark.sources import SourceRegistry, ChannelSource, Institution, DEFAULT_CONFIG


@pytest.fixture(scope="module")
def registry():
    return SourceRegistry.load(DEFAULT_CONFIG)


class TestRegistryLoad:
    def test_total_institutions(self, registry):
        assert registry.count() == 95

    def test_type_counts(self, registry):
        assert registry.count("fund") == 20
        assert registry.count("wmc") == 15
        assert registry.count("bank") == 15
        assert registry.count("insurance") == 10
        assert registry.count("edu_platform") == 10
        assert registry.count("broker_am") == 5
        assert registry.count("media") == 10
        assert registry.count("regulator") == 6
        assert registry.count("platform") == 4

    def test_names_unique(self, registry):
        names = registry.names()
        assert len(names) == len(set(names))

    def test_all_have_enabled_channel(self, registry):
        for inst in registry.institutions():
            assert inst.enabled_channels(), f"{inst.name} 没有启用的渠道"

    def test_filter_by_type(self, registry):
        funds = registry.institutions(types=["fund"])
        assert len(funds) == 20
        assert all(i.type == "fund" for i in funds)

    def test_filter_by_names(self, registry):
        sel = registry.institutions(names=["易方达基金", "招银理财"])
        assert {i.name for i in sel} == {"易方达基金", "招银理财"}

    def test_by_type_grouping(self, registry):
        d = registry.by_type()
        assert set(d) == {"fund", "wmc", "bank", "insurance", "broker_am",
                          "media", "regulator", "platform", "edu_platform"}

    def test_key_institutions_present(self, registry):
        names = registry.names()
        for n in ["易方达基金", "工银瑞信基金", "招银理财", "工银理财",
                  "工商银行", "中国人寿", "蚂蚁投教基地", "东方证券资管",
                  "中国基金报", "中国证券投资基金业协会", "天天基金"]:
            assert n in names

    def test_enabled_source_count(self, registry):
        assert registry.enabled_source_count() >= 95


class TestValidation:
    def test_duplicate_name_rejected(self, tmp_path):
        cfg = tmp_path / "s.yaml"
        cfg.write_text(
            "institutions:\n"
            "  - {name: A, type: fund, channels: []}\n"
            "  - {name: A, type: wmc, channels: []}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="重复"):
            SourceRegistry.load(cfg)

    def test_bad_type_rejected(self, tmp_path):
        cfg = tmp_path / "s.yaml"
        cfg.write_text(
            "institutions:\n  - {name: A, type: p2p, channels: []}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="机构类型"):
            SourceRegistry.load(cfg)

    def test_bad_channel_rejected(self, tmp_path):
        cfg = tmp_path / "s.yaml"
        cfg.write_text(
            "institutions:\n  - name: A\n    type: fund\n"
            "    channels:\n      - {channel: tiktok, collector: web}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="渠道"):
            SourceRegistry.load(cfg)

    def test_bad_collector_rejected(self, tmp_path):
        cfg = tmp_path / "s.yaml"
        cfg.write_text(
            "institutions:\n  - name: A\n    type: fund\n"
            "    channels:\n      - {channel: official_site, collector: spider}\n",
            encoding="utf-8")
        with pytest.raises(ValueError, match="收集器"):
            SourceRegistry.load(cfg)

    def test_missing_file(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            SourceRegistry.load(tmp_path / "nope.yaml")

    def test_empty_config_ok(self, tmp_path):
        cfg = tmp_path / "s.yaml"
        cfg.write_text("institutions: []\n", encoding="utf-8")
        assert SourceRegistry.load(cfg).count() == 0


class TestChannelSource:
    def test_defaults(self):
        c = ChannelSource(channel="official_site")
        assert c.collector == "web"
        assert c.enabled is True
        assert c.start_urls == []
