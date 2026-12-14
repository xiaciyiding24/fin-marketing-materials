"""知识库适配器测试：本地 markdown/json/csv 真实落盘；联网型离线模拟（monkeypatch）。"""
import hashlib

import pytest

from finmark import kb_adapters as adapters, kb_kb_http as kb_http, kb_ima_client as ima_client

BUNDLE = {
    "meta": {"total": 1, "generated": "2026-09-01"},
    "cards": [{"key": "card:a", "title": "素材卡-A｜2026-08-15｜abc123",
               "md": "A 卡正文", "institution": "甲基金", "fp": "abc123"}],
    "institutions": [{"key": "inst:甲基金", "title": "机构-甲基金", "md": "机构档案正文"}],
    "mocs": [{"key": "moc:main", "title": "MOC-总索引", "md": "总索引正文"}],
    "relations": {"institution": {"甲基金": ["素材卡-A｜2026-08-15｜abc123"]}},
}


class TestLocalTargets:
    def test_markdown_tree(self, tmp_path):
        files = adapters.sync_markdown({"type": "markdown", "path": str(tmp_path)}, BUNDLE)
        assert files
        assert (tmp_path / "素材卡" / "甲基金" / "素材卡-A｜2026-08-15｜abc123.md").exists()
        assert (tmp_path / "机构" / "机构-甲基金.md").read_text(encoding="utf-8") == "机构档案正文"
        assert (tmp_path / "MOC" / "MOC-总索引.md").exists()
        assert "甲基金" in (tmp_path / "relations.json").read_text(encoding="utf-8")

    def test_markdown_rerun_idempotent(self, tmp_path):
        t = {"type": "obsidian", "path": str(tmp_path)}
        f1 = adapters.sync_target(t, BUNDLE)
        f2 = adapters.sync_target(t, BUNDLE)
        assert f1 == f2  # 整覆写天然幂等

    def test_json_bundle(self, tmp_path):
        import json
        adapters.sync_json({"type": "json", "path": str(tmp_path)}, BUNDLE)
        data = json.loads((tmp_path / "kb_bundle.json").read_text(encoding="utf-8"))
        assert data["cards"][0]["title"].startswith("素材卡-")

    def test_csv_relations(self, tmp_path):
        files = adapters.sync_csv({"type": "csv", "path": str(tmp_path)}, BUNDLE)
        text = files[0] and open(files[0], encoding="utf-8-sig").read()
        assert "institution,card" in text
        assert "甲基金" in text

    def test_unknown_type_raises(self):
        with pytest.raises(RuntimeError, match="未知目标类型"):
            adapters.sync_target({"type": "evernote"}, BUNDLE)

    def test_target_types(self):
        assert "ima" in adapters.TARGET_TYPES and "obsidian" in adapters.TARGET_TYPES
        assert set(adapters.NET_TYPES) <= set(adapters.TARGET_TYPES)


class TestIma:
    class FakeIma:
        def __init__(self, *a, **kw):
            pass

        @staticmethod
        def _h(md):
            return hashlib.md5(md.encode("utf-8")).hexdigest()

        def write_note(self, title, md, prev=None, today=None, folder_id=None):
            h = self._h(md)
            if prev and prev.get("note_id") and prev.get("hash") == h:
                return "unchanged", prev["note_id"], h
            if prev and prev.get("note_id"):
                return "updated", prev["note_id"], h
            return "created", f"note-{title}", h

        def add_note_to_kb(self, note_id, title, kb_id):
            raise ima_client.ImaError(-1, "该知识库不可添加")

    def test_created_then_unchanged(self, monkeypatch):
        monkeypatch.setattr(ima_client, "ImaClient", self.FakeIma)
        t = {"name": "ima1", "type": "ima", "options": {}}
        maps = {}
        out1 = adapters.sync_ima(t, BUNDLE, maps)
        assert all(o.startswith("created") for o in out1)
        out2 = adapters.sync_ima(t, BUNDLE, maps)
        assert all(o.startswith("unchanged") for o in out2)

    def test_kb_attach_failure_isolated(self, monkeypatch):
        monkeypatch.setattr(ima_client, "ImaClient", self.FakeIma)
        out = adapters.sync_ima({"name": "i", "type": "ima",
                                 "options": {"kb_id": "kb1"}}, BUNDLE, {})
        assert any("挂到知识库失败" in o for o in out)  # 失败只提示不中断

    def test_max_docs_limit(self, monkeypatch):
        monkeypatch.setattr(ima_client, "ImaClient", self.FakeIma)
        items = {**BUNDLE, "cards": [dict(BUNDLE["cards"][0], key=f"card:{i}",
                                          fp=f"fp{i}") for i in range(5)]}
        out = adapters.sync_ima({"name": "i", "type": "ima",
                                 "options": {"max_docs": 3}}, items, {})
        assert any("max_docs" in o for o in out)
        assert sum(o.startswith("created") for o in out) == 3


class TestDify:
    DOC_IDS = {}

    @staticmethod
    def _fake_post(url, body=None, headers=None, timeout=30):
        TestDify.DOC_IDS[url] = body
        if "create-by-text" in url:
            return 201, {"document": {"id": f"d{len(TestDify.DOC_IDS)}"}}
        if "update-by-text" in url:
            return 200, {"document": {"id": "existing-doc"}}
        return 200, {}

    @pytest.fixture
    def env(self, monkeypatch):
        monkeypatch.setenv("DIFY_API_KEY", "app-test")
        monkeypatch.setattr(kb_http, "post_json", self._fake_post)
        return {"name": "d1", "type": "dify", "options": {"dataset_id": "ds1"}}

    def test_missing_key_raises(self, monkeypatch):
        monkeypatch.delenv("DIFY_API_KEY", raising=False)
        with pytest.raises(RuntimeError, match="DIFY_API_KEY"):
            adapters.sync_dify({"type": "dify", "options": {}}, BUNDLE, {})

    def test_created_updated_unchanged(self, env):
        maps = {}
        out1 = adapters.sync_dify(env, BUNDLE, maps)
        assert all(o.startswith("created") for o in out1)
        out2 = adapters.sync_dify(env, BUNDLE, maps)
        assert all(o.startswith("unchanged") for o in out2)
        changed = {**BUNDLE, "institutions": [dict(BUNDLE["institutions"][0], md="新档案")]}
        out3 = adapters.sync_dify(env, changed, maps)
        assert any(o.startswith("updated") for o in out3)

    def test_dataset_name_lookup(self, env, monkeypatch):
        monkeypatch.setattr(kb_http, "get_json",
                            lambda *a, **kw: (200, {"data": [{"name": "我的库", "id": "ds-9"}]}))
        t = {"name": "d2", "type": "dify", "options": {"dataset": "我的库"}}
        out = adapters.sync_dify(t, BUNDLE, {})
        assert any(o.startswith("created") for o in out)
        assert any("datasets/ds-9/document/create-by-text" in u for u in TestDify.DOC_IDS)


class TestNetGuards:
    def test_notion_needs_token_and_db(self, monkeypatch):
        monkeypatch.delenv("NOTION_TOKEN", raising=False)
        with pytest.raises(RuntimeError, match="NOTION_TOKEN"):
            adapters.sync_notion({"type": "notion", "options": {}}, BUNDLE, {})

    def test_yuque_needs_token_and_repo(self, monkeypatch):
        monkeypatch.delenv("YUQUE_TOKEN", raising=False)
        with pytest.raises(RuntimeError, match="YUQUE_TOKEN"):
            adapters.sync_yuque({"type": "yuque", "options": {}}, BUNDLE, {})

    def test_siyuan_needs_notebook(self, monkeypatch):
        monkeypatch.delenv("SIYUAN_ENDPOINT", raising=False)
        with pytest.raises(RuntimeError, match="notebook"):
            adapters.sync_siyuan({"type": "siyuan", "options": {}}, BUNDLE, {})

    def test_flomo_needs_webhook(self, monkeypatch):
        monkeypatch.delenv("FLOMO_WEBHOOK", raising=False)
        with pytest.raises(RuntimeError, match="FLOMO_WEBHOOK"):
            adapters.sync_flomo({"type": "flomo", "options": {}}, BUNDLE, {})


class TestFlomo:
    def test_pushes_main_moc_only(self, monkeypatch):
        calls = []

        def fake_post(url, body=None, headers=None, timeout=15):
            calls.append(body)
            return 200, {"code": 0}

        monkeypatch.setattr(kb_http, "post_json", fake_post)
        maps = {}
        out1 = adapters.sync_flomo({"name": "f", "type": "flomo",
                                    "options": {"webhook": "https://flomo.app/x"}}, BUNDLE, maps)
        assert any(o.startswith("sent") for o in out1)
        assert len(calls) == 1 and "总索引" in calls[0]["content"]
        out2 = adapters.sync_flomo({"name": "f", "type": "flomo",
                                    "options": {"webhook": "https://flomo.app/x"}}, BUNDLE, maps)
        assert any(o.startswith("unchanged") for o in out2)
        assert len(calls) == 1

    def test_flomo_error_raises(self, monkeypatch):
        monkeypatch.setattr(kb_http, "post_json",
                            lambda *a, **kw: (200, {"code": -1, "message": "bad"}))
        with pytest.raises(RuntimeError, match="flomo"):
            adapters.sync_flomo({"name": "f", "type": "flomo",
                                 "options": {"webhook": "https://x"}}, BUNDLE, {})
