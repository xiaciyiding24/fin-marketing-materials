import docx
import pytest

from finmark.models import Material
from finmark.report import build_report
from finmark.storage import Storage


def make(title, url, **kw):
    base = dict(title=title, url=url, institution="甲基金", institution_type="fund",
                channel="official_site", material_type="product",
                material_form="article", publish_date="2026-08-10")
    base.update(kw)
    return Material(**base)


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path / "out")
    s.add(make("新发债券基金认购", "https://x.com/1"))
    s.add(make("基金小课堂", "https://x.com/2", institution="乙理财",
               institution_type="wmc", material_type="edu", material_form="video",
               channel="wechat", publish_date="2026-08-20"))
    yield s
    s.close()


class TestReport:
    def test_report_created(self, storage, tmp_path):
        out = tmp_path / "报告.docx"
        path = build_report(storage, out, charts_dir=tmp_path / "charts")
        assert out.exists()
        assert out.stat().st_size > 20000  # 含图表，体积不可能太小

    def test_report_sections(self, storage, tmp_path):
        out = tmp_path / "报告.docx"
        build_report(storage, out, charts_dir=tmp_path / "charts")
        doc = docx.Document(str(out))
        text = "\n".join(p.text for p in doc.paragraphs)
        for section in ["一、总体概览", "二、发布趋势分析", "三、素材来源分析",
                        "四、投放形式与渠道分析", "五、素材类型结构",
                        "六、重点发现", "附录A", "附录B"]:
            assert section in text, f"缺少章节: {section}"

    def test_report_has_images(self, storage, tmp_path):
        out = tmp_path / "报告.docx"
        build_report(storage, out, charts_dir=tmp_path / "charts")
        doc = docx.Document(str(out))
        imgs = [r for r in doc.part.rels.values() if "image" in r.reltype]
        assert len(imgs) >= 5  # 趋势/来源/形式/渠道/类型 至少5张图

    def test_report_detail_table(self, storage, tmp_path):
        out = tmp_path / "报告.docx"
        build_report(storage, out, charts_dir=tmp_path / "charts", max_detail_rows=10)
        doc = docx.Document(str(out))
        all_text = "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
        assert "新发债券基金认购" in all_text
        assert "乙理财" in all_text

    def test_report_compliance(self, storage, tmp_path):
        out = tmp_path / "报告.docx"
        build_report(storage, out, charts_dir=tmp_path / "charts")
        doc = docx.Document(str(out))
        text = "\n".join(p.text for p in doc.paragraphs)
        assert "著作权归原发布机构" in text
        assert "不构成任何投资建议" in text

    def test_empty_storage_report(self, tmp_path):
        s = Storage(tmp_path / "empty")
        out = tmp_path / "报告.docx"
        build_report(s, out, charts_dir=tmp_path / "charts")
        assert out.exists()
        doc = docx.Document(str(out))
        text = "\n".join(p.text for p in doc.paragraphs)
        assert "未获得有效素材" in text
        s.close()
