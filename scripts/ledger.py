#!/usr/bin/env python3
"""今日头条运营台账（纯标准库，CSV 存储）。

子命令：init / add-publish / add-metrics / add-revenue / report。
数据必须来自创作者后台回读后人工录入；本脚本不登录、不抓取、不发布。

数据文件（位于 --data-dir，默认 ./toutiao-data）：
  publish.csv  发布时间、标题、链接、状态、首发、备注
  metrics.csv  记录日期、标题、链接、展现、阅读、点击率、完读率、
               点赞、评论、收藏、转发、互动、涨粉、备注
  revenue.csv  记录日期、标题、链接、预估收益、已结算收益、备注

metrics/revenue 每行表示该日期录入的当日增量（或当日后台读数口径，
全程保持一致即可），report 按日期汇总。
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

FILES: dict[str, list[str]] = {
    "publish.csv": ["published_at", "title", "url", "status", "is_first_release", "note"],
    "metrics.csv": ["recorded_at", "title", "url", "impressions", "reads", "ctr",
                    "completion_rate", "likes", "comments", "favorites", "shares",
                    "interactions", "followers_change", "note"],
    "revenue.csv": ["recorded_at", "title", "url", "estimated_revenue",
                    "settled_revenue", "note"],
}


def ensure_files(data_dir: Path) -> list[str]:
    """创建缺失的 CSV（只写表头），绝不覆盖已有文件。返回新建文件名。"""
    data_dir.mkdir(parents=True, exist_ok=True)
    created: list[str] = []
    for name, fields in FILES.items():
        path = data_dir / name
        if path.exists():
            continue
        with path.open("w", newline="", encoding="utf-8") as fh:
            csv.DictWriter(fh, fieldnames=fields).writeheader()
        created.append(name)
    return created


def append_row(data_dir: Path, name: str, row: dict[str, object]) -> None:
    ensure_files(data_dir)
    fields = FILES[name]
    with (data_dir / name).open("a", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=fields).writerow(
            {field: row.get(field, "") for field in fields})


def read_rows(data_dir: Path, name: str) -> list[dict[str, str]]:
    path = data_dir / name
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def parse_day(value: str) -> str:
    """把日期/时间字符串归一为 YYYY-MM-DD，无法解析时原样返回前 10 位。"""
    text = (value or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                "%Y/%m/%d %H:%M", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text[:10]


def to_float(value: object) -> float:
    try:
        return float(str(value).strip().replace(",", "").rstrip("%") or 0)
    except (TypeError, ValueError):
        return 0.0


def fmt_num(value: float) -> str:
    if value == int(value):
        return f"{int(value):,}"
    return f"{value:,.2f}"


def cmd_init(args: argparse.Namespace) -> int:
    created = ensure_files(args.data_dir)
    if created:
        print(f"已在 {args.data_dir} 创建：{', '.join(created)}")
    else:
        print(f"{args.data_dir} 台账文件已存在，未覆盖任何文件")
    return 0


def cmd_add_publish(args: argparse.Namespace) -> int:
    append_row(args.data_dir, "publish.csv", {
        "published_at": args.published_at,
        "title": args.title,
        "url": args.url,
        "status": args.status,
        "is_first_release": "是" if args.first_release else "否",
        "note": args.note,
    })
    print(f"已记录发布：{args.title}")
    return 0


def cmd_add_metrics(args: argparse.Namespace) -> int:
    interactions = args.interactions
    if interactions is None:
        interactions = args.likes + args.comments + args.favorites + args.shares
    append_row(args.data_dir, "metrics.csv", {
        "recorded_at": args.recorded_at,
        "title": args.title,
        "url": args.url,
        "impressions": args.impressions,
        "reads": args.reads,
        "ctr": args.ctr,
        "completion_rate": args.completion_rate,
        "likes": args.likes,
        "comments": args.comments,
        "favorites": args.favorites,
        "shares": args.shares,
        "interactions": interactions,
        "followers_change": args.followers_change,
        "note": args.note,
    })
    print(f"已记录数据：{args.title}（阅读 {fmt_num(args.reads)}，互动 {fmt_num(interactions)}）")
    return 0


def cmd_add_revenue(args: argparse.Namespace) -> int:
    append_row(args.data_dir, "revenue.csv", {
        "recorded_at": args.recorded_at,
        "title": args.title,
        "url": args.url,
        "estimated_revenue": args.estimated,
        "settled_revenue": args.settled,
        "note": args.note,
    })
    print(f"已记录收益：{args.title}（预估 {args.estimated:.2f} 元，已结算 {args.settled:.2f} 元）")
    return 0


def build_report(data_dir: Path, only_date: str | None) -> str:
    publish = read_rows(data_dir, "publish.csv")
    metrics = read_rows(data_dir, "metrics.csv")
    revenue = read_rows(data_dir, "revenue.csv")

    days = sorted(
        {parse_day(r.get("published_at", "")) for r in publish}
        | {parse_day(r.get("recorded_at", "")) for r in metrics}
        | {parse_day(r.get("recorded_at", "")) for r in revenue}
    )
    days = [d for d in days if d]
    if only_date:
        days = [only_date]

    lines = ["# 今日头条运营台账汇总", ""]
    if not days:
        lines.append("暂无数据。先运行 init 并录入发布、数据与收益记录。")
        return "\n".join(lines) + "\n"

    totals = defaultdict(float)
    for day in days:
        day_publish = [r for r in publish if parse_day(r.get("published_at", "")) == day]
        day_metrics = [r for r in metrics if parse_day(r.get("recorded_at", "")) == day]
        day_revenue = [r for r in revenue if parse_day(r.get("recorded_at", "")) == day]

        reads = sum(to_float(r.get("reads")) for r in day_metrics)
        impressions = sum(to_float(r.get("impressions")) for r in day_metrics)
        interactions = sum(to_float(r.get("interactions")) for r in day_metrics)
        followers = sum(to_float(r.get("followers_change")) for r in day_metrics)
        estimated = sum(to_float(r.get("estimated_revenue")) for r in day_revenue)
        settled = sum(to_float(r.get("settled_revenue")) for r in day_revenue)

        totals["publish"] += len(day_publish)
        totals["reads"] += reads
        totals["impressions"] += impressions
        totals["interactions"] += interactions
        totals["followers"] += followers
        totals["estimated"] += estimated
        totals["settled"] += settled

        lines.append(f"## {day}")
        lines.append("")
        lines.append(f"- 发布：{len(day_publish)} 篇")
        for row in day_publish:
            first = "（首发）" if row.get("is_first_release") == "是" else ""
            url = row.get("url") or "无链接"
            lines.append(f"  - 《{row.get('title', '')}》{first} 状态：{row.get('status', '')} {url}")
        lines.append(f"- 展现：{fmt_num(impressions)}｜阅读：{fmt_num(reads)}"
                     f"｜互动：{fmt_num(interactions)}｜粉丝变化：{fmt_num(followers)}")
        lines.append(f"- 收益：预估 {estimated:.2f} 元｜已结算 {settled:.2f} 元（两者分开计）")

        if day_metrics:
            by_title: dict[str, float] = defaultdict(float)
            for row in day_metrics:
                by_title[row.get("title", "")] += to_float(row.get("reads"))
            best_title, best_reads = max(by_title.items(), key=lambda kv: kv[1])
            lines.append(f"- 最佳文章：《{best_title}》（阅读 {fmt_num(best_reads)}）")
        lines.append("")

    if len(days) > 1:
        lines.append("## 合计")
        lines.append("")
        lines.append(f"- 发布：{fmt_num(totals['publish'])} 篇｜展现：{fmt_num(totals['impressions'])}"
                     f"｜阅读：{fmt_num(totals['reads'])}｜互动：{fmt_num(totals['interactions'])}"
                     f"｜粉丝变化：{fmt_num(totals['followers'])}")
        lines.append(f"- 收益：预估 {totals['estimated']:.2f} 元｜已结算 {totals['settled']:.2f} 元")
        lines.append("")
    return "\n".join(lines)


def cmd_report(args: argparse.Namespace) -> int:
    ensure_files(args.data_dir)
    report = build_report(args.data_dir, args.date)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"汇总已写入 {args.output}")
    else:
        print(report, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="今日头条运营台账（CSV）")
    parser.add_argument("--data-dir", type=Path, default=Path("./toutiao-data"),
                        help="台账目录（默认 ./toutiao-data）")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="初始化台账 CSV（不覆盖已有文件）")

    p = sub.add_parser("add-publish", help="记录一篇发布")
    p.add_argument("--published-at", default=datetime.now().strftime("%Y-%m-%d %H:%M"),
                   help="发布时间，如 2026-12-22 23:33（默认当前时间）")
    p.add_argument("--title", required=True, help="文章标题")
    p.add_argument("--url", default="", help="文章链接")
    p.add_argument("--status", default="已发布", help="状态：已发布/审核中/未通过等")
    p.add_argument("--first-release", action="store_true", help="是否声明头条首发")
    p.add_argument("--note", default="", help="备注")

    m = sub.add_parser("add-metrics", help="记录一篇文章某日数据（来自后台回读）")
    m.add_argument("--recorded-at", default=date.today().isoformat(), help="记录日期 YYYY-MM-DD")
    m.add_argument("--title", required=True, help="文章标题")
    m.add_argument("--url", default="", help="文章链接")
    m.add_argument("--impressions", type=float, default=0, help="展现量")
    m.add_argument("--reads", type=float, default=0, help="阅读量")
    m.add_argument("--ctr", default="", help="点击率，如 5.2%%")
    m.add_argument("--completion-rate", default="", help="阅读完成率，如 38%%")
    m.add_argument("--likes", type=float, default=0, help="点赞")
    m.add_argument("--comments", type=float, default=0, help="评论")
    m.add_argument("--favorites", type=float, default=0, help="收藏")
    m.add_argument("--shares", type=float, default=0, help="转发")
    m.add_argument("--interactions", type=float, default=None,
                   help="互动总数（缺省自动按点赞+评论+收藏+转发计算）")
    m.add_argument("--followers-change", type=float, default=0, help="粉丝变化（可为负）")
    m.add_argument("--note", default="", help="备注")

    r = sub.add_parser("add-revenue", help="记录收益（预估与已结算分开）")
    r.add_argument("--recorded-at", default=date.today().isoformat(), help="记录日期 YYYY-MM-DD")
    r.add_argument("--title", default="", help="文章标题（账号级收益可留空）")
    r.add_argument("--url", default="", help="文章链接")
    r.add_argument("--estimated", type=float, default=0, help="预估收益（元）")
    r.add_argument("--settled", type=float, default=0, help="已结算收益（元）")
    r.add_argument("--note", default="", help="备注")

    rep = sub.add_parser("report", help="按日期生成 Markdown 汇总")
    rep.add_argument("--date", default=None, help="只汇总某日 YYYY-MM-DD（缺省全部日期）")
    rep.add_argument("--output", default=None, help="写入文件而非打印")

    args = parser.parse_args(argv)
    handlers = {
        "init": cmd_init,
        "add-publish": cmd_add_publish,
        "add-metrics": cmd_add_metrics,
        "add-revenue": cmd_add_revenue,
        "report": cmd_report,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
