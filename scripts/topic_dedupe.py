#!/usr/bin/env python3
"""选题去重检查（纯标准库）。

读取候选选题与已发布标题，用字符二元组（bigram）Jaccard 相似度
找出每个选题最相似的历史标题并给出重复风险。

输入格式自动识别：
  - CSV：优先取 title/标题/topic/选题/name 列，否则取第一列；
  - Markdown：取标题行、列表项、表格第一列；
  - 纯文本：每行一个标题。

用法：
  python3 scripts/topic_dedupe.py topics.csv published.csv
  python3 scripts/topic_dedupe.py topics.md published.md --threshold 0.45
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

TITLE_COLUMNS = ["title", "标题", "topic", "选题", "name", "名称", "headline"]


def clean_title(text: str) -> str:
    text = text.strip().strip("|").strip()
    text = re.sub(r"^\d+[.、)]\s*", "", text)
    text = re.sub(r"[*_`#>]", "", text)
    return text.strip(" 《》\"'“”‘’")


def read_csv_titles(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return []
    header = [c.strip().lower() for c in rows[0]]
    col = 0
    start = 0
    for name in TITLE_COLUMNS:
        if name.lower() in header:
            col = header.index(name.lower())
            start = 1
            break
    titles = []
    for row in rows[start:]:
        if len(row) > col:
            title = clean_title(row[col])
            if title:
                titles.append(title)
    return titles


def read_markdown_titles(path: Path) -> list[str]:
    titles: list[str] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        text = line.strip()
        if not text:
            continue
        if text.startswith("|"):
            cells = [c.strip() for c in text.strip("|").split("|")]
            if not cells or set(cells[0]) <= set("-: "):
                continue
            if cells[0].lower() in TITLE_COLUMNS or cells[0] in ("日期", "date"):
                continue
            # 表格首列常是日期时，取第一个像标题的单元格。
            candidate = cells[0]
            if re.fullmatch(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", candidate) and len(cells) > 1:
                candidate = cells[1]
            title = clean_title(candidate)
        elif re.match(r"^#{1,6}\s+", text):
            title = clean_title(re.sub(r"^#{1,6}\s+", "", text))
            if title in ("已发布", "已发布标题", "选题", "候选选题", "标题", "历史标题"):
                continue
        elif re.match(r"^[-*+]\s+", text):
            title = clean_title(re.sub(r"^[-*+]\s+", "", text))
        elif path.suffix.lower() in (".txt", ".text"):
            title = clean_title(text)
        else:
            continue
        if title:
            titles.append(title)
    return titles


def read_titles(path: Path) -> list[str]:
    if path.suffix.lower() == ".csv":
        return read_csv_titles(path)
    return read_markdown_titles(path)


def normalize(text: str) -> str:
    return re.sub(r"[^0-9a-z\u3400-\u4dbf\u4e00-\u9fff]+", "", text.lower())


def bigrams(text: str) -> set[str]:
    normalized = normalize(text)
    if len(normalized) < 2:
        return set(normalized)
    return {normalized[i:i + 2] for i in range(len(normalized) - 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def risk_label(score: float, threshold: float) -> str:
    if score >= threshold:
        return "高"
    if score >= threshold * 0.6:
        return "中"
    return "低"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="选题与已发布标题去重检查")
    parser.add_argument("topics", help="候选选题文件（CSV/Markdown/纯文本）")
    parser.add_argument("published", help="已发布标题文件（CSV/Markdown/纯文本）")
    parser.add_argument("--threshold", type=float, default=0.5,
                        help="高重复风险阈值，0–1（默认 0.5）")
    parser.add_argument("--fail-on-duplicate", action="store_true",
                        help="任一选题达到高风险时以非零退出")
    args = parser.parse_args(argv)

    try:
        topics = read_titles(Path(args.topics))
        published = read_titles(Path(args.published))
    except OSError as exc:
        print(f"无法读取输入文件：{exc}", file=sys.stderr)
        return 2

    if not topics:
        print("候选选题为空，未做检查。", file=sys.stderr)
        return 2
    if not published:
        print("已发布标题为空，全部选题无历史重复。")
        for topic in topics:
            print(f"低  0.000  {topic}  ←（无历史标题）")
        return 0

    published_grams = [(title, bigrams(title)) for title in published]
    print(f"候选选题 {len(topics)} 个｜已发布标题 {len(published)} 个｜高风险阈值 {args.threshold:.2f}")
    print("-" * 72)
    high = 0
    for topic in topics:
        grams = bigrams(topic)
        best_title, best_score = "", 0.0
        for title, title_grams in published_grams:
            score = jaccard(grams, title_grams)
            if score > best_score:
                best_title, best_score = title, score
        label = risk_label(best_score, args.threshold)
        if label == "高":
            high += 1
        similar = f"《{best_title}》" if best_score > 0 else "（无相似标题）"
        print(f"{label}  {best_score:.3f}  {topic}  ← 最相似：{similar}")
    print("-" * 72)
    print(f"高重复风险 {high} 个。分数为字符二元组 Jaccard，仅作提醒，"
          "同题有新事实/新角度时人工判断。")
    if high and args.fail_on_duplicate:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
