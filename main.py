#!/usr/bin/env python3
"""Article finisher: fact-check / consistency checker for Markdown drafts.

Offline, standard library only. It does NOT verify facts against the web;
it flags claims that need a source, broken link formats, notation
inconsistencies and heading-structure problems so a human can finish
the article safely. All bundled sample data is fictional.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# Strong / absolute expressions that need evidence nearby.
ASSERTIVE_PATTERNS = [
    r"必ず", r"絶対に?", r"間違いなく", r"100\s*%", r"証明され", r"断言",
    r"誰でも", r"確実に", r"世界一", r"日本一", r"No\.?\s*1",
    r"\balways\b", r"\bnever\b", r"\bguaranteed?\b", r"\bproven\b",
    r"\beveryone\b", r"\bthe best\b",
]
ASSERTIVE_RE = re.compile("|".join(ASSERTIVE_PATTERNS), re.IGNORECASE)

# Numeric claims: percentages, money, counts, multipliers, years with stats.
NUMERIC_RE = re.compile(
    r"\d[\d,]*(?:\.\d+)?\s*(?:%|％|円|ドル|人|件|倍|時間|分|日|か月|ヶ月|年|万|億|"
    r"users?|people|times|hours?|days?|yen|dollars?)"
    r"|[$¥]\s*\d[\d,]*(?:\.\d+)?",
    re.IGNORECASE,
)

# A line counts as "sourced" if it contains a link, footnote or source note.
SOURCE_RE = re.compile(r"https?://|\[[^\]]+\]\([^)]+\)|\[\^\d+\]|出典|参考[:：]|source[:：]",
                       re.IGNORECASE)

LINK_RE = re.compile(r"!?\[([^\]]*)\]\(([^)]*)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s*(.*?)\s*$")

# Notation variant groups: if 2+ variants of one group appear, flag it.
VARIANT_GROUPS = [
    ["ユーザー", "ユーザ"],
    ["サーバー", "サーバ"],
    ["ウェブサイト", "Webサイト", "webサイト", "ホームページ"],
    ["できる", "出来る"],
    ["ください", "下さい"],
    ["いたします", "致します"],
    ["および", "及び"],
    ["たとえば", "例えば"],
    ["AIエージェント", "AI エージェント"],
    ["eメール", "Eメール", "メールアドレス"],
    ["Wi-Fi", "WiFi", "wifi"],
    ["smartphone", "スマートフォン", "スマホ"],
]


@dataclass
class Issue:
    line: int          # 1-based; 0 = whole document
    kind: str          # assertive / numeric / link / notation / heading
    excerpt: str
    suggestion: str
    needs_source: bool = False


def _excerpt(line: str, limit: int = 80) -> str:
    text = line.strip()
    return text if len(text) <= limit else text[:limit] + "…"


def check_claims(lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    in_code = False
    for i, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or not line.strip() or line.lstrip().startswith("#"):
            continue
        sourced = bool(SOURCE_RE.search(line))

        m = ASSERTIVE_RE.search(line)
        if m and not sourced:
            issues.append(Issue(
                i, "断定表現", _excerpt(line),
                f"「{m.group(0)}」は強い断定です。根拠（出典リンク・調査名・条件）を添えるか、"
                "「〜の傾向がある」等へ弱めてください。",
                needs_source=True))

        nums = NUMERIC_RE.findall(line)
        if nums and not sourced:
            shown = "、".join(dict.fromkeys(n.strip() for n in nums))[:60]
            issues.append(Issue(
                i, "数値主張", _excerpt(line),
                f"数値（{shown}）に出典がありません。調査元・対象・時点を明記してください。",
                needs_source=True))
    return issues


def check_links(lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for i, line in enumerate(lines, start=1):
        for text, url in LINK_RE.findall(line):
            url = url.strip()
            if not url:
                issues.append(Issue(i, "リンク形式", _excerpt(line),
                                    f"リンク「{text}」のURLが空です。URLを入れるかリンク記法を外してください。"))
            elif url.startswith(("htp://", "htps://", "www.")):
                issues.append(Issue(i, "リンク形式", _excerpt(line),
                                    f"URL「{url}」の形式が不正です（スキーム誤記/欠落）。https:// から書いてください。"))
            elif " " in url:
                issues.append(Issue(i, "リンク形式", _excerpt(line),
                                    f"URL「{url}」に空白が含まれています。エンコードするかURLを修正してください。"))
            elif not re.match(r"^(https?://|mailto:|#|/|\./|\.\./)", url):
                issues.append(Issue(i, "リンク形式", _excerpt(line),
                                    f"URL「{url}」にスキームがありません。https:// を付けるか相対パスか確認してください。"))
            if text.strip() in ("こちら", "ここ", "click here", "here", "link"):
                issues.append(Issue(i, "リンク形式", _excerpt(line),
                                    f"リンク文言「{text}」は内容が分かりません。リンク先の内容が分かる文言にしてください。"))
        # Bare malformed URLs outside link syntax
        for bad in re.findall(r"(?<!\()\bhtps?://[^\s)]+", line):
            issues.append(Issue(i, "リンク形式", _excerpt(line),
                                f"URL「{bad}」のスキームが誤っています。https:// の誤記ではないか確認してください。"))
    return issues


def check_notation(text: str, lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    for group in VARIANT_GROUPS:
        counts = {variant: text.count(variant) for variant in group}
        used = {v: c for v, c in counts.items() if c > 0}
        # Avoid double counting ユーザ inside ユーザー etc.
        if "ユーザー" in used and "ユーザ" in used:
            used["ユーザ"] -= used["ユーザー"]
            if used["ユーザ"] <= 0:
                del used["ユーザ"]
        if "サーバー" in used and "サーバ" in used:
            used["サーバ"] -= used["サーバー"]
            if used["サーバ"] <= 0:
                del used["サーバ"]
        if len(used) >= 2:
            detail = "、".join(f"「{v}」{c}回" for v, c in sorted(used.items(), key=lambda kv: -kv[1]))
            first_line = min(
                (i for i, line in enumerate(lines, start=1)
                 if any(v in line for v in used)), default=0)
            issues.append(Issue(
                first_line, "表記ゆれ", detail,
                "同一記事内で表記が混在しています。どちらかに統一してください（多い方に寄せるのが安全です）。"))
    return issues


def check_headings(lines: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    headings: list[tuple[int, int, str]] = []
    in_code = False
    for i, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = HEADING_RE.match(line)
        if m and line.lstrip().startswith("#"):
            headings.append((i, len(m.group(1)), m.group(2).strip()))

    if not headings:
        return [Issue(0, "見出し構造", "（見出しなし）",
                      "見出しがありません。H1タイトルとH2セクションで構造を作ってください。")]

    h1 = [h for h in headings if h[1] == 1]
    if not h1:
        issues.append(Issue(headings[0][0], "見出し構造", _excerpt(lines[headings[0][0] - 1]),
                            "H1（記事タイトル）がありません。冒頭にH1を1つ置いてください。"))
    if len(h1) > 1:
        for line_no, _lvl, title in h1[1:]:
            issues.append(Issue(line_no, "見出し構造", f"# {title}",
                                "H1が複数あります。タイトル以外はH2以下に下げてください。"))

    prev_level = headings[0][1]
    for line_no, level, title in headings:
        if not title:
            issues.append(Issue(line_no, "見出し構造", "#" * level,
                                "空の見出しです。タイトルを入れるか削除してください。"))
        if level > prev_level + 1:
            issues.append(Issue(line_no, "見出し構造", f"{'#' * level} {title}",
                                f"見出しレベルがH{prev_level}からH{level}へ飛んでいます。"
                                f"H{prev_level + 1}を挟むかレベルを直してください。"))
        if len(title) > 60:
            issues.append(Issue(line_no, "見出し構造", _excerpt(title),
                                "見出しが長すぎます（60文字超）。要点だけに絞ってください。"))
        prev_level = level
    return issues


def analyse(text: str) -> list[Issue]:
    lines = text.splitlines()
    issues = (check_claims(lines) + check_links(lines)
              + check_notation(text, lines) + check_headings(lines))
    return sorted(issues, key=lambda x: (x.line == 0, x.line, x.kind))


def report_markdown(issues: list[Issue], source_name: str) -> str:
    counts = Counter(i.kind for i in issues)
    needs_source = sum(1 for i in issues if i.needs_source)
    lines = ["# 記事仕上げチェックレポート", "",
             f"- 対象: `{source_name}`（サンプル原稿は架空です）",
             f"- 検出件数: {len(issues)}件（うち要出典フラグ: {needs_source}件）",
             "- 注意: 本ツールは外部の事実確認は行いません。主張ごとに「要出典」フラグを立て、"
             "人間が出典を確認・追加するための補助です。", "",
             "## 種別サマリー", "", "| 種別 | 件数 |", "|---|---:|"]
    for kind in ["断定表現", "数値主張", "リンク形式", "表記ゆれ", "見出し構造"]:
        lines.append(f"| {kind} | {counts.get(kind, 0)} |")

    lines += ["", "## 修正チェックリスト", ""]
    if not issues:
        lines.append("- [x] 検出なし。この観点では問題は見つかりませんでした。")
    for issue in issues:
        flag = "【要出典】" if issue.needs_source else ""
        where = f"{issue.line}行目" if issue.line else "全体"
        lines += [f"- [ ] {flag}**{issue.kind}**（{where}）: {issue.excerpt}",
                  f"  - 対応: {issue.suggestion}"]
    lines.append("")
    return "\n".join(lines)


def write_checklist_csv(issues: list[Issue], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["line", "kind", "needs_source", "excerpt", "suggestion", "done"])
        for issue in issues:
            writer.writerow([issue.line, issue.kind,
                             "要出典" if issue.needs_source else "",
                             issue.excerpt, issue.suggestion, ""])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fact-check / consistency checker for Markdown drafts")
    parser.add_argument("article", nargs="?", default="sample/article.md",
                        help="Markdown article path (default: sample/article.md)")
    parser.add_argument("--out", default="output", help="output directory")
    args = parser.parse_args(argv)

    article_path = Path(args.article)
    text = article_path.read_text(encoding="utf-8")
    issues = analyse(text)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "report.md"
    checklist_path = out_dir / "checklist.csv"
    report_path.write_text(report_markdown(issues, article_path.name), encoding="utf-8")
    write_checklist_csv(issues, checklist_path)

    counts = Counter(i.kind for i in issues)
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"
    print(f"checked {article_path}: {len(issues)} issues ({summary})")
    print(f"report -> {report_path}, checklist -> {checklist_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
