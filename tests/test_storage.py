import json

import pytest

from finmark.models import Material
from finmark.storage import Storage, safe_filename


def make(title="标题", url="https://x.com/a", **kw):
    base = dict(title=title, url=url, institution="易方达基金", institution_type="fund",
                channel="official_site")
    base.update(kw)
    return Material(**base)


@pytest.fixture
def storage(tmp_path):
    s = Storage(tmp_path)
    yield s
    s.close()


class TestSafeFilename:
    def test_illegal_chars(self):
        assert safe_filename('a/b\\c:d*e?f"g<h>i|j') == "a_b_c_d_e_f_g_h_i_j"

    def test_truncate(self):
        assert len(safe_filename("长" * 200)) == 80

    def test_empty(self):
        assert safe_filename("") == "untitled"


class TestAddAndExists:
    def test_add_new(self, storage):
        assert storage.add(make()) is True
        assert storage.count() == 1

    def test_add_duplicate_url(self, storage):
        storage.add(make())
        assert storage.add(make(title="另一个标题")) is False
        assert storage.count() == 1

    def test_exists(self, storage):
        m = make()
        storage.add(m)
        assert storage.exists(m.fingerprint)

    def test_exists_content(self, storage):
        m = make(summary="某摘要")
        storage.add(m)
        assert storage.exists_content(m.content_hash)

    def test_status_filter(self, storage):
        storage.add(make(status="error"))
        assert storage.count(status="ok") == 0
        assert storage.count(status="error") == 1
        assert storage.count(status=None) == 1


class TestQuery:
    def test_query_by_type(self, storage):
        storage.add(make("A", "https://x.com/1", institution_type="fund"))
        storage.add(make("B", "https://x.com/2", institution_type="wmc",
                         institution="招银理财"))
        assert len(storage.query(institution_type="wmc")) == 1
        assert storage.query(institution_type="wmc")[0].institution == "招银理财"

    def test_query_since_until(self, storage):
        storage.add(make("旧", "https://x.com/1", publish_date="2026-01-05"))
        storage.add(make("新", "https://x.com/2", publish_date="2026-08-15"))
        assert len(storage.query(since="2026-06-01")) == 1
        assert len(storage.query(until="2026-06-01")) == 1
        assert len(storage.query(since="2026-01-01", until="2026-12-31")) == 2

    def test_query_limit(self, storage):
        for i in range(5):
            storage.add(make(f"T{i}", f"https://x.com/{i}"))
        assert len(storage.query(limit=3)) == 3

    def test_iter_all(self, storage):
        storage.add(make("A", "https://x.com/1"))
        storage.add(make("B", "https://x.com/2"))
        assert len(list(storage.iter_all())) == 2

    def test_distinct(self, storage):
        storage.add(make("A", "https://x.com/1", institution="甲基金"))
        storage.add(make("B", "https://x.com/2", institution="乙基金"))
        assert set(storage.distinct("institution")) == {"甲基金", "乙基金"}

    def test_distinct_rejects_bad_field(self, storage):
        with pytest.raises(ValueError):
            storage.distinct("payload")


class TestArchive:
    def test_archive_path_structure(self, storage):
        m = make(publish_date="2026-08-15")
        rel = storage.archive_path(m, ".json")
        parts = rel.parts
        assert parts[0] == "materials"
        assert parts[1] == "fund"
        assert parts[2] == "易方达基金"
        assert parts[3] == "2026-08"

    def test_archive_unknown_month(self, storage):
        m = make(publish_date="08/15")  # 非法格式归入 unknown（collected_at 会自动填充）
        rel = storage.archive_path(m, ".json")
        assert "unknown" in str(rel)

    def test_save_meta_writes_file(self, storage):
        m = make(publish_date="2026-08-15")
        storage.add(m)
        path = storage.save_meta(m)
        full = storage.root / path
        assert full.exists()
        data = json.loads(full.read_text(encoding="utf-8"))
        assert data["title"] == "标题"
        # local_path 回写库
        assert storage.query()[0].local_path == path

    def test_save_body_writes_bytes(self, storage):
        m = make(publish_date="2026-08-15")
        storage.add(m)
        path = storage.save_body(m, b"<html>body</html>", ".html")
        assert (storage.root / path).read_bytes() == b"<html>body</html>"

    def test_type_label(self, storage):
        assert storage.type_label("fund") == "公募基金"
