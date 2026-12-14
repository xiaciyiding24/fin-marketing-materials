from finmark.classify import classify_type, classify_form, classify_material
from finmark.models import MaterialType, MaterialForm


class TestClassifyType:
    def test_product_new_issue(self):
        t, hits = classify_type("XX稳健增利债券基金新发认购中")
        assert t == MaterialType.PRODUCT
        assert "新发" in hits

    def test_product_fund_code_strong_signal(self):
        t, _ = classify_type("均衡优选混合 006646 火热销售")
        assert t == MaterialType.PRODUCT

    def test_product_code_not_counted_when_longer(self):
        # 超过 6 位的数字串不算基金代码
        t, _ = classify_type("编号 12345678 的普通公告")
        assert t == MaterialType.OTHER

    def test_edu_keywords(self):
        t, _ = classify_type("基金小课堂：三分钟看懂定投")
        assert t == MaterialType.EDU

    def test_edu_anti_fraud(self):
        t, _ = classify_type("防非反诈宣传月：守住钱袋子")
        assert t == MaterialType.EDU

    def test_activity(self):
        t, _ = classify_type("周年庆抽奖活动，红包雨限时开启")
        assert t == MaterialType.ACTIVITY

    def test_brand(self):
        t, _ = classify_type("公司荣膺年度最佳基金公司，品牌价值再获认可")
        assert t == MaterialType.BRAND

    def test_other_when_no_hits(self):
        t, hits = classify_type("食堂今日菜单更新通知")
        assert t == MaterialType.OTHER
        assert hits == []

    def test_title_weight_beats_summary(self):
        # 标题命中产品（2分*2），摘要命中品牌（1分*2）
        t, _ = classify_type("新发 认购 双关键词",
                             summary="品牌 荣誉 获奖 公益")
        assert t == MaterialType.PRODUCT

    def test_priority_product_over_edu_on_tie(self):
        t, _ = classify_type("定投小课堂")  # 定投(product) + 小课堂(edu) 各2分
        assert t == MaterialType.PRODUCT

    def test_summary_counts(self):
        t, _ = classify_type("公司动态", summary="投教基地投资者教育活动")
        assert t == MaterialType.EDU


class TestClassifyForm:
    def test_video_by_url(self):
        assert classify_form("宣传", "https://x.com/a/video/1") == MaterialForm.VIDEO

    def test_document_by_ext(self):
        assert classify_form("材料", "https://x.com/a/b.pdf") == MaterialForm.DOCUMENT

    def test_live_by_url(self):
        assert classify_form("预告", "https://x.com/live/123") == MaterialForm.LIVE

    def test_h5_by_url(self):
        assert classify_form("互动", "https://h5.x.com/act") == MaterialForm.H5

    def test_poster_by_text(self):
        assert classify_form("新品倒计时海报发布") == MaterialForm.POSTER

    def test_long_image_by_text(self):
        assert classify_form("一图读懂债券基金") == MaterialForm.LONG_IMAGE

    def test_audio_by_text(self):
        assert classify_form("理财播客第 12 期") == MaterialForm.AUDIO

    def test_live_by_text(self):
        assert classify_form("今晚八点直播不见不散") == MaterialForm.LIVE

    def test_article_default(self):
        assert classify_form("市场观点周报", "https://x.com/news/1") == MaterialForm.ARTICLE


class TestClassifyMaterial:
    def test_combined(self):
        t, f, tags = classify_material("一图读懂：新发基金 012345 投教指南",
                                       url="https://x.com/a")
        assert t == MaterialType.PRODUCT   # 基金代码强信号
        assert f == MaterialForm.LONG_IMAGE
        assert len(tags) <= 8

    def test_tags_from_hits(self):
        t, f, tags = classify_material("基金小课堂：理性投资防诈骗")
        assert t == MaterialType.EDU
        assert "防诈骗" in tags
