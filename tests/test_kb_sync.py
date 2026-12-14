"""知识库同步引擎测试：目标管理 / 失败隔离 / 一站式 sync / CLI kb 子命令。"""
import json

import pytest

from finmark import registry_admin
from finmark.cli import main
from finmark import kb_sync as kb_sync
from finmark.models import Material
from finmark.storage import Storage

BUNDLE = {
    "meta": {"total": 1},
    "cards": [{"key": "card:a", "title": "素材卡-A", "md": "A",
               "institution": "甲基金", "fp": "abc123"}],
    "institutions": [{"key": "inst:甲基金", "title": "机构-甲基金", "md": "I"}],
    "mocs": [{"key": "moc:main", "title": "MOC-总索引", "md": "M"}],
    "relations": {},
}


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path)
    s.add(Material(title="新发基金", url="https://x.com/1", institution="易方达基金",
                   institution_type="fund", channel="official_site",
                   material_type="product", publish_date="2026-08-15"))
    yield s
    s.close()


class TestTargetCrud:
    def test_add_and_list(self, storage):
        res = kb_sync.add_target(storage, "本地", "markdown", path=str(storage.root / "kb"))
        assert res["success"] and res["total"] == 1
        targets = kb_sync.list_targets(storage)
        assert targets[0]["name"] == "本地" and targets[0]["net"] is False

    def test_add_requires_name(self, storage):
        assert not kb_sync.add_target(storage, "  ", "markdown")["success"]

    def test_add_bad_type(self, storage):
        res = kb_sync.add_target(storage, "x", "evernote", path="/tmp")
        assert not res["success"] and "未知类型" in res["error"]

    def test_local_requires_path(self, storage):
        assert not kb_sync.add_target(storage, "x", "markdown")["success"]

    def test_duplicate_rejected(self, storage):
        kb_sync.add_target(storage, "本地", "markdown", path="/tmp")
        assert not kb_sync.add_target(storage, "本地", "json", path="/tmp")["success"]

    def test_remove_cleans_sync_state(self, storage):
        kb_sync.add_target(storage, "t1", "markdown", path="/tmp")
        st = kb_sync.load_state(storage)
        st["sync_state"]["t1"] = {"notes": {"k": {}}}
        kb_sync.save_state(storage, st)
        res = kb_sync.remove_target(storage, "t1")
        assert res["success"]
        st = kb_sync.load_state(storage)
        assert st["targets"] == [] and "t1" not in st["sync_state"]

    def test_remove_missing(self, storage):
        assert not kb_sync.remove_target(storage, "幽灵")["success"]

    def test_status(self, storage):
        kb_sync.add_target(storage, "t", "markdown", path="/tmp")
        st = kb_sync.status(storage)
        assert st["targets"] and st["last_sync"] == ""


class TestFailureIsolation:
    def test_one_failure_does_not_kill_others(self, tmp_path, monkeypatch):
        from finmark import kb_adapters as adapters
        real_markdown = adapters.sync_markdown

        def boom(target, bundle, sync_maps=None):
            if target["name"] == "坏的":
                raise RuntimeError("网络炸了")
            return real_markdown(target, bundle)

        monkeypatch.setattr(adapters, "sync_target", boom)
        ok_dir = tmp_path / "ok"
        ok, failed, details = kb_sync.run_sync(
            [{"name": "坏的", "type": "markdown", "path": str(tmp_path)},
             {"name": "好的", "type": "markdown", "path": str(ok_dir)}],
            BUNDLE, {})
        assert ok == ["好的"] and failed == ["坏的"]
        assert "❌" in details["坏的"][0]
        assert (ok_dir / "MOC" / "MOC-总索引.md").exists()


class TestSyncOneStop:
    def test_sync_to_markdown(self, storage):
        kb_dir = storage.root / "kbout"
        kb_sync.add_target(storage, "obs", "obsidian", path=str(kb_dir))
        res = kb_sync.sync(storage)
        assert res["success"] and res["ok"] == ["obs"] and not res["failed"]
        assert (kb_dir / "机构" / "机构-易方达基金.md").exists()
        assert (storage.root / "kb_state.json").exists()
        assert kb_sync.load_state(storage)["last_sync"]

    def test_sync_selected_target(self, storage):
        kb_sync.add_target(storage, "a", "markdown", path=str(storage.root / "a"))
        kb_sync.add_target(storage, "b", "markdown", path=str(storage.root / "b"))
        res = kb_sync.sync(storage, target="a")
        assert res["ok"] == ["a"]
        assert (storage.root / "b").exists() is False

    def test_sync_without_targets(self, storage):
        res = kb_sync.sync(storage)
        assert not res["success"] and "目标" in res["error"]

    def test_sync_unknown_target(self, storage):
        kb_sync.add_target(storage, "a", "markdown", path=str(storage.root / "a"))
        res = kb_sync.sync(storage, target="不存在")
        assert not res["success"]

    def test_sync_empty_storage(self, tmp_path):
        s = Storage(tmp_path)
        try:
            kb_sync.add_target(s, "m", "markdown", path=str(tmp_path / "m"))
            res = kb_sync.sync(s)
            assert not res["success"] and "没有可写入" in res["error"]
        finally:
            s.close()

    def test_targets_override(self, storage, tmp_path):
        out = tmp_path / "direct"
        res = kb_sync.sync(storage, targets_override=[
            {"name": "直推", "type": "markdown", "path": str(out)}])
        assert res["success"] and res["ok"] == ["直推"]
        assert (out / "relations.json").exists()

    def test_json_output_serializable(self, storage):
        kb_sync.add_target(storage, "j", "json", path=str(storage.root / "j"))
        res = kb_sync.sync(storage)
        json.dumps(res, ensure_ascii=False)  # CLI 打印不炸


class TestCliKb:
    def test_kb_lifecycle(self, tmp_path, capsys):
        out = tmp_path / "out"
        s = Storage(out)
        s.add(Material(title="新发基金宣传", url="https://x.com/1", institution="易方达基金",
                       institution_type="fund", channel="official_site",
                       material_type="product", publish_date="2026-08-15"))
        s.close()
        kb_dir = tmp_path / "vault"
        assert main(["--out", str(out), "kb", "add-target", "--name", "v",
                     "--type", "obsidian", "--path", str(kb_dir)]) == 0
        assert main(["--out", str(out), "kb", "push"]) == 0
        assert (kb_dir / "MOC" / "MOC-总索引.md").exists()
        capsys.readouterr()
        assert main(["--out", str(out), "kb", "status"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["targets"][0]["name"] == "v"
        assert main(["--out", str(out), "kb", "list-targets"]) == 0
        assert main(["--out", str(out), "kb", "remove-target", "--name", "v"]) == 0

    def test_kb_add_target_bad_option(self, tmp_path):
        Storage(tmp_path / "out").close()
        assert main(["--out", str(tmp_path / "out"), "kb", "add-target",
                     "--name", "x", "--type", "markdown", "--path", "p",
                     "--option", "noequals"]) == 2


class TestCliSources:
    def test_list_and_add_remove(self, tmp_path, capsys, monkeypatch):
        monkeypatch.setattr(registry_admin, "DEFAULT_USER_CONFIG",
                            tmp_path / "user.yaml")
        Storage(tmp_path / "out").close()
        assert main(["sources", "list"]) == 0
        text = capsys.readouterr().out
        assert "易方达基金" in text and "工商银行" in text

        assert main(["sources", "add", "--name", "测试机构", "--type", "bank",
                     "--url", "https://www.example.com/",
                     "--keywords", "理财", "投教"]) == 0
        capsys.readouterr()
        assert main(["sources", "disable", "--name", "测试机构"]) == 0
        capsys.readouterr()
        assert main(["sources", "list"]) == 0
        assert "⛔ 测试机构" in capsys.readouterr().out
        assert main(["sources", "enable", "--name", "测试机构"]) == 0
        capsys.readouterr()
        assert main(["sources", "remove", "--name", "测试机构"]) == 0

    def test_add_requires_name(self, tmp_path, capsys):
        Storage(tmp_path / "out").close()
        assert main(["sources", "add", "--type", "bank",
                     "--url", "https://x.com/"]) == 2
        capsys.readouterr()

    def test_bad_add_returns_1(self, tmp_path):
        Storage(tmp_path / "out").close()
        assert main(["sources", "add", "--name", "X", "--type", "p2p",
                     "--url", "https://x.com/"]) == 1
