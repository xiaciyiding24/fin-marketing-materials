"""打包层：导出明细 CSV + zip 交付包。"""
from __future__ import annotations

import csv
import zipfile
from pathlib import Path

from .models import MaterialType, MaterialForm, Channel, InstitutionType
from . import __version__

CSV_HEADERS = ["fingerprint", "publish_date", "institution", "institution_type",
               "material_type", "material_form", "channel", "title", "url",
               "local_path", "tags", "collected_at"]


def export_csv(storage, out_path, limit: int = 100000) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADERS)
        n = 0
        for m in storage.iter_all(status="ok"):
            if n >= limit:
                break
            w.writerow([m.fingerprint, m.publish_date, m.institution,
                        m.institution_type, m.material_type, m.material_form,
                        m.channel, m.title, m.url, m.local_path,
                        "|".join(m.tags), m.collected_at])
            n += 1
    return str(out_path)


def make_zip(out_zip, files=(), dirs=(), comment: str = "") -> str:
    """把文件与目录打进 zip。dirs 内文件按相对路径保留层级。"""
    out_zip = Path(out_zip)
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for fp in files:
            fp = Path(fp)
            if fp.exists():
                zf.write(fp, fp.name)
        for d in dirs:
            d = Path(d)
            if not d.exists():
                continue
            for fp in sorted(d.rglob("*")):
                if fp.is_file():
                    zf.write(fp, str(fp.relative_to(d.parent)))
        if comment:
            zf.comment = comment.encode("utf-8")[:65535]
    return str(out_zip)


def build_deliverable(storage, out_zip, report_path=None, include_materials=True) -> dict:
    """一键产出交付 zip：素材目录 + 明细 CSV + Word 报告 + README。"""
    out_zip = Path(out_zip)
    bundle = out_zip.parent / (out_zip.stem + "_bundle")
    bundle.mkdir(parents=True, exist_ok=True)

    csv_path = export_csv(storage, bundle / "素材明细.csv")
    readme = bundle / "README_说明.txt"
    readme.write_text(
        "金融营销素材收集整理交付包\n"
        f"生成工具：fin-marketing-materials v{__version__}\n"
        "内容：\n"
        "  materials/      按 机构类型/机构/月份 归档的素材元数据（JSON）\n"
        "  素材明细.csv     全量素材索引（Excel 可直接打开，UTF-8-BOM）\n"
        "  分析报告.docx    图文并茂的趋势/来源/形式分析报告\n"
        "说明：素材著作权归原发布机构，仅供内部研究，请勿公开传播。\n",
        encoding="utf-8")

    files = [csv_path, readme]
    if report_path and Path(report_path).exists():
        files.append(Path(report_path))
    dirs = [storage.root / "materials"] if include_materials else []
    make_zip(out_zip, files=files, dirs=dirs,
             comment=f"fin-marketing-materials v{__version__}")
    return {"zip": str(out_zip), "csv": csv_path, "readme": str(readme)}
