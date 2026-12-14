"""知识库渲染层测试：素材卡 / 机构档案 / MOC / 关联关系 / bundle。"""
import pytest

from finmark.models import Material
from finmark.storage import Storage
from finmark import kb_render as render


def make(title="标题", url="https://x.com/a", **kw):
    base = dict(title=title, url=url, institution="易方达基金", institution_type="fund",
                channel="official_site", publish_date="2026-08-15")
    base.update(kw)
    return Material(**base)


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path)
    s.add(make("新发基金宣传", "https://x.com/1", material_type="product"))
    s.add(make("投教长图", "https://x.com/2", institution="招银理财",
               institution_type="wmc", material_type="edu", channel="wechat",
               material_form="long_image"))
    yield s
    s.close()


class TestTitles:
    def test_inst_note_title(self):
        assert render.inst_note_title("易方达基金") == "机构-易方达基金"

    def test_card_title(self):
        m = make()
        assert m.title[:40] in render.card_title(m)
        assert m.publish_date in render.card_title(m)
        assert m.fingerprint[:6] in render.card_title(m)

    def test_label_titles(self):
        assert render.type_note_title("edu") == "类型-投教宣传"
        assert render.form_note_title("long_image") == "形式-长图"
        assert render.channel_note_title("wechat") == "渠道-微信公众号"


class TestRenderCards:
    def test_material_card_links(self):
        m = make(material_type="product", material_form="poster", channel="weibo",
                 summary="摘要内容", tags=["理财"])
        md = render.render_material_card(m)
        for link in ["[[机构-易方达基金]]", "[[类型-产品营销]]", "[[形式-海报]]",
                     "[[渠道-微博]]", "[[MOC-总索引]]", "fingerprint:", "https://x.com/a"]:
            assert link in md

    def test_material_card_minimal(self):
        md = render.render_material_card(make(summary="", tags=[]))
        assert "> 摘要内容" not in md
        assert "关键词：" not in md

    def test_institution_note(self, storage):
        ms = [m for m in storage.iter_all() if m.institution == "易方达基金"]
        md = render.render_institution_note("易方达基金", "fund", ms)
        assert "# 机构档案：易方达基金" in md
        assert "素材清单" in md
        for card in ms:
            assert f"[[{render.card_title(card)}]]" in md

    def test_main_moc(self, storage):
        ms = list(storage.iter_all(status="ok"))
        md = render.render_main_moc(
            {"total": len(ms), "institutions": 2, "channels": 2,
             "date_min": "2026-08-15", "date_max": "2026-08-15"},
            {m.institution for m in ms},
            {m.material_type for m in ms}, {m.material_form for m in ms},
            {m.channel for m in ms})
        assert "MOC-总索引" in md
        assert "[[机构-招银理财]]" in md
        assert "[[类型-投教宣传]]" in md

    def test_moc_doc(self):
        md = render._moc_doc("渠道-官网", "共 3 条素材", [("机构-甲", "3 条")])
        assert "[[机构-甲]]（3 条）" in md


class TestRelations:
    def test_build_relations(self, storage):
        rel = render.build_relations(list(storage.iter_all(status="ok")))
        assert set(rel) == {"institution", "material_type", "material_form", "channel"}
        assert rel["institution"]["易方达基金"] and rel["institution"]["招银理财"]
        assert all(isinstance(v, list) for dim in rel.values() for v in dim.values())

    def test_rel_sorted_deterministic(self, storage):
        r1 = render.build_relations(list(storage.iter_all(status="ok")))
        r2 = render.build_relations(list(storage.iter_all(status="ok")))
        assert r1 == r2


class TestBundle:
    def test_build_bundle(self, storage):
        b = render.build_bundle(storage)
        assert b["cards"] and b["institutions"] and b["mocs"]
        assert "relations" in b and "meta" in b
        titles = {d["title"] for d in b["mocs"]}
        assert "MOC-总索引" in titles
        assert "类型-投教宣传" in titles

    def test_empty_storage(self, tmp_path):
        s = Storage(tmp_path)
        try:
            assert render.build_bundle(s) == {}
        finally:
            s.close()

    def test_doc_items_order(self, storage):
        b = render.build_bundle(storage)
        items = render.doc_items(b)
        keys = [k for k, _, _ in items]
        assert keys[0].startswith("inst:") and "moc:main" in keys
        assert any(k.startswith("card:") for k in keys)
