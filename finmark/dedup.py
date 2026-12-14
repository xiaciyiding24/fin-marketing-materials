"""去重：URL 指纹 + 内容哈希，批内去重 + 对库去重。"""
from __future__ import annotations


def filter_new(materials, storage=None, check_content=True):
    """返回 (new_list, dup_count)。批内去重始终生效；传入 storage 时对库去重。"""
    new, seen_fp, seen_ch = [], set(), set()
    dup = 0
    for m in materials:
        fp, ch = m.fingerprint, m.content_hash
        if fp in seen_fp or (check_content and ch in seen_ch):
            dup += 1
            continue
        if storage is not None:
            if storage.exists(fp) or (check_content and storage.exists_content(ch)):
                dup += 1
                continue
        seen_fp.add(fp)
        seen_ch.add(ch)
        new.append(m)
    return new, dup
