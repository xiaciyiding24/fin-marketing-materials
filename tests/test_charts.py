import pytest

from finmark.charts import bar_chart, pie_chart, line_chart, build_all_charts, setup_font


class TestCharts:
    def test_bar_chart(self, tmp_path):
        p = bar_chart([("公募基金", 10), ("理财子", 6)], "测试条形图", tmp_path / "bar.png")
        assert (tmp_path / "bar.png").stat().st_size > 1000

    def test_pie_chart(self, tmp_path):
        p = pie_chart([("产品营销", 5), ("投教宣传", 3)], "测试饼图", tmp_path / "pie.png")
        assert (tmp_path / "pie.png").stat().st_size > 1000

    def test_line_chart(self, tmp_path):
        series = [("2026-08-0%d" % d, d) for d in range(1, 8)]
        line_chart(series, "测试折线", tmp_path / "line.png")
        assert (tmp_path / "line.png").stat().st_size > 1000

    def test_empty_data_no_crash(self, tmp_path):
        bar_chart([], "空", tmp_path / "e1.png")
        pie_chart([], "空", tmp_path / "e2.png")
        line_chart([], "空", tmp_path / "e3.png")
        assert (tmp_path / "e1.png").exists()
        assert (tmp_path / "e2.png").exists()
        assert (tmp_path / "e3.png").exists()

    def test_chinese_font_setup(self):
        setup_font()  # 不抛异常即可（Windows 上有微软雅黑/黑体）
        import matplotlib.pyplot as plt
        assert plt.rcParams["axes.unicode_minus"] is False

    def test_build_all_charts(self, tmp_path):
        analysis = {
            "daily": [("2026-08-01", 3), ("2026-08-02", 5)],
            "monthly": [("2026-08", 8)],
            "by_institution_type": [("公募基金", 8)],
            "top_institutions": [("甲基金", 8)],
            "by_material_type": [("产品营销", 8)],
            "by_form": [("图文", 8)],
            "by_channel": [("官网", 8)],
        }
        paths = build_all_charts(analysis, tmp_path)
        assert len(paths) == 7
        for p in paths.values():
            import os
            assert os.path.exists(p)
