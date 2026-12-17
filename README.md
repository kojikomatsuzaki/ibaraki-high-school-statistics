# 茨城県高等学校在学動態・進路統計データベース

Ibaraki High School Enrollment Dynamics and Graduate Destination Database

本リポジトリは、茨城県立高等学校（現役92校＋県立中等教育学校3校＋令和4〜8年度間の廃止7コード＝計102コード）を軸に、入学・在学動態・卒業後進路に関する公開一次統計をYAML正本として構造化し、導出統計・疑似コホートおよび公開前静的Webサイトを決定論的に再現可能とする公共研究データ基盤です。

## 現在の工程と停止条件（v0.2.1 再監査提出版・仕様書 v0.2 準拠）

2026年12月17日現在、**プロジェクト仕様書 v0.2** に基づく公開前完成案（v0.2）に対し、結城つむぎによる第二次独立監査の途中報告で指摘された3件（**AUD-01・AUD-02・AUD-03**）の修正・再生成・セルフチェック強化（31項目＋負のテスト13項目）・実ブラウザ再検証（8機能テスト・13枚PNGメタデータ検証）を完了した **再監査提出版（v0.2.1）** です。なお、原資料から正本YAMLへの独立抽出照合など第二次独立監査には未実施項目が残っており、**第二次独立監査全体は未完了**です。

- **旧版（v0.1）からの変更点**：旧版の「セルフチェック後、独立監査前に停止」条件は v0.2 で改訂され、統計処理・Web公開前完成案まで一気通貫で整備しました。
- **現在の停止ゲート（外部公開前ハードストップ）**：**GitHub Pagesの公開、Publicリポジトリへの反映、その他第三者がアクセスできる状態での外部公開・共有は、結城つむぎによる第二次独立監査およびオーナー（小松崎浩司）の最終承認まで停止**しています。
- **PM共有スナップショット**：統計処理着手前の工程1〜5状態スナップショットZIPも別途作成・共有済みです。

## ディレクトリ構成

```text
ibaraki-high-school-statistics/
├── README.md                                  # 本ファイル（v0.2）
├── .github/workflows/validate-and-build.yml   # GitHub Actions 検証・ビルドCI案（Pages公開は承認待ち無効）
├── sources/
│   ├── source_registry.yaml                   # 一次情報源台帳（正本：35件、R7 8月正誤表・R8 e-Stat追記済）
│   ├── RAW_SOURCES_ACQUISITION_GUIDE.md       # 除外済み原資料の取得先URL・配置パス・SHA-256ガイド
│   └── raw/                                   # ローカル検証用原資料（.gitignore除外・ZIP/公開対象外）
├── schema/                                    # YAML正本の JSON Schema（7ファイル）
├── data/
│   ├── master/                                # 【正本】YAML（9ファイル：観測値のみ）
│   │   ├── regions.yaml                       # 公式地域区分3系統・44市町村マスタ
│   │   ├── classifications.yaml               # 値状態・課程・統一学科・排他/再掲進路の分類定義
│   │   ├── schools.yaml                       # 県立高校・中等教育学校マスタ（102コード）
│   │   ├── school_admissions_r04_r08.yaml     # 県立高校別 入学者選抜（令和4〜8年度）
│   │   ├── school_enrollment_r08.yaml         # 県立高校別 在籍者・学級・教職員（令和8年5月1日）
│   │   ├── pref_school_basic_survey_r04_r08.yaml # 学校基本調査 県計・公私別・44市町村別（R4〜R7＋R8確報県計）
│   │   ├── pref_dropout_r03_r07.yaml          # 文科省e-Stat 中途退学者・理由別（R3〜R7・茨城県全高校）
│   │   ├── coverage_matrix.yaml               # 収録状況・欠測マトリクス
│   │   └── pseudo_cohort_readiness.yaml       # 疑似コホート定義・比較不能条件・非混同規約
│   ├── generated/                             # YAML正本からの1対1機械可読変換（JSON 10・CSV 12・manifest）
│   └── derived/                               # 【導出統計】YAML正本のみから集計した統計・疑似コホート（JSON 7・CSV 13・manifest）
├── site/                                      # 【公開前完成案】純静的Webサイト（外部CDN非依存）
│   ├── index.html                             # セマンティックHTML5・6タブ・モーダル・SVGパターン定義
│   ├── styles.css                             # WCAG AA/AAA高コントラスト・レスポンシブ・印刷対応CSS
│   ├── app.js                                 # 全6ビュー・構造化SVG二重符号化チャート・WAI-ARIAキーボード操作
│   └── data/                                  # build_site.py 生成の bundle.json・site_manifest.json
├── scripts/
│   ├── build_master_yaml.py                   # sources/raw/ → data/master/（原資料取得環境用）
│   ├── generate_outputs.py                    # data/master/ → data/generated/（raw非依存）
│   ├── build_statistics.py                    # data/master/ → data/derived/（raw非依存）
│   ├── build_site.py                          # data/master/ + data/derived/ → site/data/（raw非依存）
│   ├── self_check.py                          # 全31項目の自動検証（正本・導出統計・再編・出典網羅・再現性）
│   ├── test_self_check_negatives.py           # 欠陥注入による負のテスト（13項目・AUD-01〜03検出力実証）
│   └── verify_site_playwright.py              # ローカル閉域(127.0.0.1) Playwright動作確認・A11y・13枚画面キャプチャ・PNGメタデータ検証
├── docs/
│   ├── 01_source_registry.md                  # 情報源台帳（人間可読版・35件・確認候補2点記録）
│   ├── 02_collectability_and_coverage.md      # 収集可能性・欠測・権利/ライセンス候補・確認候補結果
│   ├── 03_information_architecture.md         # データモデル・導出統計・静的Web設計・SVG/PNGメタデータ方針
│   └── 04_progress_and_audit_handover.md      # 進捗・判断根拠・所要時間・第二次監査受渡し・GitHub公開引継ぎ手順
├── audit/
│   ├── self_check_results.yaml                # 自動セルフチェック結果（31/31 ALL_PASS）
│   ├── negative_test_results.yaml             # 負のテスト実行結果（13/13 ALL_PASS）
│   ├── 01_mana_self_check_report.md           # まなによる総合セルフチェック報告書（v0.2.1）
│   ├── web_verification_results.yaml          # Playwright実ブラウザ検証・A11y・PNGメタデータ実測ログ
│   ├── 02_web_verification_and_accessibility_report.md # Web動作確認・A11y報告書（直接/自動/未検証を厳密分離）
│   ├── 03_phase2_audit_response_aud01_03.md   # 第二次監査途中報告(AUD-01〜03)対応報告書・再監査引継ぎ資料
│   ├── v0.2_to_v0.2.1_changed_files.yaml      # 修正前後の全変更ファイル一覧・前後SHA-256・変更理由
│   ├── v0.2_to_v0.2.1_code_and_master.diff    # 正本・台帳・スクリプト・Webソースの統一差分
│   └── screenshots/                           # PC(9枚)・モバイル(4枚) 画面キャプチャPNG（標準iTXt/XMP埋込検証済）
└── logs/
    └── work_log.yaml                          # 時系列作業ログ・介入回数・所要時間・環境確認
```

## 再現・検証・ローカルプレビュー手順

原資料ファイル（`sources/raw/`）がなくても、YAML正本のみから全派生データ・導出統計・Webバンドルの再生成および全31項目の自動検証＋13項目の負のテストを再現できます。

```bash
# 必要パッケージ（Python 3.12）
pip3 install pyyaml jsonschema pillow playwright

# 1. YAML正本から機械可読CSV/JSONを再生成
python3 scripts/generate_outputs.py

# 2. YAML正本から導出統計・疑似コホートを再生成
python3 scripts/build_statistics.py

# 3. 公開前静的Webサイトのデータバンドルを再生成
python3 scripts/build_site.py

# 4. 全31項目の自動セルフチェックと13項目の負のテストを実行
python3 scripts/self_check.py
python3 scripts/test_self_check_negatives.py

# 5. ローカル閉域（127.0.0.1のみ・外部非公開）でPlaywright実ブラウザ検証を実行
python3 scripts/verify_site_playwright.py

# 6. 手元ブラウザでのローカル閉域プレビュー（外部非公開）
python3 -m http.server --bind 127.0.0.1 8000 --directory site
```

原資料からYAML正本を再構築する場合は、`sources/RAW_SOURCES_ACQUISITION_GUIDE.md` の手順に従い一次資料を `sources/raw/` に配置したうえで `python3 scripts/build_master_yaml.py` を実行してください。

## 権利・ライセンスと原資料の取扱い

- `sources/raw/` 配下の一次資料ファイルは `.gitignore` で除外し、リポジトリおよび配布ZIPに含めません（取得先URLとSHA-256は `sources/RAW_SOURCES_ACQUISITION_GUIDE.md` と `sources/source_registry.yaml` に記録）。
- YAML正本・導出データおよびプログラムコードのライセンスは未確定です。候補（データ：CC BY 4.0候補、コード：MIT License候補）と留意点を `docs/02_collectability_and_coverage.md` に整理しており、オーナー最終承認時に確定します。

## 体制

- プロジェクトオーナー・監修：小松崎浩司
- 要求仕様・PM：高橋さやか
- 調査・設計・構築：草場まな
- 独立監査：結城つむぎ

