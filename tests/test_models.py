from finmark.models import (Material, InstitutionType, MaterialType, MaterialForm,
                            Channel, normalize_url, url_fingerprint, content_fingerprint)


class TestEnums:
    def test_institution_type_labels(self):
        assert InstitutionType.FUND.label == "公募基金"
        assert InstitutionType.WMC.label == "理财子"
        assert InstitutionType.MEDIA.label == "财经媒体"
        assert InstitutionType.REGULATOR.label == "监管/协会投教"
        assert InstitutionType.PLATFORM.label == "平台渠道"
        assert InstitutionType.BROKER_AM.label == "券商资管"

    def test_material_type_labels(self):
        assert MaterialType.PRODUCT.label == "产品营销"
        assert MaterialType.BRAND.label == "品牌营销"
        assert MaterialType.EDU.label == "投教宣传"
        assert MaterialType.ACTIVITY.label == "活动运营"

    def test_material_form_labels(self):
        assert MaterialForm.VIDEO.label == "视频"
        assert MaterialForm.LIVE.label == "直播"
        assert MaterialForm.LONG_IMAGE.label == "长图"
        assert MaterialForm.DOCUMENT.label == "文档"

    def test_channel_labels(self):
        assert Channel.WECHAT.label == "微信公众号"
        assert Channel.TT_FUND.label == "天天基金"
        assert Channel.OFFICIAL_SITE.label == "官网"


class TestNormalizeUrl:
    def test_strips_utm_params(self):
        u = "https://www.x.com/a?utm_source=wx&utm_medium=share&id=3"
        assert normalize_url(u) == "https://www.x.com/a?id=3"

    def test_strips_fragment_and_trailing_slash(self):
        assert normalize_url("https://x.com/a/#sec") == "https://x.com/a"

    def test_lowercase_host_and_default_port(self):
        assert normalize_url("HTTPS://WWW.X.COM:443/a") == "https://www.x.com/a"

    def test_empty_url(self):
        assert normalize_url("") == ""

    def test_query_sorted(self):
        a = normalize_url("https://x.com/a?b=2&a=1")
        b = normalize_url("https://x.com/a?a=1&b=2")
        assert a == b


class TestFingerprints:
    def test_url_fingerprint_stable(self):
        assert url_fingerprint("https://x.com/a") == url_fingerprint("https://x.com/a")

    def test_url_fingerprint_ignores_tracking(self):
        assert url_fingerprint("https://x.com/a?id=1&utm_source=a") == \
               url_fingerprint("https://x.com/a?id=1")

    def test_url_fingerprint_differs(self):
        assert url_fingerprint("https://x.com/a") != url_fingerprint("https://x.com/b")

    def test_content_fingerprint_ignores_whitespace(self):
        assert content_fingerprint("标 题", "摘 要") == content_fingerprint("标题", "摘要")


def make_material(**kw):
    base = dict(title="测试标题", url="https://x.com/a", institution="易方达基金",
                institution_type="fund", channel="official_site")
    base.update(kw)
    return Material(**base)


class TestMaterial:
    def test_defaults(self):
        m = make_material()
        assert m.material_type == "other"
        assert m.material_form == "article"
        assert m.status == "ok"
        assert m.collected_at  # 自动填充

    def test_fingerprint_property(self):
        m = make_material()
        assert m.fingerprint == url_fingerprint(m.url)

    def test_roundtrip(self):
        m = make_material(tags=["投教"], publish_date="2026-08-01", summary="s")
        m2 = Material.from_dict(m.to_dict())
        assert m2.title == m.title
        assert m2.tags == ["投教"]
        assert m2.publish_date == "2026-08-01"
        assert m2.fingerprint == m.fingerprint

    def test_from_dict_ignores_unknown_keys(self):
        d = make_material().to_dict()
        d["fingerprint"] = "x"
        d["unknown_field"] = 1
        m = Material.from_dict(d)
        assert m.title == "测试标题"
