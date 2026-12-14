"""测试基建：禁字节码落盘 + 启动/收尾双重清理缓存残留。"""
import os
import shutil
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent

# 会话开始时间戳：交付守卫用它过滤"本次会话内被强制生成"的产物
os.environ["FINMARK_SESSION_START"] = str(time.time())


def _clean_caches():
    for p in ROOT.rglob("__pycache__"):
        shutil.rmtree(p, ignore_errors=True)
    for p in ROOT.rglob("*.pyc"):
        try:
            p.unlink()
        except OSError:
            pass
    for p in ROOT.rglob(".pytest_cache"):
        shutil.rmtree(p, ignore_errors=True)


# 启动清理：删历史残留（此刻 conftest 自身刚被写入的 pyc 也一并删掉）
_clean_caches()


def pytest_sessionfinish(session, exitstatus):
    """会话收尾兜底：直跑 `py -m pytest` 场景本次运行新生成的字节码。"""
    _clean_caches()
