#!/usr/bin/env python
"""经系统 Python 跑 pytest，禁止 pyc 落盘并在结束后清理缓存。"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _candidate_commands():
    """优先当前解释器；Windows 上再尝试 py 启动器与其它 python。"""
    yield [sys.executable, "-m", "pytest"]
    if os.name == "nt":
        launcher = shutil.which("py")
        if launcher:
            yield [launcher, "-3", "-m", "pytest"]
    for name in ("python3", "python"):
        exe = shutil.which(name)
        if exe:
            yield [exe, "-m", "pytest"]


def main():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    rc = 1
    for cmd in _candidate_commands():
        try:
            # 先探测解释器可用且装了 pytest，避免把测试失败误判为环境不可用
            probe = subprocess.call(cmd + ["--version"], cwd=str(ROOT), env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if probe != 0:
                continue
            rc = subprocess.call(cmd, cwd=str(ROOT), env=env)
            break
        except OSError:
            continue  # 当前解释器不可启动子进程时尝试下一个候选
    for p in ROOT.rglob("__pycache__"):
        shutil.rmtree(p, ignore_errors=True)
    for p in ROOT.rglob("*.pyc"):
        try:
            p.unlink()
        except OSError:
            pass
    return rc


if __name__ == "__main__":
    sys.exit(main())
