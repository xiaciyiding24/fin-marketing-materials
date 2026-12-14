"""知识库渲染层：素材卡 / 机构档案 / 主题与渠道 MOC / 关联关系。

关联约定（Obsidian 双链，其它库退化为文字交叉引用）：
  [[机构-易方达基金]]  [[类型-投教宣传]]  [[形式-长图]]  [[渠道-官网]]  [[素材卡-xxx]]
"""
from __future__ import annotations

from collections import Counter, defaultdict

from finmark.models import InstitutionType, MaterialType, MaterialForm, Channel


def _label(enum_cls, value):
    try:
        return enum_cls(value).label
    except ValueError:
        return value or "未知"


def inst_note_title(name: str) -> str:
    return f"机构-{name}"


def card_title(m) -> str:
    date = m.publish_date or "无日期"
    return f"素材卡-{m.title[:40]}｜{date}｜{m.fingerprint[:6]}"


def type_note_title(value: str) -> str:
    return f"类型-{_label(MaterialType, value)}"


def form_note_title(value: str) -> str:
    return f"形式-{_label(MaterialForm, value)}"


def channel_note_title(value: str) -> str:
    return f"渠道-{_label(Channel, value)}"


def render_material_card(m) -> str:
    """单条素材卡：frontmatter + 正文 + 关联双链。"""
    fm = [
        "---",
        f"title: {m.title[:80]}",
        f"institution: {m.institution}",
        f"institution_type: {_label(InstitutionType, m.institution_type)}",
        f"material_type: {_label(MaterialType, m.material_type)}",
        f"material_form: {_label(MaterialForm, m.material_form)}",
        f"channel: {_label(Channel, m.channel)}",
        f"publish_date: {m.publish_date or '未知'}",
        f"url: {m.url}",
        f"fingerprint: {m.fingerprint}",
        "tags: [" + ", ".join(m.tags or []) + "]",
        "---",
        "",
    ]
    body = [
        f"# {m.title}",
        "",
        f"- 来源机构：[[{inst_note_title(m.institution)}]]",
        f"- 素材类型：[[{type_note_title(m.material_type)}]]",
        f"- 投放形式：[[{form_note_title(m.material_form)}]]",
        f"- 投放渠道：[[{channel_note_title(m.channel)}]]",
        f"- 发布日期：{m.publish_date or '未知'}",
        f"- 原始链接：{m.url}",
    ]
    if m.summary:
        body += ["", f"> {m.summary[:300]}"]
    if m.tags:
        body += ["", "关键词：" + "、".join(m.tags)]
    body += ["", f"返回 [[MOC-总索引]]"]
    return "\n".join(fm + body)


def render_institution_note(name: str, inst_type: str, materials: list) -> str:
    """机构档案：概况 + 素材列表（链接到素材卡）+ 类型/形式/渠道统计。"""
    type_label = _label(InstitutionType, inst_type)
    lines = [
        "---",
        f"title: {inst_note_title(name)}",
        f"institution_type: {type_label}",
        f"materials: {len(materials)}",
        "---",
        "",
        f"# 机构档案：{name}",
        "",
        f"- 机构类型：{type_label}",
        f"- 采集素材数：{len(materials)}",
        "",
        "## 结构概览",
        "",
    ]
    for title, counter in [("素材类型", Counter(m.material_type for m in materials)),
                           ("投放形式", Counter(m.material_form for m in materials)),
                           ("投放渠道", Counter(m.channel for m in materials))]:
        enum_cls = {"素材类型": MaterialType, "投放形式": MaterialForm,
                    "投放渠道": Channel}[title]
        lines.append(f"### {title}")
        for v, c in counter.most_common():
            lines.append(f"- {_label(enum_cls, v)}：{c} 条")
        lines.append("")
    lines += ["## 素材清单", ""]
    for m in sorted(materials, key=lambda x: x.publish_date or "", reverse=True)[:200]:
        lines.append(f"- [[{card_title(m)}]]（{m.publish_date or '无日期'}）")
    lines += ["", "返回 [[MOC-总索引]]"]
    return "\n".join(lines)


def _moc_doc(title: str, intro: str, entries: list) -> str:
    lines = ["---", f"title: {title}", "---", "", f"# {title}", "", intro, ""]
    for link, note in entries:
        lines.append(f"- [[{link}]]" + (f"（{note}）" if note else ""))
    lines += ["", "返回 [[MOC-总索引]]"]
    return "\n".join(lines)


def render_main_moc(stats: dict, inst_names: list, type_values: list,
                    form_values: list, channel_values: list) -> str:
    lines = [
        "---", "title: MOC-总索引", "---", "",
        "# 金融营销素材知识库 · 总索引", "",
        f"- 素材总数：{stats.get('total', 0)}",
        f"- 覆盖机构：{stats.get('institutions', 0)} 家",
        f"- 渠道数：{stats.get('channels', 0)} 类",
        f"- 日期范围：{stats.get('date_min') or '—'} ~ {stats.get('date_max') or '—'}",
        "",
        "## 机构索引",
        "",
    ]
    for n in sorted(inst_names):
        lines.append(f"- [[{inst_note_title(n)}]]")
    lines += ["", "## 按素材类型", ""]
    for v in sorted(set(type_values)):
        lines.append(f"- [[{type_note_title(v)}]]")
    lines += ["", "## 按投放形式", ""]
    for v in sorted(set(form_values)):
        lines.append(f"- [[{form_note_title(v)}]]")
    lines += ["", "## 按投放渠道", ""]
    for v in sorted(set(channel_values)):
        lines.append(f"- [[{channel_note_title(v)}]]")
    return "\n".join(lines)


def build_relations(materials: list) -> dict:
    """关联关系结构化导出：机构→素材、类型→素材、形式→素材、渠道→素材。"""
    rel = {"institution": defaultdict(list), "material_type": defaultdict(list),
           "material_form": defaultdict(list), "channel": defaultdict(list)}
    for m in materials:
        key = card_title(m)
        rel["institution"][m.institution].append(key)
        rel["material_type"][m.material_type].append(key)
        rel["material_form"][m.material_form].append(key)
        rel["channel"][m.channel].append(key)
    return {dim: {k: sorted(v) for k, v in sorted(mapping.items())}
            for dim, mapping in rel.items()}


def build_bundle(storage, max_cards: int = 300) -> dict:
    """Storage → 知识库 bundle：cards / institutions / mocs / relations。"""
    materials = list(storage.iter_all(status="ok"))
    if not materials:
        return {}
    from finmark.analyze import overview
    ov = overview(storage)
    cards = []
    for m in materials[:max_cards]:
        cards.append({"key": f"card:{m.fingerprint}", "title": card_title(m),
                      "md": render_material_card(m),
                      "institution": m.institution, "fp": m.fingerprint})
    by_inst = defaultdict(list)
    for m in materials:
        by_inst[m.institution].append(m)
    institutions = []
    for name, ms in sorted(by_inst.items()):
        institutions.append({"key": f"inst:{name}", "title": inst_note_title(name),
                             "md": render_institution_note(name, ms[0].institution_type, ms)})
    mocs = [{"key": "moc:main", "title": "MOC-总索引",
             "md": render_main_moc(ov, list(by_inst.keys()),
                                   [m.material_type for m in materials],
                                   [m.material_form for m in materials],
                                   [m.channel for m in materials])}]
    # 类型 MOC：按 类型×机构 建立二级关联
    for dim, title_of, enum_cls in [
            ("material_type", type_note_title, MaterialType),
            ("channel", channel_note_title, Channel)]:
        values = sorted({getattr(m, dim) for m in materials})
        for v in values:
            subset = [m for m in materials if getattr(m, dim) == v]
            inst_counter = Counter(m.institution for m in subset)
            entries = [(inst_note_title(n), f"{c} 条") for n, c in inst_counter.most_common(30)]
            mocs.append({"key": f"moc:{dim}:{v}", "title": title_of(v),
                         "md": _moc_doc(title_of(v),
                                        f"共 {len(subset)} 条素材，涉及 {len(inst_counter)} 家机构。",
                                        entries)})
    return {
        "meta": {"total": ov["total"], "generated": ov.get("date_max", "")},
        "cards": cards,
        "institutions": institutions,
        "mocs": mocs,
        "relations": build_relations(materials),
    }


def doc_items(bundle: dict) -> list:
    """展开为 (key, title, md) 序列：机构档案 + MOC + 素材卡。"""
    items = []
    for group in ("institutions", "mocs", "cards"):
        for d in bundle.get(group, []):
            items.append((d["key"], d["title"], d["md"]))
    return items
