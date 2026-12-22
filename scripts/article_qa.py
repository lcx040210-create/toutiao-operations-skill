#!/usr/bin/env python3
"""今日头条 Markdown 文章发布前质检（纯标准库）。

只做本地文本检查，不登录、不发布、不抓取后台。
退出码：0 = 无 FAIL；1 = 存在 FAIL；2 = 参数或文件错误。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HANZI_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)

CLICKBAIT_WORDS = [
    "震惊", "惊呆", "速看", "必看", "不看后悔", "删前速看", "惊天",
    "炸了", "爆了", "出大事了", "万万没想到", "竟然是这样", "真相了",
    "所有人都", "全网都在", "紧急通知", "最后机会",
]

ABSOLUTE_PHRASES = [
    "百分之百", "100%", "绝对", "必然", "一定会", "永远", "所有人",
    "全部都", "无一例外", "唯一", "史上最", "全网第一", "彻底改变",
    "再也不", "注定", "毫无疑问",
]

# 把计划/传闻写成既定事实的高风险措辞。
DEFINITIVE_PATTERNS = [
    r"已(?:经)?正式上线", r"正式上线了", r"已(?:经)?上线",
    r"已(?:经)?开始收费", r"开始正式收费", r"正式收费了",
    r"已(?:经)?全面开放", r"全面收费", r"已(?:经)?官宣",
    r"确定(?:将于|在).{0,12}(?:上线|收费|发布)",
]

HEDGE_WORDS = [
    "传出", "据", "报道", "计划", "拟", "或将", "可能", "尚未",
    "未官宣", "暂未", "以官方", "待确认", "消息称",
]

SOURCE_WORDS = [
    "据", "报道", "官方", "公告", "来源", "数据显示", "统计",
    "发布会", "财报", "文件显示", "采访",
]

BOUNDARY_WORDS = [
    "尚未", "未官宣", "暂未", "以官方", "待确认", "仍需", "不确定",
    "截至", "目前", "现阶段",
]

NEGATION_BEFORE = ("未", "尚未", "没有", "不", "暂未", "并非")


def hanzi_count(text: str) -> int:
    return len(HANZI_RE.findall(text))


def compact_len(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def split_paragraphs(body: str) -> list[str]:
    paragraphs: list[str] = []
    for block in re.split(r"\n\s*\n", body):
        text = block.strip()
        if not text:
            continue
        # 去掉图片、链接目标和 Markdown 标记，只保留可读文本。
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
        text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"^[>\-*+]\s+", "", text, flags=re.MULTILINE)
        text = text.replace("**", "").replace("__", "").replace("`", "")
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            paragraphs.append(text)
    return paragraphs


def find_words(text: str, words: list[str]) -> list[str]:
    return [word for word in words if word in text]


def definitive_hits(text: str) -> list[str]:
    hits: list[str] = []
    for pattern in DEFINITIVE_PATTERNS:
        for match in re.finditer(pattern, text):
            prefix = text[max(0, match.start() - 6):match.start()]
            if any(prefix.endswith(neg) or neg in prefix for neg in NEGATION_BEFORE):
                continue
            hits.append(match.group(0))
    return sorted(set(hits))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查 Markdown 文章是否适合发布到今日头条")
    parser.add_argument("file", help="Markdown 文章路径，首个 # 标题作为文章标题")
    parser.add_argument("--min-chars", type=int, default=600,
                        help="正文最少汉字数（默认 600）")
    parser.add_argument("--max-title", type=int, default=30,
                        help="标题最多字数（默认 30，头条文章编辑器常用上限）")
    parser.add_argument("--max-paragraph", type=int, default=220,
                        help="单段建议最多字符数，超过记 WARN（默认 220）")
    args = parser.parse_args(argv)

    path = Path(args.file)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"FAIL 无法读取文件：{exc}", file=sys.stderr)
        return 2

    checks: list[tuple[str, str]] = []  # (level, message)

    title_match = TITLE_RE.search(raw)
    if title_match:
        title = title_match.group(1).strip().strip("*_`")
        body = raw[title_match.end():]
    else:
        title = ""
        body = raw
        checks.append(("FAIL", "未找到首个 # 标题"))

    title_len = compact_len(title)
    if title:
        if title_len < 2:
            checks.append(("FAIL", f"标题只有 {title_len} 字，少于 2 字"))
        elif title_len > args.max_title:
            checks.append(("FAIL", f"标题 {title_len} 字，超过上限 {args.max_title} 字"))
        else:
            checks.append(("PASS", f"标题 {title_len} 字，在 2–{args.max_title} 字内"))

    paragraphs = split_paragraphs(body)
    body_hanzi = hanzi_count(body)
    body_chars = compact_len(body)
    longest = max((compact_len(p) for p in paragraphs), default=0)

    if body_hanzi < args.min_chars:
        checks.append(("FAIL", f"正文汉字 {body_hanzi}，少于最低要求 {args.min_chars}"))
    else:
        checks.append(("PASS", f"正文汉字 {body_hanzi}，达到最低要求 {args.min_chars}"))

    if not paragraphs:
        checks.append(("FAIL", "正文没有可读段落"))
    elif len(paragraphs) < 4:
        checks.append(("WARN", f"正文只有 {len(paragraphs)} 段，结构可能过薄"))
    else:
        checks.append(("PASS", f"正文 {len(paragraphs)} 段"))

    long_paras = [compact_len(p) for p in paragraphs if compact_len(p) > args.max_paragraph]
    if long_paras:
        checks.append(("WARN",
                       f"{len(long_paras)} 段超过 {args.max_paragraph} 字"
                       f"（最长 {max(long_paras)} 字），手机阅读建议拆段"))
    else:
        checks.append(("PASS", f"最长段落 {longest} 字，未超过 {args.max_paragraph} 字"))

    clickbait = find_words(title, CLICKBAIT_WORDS)
    if clickbait:
        checks.append(("WARN", "标题疑似标题党词：" + "、".join(clickbait)))
    else:
        checks.append(("PASS", "标题未命中常见标题党词"))

    absolute = find_words(title + body, ABSOLUTE_PHRASES)
    if absolute:
        checks.append(("WARN", "绝对化表述需核实或改弱：" + "、".join(absolute)))
    else:
        checks.append(("PASS", "未命中常见绝对化表述"))

    full_text = title + "\n" + body
    hedged = bool(find_words(full_text, HEDGE_WORDS))
    definitive = definitive_hits(full_text)
    if definitive and hedged:
        checks.append(("WARN",
                       "文中既有传闻/计划边界，又出现既定事实措辞，逐处核对："
                       + "、".join(definitive)))
    elif definitive:
        checks.append(("WARN",
                       "出现已上线/已收费类既定事实措辞，确认已有官方依据："
                       + "、".join(definitive)))
    else:
        checks.append(("PASS", "未发现把未官宣事项写成已上线的措辞"))

    if find_words(body, SOURCE_WORDS):
        checks.append(("PASS", "正文包含来源/报道提示"))
    else:
        checks.append(("WARN", "正文缺少来源或报道边界提示，重要事实应注明出处"))

    rumor_like = find_words(full_text, ["传出", "计划", "拟", "或将", "消息称"])
    if rumor_like and not find_words(full_text, BOUNDARY_WORDS):
        checks.append(("WARN",
                       "涉及计划/传闻（" + "、".join(rumor_like)
                       + "）但未写明尚未官宣/以官方为准等边界"))
    elif rumor_like:
        checks.append(("PASS", "计划/传闻类信息已带不确定性边界"))

    print(f"文件：{path}")
    print(f"标题：{title or '（无）'}")
    print(f"统计：标题 {title_len} 字｜正文汉字 {body_hanzi}｜正文总字符 {body_chars}"
          f"｜段落 {len(paragraphs)}｜最长段落 {longest} 字")
    print("-" * 60)
    for level, message in checks:
        print(f"{level:<4} {message}")
    print("-" * 60)

    fails = sum(1 for level, _ in checks if level == "FAIL")
    warns = sum(1 for level, _ in checks if level == "WARN")
    if fails:
        print(f"结果：FAIL（{fails} 项失败，{warns} 项警告）——修复后再发布")
        return 1
    if warns:
        print(f"结果：WARN（0 项失败，{warns} 项警告）——人工确认警告后可发布")
        return 0
    print("结果：PASS——可进入发布前人工终检")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
