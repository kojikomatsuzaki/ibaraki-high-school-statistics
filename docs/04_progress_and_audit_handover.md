# 進捗・判断根拠・実績記録・第二次監査および公開引継ぎガイド（v0.2）

本プロジェクトの仕様書 v0.2 に基づく全作業記録（工程1〜5＋PMスナップショット共有＋確認候補2点精査＋統計処理・疑似コホート＋公開前静的Web完成案＋ローカル閉域実ブラウザ動作確認・アクセシビリティ検証・画面キャプチャ）および、結城つむぎによる第二次独立監査と将来の外部公開に向けた引継ぎ情報をまとめます。機械可読な時系列ログは `logs/work_log.yaml` に保存しています。

## 1. 工程別実施状況（v0.2 準拠）

| 工程 | 状態 | 実施概要 |
|---|---|---|
| 1. 情報源調査 | **完了** | 6系統並行調査＋v0.2確認候補2点精査。一次資料**35件**を台帳化（R7 8月正誤表・R8 e-Stat追記済）。 |
| 2. 収集可能性評価 | **完了** | L1〜L6の収録率・欠測一覧・定時制分離収録案・個別校PDF見送り・権利/ライセンス候補を整理。 |
| 3. 情報設計 | **完了** | YAML正本モデル、102学校コード、再編系譜、16統一学科、排他/再掲進路、3公式地域区分、疑似コホート仕様とJSON Schema 7本を作成。 |
| 4. データ収集・構造化 | **完了** | `data/master/*.yaml`（9正本）と `data/generated/`（JSON 10・CSV 12）を決定論的に生成。 |
| 5. PM向け中間スナップショット共有 | **完了** | 工程1〜5完了時点ZIP（`ibaraki-high-school-statistics_phase1-5_snapshot_20261217.zip`、54ファイル・原資料0件）を作成・共有済み。 |
| 6. 確認候補2点の一次資料精査 | **完了** | R8確報（県HTML概要のみ・詳細報R9.2予定 vs 文科省e-Stat県/設置者別公開済）およびR7 8月正誤表（全16頁・画像頁目視含め私立認定こども園のみ、高校影響0）を確認・台帳記録。 |
| 7. 統計処理・疑似コホート集計 | **完了** | `scripts/build_statistics.py`（YAML正本のみ入力）により `data/derived/`（JSON 7・CSV 13・manifest）を生成。 |
| 8. 公開前静的Web完成案の実装 | **完了** | `scripts/build_site.py` と `site/`（HTML/CSS/Vanilla JS・構造化SVG二重符号化・WAI-ARIA・外部CDNなし）を構築。 |
| 9. 自動検証＋ローカル閉域ブラウザ検証・キャプチャ | **完了** | `self_check.py` **29/29 ALL_PASS**。ローカル閉域 `127.0.0.1` Playwright検証 **ALL_PASS**。PC 7枚・モバイル 4枚のPNGキャプチャに標準iTXt/XMPメタデータ埋込＋抽出検証完了。 |
| 10. つむぎによる第二次独立監査（途中報告受領） | **進行中（未完了）** | 途中報告で指摘3件（AUD-01〜AUD-03）を受領。原資料→正本YAML抽出照合等は引き続き未実施。 |
| 10b. 途中報告指摘（AUD-01〜03）修正・再検証 | **完了（再監査提出版 v0.2.1）** | 修正前ZIP・リポジトリを無改変保全のうえ別作業コピーで3件修正・再生成、`self_check.py` 31/31・負のテスト13/13・Playwright 8項目/PNG 13枚すべてPASS。詳細は `audit/03_phase2_audit_response_aud01_03.md`。 |
| 11. 第二次監査完了・オーナー最終承認・外部公開 | **停止中（監査継続・承認待ち）** | **第二次独立監査全体は未完了。外部公開（Public GitHub push / GitHub Pages / 第三者共有）は監査完了およびオーナー最終承認まで厳格に停止。** |

## 2. 主な自律判断と根拠（v0.2追記分含む）

1. **原資料と導出統計の厳密分離**：`data/master/`（一次観測値）、`data/generated/`（1対1機械可読変換）、`data/derived/`（導出統計・疑似コホート）、`site/data/`（Web表示バンドル）の4層に分離し、下流3層はすべて `sources/raw/` に一切アクセスせず決定論的に再生成できます。
2. **誤読防止のUI・データ強制**：疑似コホートとe-Stat中途退学の分離表示・非混同警告、定時制3→4年比率の算出見合わせ（`null`）、進路の排他A〜Gと非加算再掲R1・R2のパネル分離、学校一覧の非序列ソート（学校コード順・五十音順のみ）をコードと検証テストの双方で担保しました。
3. **目視＋自動チェックによる不具合7件の早期解消**：拡張版 `self_check.py` と初回画面キャプチャの目視精査により、地域正式名称キー不一致、単一学科校R8在籍 `record_scope` 不一致、市町村進路表の自治体名キー不整合、中退理由凡例3キー、折れ線右端ラベル近接重なり等を検出し、全件修正後に再検証しました。
4. **デジタル情報資源メタデータ基本方針の適用**：SVGは `text`・`title`・`desc`・`g` の構造化XMLとして生成し、全11枚のPNGスクリーンショットには標準 `iTXt` および XMP（Dublin Core）を無劣化埋め込みのうえピクセルSHA-256と独立バイナリCRC/抽出検証を実施しました。

## 3. 所要時間・人間の介入・クレジット消費の記録

| 項目 | 記録値（2026年12月17日時点） | 備考 |
|---|---|---|
| 作業開始時刻 | `2026-12-17T09:36:10+09:00` | オーナー実行依頼受領時刻 |
| 工程1〜5完了時刻 | `2026-12-17T10:33:00+09:00` | 経過約57分（うち初期ファイル共有待機約18分、実質自律作業約39分） |
| v0.2 公開前完成案完了時刻 | `2026-12-17T11:15:00+09:00`（予定確定値を `logs/work_log.yaml` に記録） | v0.2指示受領（10:42）後の実質自律作業：約33分／累計自律作業：約72分 |
| v0.2.1 AUD-01〜03対応完了時刻 | `2026-12-17T13:50:00+09:00`（確定値を `logs/work_log.yaml` に記録） | 監査報告・`independent_audit.py` 受領（13:26）後の実質自律作業：約24分／累計自律作業：約96分 |
| 人間の介入回数 | **6回** | ①09:36 開始依頼、②09:54 v0.1仕様書・監査指示書共有、③09:55 監査指示書趣旨確認、④10:42 v0.2改訂3文書共有、⑤13:20 第二次監査途中報告(AUD-01〜03)対応依頼、⑥13:26 監査報告書・再出力版 `independent_audit.py` 共有 |
| 人間の介入時間（合計） | **確認不能（不明）** | オーナー側での操作・閲覧時間はサンドボックス側から計測不可のため推測せず「不明」 |
| クレジット消費量・金額 | **確認不能（不明）** | サンドボックス内ツールからはクレジット消費量・請求金額を取得できないため仕様に従い「確認不能（不明）」と記録。かなで（Dots）既存DBとの比較整理は仕様書v0.2第8節に従いオーナー／PM側で実施。 |

## 4. 結城つむぎさん第二次独立監査（再監査）への受渡し一式

修正前監査ZIP（`ibaraki-high-school-statistics_v0.2_prepub_audit_20261217.zip`、SHA-256 `6ed283ed162db24fcd87e0fda7c78a18c29889124e3ebf1d6714a16bbed6b166`）を無改変保全したうえで、再監査用ZIP（`ibaraki-high-school-statistics_v0.2.1_reaudit_20261217.zip`、原資料 `sources/raw/` と `.git/` を完全除外）に以下一式を収録しています。

1. **情報源台帳・取得ガイド**：`sources/source_registry.yaml`（35件）、`sources/RAW_SOURCES_ACQUISITION_GUIDE.md`、`docs/01_source_registry.md`
2. **設計・カバレッジ・引継ぎ文書**：`docs/02_collectability_and_coverage.md`、`docs/03_information_architecture.md`、`docs/04_progress_and_audit_handover.md`、`README.md`
3. **YAML正本・スキーマ**：`data/master/*.yaml`（9ファイル）、`schema/*.schema.json`（7ファイル）
4. **機械可読生成物・導出統計**：`data/generated/`（JSON 10・CSV 12）、`data/derived/`（JSON 7・CSV 13）
5. **公開前静的Web完成案**：`site/`（`index.html`, `styles.css`, `app.js`, `data/bundle.json`, `data/site_manifest.json`）
6. **生成・検証スクリプト一式**：`scripts/build_master_yaml.py`, `generate_outputs.py`, `build_statistics.py`, `build_site.py`, `self_check.py`, `test_self_check_negatives.py`, `verify_site_playwright.py`
7. **監査用検証記録・差分・画面キャプチャ**：`audit/03_phase2_audit_response_aud01_03.md`、`audit/v0.2_to_v0.2.1_changed_files.yaml`、`audit/v0.2_to_v0.2.1_code_and_master.diff`、`audit/self_check_results.yaml`（31/31）、`audit/negative_test_results.yaml`（13/13）、`audit/01_mana_self_check_report.md`、`audit/web_verification_results.yaml`、`audit/02_web_verification_and_accessibility_report.md`、`audit/screenshots/*.png`（PC 9枚・モバイル 4枚＝計13枚、AUD-01/AUD-02確認用2枚含む、PNG標準メタデータ検証済）
8. **作業ログ・CI定義案**：`logs/work_log.yaml`、`.github/workflows/validate-and-build.yml`

## 5. GitHub・GitHub Pages 公開引継ぎ手順（オーナー最終承認後のみ実施）

2026-12-17 時点で `gh auth status` は `The user has not enabled GitHub integration.` であるため、ローカルGitリポジトリ（`/home/ubuntu/ibaraki-high-school-statistics`）として整備済みです。**以下の手順は、第二次監査対応およびオーナーの最終承認・ライセンス確定が完了した後にのみ実行してください。**

```bash
cd /home/ubuntu/ibaraki-high-school-statistics

# 1. 原資料が追跡対象に含まれていないことを厳重確認（出力が空であること）
git ls-files sources/raw/

# 2. 公開前にプレビュー用リボン文言（site/index.html の prepub-ribbon）とライセンス表記を更新し再検証
python3 scripts/generate_outputs.py
python3 scripts/build_statistics.py
python3 scripts/build_site.py
python3 scripts/self_check.py
python3 scripts/verify_site_playwright.py

# 3. 確定したGitHubリポジトリへ登録・push（オーナー承認後）
git remote add origin https://github.com/<owner>/ibaraki-high-school-statistics.git
git push -u origin main

# 4. GitHub Pages 有効化
# GitHubリポジトリ Settings -> Pages -> Build and deployment: GitHub Actions を選択し、
# .github/workflows/validate-and-build.yml 内のコメントアウト済み deploy-pages ジョブを有効化する。
```
