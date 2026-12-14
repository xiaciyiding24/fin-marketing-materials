"""机构名单维护（registry_admin）+ 用户名单合并（load_merged）测试。"""
import pytest

from finmark import registry_admin
from finmark.sources import SourceRegistry, DEFAULT_CONFIG


class TestAddInstitution:
    def test_add_ok(self, tmp_path):
        p = tmp_path / "user.yaml"
        res = registry_admin.add_institution(
            "测试银行", "bank", "https://www.example.com/licai/", keywords=["理财"],
            path=p)
        assert res["success"] and res["action"] == "added"
        data = registry_admin.load_user(p)
        assert data["institutions"][0]["name"] == "测试银行"
        assert data["institutions"][0]["channels"][0]["start_urls"]

    def test_same_name_replaced(self, tmp_path):
        p = tmp_path / "user.yaml"
        registry_admin.add_institution("测试银行", "bank",
                                       "https://a.example.com/", path=p)
        res = registry_admin.add_institution("测试银行", "insurance",
                                             "https://b.example.com/", path=p)
        assert res["success"] and res["action"] == "replaced"
        data = registry_admin.load_user(p)
        assert len(data["institutions"]) == 1
        assert data["institutions"][0]["type"] == "insurance"

    def test_add_reactivates_disabled(self, tmp_path):
        p = tmp_path / "user.yaml"
        registry_admin.add_institution("测试银行", "bank", "https://a.example.com/", path=p)
        registry_admin.set_enabled("测试银行", False, path=p)
        assert registry_admin.load_user(p)["disable"] == ["测试银行"]
        registry_admin.add_institution("测试银行", "bank", "https://b.example.com/", path=p)
        assert registry_admin.load_user(p)["disable"] == []

    def test_bad_type_rejected(self, tmp_path):
        res = registry_admin.add_institution("X", "p2p", "https://x.com/", path=tmp_path / "u.yaml")
        assert not res["success"] and "机构类型" in res["error"]

    def test_web_without_url_rejected(self, tmp_path):
        res = registry_admin.add_institution("X", "bank", "", path=tmp_path / "u.yaml")
        assert not res["success"]


class TestRemoveAndToggle:
    def test_remove_user_entry(self, tmp_path):
        p = tmp_path / "user.yaml"
        registry_admin.add_institution("我的基金", "fund", "https://x.com/", path=p)
        res = registry_admin.remove_institution("我的基金", path=p)
        assert res["action"] == "removed_user_entry"
        assert registry_admin.load_user(p)["institutions"] == []

    def test_remove_builtin_disabled(self, tmp_path):
        p = tmp_path / "user.yaml"
        res = registry_admin.remove_institution("易方达基金", path=p)
        assert res["action"] == "disabled_builtin"
        assert "易方达基金" in registry_admin.load_user(p)["disable"]

    def test_enable_disable_builtin(self, tmp_path):
        p = tmp_path / "user.yaml"
        registry_admin.set_enabled("易方达基金", False, path=p)
        assert "易方达基金" in registry_admin.load_user(p)["disable"]
        registry_admin.set_enabled("易方达基金", True, path=p)
        assert "易方达基金" not in registry_admin.load_user(p)["disable"]


class TestListStatusAndMerge:
    @pytest.fixture
    def user_path(self, tmp_path):
        p = tmp_path / "user.yaml"
        registry_admin.add_institution("测试银行", "bank", "https://x.com/", path=p)
        registry_admin.set_enabled("易方达基金", False, path=p)
        return p

    def test_list_status_origins(self, user_path):
        rows = {r[0]: r for r in registry_admin.list_status(user_path=user_path)}
        assert rows["易方达基金"][3] is False           # 内置被停用
        assert rows["测试银行"][2] == "user" and rows["测试银行"][3] is True
        assert rows["招银理财"][2] == "builtin"

    def test_merged_count(self, user_path):
        base = SourceRegistry.load(DEFAULT_CONFIG)
        merged = SourceRegistry.load_merged(DEFAULT_CONFIG, user_path)
        assert merged.count() == base.count() + 1 - 1  # +用户机构 -停用内置

    def test_merged_excludes_disabled(self, user_path):
        merged = SourceRegistry.load_merged(DEFAULT_CONFIG, user_path)
        assert "易方达基金" not in merged.names()
        assert "测试银行" in merged.names()

    def test_merged_same_name_override(self, tmp_path):
        p = tmp_path / "user.yaml"
        registry_admin.add_institution("易方达基金", "bank", "https://new.example.com/",
                                       path=p)
        merged = SourceRegistry.load_merged(DEFAULT_CONFIG, p)
        inst = next(i for i in merged.institutions() if i.name == "易方达基金")
        assert inst.type == "bank"  # 用户同名条目覆盖内置

    def test_merged_skip_user_file(self, tmp_path):
        base = SourceRegistry.load(DEFAULT_CONFIG)
        merged = SourceRegistry.load_merged(DEFAULT_CONFIG, "__skip__")
        assert merged.count() == base.count()
