from datetime import date, timedelta

import pytest

from finmark import analyze
from finmark.models import Material
from finmark.storage import Storage


def make(title, url, **kw):
    base = dict(title=title, url=url, institution="甲基金", institution_type="fund",
                channel="official_site", material_type="product",
                material_form="article", publish_date="2026-08-10")
    base.update(kw)
    return Material(**base)


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path)
    s.add(make("A1", "https://x.com/1"))
    s.add(make("A2", "https://x.com/2", publish_date="2026-08-10"))
    s.add(make("B1", "https://x.com/3", institution="乙理财", institution_type="wmc",
               material_type="edu", material_form="video", channel="wechat",
               publish_date="2026-08-21"))
    s.add(make("C1", "https://x.com/4", institution="某媒体", institution_type="media",
               material_type="brand", publish_date="2026-07-01"))
    s.add(make("E1", "https://x.com/5", status="error"))
    yield s
    s.close()


class TestOverview:
    def test_counts(self, storage):
        ov = analyze.overview(storage)
        assert ov["total"] == 4          # error 不计入
        assert ov["institutions"] == 3
        assert ov["institution_types"] == 3
        assert ov["channels"] == 2
        assert ov["date_min"] == "2026-07-01"
        assert ov["date_max"] == "2026-08-21"
        assert ov["errors"] == 1

    def test_empty(self, tmp_path):
        s = Storage(tmp_path / "empty")
        ov = analyze.overview(s)
        assert ov["total"] == 0 and ov["date_min"] == ""
        s.close()


class TestDistributions:
    def _items(self, storage):
        return list(storage.iter_all(status="ok"))

    def test_by_institution_type(self, storage):
        d = dict(analyze.by_institution_type(self._items(storage)))
        assert d["公募基金"] == 2
        assert d["理财子"] == 1

    def test_by_material_type(self, storage):
        d = dict(analyze.by_material_type(self._items(storage)))
        assert d["产品营销"] == 2 and d["投教宣传"] == 1 and d["品牌营销"] == 1

    def test_by_form(self, storage):
        d = dict(analyze.by_form(self._items(storage)))
        assert d["图文"] == 3 and d["视频"] == 1

    def test_by_channel(self, storage):
        d = dict(analyze.by_channel(self._items(storage)))
        assert d["官网"] == 3 and d["微信公众号"] == 1

    def test_top_institutions(self, storage):
        tops = analyze.top_institutions(self._items(storage))
        assert tops[0] == ("甲基金", 2)

    def test_daily_monthly(self, storage):
        items = self._items(storage)
        daily = analyze.daily_series(items)
        assert ("2026-08-10", 2) in daily
        monthly = analyze.monthly_series(items)
        assert ("2026-08", 3) in monthly and ("2026-07", 1) in monthly

    def test_type_share_sums_100(self, storage):
        shares = analyze.type_share(self._items(storage))
        assert abs(sum(p for _, _, p in shares) - 100) < 1.5


class TestGrowth:
    def test_growth_windows(self):
        today = date(2026, 9, 1)
        items = [
            make("近", "https://x.com/a", publish_date=(today - timedelta(days=5)).isoformat()),
            make("前", "https://x.com/b", publish_date=(today - timedelta(days=40)).isoformat()),
            make("老", "https://x.com/c", publish_date=(today - timedelta(days=90)).isoformat()),
        ]
        g = analyze.growth_30d(items, today=today)
        assert g["current_30d"] == 1
        assert g["previous_30d"] == 1
        assert g["growth_pct"] == 0.0

    def test_growth_none_when_no_prev(self):
        today = date(2026, 9, 1)
        items = [make("近", "https://x.com/a",
                      publish_date=(today - timedelta(days=3)).isoformat())]
        g = analyze.growth_30d(items, today=today)
        assert g["growth_pct"] is None


class TestInsights:
    def test_generates_sentences(self, storage):
        ins = analyze.insights(storage)
        assert len(ins) >= 3
        assert any("共采集素材 4 条" in s for s in ins)
        assert any("产品营销" in s for s in ins)

    def test_empty_storage(self, tmp_path):
        s = Storage(tmp_path / "e")
        ins = analyze.insights(s)
        assert ins == ["本次采集未获得有效素材，请检查来源可用性与网络环境。"]
        s.close()

    def test_full_analysis_keys(self, storage):
        a = analyze.full_analysis(storage)
        for key in ["overview", "by_institution_type", "by_material_type", "by_form",
                    "by_channel", "top_institutions", "daily", "monthly",
                    "growth_30d", "type_share", "insights"]:
            assert key in a
