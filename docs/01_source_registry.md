# 情報源台帳

本データベースで収集・照合した一次資料**35件**の台帳です（v0.2確認候補2点の一次資料精査により2件を追加登録）。機械可読な正本は `sources/source_registry.yaml` にあり、すべての観測値は `source_id` と `source_locator`（該当ページ・シート・行・表番号）によって下記資料へ遡れます。

全35件の確認・取得日は `2026-12-17` です。ローカル検証用に取得した原資料ファイルは `sources/raw/` に保管し、SHA-256ハッシュを正本および `sources/RAW_SOURCES_ACQUISITION_GUIDE.md` に記録していますが、権利条件確定前の再配布を避けるためリポジトリ本体・ZIPには含めません。

## 1. 文部科学省 学校コード一覧（5件）

茨城県（都道府県コード `08`）・公立（設置者コード `2`）の高等学校（`D1`）および中等教育学校（`D2`）の公式13桁識別子と設置・廃止履歴の根拠です。令和4〜8年度の全5年度で、茨城県内の市町村立高校は0校（公立全102コードが茨城県立）であることを確認しました。

| source_id | 対象年度 | 基準日 | 権利区分 | 一次URL |
|---|---|---|---|---|
| `SRC-MEXT-CODE-R04` | 2022 | 2022-05-01 | 文科省利用規約（CC BY 4.0互換・要確認） | https://www.mext.go.jp/content/221222-mxt-mxt_chousa01-1000011635_2.csv |
| `SRC-MEXT-CODE-R05` | 2023 | 2023-05-01 | 文科省利用規約（CC BY 4.0互換・要確認） | https://www.mext.go.jp/content/20230809-mxt_chousa01-000011635_2.csv |
| `SRC-MEXT-CODE-R06` | 2024 | 2024-05-01 | 文科省利用規約（CC BY 4.0互換・要確認） | https://www.mext.go.jp/content/20241226-mxt_chousa01-000011635_2.csv |
| `SRC-MEXT-CODE-R07` | 2025 | 2025-05-01 | 文科省利用規約（CC BY 4.0互換・要確認） | https://www.mext.go.jp/content/20251226-mxt_chousa01-000011635_2.csv |
| `SRC-MEXT-CODE-R08` | 2026（暫定） | 2026-05-01 | 文科省利用規約（CC BY 4.0互換・要確認） | https://www.mext.go.jp/content/20260825-mxt_chousa01-000011635_2-1.csv |

## 2. 茨城県教育委員会 入学者選抜実施結果報告書・学校一覧・再編資料（10件）

県立高校別の募集定員・志願者・合格者・実入学者（5年度分）、令和8年度5月1日時点の県立高校別在籍者・学級数・教職員数、および学校異動・改革プランの一次資料です。県教委ウェブサイトにはデータ再配布許諾の明示がないため、権利区分はいずれも `unknown_needs_owner_decision` としています。

| source_id | 資料種別・該当表 | 対象年度 | 基準日 | 一次URL |
|---|---|---|---|---|
| `SRC-IBK-EDU-ADM-R04` | 令和4年度 入学者選抜実施結果報告書（p.6総括、p.7–12学校別） | 2022 | 2022-04（選抜・入学実績） | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2023/02/0610houkoku.pdf |
| `SRC-IBK-EDU-ADM-R05` | 令和5年度 入学者選抜実施結果報告書（p.6総括、p.7–12学校別） | 2023 | 2023-04（選抜・入学実績） | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2023/06/262e9e3c78ed6d094605b910ec8145c3.pdf |
| `SRC-IBK-EDU-ADM-R06` | 令和6年度 入学者選抜実施結果報告書（p.6総括、p.7–12学校別） | 2024 | 2024-04（選抜・入学実績） | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/06/ff5d06eb1c111c7f6567ce78056313be.pdf |
| `SRC-IBK-EDU-ADM-R07` | 令和7年度 入学者選抜実施結果報告書（p.6総括、p.7–12学校別） | 2025 | 2025-04（選抜・入学実績） | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2025/06/pdf20250618defbsdv.pdf |
| `SRC-IBK-EDU-ADM-R08` | 令和8年度 入学者選抜実施結果報告書（p.6総括、p.7–12学校別） | 2026 | 2026-04（選抜・入学実績） | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2026/05/0410ad7676a75e78278710e65813054d.pdf |
| `SRC-IBK-EDU-LIST-R08` | 令和8年度 茨城県公立学校等一覧（シート 2-2-2〜2-2-5） | 2026 | 2026-05-01 | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2026/10/ibaraki-school-list.xlsx |
| `SRC-IBK-EDU-GRAD-R05` | 令和5年3月 高等学校卒業者の進路状況調査（参照・クロスチェック用） | 2023・2022 | 2023-05-01 | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/02/kousotsu-r5.pdf |
| `SRC-IBK-EDU-CHANGES` | 公立学校の新設・廃止・改称等一覧 | 2021–2026 | 各異動年月日 | https://kyoiku.pref.ibaraki.jp/about/survey/changes/ |
| `SRC-IBK-EDU-REFORM-II` | 県立高等学校改革プラン（第Ⅱ期実施プラン） | 2024–2027 | 2024-01 | https://kyoiku.pref.ibaraki.jp/gakko/highschool/restructure/kaikaku-plan/ |
| `SRC-IBK-EDU-SEARCH-AREA` | 県立高校検索（5地区分類・全100件実測） | 2026 | 2026-12-17取得時点 | https://kyoiku.pref.ibaraki.jp/gakko/highschool/high-school-guide/search-highschool/ |

## 3. 茨城県政策企画部統計課 学校基本調査結果報告書（11件＋文科省e-Stat確報参照1件）

県計・公立・私立・44市町村別の入学状況（第28表）、全日制学年別在籍者（第29表）、定時制学年別在籍者（第30表）、卒業後進路状況（第50表／第51表）の一次資料です。茨城県公式サイトの利用規約は明示的なオープンデータライセンスを付しておらず、二次利用・転載制限の記載があるため `pref_site_policy_restricted_check_needed` としています。

| source_id | 該当表 | 対象年度 | 基準日 | 一次URL |
|---|---|---|---|---|
| `SRC-IBK-STAT-KIHON-R04-HYOU7` | 高等学校 第28〜30表 | 2022 | 2022-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2022k/documents/hyou7.xlsx |
| `SRC-IBK-STAT-KIHON-R04-HYOU15` | 卒業後状況 第50表 | 2022（2022年3月卒） | 2022-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2022k/documents/hyou15.xlsx |
| `SRC-IBK-STAT-KIHON-R05-HYOU7` | 高等学校 第28〜30表 | 2023 | 2023-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2023/documents/hyou7.xlsx |
| `SRC-IBK-STAT-KIHON-R05-HYOU15` | 卒業後状況 第51表 | 2023（2023年3月卒） | 2023-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2023/documents/hyou15.xlsx |
| `SRC-IBK-STAT-KIHON-R06-HYOU7` | 高等学校 第28〜30表 | 2024 | 2024-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2024/documents/hyou7.xlsx |
| `SRC-IBK-STAT-KIHON-R06-HYOU15` | 卒業後状況 第51表 | 2024（2024年3月卒） | 2024-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2024/documents/hyou15.xlsx |
| `SRC-IBK-STAT-KIHON-R07-HYOU7` | 高等学校 第28〜30表（第33表に`#REF!`あり） | 2025 | 2025-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/hyou7.xlsx |
| `SRC-IBK-STAT-KIHON-R07-HYOU15` | 卒業後状況 第51表 | 2025（2025年3月卒） | 2025-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/hyou15.xlsx |
| `SRC-IBK-STAT-KIHON-R07-ERRATA` | 令和7年度年次統計正誤表（p.175 就職者数 43→4,086） | 2025 | 2026-07-15公表 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/nenji-260715.pdf |
| `SRC-IBK-STAT-KIHON-R07-ERRATA-AUG` | 令和7年度「茨城の学校統計」正誤表（全16頁／私立幼保連携型認定こども園1園のみ、高校統計への影響なし確認済） | 2025 | 2026-08-24公表 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/r7seigohyou.pdf |
| `SRC-IBK-STAT-KIHON-R08-CONFIRMED` | 令和8年度学校基本調査確報（HTML表4・表5、2026-12-16公表） | 2026（2026年3月卒） | 2026-05-01 | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2026k/index.html |
| `SRC-MEXT-KIHON-R08-ESTAT` | 令和8年度学校基本調査確報（文科省・e-Stat 都道府県別・設置者別・市町村別統計表、2026-12-16公表。卒業後進路の茨城県44市町村別原Excelは2026-12-22追加確認） | 2026 | 2026-05-01 | https://www.e-stat.go.jp/stat-search/files?page=1&toukei=00400001&tstat=000001011528&cycle=0&tclass1=000001251601 |

## 4. 文部科学省 児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査（e-Stat、5件）

茨城県全高校（国公私立・全日制・定時制・通信制・中等教育学校後期課程を含む）の中途退学者数・中退率（4月1日在籍者分母）・事由別内訳の一次資料です。e-Stat利用規約により、出典表示を条件に CC BY 4.0 互換で利用可能です。

| source_id | 対象年度 | 分母基準日／観測期間 | 権利区分 | 一次URL |
|---|---|---|---|---|
| `SRC-ESTAT-DROPOUT-R03` | 2021（令和3年度） | 2021-04-01 ／ 年度間 | CC BY 4.0互換（e-Stat） | https://www.e-stat.go.jp/stat-search/files?stat_infid=000032250627 |
| `SRC-ESTAT-DROPOUT-R04` | 2022（令和4年度） | 2022-04-01 ／ 年度間 | CC BY 4.0互換（e-Stat） | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040108404 |
| `SRC-ESTAT-DROPOUT-R05` | 2023（令和5年度） | 2023-04-01 ／ 年度間 | CC BY 4.0互換（e-Stat） | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040221447 |
| `SRC-ESTAT-DROPOUT-R06` | 2024（令和6年度） | 2024-04-01 ／ 年度間 | CC BY 4.0互換（e-Stat） | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040366395 |
| `SRC-ESTAT-DROPOUT-R07` | 2025（令和7年度） | 2025-04-01 ／ 年度間 | CC BY 4.0互換（e-Stat） | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040534308 |

## 5. 公式地域区分・統計定義マニュアル（3件）

| source_id | 資料名 | 発行主体 | 対象年度 | 一次URL |
|---|---|---|---|---|
| `SRC-IBK-PREF-5REGION` | 茨城県5地域区分（市町村一覧） | 茨城県政策企画部統計課・広報広聴課 | 2022–2026（現行44市町村） | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/bukka/watch/chogai.html |
| `SRC-IBK-EDU-OFFICE` | 教育事務所管轄区域一覧 | 茨城県教育委員会 | 2022–2026 | https://kyoiku.pref.ibaraki.jp/about/iinkai/organization/kyoiku-jimusho/ |
| `SRC-MEXT-KIHON-MANUAL-R07` | 令和7年度 学校基本調査の手引（高等学校） | 文部科学省 | 2025 | https://www.mext.go.jp/content/20250305-mxt_chousa01-000040750_05.pdf |

## 6. 確認済みだがv1本表には未統合の参照資料

個別県立高校8校（笠間・茨城東・日立第二・古河第二・境・竜ヶ崎第一・鉾田第二・大子清流）の進路実績PDF・学校経営計画表も一次確認しましたが、延べ合格件数と実進学者数の混在、現役・既卒の混在、基準日不統一、著作権表記の制約があるため、v1の県統一表には統合していません。詳細は `docs/02_collectability_and_coverage.md` に記録しています。
