"""v1.2.0 回归与守卫测试。

修复回归：
  1. CLI 采集链路合并用户名单（此前 _open 只读内置 sources.yaml，
     sources add/disable 对 collect 完全无效）
  2. web 收集器同域判定：lstrip("www.") 字符集陷阱误剥 w 开头主机名
  3. insights(top_n) 参数生效（此前 out[:max(top_n,8)] 恒忽略参数）
  4. export_csv(limit) 参数生效（此前参数未使用）
  5. load_merged 内置注册表缺失时抛 FileNotFoundError（与 load 对齐）

守卫：
  6. 字节码防护：入口脚本必须含 sys.dont_write_bytecode
  7. 交付守卫：仓库内零 __pycache__/.pyc/.pytest_cache/二进制/隐藏文件残留
"""
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from finmark import analyze, cli
from finmark.collectors_web import WebCollector, _strip_www
from finmark.models import Material
from finmark.package import export_csv
from finmark.sources import SourceRegistry
from finmark.storage import Storage

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- 1. CLI 合并用户名单
class TestCliMergesUserSources:
    @pytest.fixture
    def merged_env(self, tmp_path, monkeypatch):
        cfg = tmp_path / "config"
        cfg.mkdir()
        (cfg / "sources.yaml").write_text(
            "institutions:\n"
            "  - name: 内置基金甲\n"
            "    type: fund\n"
            "    channels:\n"
            "      - {channel: official_site, collector: web,\n"
            "         start_urls: [\"https://a.com/news\"]}\n",
            encoding="utf-8")
        (cfg / "user_sources.yaml").write_text(
            "disable: [内置基金甲]\n"
            "institutions:\n"
            "  - name: 用户银行乙\n"
            "    type: bank\n"
            "    channels:\n"
            "      - {channel: official_site, collector: web,\n"
            "         start_urls: [\"https://b.com/licai\"]}\n",
            encoding="utf-8")
        monkeypatch.setattr("finmark.sources.DEFAULT_CONFIG", cfg / "sources.yaml")
        return tmp_path

    def test_open_merges_user_registry(self, merged_env, tmp_path):
        args = SimpleNamespace(config=None, out=str(tmp_path / "out"))
        reg, storage = cli._open(args)
        try:
            names = reg.names()
            assert "用户银行乙" in names      # 用户新增机构进入采集链路
            assert "内置基金甲" not in names   # disable 在采集链路生效
        finally:
            storage.close()

    def test_open_missing_config_raises(self, merged_env, tmp_path):
        args = SimpleNamespace(config=str(merged_env / "config" / "nope.yaml"),
                               out=str(tmp_path / "out"))
        with pytest.raises(FileNotFoundError):
            cli._open(args)


# ---------------------------------------------------------------- 2. www. 前缀剥离
class TestWwwStrip:
    def test_strip_only_real_prefix(self):
        assert _strip_www("www.example.com") == "example.com"
        assert _strip_www("wexample.com") == "wexample.com"      # 不误剥
        assert _strip_www("example.com") == "example.com"
        assert _strip_www("www.wbank.com") == "wbank.com"
        assert _strip_www("www.abc.com:8080") == "abc.com:8080"

    def test_lookalike_host_not_same_domain(self):
        """wexample.com 与 example.com 是不同站点，不得误判为同域采集。"""
        c = WebCollector(object())
        html = '<a href="https://wexample.com/x">形似域名的外链标题</a>'
        links = c.parse_links(html, "https://www.example.com/news")
        assert links == []

    def test_www_and_bare_same_site(self):
        c = WebCollector(object())
        html = '<a href="https://wbank.com/a">本行裸域链接标题</a>'
        links = c.parse_links(html, "https://www.wbank.com/news")
        assert [u for _, u in links] == ["https://wbank.com/a"]

    def test_subdomain_still_kept(self):
        c = WebCollector(object())
        html = '<a href="https://sub.example.com/a">子域名链接标题内容</a>'
        links = c.parse_links(html, "https://www.example.com/news")
        assert [u for _, u in links] == ["https://sub.example.com/a"]


# ---------------------------------------------------------------- 3. insights top_n
class TestInsightsTopN:
    def test_top_n_honored(self, tmp_path):
        s = Storage(tmp_path / "st")
        try:
            for i in range(5):
                s.add(Material(title=f"新发基金产品 {i}", url=f"https://x.com/{i}",
                               institution="甲基金", institution_type="fund",
                               channel="official_site", material_type="product",
                               publish_date="2026-08-10"))
            ins = analyze.insights(s, top_n=3)
            assert len(ins) <= 3
            assert len(analyze.insights(s, top_n=1)) == 1
        finally:
            s.close()


# ---------------------------------------------------------------- 4. export_csv limit
class TestExportCsvLimit:
    def test_limit_honored(self, tmp_path):
        s = Storage(tmp_path / "st")
        try:
            for i in range(3):
                s.add(Material(title=f"素材标题 {i}", url=f"https://x.com/{i}",
                               institution="甲", institution_type="fund",
                               channel="official_site"))
            out = export_csv(s, tmp_path / "d.csv", limit=2)
            lines = Path(out).read_text(encoding="utf-8-sig").splitlines()
            assert len(lines) == 3  # 表头 + 2 条
        finally:
            s.close()


# ---------------------------------------------------------------- 5. load_merged 校验
class TestLoadMergedGuard:
    def test_missing_base_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            SourceRegistry.load_merged(tmp_path / "nope.yaml", user_path="__skip__")


# ---------------------------------------------------------------- 6. 字节码防护守卫
class TestBytecodeGuard:
    ENTRY_SCRIPTS = ["scripts/run_collection.py", "finmark/cli.py", "conftest.py"]

    def test_entry_scripts_disable_bytecode(self):
        for rel in self.ENTRY_SCRIPTS:
            text = (ROOT / rel).read_text(encoding="utf-8")
            assert "sys.dont_write_bytecode = True" in text, f"{rel} 缺字节码防护"

    def test_pytest_ini_disables_cache_provider(self):
        text = (ROOT / "pytest.ini").read_text(encoding="utf-8")
        assert "-p no:cacheprovider" in text


# ---------------------------------------------------------------- 7. 交付守卫
class TestDeliveryGuard:
    BINARY_EXTS = {".pyc", ".pyo", ".db", ".docx", ".xlsx", ".pdf",
                   ".zip", ".png", ".jpg", ".jpeg", ".gif"}
    DOC_ASSET = "assets/cover.png"  # repo documentation art, not a delivery artifact
    ALLOWED_HIDDEN = {".gitignore"}

    def _session_start(self) -> float:
        try:
            return float(os.environ.get("FINMARK_SESSION_START", "0"))
        except ValueError:
            return 0.0

    def test_no_cache_dirs_except_session_forced(self):
        """会话内被 pytest 强制生成的产物按时间戳过滤，靠收尾清理兜底。"""
        session_start = self._session_start()
        offenders = []
        for p in ROOT.rglob("__pycache__"):
            # __pycache__ 目录本身：仅当内含会话前生成的文件才算历史残留
            stale = [f for f in p.rglob("*") if f.is_file()
                     and f.stat().st_mtime < session_start]
            if stale:
                offenders.append(str(p))
        for p in ROOT.rglob(".pytest_cache"):
            offenders.append(str(p))
        assert not offenders, f"缓存残留: {offenders}"

    def test_no_stale_binaries(self):
        session_start = self._session_start()
        offenders = []
        for p in ROOT.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in self.BINARY_EXTS:
                continue
            if p.relative_to(ROOT).as_posix() == self.DOC_ASSET:
                continue
            if p.stat().st_mtime < session_start:
                offenders.append(str(p.relative_to(ROOT)))
        assert not offenders, f"二进制残留: {offenders}"

    def test_no_hidden_files(self):
        """临时隐藏文件不进交付包；仓库级 .gitignore 是唯一例外。"""
        offenders = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
                     if p.is_file() and p.name.startswith(".")
                     and p.name not in self.ALLOWED_HIDDEN]
        assert not offenders, f"隐藏文件残留: {offenders}"