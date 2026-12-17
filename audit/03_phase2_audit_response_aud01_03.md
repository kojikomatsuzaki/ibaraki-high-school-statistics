# 第二次独立監査 途中報告（AUD-01〜AUD-03）対応報告書および再監査引継ぎ資料

- **作成日**：2026年12月17日
- **作成者**：草場まな（調査・設計・構築）
- **対象プロジェクト**：茨城県高等学校在学動態・進路統計データベース（仕様書 v0.2 準拠）
- **提出先**：小松崎浩司（プロジェクトオーナー）、高橋さやか（PM）、結城つむぎ（独立監査）
- **作業版**：`v0.2.1`（修正前 `v0.2` 監査対象ZIP・リポジトリとは分離した作業コピーで実施）

---

## 0. 本報告書の範囲と位置づけ（最重要事項）

本報告書は、結城つむぎさんによる第二次独立監査の途中報告で指摘された **3件（AUD-01・AUD-02・AUD-03）** への確認・修正・再生成・セルフチェック強化・実ブラウザ再検証の結果と、再監査用の受け渡し資料をまとめたものです。

- **第二次独立監査全体は未完了です**：原資料ファイル（PDF・Excel・HTML）から正本YAMLへの抽出照合など、第二次独立監査には引き続き未実施の項目が残っています。**今回の修正および再検証の完了をもって、第二次独立監査全体が完了したとは扱いません。**
- **外部公開前の停止条件を厳守しています**：GitHub Pagesの公開、Publicリポジトリへの反映、その他第三者がアクセスできる状態での外部公開・共有は一切行っていません。

---

## 1. 修正前の状態の保全と差分追跡

1. **修正前 監査対象ZIP（無改変保全）**
   - パス：`/home/ubuntu/ibaraki-high-school-statistics_v0.2_prepub_audit_20261217.zip`
   - ファイルサイズ：`9,999,785 bytes`
   - SHA-256：`6ed283ed162db24fcd87e0fda7c78a18c29889124e3ebf1d6714a16bbed6b166`
   - 状態：一度も変更せず完全保全済み（ZIP再作成後にも同一SHA-256を再確認）。
2. **修正前 リポジトリ原本（無改変保全）**
   - パス：`/home/ubuntu/ibaraki-high-school-statistics/`（ローカルコミット `f77b66a`）
   - 状態：変更前後の全ファイル比較の基準（baseline）として無改変のまま保全。
3. **修正作業コピー（分離環境）**
   - パス：`/home/ubuntu/ibaraki-high-school-statistics-v0.2.1-audit-fix/`
   - 全変更ファイルの一覧・前後サイズ・前後SHA-256・変更理由を `audit/v0.2_to_v0.2.1_changed_files.yaml` に、正本・台帳・スクリプト・Webソースの統一差分を `audit/v0.2_to_v0.2.1_code_and_master.diff` に記録しています。

---

## 2. 指摘3件の調査・修正内容と根拠

### 2.1 AUD-01：明野高校の再編に関する注記（筑西市・桜川市）

#### 監査指摘と修正前の状態
- **指摘内容**：`scripts/build_statistics.py` 内の手書き定数 `REORG_MUNI_WARNINGS["08227"]` に「明野高校の令和7年度募集停止・下館第二高校への統合予定（令和8年度末閉校予定）」と記載されており、これが導出データ（`pseudo_cohorts_r04_r07.json`, `derived_pseudo_cohorts_municipal_ft.csv`, `enrollment_trends_r04_r07.json`, `derived_municipal_enrollment_r04_r07.csv`）および Webバンドル（`site/data/bundle.json`）に波及していた。
- **事実確認**：県教育委員会の一次資料では、明野高校の再編先は下館第二高校ではなく **真壁高校（桜川市）への「機能統合」** である。

#### 県教育委員会 一次資料の精査記録（確認日：2026年12月17日）

| 一次資料名 | URL | 該当箇所・記載事実 |
|---|---|---|
| 茨城県教育委員会「県立高等学校改革プラン」公式ページ | `https://kyoiku.pref.ibaraki.jp/gakko/highschool/restructure/kaikaku-plan/` | 実施計画Ⅱ期の位置づけおよび概要PDF・関連資料への公式リンク |
| 『県立高等学校改革プラン 実施計画Ⅱ期（概要）』PDF | `https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/01/7cb30805cf519abb3791470a9134476b.pdf` | **p.1「2 再編の定義」**：`改編統合`（2校を統合し課程・学科改編を伴う新校設置）と **`機能統合`**（原則として課程・学科改編を伴わず、1校の特色ある教育活動を統合先校が継承）を明確に区別。<br>**p.2「3 実施内容」**：**明野高校（筑西市 `D108222700042`）→ 機能統合先：真壁高校（桜川市 `D108223100028`）**。実施時期：**令和7年度（2025年度）**。募集：**令和6年度（2024年度）入学者選抜まで募集（＝令和7年度より募集停止）**。閉校時期：**令和8年度末（2027年3月）閉校予定**（明野高校校舎は原則利活用しない）。下館第二高校は統合先ではない。 |
| 茨城県教育委員会 教育長定例記者会見（令和6年10月3日） | `https://kyoiku.pref.ibaraki.jp/kaiken/kaiken-32448/` | 令和7年度入学者選抜における明野高校募集停止および真壁高校への機能統合に係る公式発表内容との整合を確認。 |

#### 実施した修正
1. **情報源台帳の拡充（`sources/source_registry.yaml`）**：`SRC-IBK-EDU-REFORM-II` に実施計画Ⅱ期概要PDF URL・記者会見URL・該当箇所（「2 再編の定義」p.1、「3 実施内容」p.2）と確認日 `2026-12-17` を明記。
2. **正本YAMLおよび構築スクリプトの更新（`data/master/schools.yaml`・`scripts/build_master_yaml.py`）**：
   - 明野高等学校（`D108222700042`）：`successor_codes: ['D108223100028']`（真壁高等学校）を追加し、`event_type: "functional_integration_and_planned_closure"`、時点に即した表現「令和7年度より真壁高等学校（桜川市）へ機能統合（令和6年度入学者選抜まで募集・令和7年度募集停止、令和8年度末［2027年3月］閉校予定）」へ統一。
   - 真壁高等学校（`D108223100028`）：既存スキーマの範囲内で双方向履歴（`event_type: "functional_integration_receiver"`, `predecessor_codes: ['D108222700042']`, `status_fy2026: "active"` は不変）を追加。これにより `schools_with_reorganization_history` は **16 → 17** に整合更新。
3. **市町村別再編注記の正本動的生成化（`scripts/build_statistics.py`）**：
   - ハードコードされていた `REORG_MUNI_WARNINGS` を廃止し、`data/master/schools.yaml` の `reorganization_history`・`successor_codes`・`predecessor_codes`・`evidence_source_id` から市町村別注記を自動生成する `build_municipal_reorg_warnings(schools_doc, muni_by_jis)` へ置換。
   - 「改編統合／統合」と「機能統合」を混同せず、対象校の `event_type` と `note`、出典ID（`[出典: SRC-IBK-EDU-REFORM-II]` 等）を直接反映する設計とし、再発を構造的に防止。
4. **Web UIの整合更新（`site/app.js`）**：再編フィルタラベルのハードコード `16校` を `DB.overview.counts.schools_with_reorganization_history`（現在 `17校`）の動的参照へ修正。
5. **構造化セルフチェックの追加（`scripts/self_check.py`：`CHK-REORG-01`）**：
   - ファイル全体での「明野」と「下館第二」の共起を誤検知とする単純テキスト検索は採用せず、① `schools.yaml` の `successor_codes`/`predecessor_codes` の双方向整合、② 各自治体の `reorganization_note` が正本上でその自治体に紐づく学校名およびリンク先学校名のみを参照していること、③ `functional_integration_*` 履歴がある場合は「機能統合」という正確な語が使われていること、のレコード単位構造検証を実装。
6. **実ブラウザ検証と画面キャプチャ（`scripts/verify_site_playwright.py`：`FT-AUD01-01`）**：
   - 筑西市行に「明野高等学校」「真壁高等学校」「機能統合」「SRC-IBK-EDU-REFORM-II」が表示され「下館第二」が含まれないことをDOM直接検証し、確認キャプチャ `audit/screenshots/pc_04b_chikusei_reorg_note.png` を撮影・目視確認。

---

### 2.2 AUD-02：概要KPIの出典ID不整合

#### 監査指摘と修正前の状態
- **指摘内容**：`scripts/build_statistics.py` の `headline_kpis` 構築部で中退KPI（`kpi-r7-dropout`）にハードコードされた `SRC-MEXT-ESTAT-DROPOUT-R07` が出力され、情報源台帳（`sources/source_registry.yaml`）の登録ID `SRC-ESTAT-DROPOUT-R07` と不整合になっていた（`data/derived/json/overview_summary.json` および `site/data/bundle.json` に波及）。

#### 実施した修正
1. **正本YAMLからの `source_id` 動的取得化（`scripts/build_statistics.py`）**：
   - 全5件の `headline_kpis` について `source_id` の手書き重複定義を廃止し、各正本YAML（`school_enrollment_r08.yaml`, `school_admissions_r04_r08.yaml`, `pref_school_basic_survey_r04_r08.yaml`, `pref_dropout_r03_r07.yaml`）の実際の `source_id` フィールドから直接読み込むよう変更。
   - `kpi-r7-dropout` は `fy25_drp["source_id"]`（＝`SRC-ESTAT-DROPOUT-R07`）を動的に取得。あわせて3か年参照である `kpi-cohort-2023` には `source_ids` 配列（R5〜R7の3資料ID）も付与。
2. **全出典ID参照検査の追加（`scripts/self_check.py`：`CHK-SRC-REF-02`）**：
   - **検査対象（In-Scope）**：`data/master/`, `data/generated/`, `data/derived/`, `site/` 配下の全58テキストファイル（`.yaml`, `.json`, `.csv`, `.js`, `.html`, `.css`）。① YAML/JSON内の構造化キー（`source_id`, `source_ids`, `evidence_source_id` 等：**全9,239参照**）と、② 全58ファイル本文中の `SRC-[A-Z0-9-]+` トークンの両方を台帳35件と全数照合し、未登録ID **0件** を確認。
   - **検査対象外（Out-of-Scope）**：`scripts/`（テストコード中の意図的な無効ID例示や正規表現リテラル）、`audit/`・`docs/`・`logs/`（AUD-02の修正前誤記ID `SRC-MEXT-ESTAT-DROPOUT-R07` の事実記録・差分説明文）、`sources/raw/`（原資料ディレクトリ）。これらを対象外として明示し、実際のデータ参照と例示・記録用文字列を厳密に区別。
3. **Web画面上での出典ID追跡性の強化と確認（`site/app.js`, `site/styles.css`, `FT-AUD02-01`）**：
   - 概要KPIカードに表示される出典IDをクリック可能な高コントラストボタン（`.source-jump-btn`）とし、クリックすると「6. 出典・来歴・制約」タブへ自動遷移して当該 `source_id` で台帳を絞り込みハイライト表示する機能を実装。
   - Playwrightテスト `FT-AUD02-01` で `SRC-ESTAT-DROPOUT-R07` を実際にクリックし、台帳の該当1件（文科省e-Stat 表6-8 `statInfId=000040534308`・表6-9 `statInfId=000040534310`、一次資料URL付き）へ直接追跡できることを検証し、確認キャプチャ `audit/screenshots/pc_01_overview.png` および `audit/screenshots/pc_06b_source_trace_dropout_r07.png` を撮影・目視確認。

---

### 2.3 AUD-03：定時制疑似コホートの検証キー不整合（`CHK-DERIVED-02`）

#### 監査指摘と修正前の状態
- **指摘内容**：`scripts/self_check.py` の `CHK-DERIVED-02` が、実データ（`pseudo_cohorts_r04_r07.json`）に存在しないキー `level_g4_vs_g3_pct` を `r.get("level_g4_vs_g3_pct") is not None` で検査していたため、キー不在でも常に `None` となり暗黙にPASSしてしまう検証上の欠陥があった。

#### 仕様と実出力キーの対応確認（2指標を同一視しない整理）
定時制疑似コホートでは、3年修業（三修制・単位制）による3年次卒業と4年次在籍が混在するため、3年→4年をまたぐ水準比較は構造的に比較不能である。実出力（`data/derived/json/pseudo_cohorts_r04_r07.json` の `part_time_cohorts` 各行）のキーは以下の4つで設計されており、2つの見合わせ指標は**別個の指標**である。

| 実出力キー | 指標の定義 | 仕様上の扱い | 期待値 |
|---|---|---|---|
| `g4_may1` | 4年次5月1日在学者数（観測値） | 観測値のみ表示（未公表年度は `null`） | 2022入学=`84`（公立）等／2023入学=`null` |
| `net_change_g3_to_g4` | **3年→4年の純増減人数**（変化指標） | 構造的比較不能のため算出見合わせ | **必須キー存在 かつ 常に `null`** |
| `level_g4_vs_g1_pct` | **4年／1年の水準比率（%）**（1年基準比率） | 3年次卒業混在により4年次比較不能のため算出見合わせ | **必須キー存在 かつ 常に `null`** |
| `g3_to_g4_status` | 比較可能性ステータス | 算出見合わせ理由を明示 | **必須キー存在 かつ 常に `"withheld_structural_incomparability"`** |

（なお、`level_g4_vs_g3_pct`［4年／3年比率］や `net_change_rate_g3_to_g4_pct`［3→4年変化率］等のキーは**出力自体を禁止**すべき指標であり、誤って追加された場合は値が `null` であってもFAILとして検出すべき対象である。）

#### 実施した修正と負のテストによる検出力実証
1. **`validate_derived_pseudo_cohorts(pc_der)` の厳格実装（`scripts/self_check.py`）**：
   - `.get()` による暗黙PASSを排除し、`PT_REQUIRED_KEYS`（`net_change_g3_to_g4`, `level_g4_vs_g1_pct`, `g3_to_g4_status`, `g4_may1` 等）の明示的キー存在チェックを必須化。
   - `net_change_g3_to_g4 is not None`（3→4年変化）と `level_g4_vs_g1_pct is not None`（4年／1年比率）を独立に検査し、両者を同一視しない。
   - `g3_to_g4_status != "withheld_structural_incomparability"` をFAILとして検出。
   - `ALLOWED_PT_G4_KEYS = {"g4_may1", "net_change_g3_to_g4", "level_g4_vs_g1_pct", "g3_to_g4_status"}` 以外の `g4` を含む任意のキー（例：`level_g4_vs_g3_pct`, `net_change_rate_g3_to_g4_pct` 等）が出現した場合は、値が `None` であっても即座にFAILとする禁止指標検出を実装。
   - 全日制2024年度入学の未公表3年次欄（`g3_may1`）についても、キー存在＋`null` の両方を厳格検証。
2. **負のテストスイートの新設・実行（`scripts/test_self_check_negatives.py` → `audit/negative_test_results.yaml`）**：
   - 本番データを一切汚さずにメモリ上で意図的欠陥データを注入し、検証関数が実際にFAILを返すこと（およびクリーンデータが0誤検知でPASSすること）を自動テスト化。
   - **結果：13/13 ALL_PASS**（うちAUD-03欠陥注入7件、AUD-01欠陥注入2件、AUD-02欠陥注入1件、正常系ベースライン3件すべて期待通り判定）。

| テストID | 対象検査 | 注入したケース | 期待 | 実測結果 |
|---|---|---|---|---|
| `NEG-BASE-01` | `CHK-DERIVED-02` | 正常な修正後 `pseudo_cohorts_r04_r07.json` | PASS | PASS（0件） |
| `NEG-BASE-02` | `CHK-REORG-01` | 正常な正本・導出・Web（同一ファイル内に明野と下館第二が別校として共存） | PASS | PASS（0件・誤検知ゼロ） |
| `NEG-BASE-03` | `CHK-SRC-REF-02` | 正常な `data/`・`site/` 全58ファイル | PASS | PASS（0件） |
| `NEG-AUD03-01` | `CHK-DERIVED-02` | 必須キー `net_change_g3_to_g4` を削除 | FAIL | **DETECTED_FAILURE（1件）** |
| `NEG-AUD03-02` | `CHK-DERIVED-02` | 必須キー `level_g4_vs_g1_pct` を削除 | FAIL | **DETECTED_FAILURE（1件）** |
| `NEG-AUD03-03` | `CHK-DERIVED-02` | `net_change_g3_to_g4` に `-273` を混入 | FAIL | **DETECTED_FAILURE（1件）** |
| `NEG-AUD03-04` | `CHK-DERIVED-02` | `level_g4_vs_g1_pct` に `18.38` を混入（G3→G4とは独立検査） | FAIL | **DETECTED_FAILURE（1件）** |
| `NEG-AUD03-05` | `CHK-DERIVED-02` | `g3_to_g4_status` を `"comparable"` に改変 | FAIL | **DETECTED_FAILURE（1件）** |
| `NEG-AUD03-06` | `CHK-DERIVED-02` | 禁止指標 `level_g4_vs_g3_pct: 23.53` を誤追加 | FAIL | **DETECTED_FAILURE（1件）** |
| `NEG-AUD03-07` | `CHK-DERIVED-02` | 禁止キー `net_change_rate_g3_to_g4_pct: None` を誤追加 | FAIL | **DETECTED_FAILURE（1件）** |
| `NEG-AUD01-01` | `CHK-REORG-01` | 筑西市注記へ「下館第二高校への統合予定」を再注入 | FAIL | **DETECTED_FAILURE（6件）** |
| `NEG-AUD01-02` | `CHK-REORG-01` | 筑西市注記の「機能統合」を単なる「統合」へ改変 | FAIL | **DETECTED_FAILURE（2件）** |
| `NEG-AUD02-01` | `CHK-SRC-REF-02` | `overview_summary.json` へ未登録 `SRC-MEXT-ESTAT-DROPOUT-R07` を注入 | FAIL | **DETECTED_FAILURE（2件）** |

---

## 3. 今回の修正過程で発見した追加の問題・確認事項

1. **ハードコード再編注記による正本との乖離（常陸太田市 `08212` 他）**
   - **事実**：`build_statistics.py` の旧手書き辞書 `REORG_MUNI_WARNINGS` では、常陸太田市（`08212`）について「対象期間の募集停止なし」と誤記していたが、正本 `schools.yaml` には太田第一高等学校定時制（`D108221200018`）の「令和7年度募集停止・令和9年度末閉校予定（改革プランⅡ期）」が記録済みだった。また坂東市（`08228`：令和4年3月岩井・坂東総合閉校）、結城市（`08207`：鬼怒商業）、桜川市（`08231`：真壁高校の機能統合受入）の参考注記が抜けていた。
   - **影響**：統計数値や `comparability_status` には影響しないが、市町村表の注記文言が正本と齟齬を生じていた。
   - **対応**：市町村別再編注記を `schools.yaml` からの動的生成へ置換したことで、広範な仕様変更を伴わずに全8自治体（結城市・常陸太田市・笠間市・つくば市・ひたちなか市・筑西市・坂東市・桜川市）の注記を正本と100%整合させた。
2. **`schools.yaml` の機能統合リンク片方向欠落**
   - **事実**：修正前の `schools.yaml` では明野高校の `successor_codes` が空であり、受入先の真壁高校にも機能統合先としての履歴がなかった。
   - **影響**：学校詳細・再編フィルタから明野↔真壁の双方向関係が追えなかった。
   - **対応**：既存スキーマ（`schools.schema.json`）を変更せず双方向リンクを追加（真壁高校の `status_fy2026: active` は不変）。
3. **Web UIのハードコード件数（`site/app.js`）**
   - **事実**：県立高校探索タブの再編フィルタに `再編・閉校・新設履歴ありのみ（16校）` と件数がハードコードされていた。
   - **対応**：`DB.overview.counts.schools_with_reorganization_history` の動的参照に変更（真壁高校の履歴追加に伴い `17校` へ自動整合）。

---

## 4. 数値・対象範囲への影響確認

修正前リポジトリ（`/home/ubuntu/ibaraki-high-school-statistics/`）と修正後作業コピー（`/home/ubuntu/ibaraki-high-school-statistics-v0.2.1-audit-fix/`）の導出JSON 7ファイル全件を再帰比較した結果：

- **統計数値（在学者数・募集定員・実入学者数・疑似コホート人数/増減/水準・卒業後進路・中途退学）の変更：0件（完全一致）**
- **比較可能性ステータス（`comparability_status`・`g3_to_g4_status`）の変更：0件（完全一致）**
- **意図的に変更されたメタ集計値・再編フラグ（全3点）**：
  1. `overview_summary.json` の `counts.schools_with_reorganization_history` が **`16` → `17`** に変化（AUD-01対応で真壁高等学校 `D108223100028` に機能統合受入先としての双方向履歴を追加したため。現役県立高校92校・中等教育学校3校・計102コードの収録対象範囲自体は不変）。
  2. `enrollment_trends_r04_r07.json` / `derived_municipal_enrollment_r04_r07.csv` の `reorganization_warning_flag` が `schools.yaml` の `event_type` ベースの動的生成名に統一され、結城市・坂東市・桜川市にも参考フラグが付与された（`reorganization_note` との1対1整合のため）。
  3. `pseudo_cohorts_r04_r07.json` の県西地域 `includes_reorg_municipalities` が **`1`自治体（筑西市のみ） → `4`自治体（結城市・筑西市・坂東市・桜川市）** に拡充された（正本からの動的生成化に伴う正当な網羅性向上）。

---

## 5. 受領版 `independent_audit.py` の扱い・実行結果および `obs_int` 影響調査

### 5.1 受領ファイルの同一性・ハッシュ記録
- **受領ファイル**：`/home/ubuntu/upload/independent_audit.py`（UTF-8 / LF / `25,738 bytes`）
- **受領ファイルのSHA-256**：`06f9e2f57d81620318a9083e4701e1b774966905cbe5f725ee93033b7d5d744a`（つむぎさん報告値と完全一致）
- **改変の有無**：**無改変のまま（read-only）** で参照・実行し、改変版は作成していない。
- **未確認事項（限界）**：こうじくんのローカル環境（`/Users/koji/ibaraki-high-school/independent_audit.py`）で前回実際に実行された実ファイルには本サンドボックスからアクセスできないため、受領版との**バイト単位の一致は未確認**（ローカルで `shasum -a 256 /Users/koji/ibaraki-high-school/independent_audit.py` による照合が必要）。

### 5.2 無改変 `independent_audit.py` の修正前後実行結果比較

| チェックID | 修正前（`--skip-repro`） | 修正後（フル実行） | 差異・所見 |
|---|---|---|---|
| `REPRO-COPY-01` | SKIPPED | **PASS**（0件） | 隔離コピー上での4スクリプト再生成＋manifest一致を確認 |
| `IND-STRUCT-01` | PASS | **PASS**（0件） | 正本・導出構造整合 |
| `IND-SRC-01` | **FAIL**（2件：`SRC-MEXT-ESTAT-DROPOUT-R07`） | **PASS**（0件） | **AUD-02完全解消** |
| `IND-ADM-01` | PASS | **PASS**（0件） | 入試857件再集計一致 |
| `IND-ENR-01` | PASS | **PASS**（0件） | R8在籍再集計一致 |
| `IND-COHORT-01` | PASS | **PASS**（0件） | 疑似コホート再計算一致 |
| `IND-GRAD-01` | PASS | **PASS**（0件） | 卒業後進路排他・再掲一致 |
| `IND-TEXT-01` | **FAIL**（8件） | **FAIL**（7件） | `pseudo_cohorts_r04_r07.json` の実誤記は解消（8→7件）。残存7件は無改変スクリプト側の既知誤検知2パターンのみ（下記詳述） |
| `IND-PNG-01` | PASS（11枚） | **PASS**（13枚） | AUD-01・AUD-02確認用2枚を含む全13枚のCRC・XMP検証通過 |
| `AUDIT-INTEGRITY-01` | PASS | **PASS**（0件） | スクリプト完全性通過 |

- **`IND-TEXT-01` 残存7件の内訳（すべて無改変スクリプトの判定方式に起因する誤検知であることを確認済み）**：
  1. 5ファイル（`schools.yaml`, `school_admissions_r04_r08.yaml`, `school_enrollment_r08.yaml`, `school_profiles_r04_r08.json`, `site/data/bundle.json`）：無改変スクリプトがファイル全体に対して `if "明野" in txt and "下館第二" in txt` で判定しているため、両校が独立した県立高校として同一データファイルに収録されているだけで検知される。各ファイル内の筑西市注記および明野高校の履歴に「下館第二」は一切含まれていないことを `CHK-REORG-01` と目視で確認済み。
  2. 2ファイル（`site/index.html`, `site/app.js`）：フッターおよび権利・再配布方針の説明文中の「原資料ファイル（`sources/raw/`）：権利確認前のため非収録・非再配布」という文字列に `"sources/raw/"` が含まれるために検知されたもので、実際のローカル原資料パス（`local_raw_path` や実ファイルパス）の漏洩ではない。

### 5.3 `obs_int(cell)` の「読み取れない値を0として扱う処理」の実際データ影響調査
- **該当箇所**：`independent_audit.py` 66〜69行目の `obs_int(cell)` は、セル値が `int`/`float` でない場合（欠測や文字列など）に `return 0` へフォールバックする実装となっている。
- **対象データ全数調査結果（全1,900セル）**：
  - `data/master/school_admissions_r04_r08.yaml`：`recruitment_capacity` 857セル（すべて `status=observed`, `int`）、`actual_entrants` 857セル（`observed` 856セル + `zero` 1セル、すべて `int`）
  - `data/master/school_enrollment_r08.yaml`：リーフ行 `students` 183セル（すべて `status=observed`, `int`）＋中等教育学校D2 `upper_students` 3セル（すべて `status=observed`, `int`）
  - **非数値フォールバック（0強制変換）が発動したセル数：`0 / 1,900セル`**
- **結論と限界の明記**：現在の正本データに対しては `obs_int` のフォールバックは一度も発動しておらず、今回の `IND-ADM-01`・`IND-ENR-01` 結果への実数値影響はゼロです。ただし、将来データに欠測や文字列が混入した場合には誤って0合算されうる設計上の注意点が存在します。また、**`independent_audit.py` のPASSは「YAML正本から導出データ・Web出力までの整合および限定的テキスト・PNG検査」の範囲に限られ、原資料（PDF/Excel）から正本YAMLへの抽出正確性を含む「全件の正確性」を保証するものではありません。**

---

## 6. 再生成・セルフチェック・Playwright検証の実行手順・環境・結果

- **実行環境**：Ubuntu Linux（クラウドサンドボックス `sandbox:root:7vipH8scqjQ1dPT2HqkE7E`）、Python 3.12、`pyyaml`, `jsonschema`, `pillow`, `playwright` + `/usr/bin/chromium`、Git 2.43.0（`exiftool` 未導入）。
- **実行コマンドと結果（すべて `/home/ubuntu/ibaraki-high-school-statistics-v0.2.1-audit-fix/` で実行）**：

```bash
python3 scripts/generate_outputs.py           # 成功（JSON 10・CSV 12 再生成）
python3 scripts/build_statistics.py           # 成功（JSON 7・CSV 13 再生成）
python3 scripts/build_site.py                 # 成功（bundle.json・site_manifest.json 再生成）
python3 scripts/self_check.py                 # ALL_PASS (31/31) -> audit/self_check_results.yaml
python3 scripts/test_self_check_negatives.py  # ALL_PASS (13/13) -> audit/negative_test_results.yaml
python3 scripts/verify_site_playwright.py     # ALL_PASS (8機能テスト・5,462要素コントラスト最小7.29:1・13枚PNGメタデータ)
```

---

## 7. 未解決事項とつむぎさんに確認してほしい点

### 未解決・未実施事項（第二次独立監査は継続中）
1. **原資料ファイル（PDF・Excel・HTML）から正本YAMLへの独立抽出照合**：本対応の範囲外であり未実施。権利未確認原資料はZIP非同梱のため、`sources/RAW_SOURCES_ACQUISITION_GUIDE.md` のURL・SHA-256に基づき監査側で照合予定。
2. **こうじくんローカル実行版 `independent_audit.py` のSHA-256照合**：受領版（`06f9e2f5...`）とのバイト単位同一性はローカル環境での確認待ち。
3. **実機スクリーンリーダー（VoiceOver / NVDA）・実機スマートフォン実操作・`exiftool` 検証・GitHub Pages実配信確認**：本サンドボックス環境制約および外部公開停止条件により引き続き未検証。
4. **オーナー最終判断待ち事項（v0.2より継続）**：R8学校基本調査の扱い（令和9年2月県詳細報待ちかe-Stat先行補完か）、定時制収録の確定、データ・コードの最終ライセンス確定、外部公開最終承認。

### つむぎさんへの再監査確認依頼ポイント
1. **AUD-01**：県教委一次資料3点と `schools.yaml`（明野↔真壁の双方向機能統合リンク）、動的生成された8自治体の再編注記（特に筑西市・桜川市・常陸太田市）、`CHK-REORG-01` の妥当性、および確認キャプチャ `audit/screenshots/pc_04b_chikusei_reorg_note.png`。
2. **AUD-02**：`headline_kpis` の正本YAML動的取得化、`SRC-ESTAT-DROPOUT-R07` 整合、`CHK-SRC-REF-02` の対象範囲（58ファイル・9,239構造化参照）と対象外区分の妥当性、および確認キャプチャ `pc_01_overview.png`・`pc_06b_source_trace_dropout_r07.png`。
3. **AUD-03**：`CHK-DERIVED-02` における `net_change_g3_to_g4` と `level_g4_vs_g1_pct` の分離検査・必須キー存在検証・禁止キー検出、および `scripts/test_self_check_negatives.py`（13/13）の検出力。
4. **差分と再現性**：`audit/v0.2_to_v0.2.1_changed_files.yaml`・`audit/v0.2_to_v0.2.1_code_and_master.diff` の意図確認、および `independent_audit.py` の `IND-TEXT-01` 誤検知2パターンと `obs_int` フォールバックの監査ツール側での扱い。
