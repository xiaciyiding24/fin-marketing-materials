#!/usr/bin/env python
"""fin-marketing-materials 一键入口：采集→分析→Word报告→zip交付包。

用法：
  python scripts/run_collection.py all --out output
  python scripts/run_collection.py collect --types fund wmc --limit-sources 5
  python scripts/run_collection.py report --out output
  python scripts/run_collection.py package --out output
"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # CLI 直跑也不落 pyc
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from finmark.cli import main

if __name__ == "__main__":
    sys.exit(main())
