"""存储层：SQLite 索引 + 文件归档。"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from .models import Material, InstitutionType

SCHEMA = """
CREATE TABLE IF NOT EXISTS materials (
    fingerprint   TEXT PRIMARY KEY,
    content_hash  TEXT,
    title         TEXT NOT NULL,
    url           TEXT NOT NULL,
    institution   TEXT NOT NULL,
    institution_type TEXT NOT NULL,
    channel       TEXT NOT NULL,
    material_type TEXT NOT NULL,
    material_form TEXT NOT NULL,
    publish_date  TEXT,
    collected_at  TEXT NOT NULL,
    summary       TEXT,
    local_path    TEXT,
    tags          TEXT,
    status        TEXT DEFAULT 'ok',
    error         TEXT,
    payload       TEXT
);
CREATE INDEX IF NOT EXISTS idx_inst ON materials(institution);
CREATE INDEX IF NOT EXISTS idx_itype ON materials(institution_type);
CREATE INDEX IF NOT EXISTS idx_mtype ON materials(material_type);
CREATE INDEX IF NOT EXISTS idx_pdate ON materials(publish_date);
"""

_ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def safe_filename(name: str, max_len: int = 80) -> str:
    name = _ILLEGAL.sub("_", (name or "").strip()).strip(" .")
    return (name[:max_len] or "untitled")


class Storage:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "materials").mkdir(exist_ok=True)
        self.db_path = self.root / "index.db"
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ---------------- 写入 ----------------
    def add(self, m: Material) -> bool:
        """入库；URL 指纹重复返回 False。"""
        try:
            self.conn.execute(
                """INSERT INTO materials
                   (fingerprint, content_hash, title, url, institution, institution_type,
                    channel, material_type, material_form, publish_date, collected_at,
                    summary, local_path, tags, status, error, payload)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (m.fingerprint, m.content_hash, m.title, m.url, m.institution,
                 m.institution_type, m.channel, m.material_type, m.material_form,
                 m.publish_date, m.collected_at, m.summary, m.local_path,
                 json.dumps(m.tags, ensure_ascii=False), m.status, m.error,
                 json.dumps(m.to_dict(), ensure_ascii=False)),
            )
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def exists(self, fingerprint: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM materials WHERE fingerprint=?",
                                (fingerprint,)).fetchone()
        return row is not None

    def exists_content(self, content_hash: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM materials WHERE content_hash=? LIMIT 1",
                                (content_hash,)).fetchone()
        return row is not None

    # ---------------- 归档 ----------------
    def archive_path(self, m: Material, ext: str = ".json") -> Path:
        """归档路径：materials/<机构类型>/<机构>/<YYYY-MM>/<标题>.<ext>"""
        month = (m.publish_date or m.collected_at or "0000")[:7].replace("/", "-")
        safe_month = month if re.match(r"^\d{4}-\d{2}$", month) else "unknown"
        return (Path("materials") / m.institution_type / safe_filename(m.institution, 40)
                / safe_month / (safe_filename(m.title) + ext))

    def save_meta(self, m: Material) -> str:
        rel = self.archive_path(m, ".json")
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(m.to_dict(), ensure_ascii=False, indent=2),
                     encoding="utf-8")
        m.local_path = str(rel).replace("\\", "/")
        self._update_local_path(m)
        return m.local_path

    def save_body(self, m: Material, content: bytes, ext: str = ".html") -> str:
        rel = self.archive_path(m, ext)
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        m.local_path = str(rel).replace("\\", "/")
        self._update_local_path(m)
        return m.local_path

    def _update_local_path(self, m: Material):
        self.conn.execute("UPDATE materials SET local_path=?, payload=? WHERE fingerprint=?",
                          (m.local_path, json.dumps(m.to_dict(), ensure_ascii=False),
                           m.fingerprint))
        self.conn.commit()

    # ---------------- 查询 ----------------
    def query(self, institution_type=None, institution=None, material_type=None,
              channel=None, since=None, until=None, status="ok", limit=1000) -> list:
        sql = "SELECT payload FROM materials WHERE 1=1"
        args = []
        if status:
            sql += " AND status=?"; args.append(status)
        if institution_type:
            sql += " AND institution_type=?"; args.append(institution_type)
        if institution:
            sql += " AND institution=?"; args.append(institution)
        if material_type:
            sql += " AND material_type=?"; args.append(material_type)
        if channel:
            sql += " AND channel=?"; args.append(channel)
        if since:
            sql += " AND publish_date>=?"; args.append(since)
        if until:
            sql += " AND publish_date<=?"; args.append(until)
        sql += " ORDER BY publish_date DESC, collected_at DESC LIMIT ?"
        args.append(limit)
        return [Material.from_dict(json.loads(r["payload"]))
                for r in self.conn.execute(sql, args)]

    def iter_all(self, status=None):
        sql = "SELECT payload FROM materials"
        args = []
        if status:
            sql += " WHERE status=?"; args.append(status)
        for r in self.conn.execute(sql, args):
            yield Material.from_dict(json.loads(r["payload"]))

    def count(self, status="ok") -> int:
        if status:
            return self.conn.execute(
                "SELECT COUNT(*) c FROM materials WHERE status=?", (status,)).fetchone()["c"]
        return self.conn.execute("SELECT COUNT(*) c FROM materials").fetchone()["c"]

    def distinct(self, field_name: str) -> list:
        allowed = {"institution", "institution_type", "channel", "material_type",
                   "material_form", "publish_date"}
        if field_name not in allowed:
            raise ValueError(f"不允许的字段: {field_name}")
        rows = self.conn.execute(
            f"SELECT DISTINCT {field_name} v FROM materials WHERE status='ok'").fetchall()
        return sorted(r["v"] for r in rows if r["v"])

    def type_label(self, type_value: str) -> str:
        return InstitutionType(type_value).label
