# 公開前Webサイト 動作確認・アクセシビリティ・メタデータ検証報告書（v0.2.1 再監査提出版）

作成日：2026年12月17日｜実施者：草場まな｜機械可読結果：`audit/web_verification_results.yaml`｜検証スクリプト：`scripts/verify_site_playwright.py`

**重要方針（つむぎさん第二次監査指示書 v0.2 準拠）**：本報告書では、**「直接実行して確認できた項目」**、**「自動計測・バイナリ検証等で確認した項目」**、および**「本環境では未検証の項目」**を厳密に区別して記録します。

## 1. 検証環境と外部非公開の厳守

- **配信方式**：Python `http.server` をローカル閉域ループバック（`http://127.0.0.1:<ephemeral_port>`）のみにバインドし、検証終了直後に即時停止しました。
- **外部公開・共有**：GitHub Pages公開、Publicリポジトリ反映、外部ネットワーク公開は一切行っていません（オーナー最終承認前の停止条件を厳守）。
- **実行ブラウザ**：ヘッドレス Chromium（`/usr/bin/chromium`、Playwright Python API 経由、`locale="ja-JP"`）。
- **検証ビューポート**：PC `1440×900`、モバイル `390×844`（DPR=2、`is_mobile=True`, `has_touch=True`）。

## 2. 直接実行して確認できた項目（Direct Verification）

### 2.1 全6ビュー描画・実行時エラーゼロ確認
PC（1440×900）およびモバイル（390×844）の全6タブ（概要・県立高校別探索・地域/市町村別・在学動態/疑似コホート/中退・卒業後進路・出典/来歴/制約）を直接遷移し、以下を確認しました。

- `console.error`：**0件**（初回実行時に検出した `/favicon.ico` 404 をインラインSVG favicon追加で解消後、再確認）
- 未捕捉例外（`pageerror`）：**0件**
- HTTP 4xx/5xx リクエスト失敗：**0件**

### 2.2 インタラクティブ機能・キーボード操作テスト（8/8 PASS）

| テストID | 検証した操作 | 実測結果 | 判定 |
|---|---|---|---|
| `FT-KEY-01` | タブバー上のキーボード操作（`ArrowRight` / `End` / `Home`） | `tab-overview` → `tab-schools` → `tab-provenance` → `tab-overview` へフォーカスと表示パネルが連動遷移 | PASS |
| `FT-SCH-01` | 高校探索の再編フィルタ、名称検索（`水戸第一`）、詳細モーダル表示、`Escape` 閉鎖、フォーカス復帰 | 再編フィルタで `17 / 102 コード`（真壁高校の機能統合受入先追加を反映）、検索で `1 / 102 コード`、水戸第一詳細（R8在籍723人・18学級・入試5か年グラフ）表示、`Escape` で閉鎖後、起動元の詳細ボタン（`D108220100015`）へフォーカス復帰 | PASS |
| `FT-REG-01` | 公式地域区分3系統切替による常陸大宮市・大子町の境界移動検証（R8全日制） | `pref_5region` の県北地域（13校・定員2,040・実入学1,418）→ `edu_office_jurisdiction` の県北教育事務所（10校・定員1,760・実入学1,322）および水戸教育事務所（22校・定員4,250・実入学3,560）へ3校・定員280・実入学96が正確に移動し、全県計は不変 | PASS |
| `FT-AUD01-01` | **AUD-01修正確認**：市町村別疑似コホート表の筑西市行の表示・出典検証 | 「明野高等学校」「真壁高等学校」「機能統合」「`SRC-IBK-EDU-REFORM-II`」が表示され、「下館第二」が含まれないことを直接確認（`pc_04b_chikusei_reorg_note.png` 撮影済） | PASS |
| `FT-DYN-01` | 疑似コホート設置者切替（公立→私立）および定時制3→4年比率の表示確認 | 「3→4年比率：算出見合わせ」バッジの表示、および私立系列切替時の表キャプション変更を確認 | PASS |
| `FT-DST-01` | 卒業後進路の表示系列切替（全県5か年／設置者別4か年／地域別4か年）およびR1・R2分離確認 | 設置者別8行（4年×公私）、地域別5行の描画と、「非加算・再掲」独立セクションの分離表示を確認 | PASS |
| `FT-PRV-01` | 情報源台帳（35件）のキーワード検索（`正誤表`） | 令和7年度7月・8月正誤表の2件が正確に抽出されることを確認 | PASS |
| `FT-AUD02-01` | **AUD-02修正確認**：概要中退KPI出典ボタン `SRC-ESTAT-DROPOUT-R07` クリックによる台帳追跡 | 出典タブへ遷移して該当1行（文科省e-Stat 表6-8/6-9・一次資料URL付き）がハイライト抽出されることを確認（`pc_06b_source_trace_dropout_r07.png` 撮影済） | PASS |

### 2.3 画面キャプチャ目視確認で発見・修正した不具合の記録
初回撮影後の目視確認および自動検証により計7件の不具合・改善点を検出し、修正後に全29項目のセルフチェックとPlaywright再検証・再撮影を実施して解消を確認しました。

1. `build_statistics.py` の地域別集計キー不整合（`regions.yaml` 正式名称 `県北地域`・`水戸`・`水戸教育事務所` 等と `REGION_ORDER_MAP` の不一致）および附属中サブ行 `subrow_type` 文字列不一致を修正（`CHK-DERIVED-01` で検出）。
2. `build_statistics.py` の学校別プロファイル R8在籍 `record_scope` 判定不整合（単一学科校が0人表示となる不具合）を修正し、`CHK-DERIVED-05` を追加して全102校合算が全日制44,978人・定時制1,386人・通信制923人・専攻科64人・中等後期1,144人と完全一致することを確認（モーダル目視で検出）。
3. `build_statistics.py` の再編注意自治体マップ `08212`（常陸太田市）の注記文言誤記を修正（地域表目視で検出）。
4. `site/app.js` 44市町村別卒業後進路表の自治体名参照キー（`municipality_name` → `entity_name`）を修正（進路表目視で検出）。
5. `site/app.js` 中途退学理由凡例のキー名3件（`illness_injury_death`, `problem_behavior_etc`, `other_reasons`）をデータに一致させ100%日本語表示化（中退グラフ目視で検出）。
6. `site/app.js` 地域別5か年折れ線グラフ右端の近接ラベル重なり（県央3,464 vs 県西3,463、鹿行1,423 vs 県北1,418）を衝突回避配置＋引出線で解消（折れ線グラフ目視で検出）。
7. `site/index.html` のインラインSVGファビコン追加（404コンソールエラー解消）および `school-reorg-checkbox` の明示的 `for`/`aria-label` 追加（無名コントロール解消）。

## 3. 自動計測・構造検証で確認した項目（Automated / Indirect Verification）

### 3.1 アクセシビリティ実測サマリ（全6ビュー）

| ビュー | ランドマーク (`header/nav/main/footer` + skip) | `h1`数 / 見出し飛び | 可視SVGチャート全数 (`role="img"+title+desc`) | 可視テーブル全数 (`caption`+`th[scope]`) | 無名コントロール | コントラスト実測要素数（最小比 / AA違反） | PC横溢れ | モバイル390px横溢れ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1. 概要 | 完備 (`lang="ja"`) | 1 / 0 | 0 (OK) | 1 (OK) | 0 | 84要素（最小 **7.29:1** / 違反0） | 0px | 0px |
| 2. 県立高校探索 | 完備 | 1 / 0 | 0 (OK) | 1 (OK) | 0 | 969要素（最小 **7.29:1** / 違反0） | 0px | 0px |
| 3. 地域・市町村 | 完備 | 1 / 0 | 1 (OK) | 2 (OK) | 0 | 447要素（最小 **7.29:1** / 違反0） | 0px | 0px |
| 4. 在学動態・中退 | 完備 | 1 / 0 | 2 (OK) | 5 (OK) | 0 | 499要素（最小 **7.29:1** / 違反0） | 0px | 0px |
| 5. 卒業後進路 | 完備 | 1 / 0 | 1 (OK) | 3 (OK) | 0 | 460要素（最小 **7.44:1** / 違反0） | 0px | 0px |
| 6. 出典・来歴 | 完備 | 1 / 0 | 0 (OK) | 3 (OK) | 0 | 272要素（最小 **7.29:1** / 違反0） | 0px | 0px |

- 色覚多様性・白黒印刷配慮：全SVGグラフで Okabe-Ito 準拠パレットに加え、SVG `<pattern>`（斜線・ドット・横線・縦線・格子等）、折れ線の線種（実線・破線・点線・一点鎖線）およびマーカー形状（丸・四角・三角・ひし形・十字）と直接数値ラベルの二重符号化を実装しました。

### 3.2 画面キャプチャ一覧とPNG標準メタデータ検証（全13枚）
すべての画面キャプチャ（`audit/screenshots/` 配下13ファイル：PC 9枚・モバイル 4枚、AUD-01/AUD-02確認用2枚を含む）に対し、デジタル情報資源メタデータ基本方針に基づき、PNG標準 `iTXt` チャンクおよび XMP（`XML:com.adobe.xmp`, Dublin Core / DCMI Terms）を可逆埋め込みしました。不明な権利・ライセンスは推測せず `"Undecided (pre-publication audit draft; owner final approval pending)"` として明示しています。

全13枚について以下を実ツール・独立バイナリ検証で確認済みです（詳細は `audit/web_verification_results.yaml` 参照）：
- メタデータ埋め込み前後のRGBAピクセルSHA-256が **13/13完全一致**（画質変化ゼロ）。
- 独立バイナリPNGチャンクパーサによる全チャンクCRC検証でエラー **0件**。
- `XML:com.adobe.xmp` および `Title`, `Description`, `Author`, `Creation Time`, `Software`, `Source`, `Comment` の全7種の `iTXt` 抽出を確認（なお本サンドボックスには `exiftool` が未導入のため `exiftool_verified: null` であり、独立バイナリパーサ＋Pillow再読込で代替検証済みです）。

| ファイル名 | 対象画面 | 解像度 |
|---|---|---|
| `audit/screenshots/pc_01_overview.png` | PC：概要・収録範囲・AUD-02修正後KPI出典ボタン | 1440×3142 |
| `audit/screenshots/pc_02_schools.png` | PC：県立高校別探索（102コード一覧） | 1440×6874（全ページ） |
| `audit/screenshots/pc_02b_school_modal_mito1.png` | PC：学校詳細モーダル（水戸第一高等学校） | 1440×900 |
| `audit/screenshots/pc_03_regions.png` | PC：地域別3系統・44市町村別比較 | 1440×4348 |
| `audit/screenshots/pc_04_dynamics.png` | PC：在学動態・疑似コホート・e-Stat中退 | 1440×6194 |
| `audit/screenshots/pc_04b_chikusei_reorg_note.png` | **PC（AUD-01確認）**：筑西市・桜川市再編注記（明野→真壁機能統合・出典表示） | 1440×900 |
| `audit/screenshots/pc_05_destinations.png` | PC：卒業後進路（排他A〜G・非加算R1/R2・市町村別） | 1440×4150 |
| `audit/screenshots/pc_06_provenance.png` | PC：出典台帳35件・不一致・権利・再現手順 | 1440×5324（全ページ） |
| `audit/screenshots/pc_06b_source_trace_dropout_r07.png` | **PC（AUD-02確認）**：KPI `SRC-ESTAT-DROPOUT-R07` クリック後の台帳追跡表示 | 1440×900 |
| `audit/screenshots/mobile_01_overview.png` | モバイル（390×844, DPR=2）：概要 | 780×1688 |
| `audit/screenshots/mobile_02_schools.png` | モバイル（390×844, DPR=2）：県立高校別探索 | 780×1688 |
| `audit/screenshots/mobile_04_dynamics.png` | モバイル（390×844, DPR=2）：在学動態・疑似コホート | 780×1688 |
| `audit/screenshots/mobile_05_destinations.png` | モバイル（390×844, DPR=2）：卒業後進路 | 780×1688 |

## 4. 未検証項目（Unverified Items — 推測せず明示）

以下の項目は本クラウドサンドボックス環境または外部公開停止条件の制約上、**未検証**です。

1. **実機スクリーンリーダーによる人間主体の読み上げ聴取テスト**：macOS VoiceOver、Windows NVDA、iOS VoiceOver 等での実音声確認は未実施（DOM/ARIA属性・見出し・フォーカス復帰のみ直接・自動確認済み）。
2. **実機スマートフォン（iPhone / Android）での実タッチ操作・ピンチ拡大テスト**：Chromiumのモバイルエミュレーション（390×844, DPR=2, `has_touch=True`）による代替検証のみ実施。
3. **外部公開環境（GitHub Pages 等）でのHTTPS配信・キャッシュ・相対パス挙動**：オーナー最終承認前の外部公開禁止規定により未実施。
4. **`exiftool` によるPNGメタデータ再読込**：本環境に `exiftool` コマンドが存在しないため、独立バイナリPNGチャンクパーサ（CRC＋iTXt復号）および Pillow 再読込による検証で代替。
