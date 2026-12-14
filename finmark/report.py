"""Word 报告生成：python-docx，图文并茂。"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from . import __version__
from .analyze import full_analysis
from .charts import build_all_charts

_HEAD_COLOR = RGBColor(0x1F, 0x4E, 0x79)


def _set_font(run, size=11, bold=False, color=None, east="宋体", ascii_font="Calibri"):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = ascii_font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), east)
    if color:
        run.font.color.rgb = color


def _add_heading(doc, text, level=1):
    p = doc.add_heading("", level=level)
    run = p.add_run(text)
    _set_font(run, size=16 if level == 1 else 13, bold=True,
              color=_HEAD_COLOR, east="微软雅黑", ascii_font="Calibri")
    return p


def _add_para(doc, text, size=11, bold=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    _set_font(run, size=size, bold=bold)
    return p


def _add_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(str(h))
        _set_font(run, size=10, bold=True)
    for row in rows:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v))
            _set_font(run, size=10)
    if widths:
        for i, w in enumerate(widths):
            for r in table.rows:
                r.cells[i].width = Cm(w)
    return table


def _add_picture(doc, path, width_cm=15):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width_cm))


def build_report(storage, out_path, charts_dir=None, title="金融营销素材收集分析报告",
                 max_detail_rows: int = 50) -> str:
    """生成图文并茂的 Word 分析报告，返回文件路径。"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    charts_dir = Path(charts_dir or out_path.parent / "charts")

    a = full_analysis(storage)
    ov = a["overview"]
    charts = build_all_charts(a, charts_dir)

    doc = Document()
    # 页面边距
    for section in doc.sections:
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)

    # ---- 封面 ----
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("\n\n\n" + title)
    _set_font(run, size=26, bold=True, east="微软雅黑")
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p2.add_run(f"\n报告日期：{date.today().isoformat()}\n"
                     f"统计口径：{ov['total']} 条素材 / {ov['institutions']} 家机构"
                     f" / {ov['channels']} 类渠道\n"
                     f"生成工具：fin-marketing-materials v{__version__}")
    _set_font(run, size=12)
    doc.add_page_break()

    # ---- 一、总体概览 ----
    _add_heading(doc, "一、总体概览", 1)
    _add_para(doc, "本报告基于对公募基金、理财子、银行、保险公司、第三方投教平台、券商资管、"
                   "财经媒体、监管/协会投教与平台渠道公开营销宣传物料的采集结果，"
                   "对素材趋势、来源结构与投放形式进行分析。")
    _add_table(doc,
               ["指标", "数值"],
               [["素材总量", ov["total"]],
                ["覆盖机构数", ov["institutions"]],
                ["机构类型数", ov["institution_types"]],
                ["投放渠道数", ov["channels"]],
                ["发布日期范围", f"{ov['date_min'] or '—'} ~ {ov['date_max'] or '—'}"],
                ["采集异常记录", ov["errors"]]],
               widths=[6, 9])

    # ---- 二、趋势分析 ----
    _add_heading(doc, "二、发布趋势分析", 1)
    _add_para(doc, "按发布日期统计素材数量，观察营销宣传节奏的时间分布特征。")
    _add_picture(doc, charts["daily_trend"])
    if a["monthly"]:
        _add_picture(doc, charts["monthly_trend"])
    g = a["growth_30d"]
    if g["growth_pct"] is not None:
        _add_para(doc, f"近 30 天发布 {g['current_30d']} 条，前 30 天 {g['previous_30d']} 条，"
                       f"环比 {'上升' if g['growth_pct'] >= 0 else '下降'} "
                       f"{abs(g['growth_pct'])}%。")

    # ---- 三、来源分析 ----
    _add_heading(doc, "三、素材来源分析", 1)
    _add_para(doc, "从机构类型与具体机构两个维度观察素材来源结构。")
    _add_picture(doc, charts["institution_type"])
    _add_picture(doc, charts["top_institutions"])
    _add_table(doc, ["机构类型", "素材数"], a["by_institution_type"], widths=[7, 7])
    if a["top_institutions"]:
        _add_table(doc, ["机构", "素材数"], a["top_institutions"][:10], widths=[9, 5])

    # ---- 四、投放形式与渠道 ----
    _add_heading(doc, "四、投放形式与渠道分析", 1)
    _add_para(doc, "按素材载体形式（图文/海报/视频/直播/H5等）与投放渠道统计分布。")
    _add_picture(doc, charts["form"])
    _add_picture(doc, charts["channel"])
    _add_table(doc, ["投放形式", "素材数"], a["by_form"], widths=[7, 7])
    _add_table(doc, ["投放渠道", "素材数"], a["by_channel"], widths=[7, 7])

    # ---- 五、类型结构 ----
    _add_heading(doc, "五、素材类型结构（产品营销 / 品牌营销 / 投教宣传）", 1)
    _add_picture(doc, charts["material_type"])
    _add_table(doc, ["素材类型", "数量", "占比"],
               [[label, cnt, f"{pct}%"] for label, cnt, pct in a["type_share"]],
               widths=[6, 4, 4])

    # ---- 六、重点发现 ----
    _add_heading(doc, "六、重点发现", 1)
    for i, s in enumerate(a["insights"], 1):
        _add_para(doc, f"{i}. {s}")

    # ---- 附录A 素材明细 ----
    _add_heading(doc, "附录A：素材明细（按发布日期排序，最多 %d 条）" % max_detail_rows, 1)
    items = storage.query(limit=max_detail_rows)
    _add_table(doc,
               ["发布日期", "机构", "类型", "形式", "渠道", "标题"],
               [[m.publish_date or "—", m.institution,
                 _safe_label(m.material_type), _safe_label(m.material_form, "form"),
                 _safe_label(m.channel, "channel"),
                 m.title[:40]] for m in items],
               widths=[2.4, 3.2, 2.2, 1.8, 2.0, 6.4])

    # ---- 附录B 合规说明 ----
    _add_heading(doc, "附录B：合规与版权说明", 1)
    for text in [
        "1. 本报告及配套素材包仅用于内部研究与竞品分析，不构成任何投资建议。",
        "2. 所采集素材的著作权归原发布机构所有，二次使用须获得授权并注明来源。",
        "3. 采集过程遵循目标网站 robots 协议与访问频率限制，仅获取公开页面。",
        "4. 素材分类由关键词规则自动完成，可能存在误判，引用前请人工复核。",
    ]:
        _add_para(doc, text)

    doc.save(str(out_path))
    return str(out_path)


def _safe_label(value: str, kind: str = "type") -> str:
    from .models import MaterialType, MaterialForm, Channel
    try:
        if kind == "type":
            return MaterialType(value).label
        if kind == "form":
            return MaterialForm(value).label
        return Channel(value).label
    except ValueError:
        return value or "—"
