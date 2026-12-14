"""素材分类：类型（产品营销/品牌营销/投教宣传/活动运营）与形式（图文/海报/视频等）。"""
from __future__ import annotations

import re

from .models import MaterialType, MaterialForm

# 类型关键词（标题权重 2，摘要权重 1）
TYPE_KEYWORDS = {
    MaterialType.PRODUCT: [
        "新发", "认购", "申购", "首发", "募集", "开售", "热卖", "重磅推出", "即将发行",
        "费率优惠", "定投", "持有期", "净值", "基金经理", "FOF", "ETF", "联接基金",
        "固收+", "养老目标", "同业存单", "短债", "纯债", "混合基金", "股票基金",
        "理财产品", "业绩比较基准", "封闭期", "开放日", "分红", "清盘", "限购",
    ],
    MaterialType.EDU: [
        "投教", "投资者教育", "投资者保护", "理财课堂", "基金课堂", "小课堂", "科普",
        "防非", "反诈", "防诈骗", "风险提示", "理性投资", "价值投资", "长期投资",
        "入门", "指南", "避坑", "知识", "秒懂", "一图读懂", "三分钟", "问答", "Q&A",
        "适当性", "风险测评", "防非宣传", "金融知识", "国民教育",
    ],
    MaterialType.ACTIVITY: [
        "活动", "抽奖", "红包", "福利", "有奖", "直播预告", "直播回", "答题",
        "签到", "积分", "兑换", "优惠券", "体验金", "红包雨", "嘉年华", "宠粉",
        "限时", "秒杀", "拼团", "邀请有礼",
    ],
    MaterialType.BRAND: [
        "品牌", "周年", "司庆", "成立", "社会责任", "公益", "ESG", "荣誉", "获奖",
        "荣膺", "斩获", "排名", "评级", "五星", "形象", "焕新", "升级", "战略合作",
        "发布会", "品牌日", "企业文化", "雇主", "年报", "社会责任报告",
    ],
}

# 同分时的优先级：产品 > 投教 > 活动 > 品牌 > 其他
_TYPE_PRIORITY = [MaterialType.PRODUCT, MaterialType.EDU, MaterialType.ACTIVITY,
                  MaterialType.BRAND, MaterialType.OTHER]

_FUND_CODE = re.compile(r"(?<!\d)\d{6}(?!\d)")

FORM_URL_HINTS = {
    MaterialForm.VIDEO: [".mp4", ".m3u8", "video", "shipin"],
    MaterialForm.DOCUMENT: [".pdf", ".doc", ".docx", ".ppt", ".xls", "whitepaper"],
    MaterialForm.H5: ["h5", "/m/", "activity", "huodong", "act."],
    MaterialForm.AUDIO: [".mp3", "audio", "podcast", "ximalaya"],
    MaterialForm.LIVE: ["live", "zhibo", "livestreaming"],
}

FORM_TEXT_HINTS = {
    MaterialForm.VIDEO: ["视频", "短片", "动画", "微电影", "vlog", "VLOG"],
    MaterialForm.LIVE: ["直播", "直播间", "开播"],
    MaterialForm.POSTER: ["海报", "倒计时", "开屏"],
    MaterialForm.LONG_IMAGE: ["长图", "一图读懂", "一图看懂", "图解"],
    MaterialForm.H5: ["H5", "h5", "互动游戏", "小游戏", "测试"],
    MaterialForm.AUDIO: ["音频", "播客", "电台", "广播"],
    MaterialForm.DOCUMENT: ["白皮书", "报告", "手册", "PDF", "pdf"],
}


def _score(text: str, keywords: list) -> int:
    return sum(1 for kw in keywords if kw and kw in text)


def classify_type(title: str, summary: str = "") -> tuple:
    """返回 (MaterialType, 命中关键词列表)。基金代码命中计为产品营销强信号。"""
    title = title or ""
    summary = summary or ""
    scores = {}
    hits = {}
    for mtype, kws in TYPE_KEYWORDS.items():
        t_hits = [kw for kw in kws if kw in title]
        s_hits = [kw for kw in kws if kw in summary]
        scores[mtype] = 2 * len(t_hits) + len(s_hits)
        hits[mtype] = t_hits + s_hits
    if _FUND_CODE.search(title) or _FUND_CODE.search(summary):
        scores[MaterialType.PRODUCT] += 5
        hits[MaterialType.PRODUCT].append("6位基金代码")
    best = max(_TYPE_PRIORITY, key=lambda t: (scores.get(t, 0), -_TYPE_PRIORITY.index(t)))
    if scores.get(best, 0) == 0:
        return MaterialType.OTHER, []
    return best, hits[best]


def classify_form(title: str, url: str = "") -> MaterialForm:
    title = title or ""
    url_l = (url or "").lower()
    for form, hints in FORM_URL_HINTS.items():
        if any(h in url_l for h in hints):
            return form
    for form, hints in FORM_TEXT_HINTS.items():
        if any(h in title for h in hints):
            return form
    return MaterialForm.ARTICLE


def classify_material(title: str, summary: str = "", url: str = "") -> tuple:
    """一站式分类：返回 (MaterialType, MaterialForm, tags)。"""
    mtype, hits = classify_type(title, summary)
    form = classify_form(title, url)
    tags = sorted(set(hits))[:8]
    return mtype, form, tags
