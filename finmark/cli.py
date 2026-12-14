"""命令行入口：collect / analyze / report / package / all / sources / kb。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, registry_admin
from .analyze import full_analysis
from .charts import build_all_charts
from finmark.collectors___init__ import build_collectors
from .http import HttpClient
from finmark import kb_sync as kb_sync
from .package import build_deliverable, export_csv
from .pipeline import Pipeline
from .report import build_report
from .sources import SourceRegistry
from .storage import Storage


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="finmark",
        description="金融营销素材收集整理：公募基金/理财子/媒体/投教素材的采集、归档、分析与交付")
    p.add_argument("--config", default=None, help="sources.yaml 路径（默认包内 config）")
    p.add_argument("--out", default="output", help="输出根目录（默认 ./output）")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--types", nargs="*", default=None,
                        help="机构类型过滤: fund wmc bank insurance broker_am edu_platform "
                             "media regulator platform")
        sp.add_argument("--names", nargs="*", default=None, help="机构名过滤")
        sp.add_argument("--limit-sources", type=int, default=None, help="限制来源数（试运行）")
        sp.add_argument("--workers", type=int, default=4,
                        help="来源并行采集线程数（默认 4，1=串行）")

    sub.add_parser("collect", help="采集素材并归档")
    common(sub.choices["collect"])
    sub.choices["collect"].add_argument("--min-interval", type=float, default=2.0,
                                        help="单域最小请求间隔秒数")

    sub.add_parser("analyze", help="输出分析 JSON")
    sub.add_parser("report", help="生成 Word 分析报告")
    sub.choices["report"].add_argument("--max-rows", type=int, default=50)

    sub.add_parser("package", help="导出 CSV 并打 zip 交付包")
    sub.choices["package"].add_argument("--zip", default=None, help="zip 输出路径")

    sp_all = sub.add_parser("all", help="采集→分析→报告→打包 一键完成")
    common(sp_all)
    sp_all.add_argument("--min-interval", type=float, default=2.0)
    sp_all.add_argument("--max-rows", type=int, default=50)

    sp_src = sub.add_parser("sources", help="机构名单维护：list/add/remove/enable/disable")
    sp_src.add_argument("action", choices=["list", "add", "remove", "enable", "disable"])
    sp_src.add_argument("--name", default=None, help="机构名（add/remove/enable/disable 必填）")
    sp_src.add_argument("--type", default=None,
                        help="机构类型: fund wmc bank insurance broker_am edu_platform "
                             "media regulator platform（add 必填）")
    sp_src.add_argument("--url", default=None, help="起始 URL（add 必填）")
    sp_src.add_argument("--channel", default="official_site", help="渠道（默认 official_site）")
    sp_src.add_argument("--keywords", nargs="*", default=None, help="纳入关键词")
    sp_src.add_argument("--collector", default="web", choices=["web", "rss", "search"])

    sp_kb = sub.add_parser("kb", help="知识库维护：push/add-target/remove-target/list-targets/status")
    sp_kb.add_argument("action", choices=["push", "add-target", "remove-target",
                                          "list-targets", "status"])
    sp_kb.add_argument("--target", default="", help="只同步指定目标（push 可选）")
    sp_kb.add_argument("--name", default=None, help="目标名（add-target/remove-target 必填）")
    sp_kb.add_argument("--type", default=None,
                       help="目标类型: " + "/".join(kb_sync.adapters.TARGET_TYPES))
    sp_kb.add_argument("--path", default="", help="本地目标目录（markdown/obsidian/json/csv）")
    sp_kb.add_argument("--option", action="append", default=None,
                       help="目标选项 key=value（可重复，如 dataset_id=xxx notebook_id=yyy）")
    sp_kb.add_argument("--max-cards", type=int, default=300, help="单轮素材卡写入上限")

    # v1.4.0: 全局参数允许写在子命令之后（SKILL.md 快速示例的写法）
    # 用 SUPPRESS 避免未显式传入时覆盖子命令之前已解析的全局值
    for sp in sub.choices.values():
        sp.add_argument("--config", default=argparse.SUPPRESS,
                        help="sources.yaml 路径（默认包内 config）")
        sp.add_argument("--out", default=argparse.SUPPRESS,
                        help="输出根目录（默认 ./output）")
    return p


def _open(args):
    # 合并用户名单（config/user_sources.yaml）：增删启停必须在采集链路生效
    reg = SourceRegistry.load_merged(args.config)
    storage = Storage(Path(args.out))
    return reg, storage


def cmd_collect(args) -> int:
    reg, storage = _open(args)
    http = HttpClient(min_interval=args.min_interval)
    pipe = Pipeline(reg, build_collectors(http), storage)
    stats = pipe.run(types=args.types, names=args.names, limit_sources=args.limit_sources, workers=args.workers)
    print(json.dumps(stats.to_dict(), ensure_ascii=False, indent=2))
    storage.close()
    return 0


def cmd_analyze(args) -> int:
    _, storage = _open(args)
    result = full_analysis(storage)
    # 序列化前把元组转列表
    text = json.dumps(result, ensure_ascii=False, indent=2, default=list)
    out = Path(args.out) / "analysis.json"
    out.write_text(text, encoding="utf-8")
    print(text)
    storage.close()
    return 0


def cmd_report(args) -> int:
    _, storage = _open(args)
    out = Path(args.out) / "金融营销素材分析报告.docx"
    path = build_report(storage, out, charts_dir=Path(args.out) / "charts",
                        max_detail_rows=args.max_rows)
    print(f"报告已生成: {path}")
    storage.close()
    return 0


def cmd_package(args) -> int:
    _, storage = _open(args)
    out_zip = args.zip or str(Path(args.out) / "金融营销素材交付包.zip")
    report = Path(args.out) / "金融营销素材分析报告.docx"
    res = build_deliverable(storage, out_zip,
                            report_path=report if report.exists() else None)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    storage.close()
    return 0


def cmd_all(args) -> int:
    reg, storage = _open(args)
    http = HttpClient(min_interval=args.min_interval)
    pipe = Pipeline(reg, build_collectors(http), storage)
    stats = pipe.run(types=args.types, names=args.names, limit_sources=args.limit_sources, workers=args.workers)
    print(f"采集完成: 来源 {stats.sources_ok}/{stats.sources_total} 成功, "
          f"新入库 {stats.new} 条, 重复 {stats.dup} 条, 错误 {len(stats.errors)} 个")
    # v1.4.0: 一键流程同样持久化 analysis.json，与文档输出目录结构一致
    analysis = full_analysis(storage)
    (Path(args.out) / "analysis.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2, default=list), encoding="utf-8")
    report = build_report(storage, Path(args.out) / "金融营销素材分析报告.docx",
                          charts_dir=Path(args.out) / "charts", max_detail_rows=args.max_rows)
    print(f"报告已生成: {report}")
    res = build_deliverable(storage, Path(args.out) / "金融营销素材交付包.zip",
                            report_path=report)
    print(f"交付包已生成: {res['zip']}")
    storage.close()
    return 0


def cmd_sources(args) -> int:
    if args.action == "list":
        rows = registry_admin.list_status(args.config)
        enabled = sum(1 for r in rows if r[3])
        print(f"机构名单：共 {len(rows)} 家（启用 {enabled} / 停用 {len(rows) - enabled}）")
        for name, type_, origin, on in rows:
            mark = "✅" if on else "⛔"
            print(f"  {mark} {name}  [{type_}]  ({origin})")
        return 0
    if not args.name:
        print("❌ 需要 --name", file=sys.stderr)
        return 2
    if args.action == "add":
        if not args.type or not args.url:
            print("❌ add 需要 --type 和 --url", file=sys.stderr)
            return 2
        res = registry_admin.add_institution(args.name, args.type, args.url,
                                             channel=args.channel, keywords=args.keywords,
                                             collector=args.collector)
    elif args.action == "remove":
        res = registry_admin.remove_institution(args.name)
    else:
        res = registry_admin.set_enabled(args.name, args.action == "enable")
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("success") else 1


def _parse_options(pairs) -> dict:
    opts = {}
    for item in pairs or []:
        if "=" not in item:
            raise ValueError(f"--option 需要 key=value 格式：{item}")
        k, v = item.split("=", 1)
        opts[k.strip()] = v.strip()
    return opts


def cmd_kb(args) -> int:
    storage = Storage(Path(args.out))
    try:
        if args.action == "add-target":
            if not args.name or not args.type:
                print("❌ add-target 需要 --name 和 --type", file=sys.stderr)
                return 2
            try:
                opts = _parse_options(args.option)
            except ValueError as e:
                print(f"❌ {e}", file=sys.stderr)
                return 2
            res = kb_sync.add_target(storage, args.name, args.type,
                                     path=args.path, options=opts)
            print(json.dumps(res, ensure_ascii=False))
            return 0 if res.get("success") else 1
        if args.action == "remove-target":
            if not args.name:
                print("❌ remove-target 需要 --name", file=sys.stderr)
                return 2
            res = kb_sync.remove_target(storage, args.name)
            print(json.dumps(res, ensure_ascii=False))
            return 0 if res.get("success") else 1
        if args.action == "list-targets":
            print(json.dumps(kb_sync.list_targets(storage), ensure_ascii=False, indent=2))
            return 0
        if args.action == "status":
            print(json.dumps(kb_sync.status(storage), ensure_ascii=False, indent=2))
            return 0
        res = kb_sync.sync(storage, target=args.target, max_cards=args.max_cards)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res.get("success") else 1
    finally:
        storage.close()


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return {"collect": cmd_collect, "analyze": cmd_analyze, "report": cmd_report,
            "package": cmd_package, "all": cmd_all,
            "sources": cmd_sources, "kb": cmd_kb}[args.cmd](args)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.exit(main())
