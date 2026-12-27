import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main as finisher  # noqa: E402


def kinds(text):
    return [i.kind for i in finisher.analyse(text)]


class TestClaims(unittest.TestCase):
    def test_assertive_without_source_flagged(self):
        issues = finisher.analyse("# 題\n\n誰でも必ず成功します。\n")
        flagged = [i for i in issues if i.kind == "断定表現"]
        self.assertEqual(len(flagged), 1)
        self.assertTrue(flagged[0].needs_source)

    def test_numeric_without_source_flagged(self):
        issues = finisher.analyse("# 題\n\n利用者の78%が改善したと回答しています。\n")
        self.assertIn("数値主張", [i.kind for i in issues])

    def test_sourced_numeric_not_flagged(self):
        text = "# 題\n\n利用者は約100万人です（出典: ○○調査2025）。\n"
        self.assertNotIn("数値主張", kinds(text))

    def test_code_block_ignored(self):
        text = "# 題\n\n```\n必ず100%成功\n```\n"
        self.assertNotIn("断定表現", kinds(text))


class TestLinks(unittest.TestCase):
    def test_empty_and_malformed_links(self):
        text = "# 題\n\n[詳細]() と [ガイド](htp://example.com) と [公式](https://example.com)\n"
        link_issues = [i for i in finisher.analyse(text) if i.kind == "リンク形式"]
        self.assertGreaterEqual(len(link_issues), 2)

    def test_vague_link_text(self):
        text = "# 題\n\n詳しくは[こちら](https://example.com/guide)へ。\n"
        self.assertIn("リンク形式", kinds(text))


class TestNotation(unittest.TestCase):
    def test_variant_mix_flagged(self):
        text = "# 題\n\nユーザーの声。ユーザも増えています。\n"
        self.assertIn("表記ゆれ", kinds(text))

    def test_consistent_notation_ok(self):
        text = "# 題\n\nユーザーの声。ユーザーの満足度。\n"
        self.assertNotIn("表記ゆれ", kinds(text))


class TestHeadings(unittest.TestCase):
    def test_missing_h1_and_level_skip(self):
        text = "## セクション\n\n本文。\n\n#### 深い見出し\n\n本文。\n"
        heading_issues = [i for i in finisher.analyse(text) if i.kind == "見出し構造"]
        self.assertGreaterEqual(len(heading_issues), 2)

    def test_multiple_h1(self):
        text = "# 題1\n\n## 節\n\n# 題2\n"
        self.assertIn("見出し構造", kinds(text))

    def test_clean_article_has_no_issues(self):
        text = ("# 題\n\n## 節\n\n"
                "在宅ワークの工夫を紹介します。詳しくは[公式ガイド](https://example.com/guide)をご覧ください。\n")
        self.assertEqual(finisher.analyse(text), [])


class TestReport(unittest.TestCase):
    def test_report_contains_checklist_and_flag(self):
        issues = finisher.analyse("# 題\n\n必ず成功します。\n")
        report = finisher.report_markdown(issues, "article.md")
        self.assertIn("修正チェックリスト", report)
        self.assertIn("要出典", report)
        self.assertIn("- [ ]", report)


if __name__ == "__main__":
    unittest.main()
