# AI生成物の仕上げ・ファクトチェック補助 / Article Finisher

Markdown記事原稿を検査し、**出典なしの断定表現・数値主張に「要出典」フラグ**を立て、リンク切れ形式・表記ゆれ・見出し構造の問題を**修正チェックリスト付きレポート**で出すオフラインCLIです。

> 本ツール自体は外部の事実確認を行いません。主張ごとに要出典フラグを立て、人間が出典を確認・追加して仕上げるための補助です。
> サンプル原稿は架空です。数値・主張は実在の調査に基づくものではありません。

## 実行方法 / Usage

Python 3.10+、標準ライブラリのみ。外部APIキー不要、ネットワーク不要。

```bash
cd article-finisher
python3 main.py sample/article.md --out output
python3 -m unittest discover -s tests -v
```

## 検査項目 / Checks

| 種別 | 内容 |
|---|---|
| 断定表現 | 「必ず」「絶対」「100%」「証明」「always」「guaranteed」等が、同じ行に出典・リンクなしで使われている箇所 |
| 数値主張 | %・円・人・倍などの数値に出典表記（リンク、脚注、「出典:」等）がない箇所 |
| リンク形式 | URL空、スキーム誤記（htp://等）、空白入りURL、スキームなし、「こちら」等の曖昧なリンク文言 |
| 表記ゆれ | ユーザー/ユーザ、ウェブサイト/Webサイト、できる/出来る等の混在 |
| 見出し構造 | H1なし・複数H1、レベル飛び（H2→H4）、空見出し、長すぎる見出し |

コードブロック内は検査対象外です。出典ありと判定するのは、同じ行にURL・Markdownリンク・脚注・「出典」「参考:」等がある場合です。

## 出力 / Output

- `output/report.md` — 種別サマリー＋行番号・抜粋・対応案付き修正チェックリスト
- `output/checklist.csv` — 同内容のCSV（進捗管理用、done列付き）

## カスタマイズ範囲 / Customization

- 断定表現・表記ゆれ辞書の追加（媒体の表記ルール、業界用語、NG表現）
- 数値主張の判定条件（対象単位、許容する出典形式）
- 英語記事向けルールの強化、見出し文字数上限の変更
- レポート形式の変更（スプレッドシート、チケット起票用CSV等）
- 出典確認そのものの代行（人間が一次資料を確認して出典を付与する作業）

## English summary

Offline CLI (Python standard library only) that checks a Markdown draft for
unsourced absolute claims and numeric claims (flagged "needs source"),
broken link formats, notation inconsistencies, and heading-structure
problems, then emits a fix checklist report (Markdown + CSV). It does not
verify facts itself — it prepares the checklist for a human finisher.
All sample content is fictional.
