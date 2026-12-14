import json
import re
from pathlib import Path

import finmark
from finmark.cli import main

ROOT = Path(__file__).resolve().parent.parent


class TestVersionPinned:
    def test_skill_md_matches_package(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        m = re.search(r"^version:\s*(\S+)", text, re.M)
        assert m, "SKILL.md 缺 version"
        assert m.group(1) == finmark.__version__

    def test_readme_mentions_version(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        assert finmark.__version__ in text


class TestCli:
    def test_report_command(self, tmp_path):
        from finmark.storage import Storage
        from finmark.models import Material
        s = Storage(tmp_path / "out")
        s.add(Material(title="新发基金", url="https://x.com/1", institution="甲",
                       institution_type="fund", channel="official_site",
                       publish_date="2026-08-10"))
        s.close()
        rc = main(["--out", str(tmp_path / "out"), "report"])
        assert rc == 0
        assert (tmp_path / "out" / "金融营销素材分析报告.docx").exists()

    def test_analyze_command(self, tmp_path, capsys):
        from finmark.storage import Storage
        Storage(tmp_path / "out").close()
        rc = main(["--out", str(tmp_path / "out"), "analyze"])
        assert rc == 0
        out = capsys.readouterr().out
        data = json.loads(out)
        assert "overview" in data

    def test_package_command(self, tmp_path):
        from finmark.storage import Storage
        from finmark.models import Material
        s = Storage(tmp_path / "out")
        s.add(Material(title="新发基金", url="https://x.com/1", institution="甲",
                       institution_type="fund", channel="official_site"))
        s.close()
        rc = main(["--out", str(tmp_path / "out"), "package"])
        assert rc == 0
        assert (tmp_path / "out" / "金融营销素材交付包.zip").exists()
