# e-Stat 市町村別表の追加確認と注記訂正

- 確認日：2026-12-22（JST）
- 記録作成日：2026-12-23（JST）
- 確認担当：歌音かなで（ChatGPT Dot）
- 対象：文部科学省 学校基本調査（令和8年度確報、2026-12-16公表）
- 対象台帳ID：`SRC-MEXT-KIHON-R08-ESTAT`
- 訂正の範囲：情報源の公開範囲に関する注記（CAND-01）。統計値・収録年度・監査報告書の原記録は変更しない。

## 確認資料

高等学校（全日制・定時制）の卒業後の状況調査、市町村別、全設置者。統計表の標題・区分とダウンロードしたExcelの内容を確認した。隣接IDの国立のみのファイルとは区別した。

| 表番号・区分 | Excel取得URL（e-Stat統計情報ID） | SHA-256 |
|---|---|---|
| eyx-235 男女計 | [000040547642](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040547642) | `008d56b16975bc8cb4bcee0b818c2a63561310c575ab82cb58acbeda1be9b260` |
| eyx-239 男 | [000040547646](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040547646) | `959f1969b948ec97fd893906fc94a193f017ab57103cfb98aa9806c52ab93b4e` |
| eyx-243 女 | [000040547650](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040547650) | `0ec22026a4a8d179cf9ecc6743f5fc830fab3a07377eea471898f275ce8179e7` |

## 検証結果

- 3ファイルの「茨城県」シート：県計6行目、市町村7–50行目、B列の名称・C:M列の数値を確認。44市町村の識別と、各列の市町村合計＝県計・各行の男女計＝男＋女を確認した。
- 県計の卒業者数21,756人、大学等進学者数12,498人は2026年12月16日の県確報HTML（台帳 `SRC-IBK-STAT-KIHON-R08-CONFIRMED`）と一致した。
- 前年（R7）のe-Stat同系列ファイル（[男女計](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040393642)、[男](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040393649)、[女](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040393653)）と県第51表（[hyou15.xlsx](https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/hyou15.xlsx)）の県計＋44市町村を名称で照合した。45行×25項目（男女計の卒業者数・A・G、男女別の卒業者数・排他区分等のC:M列）計1,125項目が一致した。率・すべての再掲・設置者別の一致を意味しない。

## 限界

- 令和8年度の茨城県詳細報告書は2026-12-17確認時に令和9年2月目途の公表予定。その市町村別値との照合は未実施。
- 学年別在籍の市町村別表（[000040547282](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040547282)、[000040547286](https://www.e-stat.go.jp/stat-search/file-download?fileKind=0&statInfId=000040547286)）は掲載一覧で確認したのみ。原Excelの値、設置者範囲、県表との対応は未検証。入学状況の市町村別同等表についても未確認。
- 原Excelは公開リポジトリに同梱しない。この記録は情報源の所在と既に実施した検証の記録であり、正本への数値追加や全項目の監査完了を意味しない。設置者範囲の相違を考慮して別出典として検討する。
- 2026-12-17時点の監査・作業ログに残る旧注記は当時の記録として保全する。今回の訂正および追加確認がその記載に優先する。

## 注記訂正の再生成・検証（2026-12-23）

- 基点コミット：e7e9d8ef88263c1e870b57de03ec4ac413fbee76
- generate_outputs.py / build_statistics.py / build_site.py の再生成成功。
- self_check.py：31/31 PASS（決定論的再生成を含む）。
- test_self_check_negatives.py：13/13 PASS。
- 基点のWebバンドルと比較し、対象の台帳1件の2フィールドとCAND-01の3フィールド以外が同一であることを確認。観測値の正本・過去の監査記録・作業記録は変更対象外。
- 今回の自動検証は既存データの再生成・整合性チェックであり、新年度データの全件独立監査ではない。公開サイトへの反映は未実施。
