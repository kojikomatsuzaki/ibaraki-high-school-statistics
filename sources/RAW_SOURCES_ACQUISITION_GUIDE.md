# 原資料取得ガイド（権利・再配布条件未確認ファイルの除外に伴う再取得手順）

本ZIPおよびリポジトリには、権利・再配布条件の確認が完了していない原資料ファイル（`sources/raw/` 配下）を含めていません。
正本YAML（`data/master/*.yaml`）の再生成（`scripts/build_master_yaml.py`）を行う場合のみ、以下の一次資料URLから各ファイルをダウンロードし、指定の相対パスに配置してください。
なお、正本YAMLからの派生データ生成（`scripts/generate_outputs.py`）およびセルフチェックの大部分は、`sources/raw/` なしでも正本YAMLのみで確認できます。

- 基準時点: v0.2 公開前完成案・第二次監査提出版（2026-12-17）
- 登録情報源数: 35件（v0.2確認候補2点精査により `SRC-IBK-STAT-KIHON-R07-ERRATA-AUG` および `SRC-MEXT-KIHON-R08-ESTAT` を追記）

## 原資料一覧（必要ファイル名・取得先URL・検証用SHA-256）

| 資料ID | 名称 | 発行主体 | 配置パス（リポジトリ相対） | 取得先URL | SHA-256（取得時検証値） | 権利・再配布条件の現状 |
|---|---|---|---|---|---|---|
| `SRC-MEXT-CODE-R04` | 文部科学省 学校コード一覧（令和4年5月1日時点・確定版・東日本CSV） | 文部科学省 | `sources/raw/school_codes/mext-school-code-2022-east.csv` | https://www.mext.go.jp/content/221222-mxt-mxt_chousa01-1000011635_2.csv | `4c590b2ead692bdb...` | `mext_terms_cc_by_4_compatible_check_needed` / `do_not_redistribute_raw_without_approval` |
| `SRC-MEXT-CODE-R05` | 文部科学省 学校コード一覧（令和5年5月1日時点・確定版・東日本CSV） | 文部科学省 | `sources/raw/school_codes/mext-school-code-2023-east.csv` | https://www.mext.go.jp/content/20230809-mxt_chousa01-000011635_2.csv | `b40ab411dbae207b...` | `mext_terms_cc_by_4_compatible_check_needed` / `do_not_redistribute_raw_without_approval` |
| `SRC-MEXT-CODE-R06` | 文部科学省 学校コード一覧（令和6年5月1日時点・確定版・東日本CSV） | 文部科学省 | `sources/raw/school_codes/mext-school-code-2024-east.csv` | https://www.mext.go.jp/content/20241226-mxt_chousa01-000011635_2.csv | `53bd4cc42a4bec53...` | `mext_terms_cc_by_4_compatible_check_needed` / `do_not_redistribute_raw_without_approval` |
| `SRC-MEXT-CODE-R07` | 文部科学省 学校コード一覧（令和7年5月1日時点・確定版・東日本CSV） | 文部科学省 | `sources/raw/school_codes/mext-school-code-2025-east.csv` | https://www.mext.go.jp/content/20251226-mxt_chousa01-000011635_2.csv | `0d65288d2ec0afcd...` | `mext_terms_cc_by_4_compatible_check_needed` / `do_not_redistribute_raw_without_approval` |
| `SRC-MEXT-CODE-R08` | 文部科学省 学校コード一覧（令和8年5月1日時点・暫定版・東日本CSV） | 文部科学省 | `sources/raw/school_codes/mext-school-code-2026-east.csv` | https://www.mext.go.jp/content/20260825-mxt_chousa01-000011635_2-1.csv | `7818b84619ecbd96...` | `mext_terms_cc_by_4_compatible_check_needed` / `do_not_redistribute_raw_without_approval` |
| `SRC-IBK-EDU-LIST-R08` | 市町村教育委員会・公立学校等一覧（令和8年5月1日時点）Excel | 茨城県教育委員会（教育庁総務課 法制・教育統計担当） | `sources/raw/school_list/ibaraki-school-list-r8.xlsx` | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2026/10/ibaraki-school-list.xlsx | `ca4da16ec8f548c2...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-ADM-R04` | 令和4年度 茨城県立高等学校入学者選抜実施状況報告書 | 茨城県教育委員会 | `sources/raw/admissions/r04_nyushi_houkoku.pdf` | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2023/02/0610houkoku.pdf | `774f5cf78b4a52df...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-ADM-R05` | 令和5年度 茨城県立高等学校入学者選抜実施状況報告書 | 茨城県教育委員会 | `sources/raw/admissions/r05_nyushi_houkoku.pdf` | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2023/06/262e9e3c78ed6d094605b910ec8145c3.pdf | `bc71448cb042abf6...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-ADM-R06` | 令和6年度 茨城県立高等学校入学者選抜実施状況報告書 | 茨城県教育委員会 | `sources/raw/admissions/r06_nyushi_houkoku.pdf` | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/06/ff5d06eb1c111c7f6567ce78056313be.pdf | `757bc8f45da099d1...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-ADM-R07` | 令和7年度 茨城県立高等学校入学者選抜実施状況報告書 | 茨城県教育委員会 | `sources/raw/admissions/r07_nyushi_houkoku.pdf` | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2025/06/pdf20250618defbsdv.pdf | `45dd44f18a0f3119...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-ADM-R08` | 令和8年度 茨城県立高等学校入学者選抜実施状況報告書 | 茨城県教育委員会 | `sources/raw/admissions/r08_nyushi_houkoku.pdf` | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2026/05/0410ad7676a75e78278710e65813054d.pdf | `bf896c6db0ccff3c...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R04-HYOU7` | 令和4年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕統計表（hyou7.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2022-hyou7.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2022k/documents/hyou7.xlsx | `f988a3c15a863038...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R04-HYOU15` | 令和4年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕卒業後の状況調査（hyou15.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2022-hyou15.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2022k/documents/hyou15.xlsx | `870b5931d94919bc...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R05-HYOU7` | 令和5年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕統計表（hyou7.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2023-hyou7.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2023/documents/hyou7.xlsx | `67ee01ab14500fa2...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R05-HYOU15` | 令和5年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕卒業後の状況調査（hyou15.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2023-hyou15.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2023/documents/hyou15.xlsx | `8018f6a78683b978...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R06-HYOU7` | 令和6年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕統計表（hyou7.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2024-hyou7.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2024/documents/hyou7.xlsx | `a085372d0b4e7ae4...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R06-HYOU15` | 令和6年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕卒業後の状況調査（hyou15.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2024-hyou15.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2024/documents/hyou15.xlsx | `a5de479e72d34dd9...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R07-HYOU7` | 令和7年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕統計表（hyou7.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2025-hyou7.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/hyou7.xlsx | `39381cdf220d527c...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R07-HYOU15` | 令和7年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕卒業後の状況調査（hyou15.xlsx） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2025-hyou15.xlsx` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/hyou15.xlsx | `a866760c39d34294...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R07-ERRATA` | 令和7年度学校基本調査結果報告書 正誤表（参考・年次統計 2026年7月15日） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/r7-nenji-errata-260715.pdf` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/nenji-260715.pdf | `19561128bc8172f0...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R07-ERRATA-AUG` | 令和7年度「茨城の学校統計」（学校基本調査結果報告書）正誤表（2026年8月24日掲載・16頁／私立幼保連携型認定こども園のみ、高校統計影響なし確認済） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/r7-seigohyou-260824.pdf` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/r7seigohyou.pdf | `31113e6cf2f9e319...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-STAT-KIHON-R08-CONFIRMED` | 令和8年度学校基本調査結果（確報） | 茨城県政策企画部統計課 | `sources/raw/pref_kihon/2026k-index.html` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2026k/index.html | `a6c183c2fa501c5b...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-MEXT-KIHON-R08-ESTAT` | 令和8年度学校基本調査 確報（文部科学省・e-Stat 都道府県別・設置者別・市町村別統計表／2026年12月16日公表・卒業後進路の茨城県44市町村別原Excelは2026年12月22日追加確認） | 文部科学省（政府統計の総合窓口 e-Stat） | （ローカル保存なし／Web参照） | https://www.e-stat.go.jp/stat-search/files?page=1&toukei=00400001&tstat=000001011528&cycle=0&tclass1=000001251601 | — | `cc_by_4_compatible_estat` / `allowed_with_attribution` |
| `SRC-IBK-EDU-GRAD-R05` | Ⅱ 高等学校等生徒の卒業後の進路状況調査（令和5年3月卒） | 茨城県教育委員会 | `sources/raw/graduate_board/kousotsu-r5.pdf` | https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/02/kousotsu-r5.pdf | `e0e8e9e136fa895f...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-ESTAT-DROPOUT-R03` | 児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査（令和3年度）表6-8・表6-9 都道府県別中途退学者数・事由別（国公私立高等学校） | 文部科学省（掲載：政府統計の総合窓口 e-Stat） | `sources/raw/estat_dropout/r03_6-8_dropout.xlsx` | https://www.e-stat.go.jp/stat-search/files?stat_infid=000032250627 | `18be2f3acb0e4f67...` | `cc_by_4_compatible_estat` / `allowed_with_attribution` |
| `SRC-ESTAT-DROPOUT-R04` | 児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査（令和4年度）表6-8・表6-9 都道府県別中途退学者数・事由別（国公私立高等学校） | 文部科学省（掲載：政府統計の総合窓口 e-Stat） | `sources/raw/estat_dropout/r04_6-8_dropout.xlsx` | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040108404 | `f588cbc3f5f7b2ac...` | `cc_by_4_compatible_estat` / `allowed_with_attribution` |
| `SRC-ESTAT-DROPOUT-R05` | 児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査（令和5年度）表6-8・表6-9 都道府県別中途退学者数・事由別（国公私立高等学校） | 文部科学省（掲載：政府統計の総合窓口 e-Stat） | `sources/raw/estat_dropout/r05_6-8_dropout.xlsx` | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040221447 | `0afc575f232df5cf...` | `cc_by_4_compatible_estat` / `allowed_with_attribution` |
| `SRC-ESTAT-DROPOUT-R06` | 児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査（令和6年度）表6-8・表6-9 都道府県別中途退学者数・事由別（国公私立高等学校） | 文部科学省（掲載：政府統計の総合窓口 e-Stat） | `sources/raw/estat_dropout/r06_6-8_dropout.xlsx` | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040366395 | `fe09c13a851def35...` | `cc_by_4_compatible_estat` / `allowed_with_attribution` |
| `SRC-ESTAT-DROPOUT-R07` | 児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査（令和7年度）表6-8・表6-9 都道府県別中途退学者数・事由別（国公私立高等学校） | 文部科学省（掲載：政府統計の総合窓口 e-Stat） | `sources/raw/estat_dropout/r07_6-8_dropout.xlsx` | https://www.e-stat.go.jp/stat-search/files?stat_infid=000040534308 | `f0d9558f0bf2ea4c...` | `cc_by_4_compatible_estat` / `allowed_with_attribution` |
| `SRC-IBK-PREF-5REGION` | 茨城県 5地域区分（県北・県央・鹿行・県南・県西）市町村対応表（茨城県景気ウォッチャー調査概要／県内の市町村） | 茨城県政策企画部統計課・総務部知事公室広報広聴課 | `sources/raw/regions/chogai.html` | https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/bukka/watch/chogai.html | `083d9b1270206644...` | `pref_site_policy_restricted_check_needed` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-SEARCH-AREA` | 茨城県教育委員会 県立高校検索（5地区別検索結果：県北・鹿行・水戸・県南・県西） | 茨城県教育委員会 | `sources/raw/regions/kenritsu_search_areas_parsed.json` | https://kyoiku.pref.ibaraki.jp/gakko/highschool/high-school-guide/search-highschool/ | `18c11eed3e6dc5c5...` | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-OFFICE` | 教育事務所―県内教育事務所と管轄市町村 | 茨城県教育委員会 | （ローカル保存なし／Web参照） | https://kyoiku.pref.ibaraki.jp/about/iinkai/organization/kyoiku-jimusho/ | — | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-CHANGES` | 学校の新設・廃止等の情報（令和2年度末〜令和7年度末・令和8年度当初） | 茨城県教育委員会 | （ローカル保存なし／Web参照） | https://kyoiku.pref.ibaraki.jp/about/survey/changes/ | — | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-IBK-EDU-REFORM-II` | 県立高等学校改革プラン 実施プランⅡ期（令和6年1月） | 茨城県教育委員会（高校教育課 高校教育改革推進室） | （ローカル保存なし／Web参照） | https://kyoiku.pref.ibaraki.jp/gakko/highschool/restructure/kaikaku-plan/ | — | `unknown_needs_owner_decision` / `do_not_redistribute_raw` |
| `SRC-MEXT-KIHON-MANUAL-R07` | 令和7年度 学校基本調査の手引（高等学校）および e-Stat都道府県別統計表（参考・照合源） | 文部科学省 | （ローカル保存なし／Web参照） | https://www.mext.go.jp/content/20250305-mxt_chousa01-000040750_05.pdf | — | `cc_by_4_compatible_estat` / `allowed_with_attribution` |

## 完全SHA-256照合リスト（ローカル保存対象ファイル）

```text
4c590b2ead692bdb653e00348523cfccfbeaa0dc3b21cb287e831a29223076ae  sources/raw/school_codes/mext-school-code-2022-east.csv
b40ab411dbae207b060f62123d2eab44b5b30676b9f74cced1017a7874636ad5  sources/raw/school_codes/mext-school-code-2023-east.csv
53bd4cc42a4bec535270d9d7c82e0a65012a0a804f9633fccecc9fa843e93e43  sources/raw/school_codes/mext-school-code-2024-east.csv
0d65288d2ec0afcde7858c21a40735c28467fee930612972cada159cf3dfd3b3  sources/raw/school_codes/mext-school-code-2025-east.csv
7818b84619ecbd9697f7fd2cefb1e8083867205249b0e6bd128518f70be86a5a  sources/raw/school_codes/mext-school-code-2026-east.csv
ca4da16ec8f548c24d424f24e79dcf16b630147c6998d3ff99c6b49d3bcd55ca  sources/raw/school_list/ibaraki-school-list-r8.xlsx
774f5cf78b4a52df7db0fb7096112e0dcf1bacf3bf51d2ae2c2a7a6e5fe71f69  sources/raw/admissions/r04_nyushi_houkoku.pdf
bc71448cb042abf6ef633577d78b5dfb322d4d13247aa31a607740bdbffef3b1  sources/raw/admissions/r05_nyushi_houkoku.pdf
757bc8f45da099d111e5db8ca4d0f539a5bddd1af1c73835c9bea125d7050b9b  sources/raw/admissions/r06_nyushi_houkoku.pdf
45dd44f18a0f311958b80d2235e3ee1b6a4046390ee9b8ff83c1bdb4dd04642a  sources/raw/admissions/r07_nyushi_houkoku.pdf
bf896c6db0ccff3ce5eb35c98d4dbd5d252411a07a19a3f220697b48306378c2  sources/raw/admissions/r08_nyushi_houkoku.pdf
f988a3c15a863038b27ae49e0e5f17cb7ed0c27b586db44260449e074a0915df  sources/raw/pref_kihon/2022-hyou7.xlsx
870b5931d94919bcfa4553d4e1b648c8c056450d48aae8a98248f17f0c3bf823  sources/raw/pref_kihon/2022-hyou15.xlsx
67ee01ab14500fa2df0f91e9396f29e90221c2f1639af863e02ef567afb3d0b1  sources/raw/pref_kihon/2023-hyou7.xlsx
8018f6a78683b978373fdd0d4d63362185aff795996f4f49d6062894683a84ca  sources/raw/pref_kihon/2023-hyou15.xlsx
a085372d0b4e7ae4ac3853baf4989d8980c611d2f0e8b2503006ab60e979965b  sources/raw/pref_kihon/2024-hyou7.xlsx
a5de479e72d34dd9bf2ed0ee956f04ba59f94703f2911f0fda79de90e648b722  sources/raw/pref_kihon/2024-hyou15.xlsx
39381cdf220d527c2bfed2b259eb602924a14b6e43d11345da012123825a3f98  sources/raw/pref_kihon/2025-hyou7.xlsx
a866760c39d34294c98553ba66b1b8f90964170ed7b8baf58e8cab27cde4b430  sources/raw/pref_kihon/2025-hyou15.xlsx
19561128bc8172f07581e191064cfa03ba0782457e6efde2ae27799ed8d07f79  sources/raw/pref_kihon/r7-nenji-errata-260715.pdf
31113e6cf2f9e319c3060337cd405d2fa1f320935730145fa73c3f6a071cb3ed  sources/raw/pref_kihon/r7-seigohyou-260824.pdf
a6c183c2fa501c5b5633ef92e806b3f827c81abc3006afd79208c9526348688d  sources/raw/pref_kihon/2026k-index.html
e0e8e9e136fa895f303b003a34be86c841f11834e9334aae482d1888a6f956e9  sources/raw/graduate_board/kousotsu-r5.pdf
18be2f3acb0e4f67202ae02274030e6bf62a0162ec58c5c008b983d32b608041  sources/raw/estat_dropout/r03_6-8_dropout.xlsx
f588cbc3f5f7b2acd4f9dec2aefb32a193d14bda4b7b8e90f4e5194b1f23a5b7  sources/raw/estat_dropout/r04_6-8_dropout.xlsx
0afc575f232df5cfd76cc8efd4808c3bc4b982fab72d5c301634cbf4553b3540  sources/raw/estat_dropout/r05_6-8_dropout.xlsx
fe09c13a851def3579c23e9831af5dd8ab04ecd596ee2fb616761e4cd13f0b43  sources/raw/estat_dropout/r06_6-8_dropout.xlsx
f0d9558f0bf2ea4c916f3abca40a75765afa76970d22c46639c1713c030666fd  sources/raw/estat_dropout/r07_6-8_dropout.xlsx
083d9b12702066444b9a60ebc9b4e92ae72c2bea07dc8f351c5e5421b7388d7e  sources/raw/regions/chogai.html
18c11eed3e6dc5c55ad35fd5bf36e7d3eb9a63d4df71b47dc26bb658f31136bd  sources/raw/regions/kenritsu_search_areas_parsed.json
```

## 注意事項

- 上記URLはすべて 2026-12-17 時点で確認した一次資料URLです。行政サイトの更新・年度切替によりURLやファイル内容が変更される場合があります。
- 権利・再配布条件の確認が済んでいない原資料は、オーナーの最終判断までリポジトリ・ZIPへ同梱しません。
