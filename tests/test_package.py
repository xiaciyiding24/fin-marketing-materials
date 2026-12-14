import csv
import zipfile

import pytest

from finmark.models import Material
from finmark.package import export_csv, make_zip, build_deliverable
from finmark.storage import Storage


def make(title, url, **kw):
    base = dict(title=title, url=url, institution="甲基金", institution_type="fund",
                channel="official_site", publish_date="2026-08-10", tags=["新发"])
    base.update(kw)
    return Material(**base)


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path / "out")
    s.add(make("标题甲", "https://x.com/1"))
    s.add(make("标题乙", "https://x.com/2", institution="乙理财", institution_type="wmc"))
    for m in s.iter_all(status="ok"):
        s.save_meta(m)
    yield s
    s.close()


class TestExportCsv:
    def test_csv_readable_with_bom(self, storage, tmp_path):
        p = export_csv(storage, tmp_path / "明细.csv")
        with open(p, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        assert rows[0][0] == "fingerprint"
        assert len(rows) == 3  # 表头 + 2 条
        titles = {r[7] for r in rows[1:]}
        assert titles == {"标题甲", "标题乙"}

    def test_csv_excludes_error_status(self, storage, tmp_path):
        storage.add(make("坏记录", "https://x.com/bad", status="error"))
        p = export_csv(storage, tmp_path / "明细.csv")
        with open(p, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        assert len(rows) == 3


class TestMakeZip:
    def test_zip_files_and_dirs(self, tmp_path):
        f1 = tmp_path / "a.txt"
        f1.write_text("hello", encoding="utf-8")
        d = tmp_path / "bundle"
        (d / "sub").mkdir(parents=True)
        (d / "sub" / "b.txt").write_text("world", encoding="utf-8")
        out = tmp_path / "包.zip"
        make_zip(out, files=[f1], dirs=[d], comment="测试")
        with zipfile.ZipFile(out) as zf:
            names = zf.namelist()
            assert "a.txt" in names
            assert any(n.endswith("sub/b.txt") for n in names)
            assert zf.comment == "测试".encode()

    def test_missing_inputs_ignored(self, tmp_path):
        out = tmp_path / "空.zip"
        make_zip(out, files=[tmp_path / "不存在.txt"], dirs=[tmp_path / "不存在目录"])
        assert out.exists()


class TestDeliverable:
    def test_full_bundle(self, storage, tmp_path):
        report = tmp_path / "报告.docx"
        report.write_bytes(b"fake-docx")  # 存在性即可
        res = build_deliverable(storage, tmp_path / "交付.zip", report_path=report)
        with zipfile.ZipFile(res["zip"]) as zf:
            names = zf.namelist()
        assert any(n.endswith(".csv") for n in names)
        assert any("README" in n for n in names)
        assert any(n.endswith("报告.docx") for n in names)
        assert any(n.startswith("materials/") for n in names)  # 素材归档入内

    def test_without_report(self, storage, tmp_path):
        res = build_deliverable(storage, tmp_path / "交付.zip", report_path=None)
        with zipfile.ZipFile(res["zip"]) as zf:
            names = zf.namelist()
        assert not any(n.endswith(".docx") for n in names)

    def test_exclude_materials(self, storage, tmp_path):
        res = build_deliverable(storage, tmp_path / "交付.zip", include_materials=False)
        with zipfile.ZipFile(res["zip"]) as zf:
            names = zf.namelist()
        assert not any(n.startswith("materials/") for n in names)
