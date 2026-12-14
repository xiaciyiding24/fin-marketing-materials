"""分析层：趋势、来源、形式、类型结构聚合与自动洞察。"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from .models import InstitutionType, MaterialType, MaterialForm, Channel


def overview(storage) -> dict:
    items = list(storage.iter_all(status="ok"))
    dates = sorted(m.publish_date for m in items if m.publish_date)
    return {
        "total": len(items),
        "institutions": len({m.institution for m in items}),
        "institution_types": len({m.institution_type for m in items}),
        "channels": len({m.channel for m in items}),
        "date_min": dates[0] if dates else "",
        "date_max": dates[-1] if dates else "",
        "errors": storage.count(status="error"),
    }


def _label_counter(items, key, label_of) -> list:
    c = Counter(key(m) for m in items if key(m))
    return [(label_of(k), v) for k, v in c.most_common()]


def by_institution_type(items) -> list:
    return _label_counter(items, lambda m: m.institution_type,
                          lambda v: InstitutionType(v).label if v in InstitutionType._value2member_map_ else v)


def by_material_type(items) -> list:
    return _label_counter(items, lambda m: m.material_type,
                          lambda v: MaterialType(v).label if v in MaterialType._value2member_map_ else v)


def by_form(items) -> list:
    return _label_counter(items, lambda m: m.material_form,
                          lambda v: MaterialForm(v).label if v in MaterialForm._value2member_map_ else v)


def by_channel(items) -> list:
    return _label_counter(items, lambda m: m.channel,
                          lambda v: Channel(v).label if v in Channel._value2member_map_ else v)


def top_institutions(items, n: int = 10) -> list:
    c = Counter(m.institution for m in items)
    return c.most_common(n)


def daily_series(items) -> list:
    c = Counter(m.publish_date for m in items if m.publish_date)
    return sorted(c.items())


def monthly_series(items) -> list:
    c = Counter(m.publish_date[:7] for m in items if m.publish_date and len(m.publish_date) >= 7)
    return sorted(c.items())


def growth_30d(items, today: date = None) -> dict:
    """近 30 天 vs 前 30 天 环比。"""
    today = today or date.today()
    d30 = today - timedelta(days=30)
    d60 = today - timedelta(days=60)
    cur = prev = 0
    for m in items:
        if not m.publish_date:
            continue
        try:
            d = date.fromisoformat(m.publish_date[:10])
        except ValueError:
            continue
        if d30 < d <= today:
            cur += 1
        elif d60 < d <= d30:
            prev += 1
    pct = None
    if prev > 0:
        pct = round((cur - prev) / prev * 100, 1)
    return {"current_30d": cur, "previous_30d": prev, "growth_pct": pct}


def type_share(items) -> list:
    """[(label, count, pct)]"""
    total = len(items) or 1
    return [(label, cnt, round(cnt / total * 100, 1))
            for label, cnt in by_material_type(items)]


def insights(storage, top_n: int = 8) -> list:
    """自动生成中文洞察要点，最多返回 top_n 条。"""
    items = list(storage.iter_all(status="ok"))
    out = []
    if not items:
        return ["本次采集未获得有效素材，请检查来源可用性与网络环境。"]
    ov = overview(storage)
    out.append(f"共采集素材 {ov['total']} 条，覆盖 {ov['institutions']} 家机构、"
               f"{ov['channels']} 类渠道" +
               (f"，发布日期跨度 {ov['date_min']} 至 {ov['date_max']}。" if ov['date_min'] else "。"))
    shares = type_share(items)
    if shares:
        top_type, top_cnt, top_pct = shares[0]
        out.append(f"素材类型以「{top_type}」为主，占比 {top_pct}%（{top_cnt} 条）。")
        edu = next((s for s in shares if s[0] == "投教宣传"), None)
        if edu:
            out.append(f"投教宣传类素材 {edu[1]} 条，占比 {edu[2]}%，"
                       + ("投教内容供给充足，可作为内容营销主力方向。" if edu[2] >= 30
                          else "投教内容占比偏低，存在加大投入的空间。"))
    g = growth_30d(items)
    if g["growth_pct"] is not None:
        trend = "上升" if g["growth_pct"] >= 0 else "下降"
        out.append(f"近 30 天素材发布量 {g['current_30d']} 条，环比{trend} "
                   f"{abs(g['growth_pct'])}%。")
    forms = by_form(items)
    if forms:
        top_form, fcnt = forms[0]
        out.append(f"投放形式以「{top_form}」居多（{fcnt} 条），"
                   f"视频/直播/H5 等富媒体形式共 "
                   f"{sum(c for l, c in forms if l in ('视频', '直播', 'H5互动'))} 条。")
    tops = top_institutions(items, 3)
    if tops:
        names = "、".join(f"{n}（{c} 条）" for n, c in tops)
        out.append(f"发布最活跃的机构：{names}。")
    channels = by_channel(items)
    if channels:
        out.append(f"渠道分布上「{channels[0][0]}」贡献最多素材（{channels[0][1]} 条），"
                   f"共覆盖 {len(channels)} 类投放渠道。")
    if ov["errors"]:
        out.append(f"另有 {ov['errors']} 条记录采集异常，详见索引库 status=error 记录。")
    return out[:top_n]


def full_analysis(storage) -> dict:
    items = list(storage.iter_all(status="ok"))
    return {
        "overview": overview(storage),
        "by_institution_type": by_institution_type(items),
        "by_material_type": by_material_type(items),
        "by_form": by_form(items),
        "by_channel": by_channel(items),
        "top_institutions": top_institutions(items, 10),
        "daily": daily_series(items),
        "monthly": monthly_series(items),
        "growth_30d": growth_30d(items),
        "type_share": type_share(items),
        "insights": insights(storage),
    }
