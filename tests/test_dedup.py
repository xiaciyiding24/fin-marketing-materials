from finmark.dedup import filter_new
from finmark.models import Material
from finmark.storage import Storage


def make(title, url, **kw):
    base = dict(title=title, url=url, institution="A", institution_type="fund",
                channel="official_site")
    base.update(kw)
    return Material(**base)


class TestInBatchDedup:
    def test_same_url_deduped(self):
        ms = [make("标题甲", "https://x.com/a"), make("标题乙", "https://x.com/a")]
        new, dup = filter_new(ms)
        assert len(new) == 1 and dup == 1

    def test_tracking_param_equivalence(self):
        ms = [make("标题甲", "https://x.com/a?utm_source=wx"),
              make("标题乙", "https://x.com/a")]
        new, dup = filter_new(ms)
        assert len(new) == 1

    def test_same_content_deduped(self):
        ms = [make("相同标题", "https://x.com/a"),
              make("相同标题", "https://x.com/b")]
        new, dup = filter_new(ms)
        assert len(new) == 1 and dup == 1

    def test_content_check_disabled(self):
        ms = [make("相同标题", "https://x.com/a"),
              make("相同标题", "https://x.com/b")]
        new, dup = filter_new(ms, check_content=False)
        assert len(new) == 2 and dup == 0

    def test_distinct_kept(self):
        ms = [make("甲", "https://x.com/a"), make("乙", "https://x.com/b")]
        new, dup = filter_new(ms)
        assert len(new) == 2 and dup == 0


class TestStorageDedup:
    def test_against_db(self, tmp_path):
        s = Storage(tmp_path)
        s.add(make("甲", "https://x.com/a"))
        new, dup = filter_new([make("乙", "https://x.com/a"),
                               make("丙", "https://x.com/c")], s)
        assert len(new) == 1 and dup == 1
        assert new[0].title == "丙"
        s.close()

    def test_content_hash_against_db(self, tmp_path):
        s = Storage(tmp_path)
        s.add(make("相同标题", "https://x.com/a"))
        new, dup = filter_new([make("相同标题", "https://x.com/other")], s)
        assert len(new) == 0 and dup == 1
        s.close()
