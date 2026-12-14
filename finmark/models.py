"""数据模型：机构类型、素材类型、素材形式、渠道与素材记录。"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode


class InstitutionType(str, Enum):
    FUND = "fund"                    # 公募基金
    WMC = "wmc"                      # 理财子
    BANK = "bank"                    # 银行（理财/投教频道）
    INSURANCE = "insurance"          # 保险公司
    BROKER_AM = "broker_am"          # 券商资管
    MEDIA = "media"                  # 财经媒体
    REGULATOR = "regulator"          # 监管/协会投教
    PLATFORM = "platform"            # 平台渠道（天天基金/蚂蚁财富等）
    EDU_PLATFORM = "edu_platform"    # 第三方投教平台

    @property
    def label(self) -> str:
        return {
            "fund": "公募基金",
            "wmc": "理财子",
            "bank": "银行",
            "insurance": "保险公司",
            "broker_am": "券商资管",
            "media": "财经媒体",
            "regulator": "监管/协会投教",
            "platform": "平台渠道",
            "edu_platform": "第三方投教平台",
        }[self.value]


class MaterialType(str, Enum):
    PRODUCT = "product"    # 产品营销
    BRAND = "brand"        # 品牌营销
    EDU = "edu"            # 投教宣传
    ACTIVITY = "activity"  # 活动运营
    OTHER = "other"

    @property
    def label(self) -> str:
        return {
            "product": "产品营销",
            "brand": "品牌营销",
            "edu": "投教宣传",
            "activity": "活动运营",
            "other": "其他",
        }[self.value]


class MaterialForm(str, Enum):
    ARTICLE = "article"        # 图文
    POSTER = "poster"          # 海报
    VIDEO = "video"            # 视频
    LIVE = "live"              # 直播
    H5 = "h5"                  # H5 互动
    LONG_IMAGE = "long_image"  # 长图
    AUDIO = "audio"            # 音频/播客
    DOCUMENT = "document"      # 文档/PDF/白皮书
    OTHER = "other"

    @property
    def label(self) -> str:
        return {
            "article": "图文",
            "poster": "海报",
            "video": "视频",
            "live": "直播",
            "h5": "H5互动",
            "long_image": "长图",
            "audio": "音频",
            "document": "文档",
            "other": "其他",
        }[self.value]


class Channel(str, Enum):
    OFFICIAL_SITE = "official_site"
    WECHAT = "wechat"
    WEIBO = "weibo"
    DOUYIN = "douyin"
    BILIBILI = "bilibili"
    XUEQIU = "xueqiu"
    TT_FUND = "tt_fund"
    ANT_FORTUNE = "ant_fortune"
    TX_LICAI = "tx_licai"
    NEWS_APP = "news_app"
    RSS = "rss"
    SEARCH = "search"
    OTHER = "other"

    @property
    def label(self) -> str:
        return {
            "official_site": "官网",
            "wechat": "微信公众号",
            "weibo": "微博",
            "douyin": "抖音",
            "bilibili": "B站",
            "xueqiu": "雪球",
            "tt_fund": "天天基金",
            "ant_fortune": "蚂蚁财富",
            "tx_licai": "腾讯理财通",
            "news_app": "新闻客户端",
            "rss": "RSS订阅",
            "search": "搜索发现",
            "other": "其他",
        }[self.value]


_TRACKING_PARAMS = re.compile(r"^(utm_|spm|from|source|ref|share|_t|timestamp)", re.I)


def normalize_url(url: str) -> str:
    """归一化 URL：小写 scheme/host、去默认端口、去跟踪参数、去 fragment、去尾斜杠。"""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    scheme = (parts.scheme or "https").lower()
    host = parts.netloc.lower()
    if host.endswith(":80") and scheme == "http":
        host = host[:-3]
    if host.endswith(":443") and scheme == "https":
        host = host[:-4]
    query = urlencode(
        sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
               if not _TRACKING_PARAMS.match(k))
    )
    path = parts.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunsplit((scheme, host, path, query, ""))


def url_fingerprint(url: str) -> str:
    return hashlib.sha1(normalize_url(url).encode("utf-8")).hexdigest()[:16]


def content_fingerprint(title: str, summary: str = "") -> str:
    base = re.sub(r"\s+", "", (title or "") + "|" + (summary or ""))
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]


@dataclass
class Material:
    """一条营销素材记录。"""
    title: str
    url: str
    institution: str
    institution_type: str           # InstitutionType.value
    channel: str                    # Channel.value
    material_type: str = "other"    # MaterialType.value
    material_form: str = "article"  # MaterialForm.value
    publish_date: str = ""          # YYYY-MM-DD，未知为空
    collected_at: str = ""
    summary: str = ""
    local_path: str = ""            # 归档文件相对路径
    tags: list = field(default_factory=list)
    status: str = "ok"              # ok / error
    error: str = ""

    def __post_init__(self):
        if not self.collected_at:
            self.collected_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    @property
    def fingerprint(self) -> str:
        return url_fingerprint(self.url)

    @property
    def content_hash(self) -> str:
        return content_fingerprint(self.title, self.summary)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["fingerprint"] = self.fingerprint
        d["content_hash"] = self.content_hash
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Material":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})
