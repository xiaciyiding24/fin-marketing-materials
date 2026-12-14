"""图表层：matplotlib 中文图表，输出 PNG 供 Word 报告嵌入。"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # 无界面环境

import matplotlib.pyplot as plt

_FONT_CANDIDATES = ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC",
                    "WenQuanYi Micro Hei", "Arial Unicode MS"]


def setup_font() -> str:
    """设置中文字体，返回实际生效的字体名。"""
    from matplotlib import font_manager
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in _FONT_CANDIDATES:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name]
            plt.rcParams["axes.unicode_minus"] = False
            return name
    plt.rcParams["axes.unicode_minus"] = False
    return ""


def _new_fig(w=8, h=4.5):
    setup_font()
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    return fig, ax


def bar_chart(data, title: str, out_path, xlabel: str = "", horizontal: bool = True):
    """data: [(label, count)]"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not data:
        data = [("无数据", 0)]
    labels = [d[0] for d in data]
    values = [d[1] for d in data]
    fig, ax = _new_fig(8, max(3.5, 0.45 * len(labels) + 1.5))
    if horizontal:
        ax.barh(labels[::-1], values[::-1], color="#2f6fbd")
        for i, v in enumerate(values[::-1]):
            ax.text(v, i, f" {v}", va="center", fontsize=9)
    else:
        ax.bar(labels, values, color="#2f6fbd")
    ax.set_title(title, fontsize=13)
    if xlabel:
        ax.set_xlabel(xlabel)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return str(out_path)


def pie_chart(data, title: str, out_path):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not data:
        data = [("无数据", 1)]
    labels = [f"{l}（{v}）" for l, v in data]
    values = [v for _, v in data]
    fig, ax = _new_fig(7, 5)
    colors = ["#2f6fbd", "#e08a3c", "#4ba38a", "#b65252", "#7b6bc4", "#8a8a8a",
              "#c4a43c", "#3c9fc4", "#a0522d", "#6b8e23"]
    ax.pie(values, labels=labels, autopct="%1.1f%%", startangle=90,
           colors=colors[: len(values)], textprops={"fontsize": 9})
    ax.set_title(title, fontsize=13)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return str(out_path)


def line_chart(series, title: str, out_path, xlabel: str = "日期", ylabel: str = "素材数"):
    """series: [(label, value)] 时间序列"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not series:
        series = [("无数据", 0)]
    labels = [s[0] for s in series]
    values = [s[1] for s in series]
    fig, ax = _new_fig(9, 4)
    ax.plot(range(len(values)), values, marker="o", markersize=3,
            linewidth=1.5, color="#2f6fbd")
    step = max(1, len(labels) // 10)
    ax.set_xticks(range(0, len(labels), step))
    ax.set_xticklabels([labels[i] for i in range(0, len(labels), step)],
                       rotation=45, ha="right", fontsize=8)
    ax.set_title(title, fontsize=13)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)
    return str(out_path)


def build_all_charts(analysis: dict, charts_dir) -> dict:
    """按分析结果生成全套图表，返回 {图表键: 路径}。"""
    charts_dir = Path(charts_dir)
    charts_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    paths["daily_trend"] = line_chart(analysis.get("daily"), "素材发布趋势（按日）",
                                      charts_dir / "trend_daily.png")
    paths["monthly_trend"] = line_chart(analysis.get("monthly"), "素材发布趋势（按月）",
                                        charts_dir / "trend_monthly.png")
    paths["institution_type"] = pie_chart(analysis.get("by_institution_type"),
                                          "素材来源机构类型分布",
                                          charts_dir / "src_institution_type.png")
    paths["top_institutions"] = bar_chart(analysis.get("top_institutions"),
                                          "发布量 Top 机构", charts_dir / "src_top_inst.png")
    paths["material_type"] = pie_chart(analysis.get("by_material_type"),
                                       "素材类型结构（营销/品牌/投教）",
                                       charts_dir / "type_share.png")
    paths["form"] = bar_chart(analysis.get("by_form"), "投放形式分布",
                              charts_dir / "form_dist.png")
    paths["channel"] = pie_chart(analysis.get("by_channel"), "投放渠道分布",
                                 charts_dir / "channel_dist.png")
    return paths
