#!/usr/bin/env python3
"""
Deterministic YAML Master Builder for:
  茨城県高等学校在学動態・進路統計データベース
  (Ibaraki High School Enrollment Dynamics and Graduate Destination Database)

Reads ONLY verified local primary source files under sources/raw/
and emits human-readable, provenance-rich YAML master files under:
  - sources/source_registry.yaml
  - data/master/*.yaml

No estimates, no imputed missing values, strict distinction of:
  observed / zero / missing / not_disclosed / not_applicable / not_surveyed / source_error
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import openpyxl
import pdfplumber
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / 'sources' / 'raw'
MASTER = ROOT / 'data' / 'master'
RETRIEVED_AT = '2026-12-17'


class CleanDumper(yaml.SafeDumper):
    pass


def _str_representer(dumper: yaml.SafeDumper, data: str):
    if '\n' in data:
        return dumper.represent_scalar('tag:yaml.org,2002:str', data, style='|')
    return dumper.represent_scalar('tag:yaml.org,2002:str', data)


CleanDumper.add_representer(str, _str_representer)


# schools.yaml と定義書は同じ生成処理で更新する。
SCHOOL_CODE_DEFINITIONS_PATH = ROOT / 'docs' / 'school_code_definitions.md'
SCHOOL_MASTER_HEADER = (
    '# 学校コード・学校種別・状態の値の定義は、\n'
    '# docs/school_code_definitions.md をご確認ください。\n'
)
SCHOOL_CODE_DEFINITIONS = """# 学校コードと学校マスタの値の定義

<!-- この文書は scripts/build_master_yaml.py から生成されます。変更は生成元に反映してください。 -->

## 対象と基準時点

`data/master/schools.yaml` は、令和4〜8年度に収録された茨城県立高校・県立中等教育学校の学校コードを保持します。現行の `status_fy2026` および表示上の分類は令和8年度時点のデータであり、現在の状態を保証するものではありません。

## 学校種別

| 値 | 意味 |
| --- | --- |
| `D1` | 高等学校 |
| `D2` | 中等教育学校 |

学校種別は現存・再編の状態を示すものではありません。

## 学校コードと再編履歴

`status_fy2026` は、このデータベースにおける令和8年度時点の学校コードと再編状況に関する分類です。文部科学省の一覧にある学校コードの属性情報廃止年月日と、別途確認した学校・課程の再編履歴に基づきます。学校そのものの廃校日を一律に示す値ではありません。

| 値 | 意味 | 画面上の扱い |
| --- | --- | --- |
| `active` | 基準時点で有効な学校コード | 学校種に応じた県立高校・県立中等教育学校 |
| `active_part_time_phasing_out` | 学校は存続し、定時制課程の募集停止・閉課程予定などの履歴がある | 県立高校 |
| `active_campus_partnership` | 学校は存続し、学校連携型キャンパス制の履歴がある | 県立高校 |
| `phasing_out` | 募集停止や機能統合・閉校予定などの履歴がある | 基準時点では県立高校 |
| `closed` | 文部科学省の学校コード属性情報に廃止年月日がある | 過去の学校コード |

`mext_attr_set_date` と `mext_attr_abolish_date` はコードの属性情報の設定日・廃止日です。実際の開校日・閉校日や課程の廃止日と同一とは限りません。`reorganization_history` の `event_type`・日付・注記・出典をあわせて確認してください。再編情報の詳細には継続確認が必要なものもあります。

画面の「県立高校」「県立中等教育学校」は、それぞれ `D1`・`D2` かつ `status_fy2026 != closed` のコードを示します。「過去の学校コード」は `status_fy2026 == closed` を示します。各年度の基準日や対象数は更新時に確認してください。
"""


def write_school_code_definitions() -> None:
    """定義書を学校マスタの生成元から再現可能に出力する。"""
    SCHOOL_CODE_DEFINITIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHOOL_CODE_DEFINITIONS_PATH.write_text(SCHOOL_CODE_DEFINITIONS, encoding='utf-8')


def dump_yaml(path: Path, data: Any, header: str = '') -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.dump(
        data,
        Dumper=CleanDumper,
        allow_unicode=True,
        sort_keys=False,
        width=120,
        default_flow_style=False,
    )
    path.write_text(header + text, encoding='utf-8')

def sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def norm_str(s: Any) -> str:
    if s is None:
        return ''
    t = str(s).replace('\u3000', ' ').replace('\n', ' ').strip()
    t = re.sub(r'\s+', ' ', t)
    return t


def nfkc_num_str(s: Any) -> str:
    return unicodedata.normalize('NFKC', norm_str(s))


def parse_cell_value(val: Any, zero_symbol_is_zero_or_na: str = 'zero_or_not_applicable') -> dict[str, Any]:
    """
    Parse an Excel/PDF/HTML statistical cell without losing original symbol semantics.
    Returns dict with keys: value (int|float|None), value_status, raw_value.
    """
    if val is None:
        return {'value': None, 'value_status': 'missing', 'raw_value': None}
    raw_s = str(val).strip()
    if raw_s == '':
        return {'value': None, 'value_status': 'missing', 'raw_value': ''}
    if raw_s.startswith('#') and raw_s.endswith('!'):
        return {'value': None, 'value_status': 'source_error', 'raw_value': raw_s}
    if raw_s in ('-', '－', '―', '‐', '−'):
        return {'value': None, 'value_status': zero_symbol_is_zero_or_na, 'raw_value': raw_s}
    if raw_s in ('…', '...', '⋯'):
        return {'value': None, 'value_status': 'not_surveyed', 'raw_value': raw_s}
    if raw_s in ('*', '＊', 'x', 'X', '×'):
        return {'value': None, 'value_status': 'not_disclosed', 'raw_value': raw_s}
    if isinstance(val, (int, float)):
        if isinstance(val, float) and val.is_integer():
            v = int(val)
        else:
            v = round(val, 4) if isinstance(val, float) else val
        return {'value': v, 'value_status': 'zero' if v == 0 else 'observed', 'raw_value': raw_s}
    cleaned = nfkc_num_str(raw_s).replace(',', '').replace(' ', '')
    cleaned = cleaned.replace('△', '-').replace('▲', '-')
    if re.fullmatch(r'-?\d+', cleaned):
        v = int(cleaned)
        return {'value': v, 'value_status': 'zero' if v == 0 else 'observed', 'raw_value': raw_s}
    if re.fullmatch(r'-?\d+\.\d+', cleaned):
        v = float(cleaned)
        return {'value': v, 'value_status': 'zero' if v == 0.0 else 'observed', 'raw_value': raw_s}
    return {'value': None, 'value_status': 'unparsed_text', 'raw_value': raw_s}


# ---------------------------------------------------------------------------
# 1. SOURCE REGISTRY (sources/source_registry.yaml)
# ---------------------------------------------------------------------------
def build_source_registry() -> dict[str, Any]:
    entries = [
        {
            'source_id': 'SRC-MEXT-CODE-R04',
            'title': '文部科学省 学校コード一覧（令和4年5月1日時点・確定版・東日本CSV）',
            'issuer': '文部科学省',
            'category': 'school_master',
            'target_years': ['2022'],
            'reference_date': '2022-05-01',
            'url': 'https://www.mext.go.jp/content/221222-mxt-mxt_chousa01-1000011635_2.csv',
            'index_url': 'https://www.mext.go.jp/b_menu/toukei/mext_01087.html',
            'pages_or_tables': 'CSV全行のうち都道府県番号08（茨城県）・学校種D1/D2・設置区分2（公立）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'mext_terms_cc_by_4_compatible_check_needed',
                'summary': '文部科学省ウェブサイト利用規約（CC BY 4.0互換、数値・簡単な表は著作権対象外）がサイト全体に適用されるが、学校コード個別ページに明示的ライセンス表記はなく要オーナー確認。',
                'terms_url': 'https://www.mext.go.jp/b_menu/1351168.htm',
                'raw_file_redistribution': 'do_not_redistribute_raw_without_approval',
            },
            'local_raw_path': 'sources/raw/school_codes/mext-school-code-2022-east.csv',
            'notes': '属性情報設定・廃止年月日はコード管理上の日付であり、実開閉校日とは別管理。',
        },
        {
            'source_id': 'SRC-MEXT-CODE-R05',
            'title': '文部科学省 学校コード一覧（令和5年5月1日時点・確定版・東日本CSV）',
            'issuer': '文部科学省',
            'category': 'school_master',
            'target_years': ['2023'],
            'reference_date': '2023-05-01',
            'url': 'https://www.mext.go.jp/content/20230809-mxt_chousa01-000011635_2.csv',
            'index_url': 'https://www.mext.go.jp/b_menu/toukei/mext_01087.html',
            'pages_or_tables': 'CSV全行のうち都道府県番号08・学校種D1/D2・設置区分2（公立）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'mext_terms_cc_by_4_compatible_check_needed',
                'summary': '文部科学省サイト利用規約（CC BY 4.0互換）の適用範囲を確認対象とする。',
                'terms_url': 'https://www.mext.go.jp/b_menu/1351168.htm',
                'raw_file_redistribution': 'do_not_redistribute_raw_without_approval',
            },
            'local_raw_path': 'sources/raw/school_codes/mext-school-code-2023-east.csv',
            'notes': '令和5年4月改編のIT未来高校・つくばサイエンス高校のコード設定を確認。',
        },
        {
            'source_id': 'SRC-MEXT-CODE-R06',
            'title': '文部科学省 学校コード一覧（令和6年5月1日時点・確定版・東日本CSV）',
            'issuer': '文部科学省',
            'category': 'school_master',
            'target_years': ['2024'],
            'reference_date': '2024-05-01',
            'url': 'https://www.mext.go.jp/content/20241226-mxt_chousa01-000011635_2.csv',
            'index_url': 'https://www.mext.go.jp/b_menu/toukei/mext_01087.html',
            'pages_or_tables': 'CSV全行のうち都道府県番号08・学校種D1/D2・設置区分2（公立）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'mext_terms_cc_by_4_compatible_check_needed',
                'summary': '文部科学省サイト利用規約（CC BY 4.0互換）の適用範囲を確認対象とする。',
                'terms_url': 'https://www.mext.go.jp/b_menu/1351168.htm',
                'raw_file_redistribution': 'do_not_redistribute_raw_without_approval',
            },
            'local_raw_path': 'sources/raw/school_codes/mext-school-code-2024-east.csv',
            'notes': '友部高校の属性情報廃止年月日（2024/5/1）を確認。',
        },
        {
            'source_id': 'SRC-MEXT-CODE-R07',
            'title': '文部科学省 学校コード一覧（令和7年5月1日時点・確定版・東日本CSV）',
            'issuer': '文部科学省',
            'category': 'school_master',
            'target_years': ['2025'],
            'reference_date': '2025-05-01',
            'url': 'https://www.mext.go.jp/content/20251226-mxt_chousa01-000011635_2.csv',
            'index_url': 'https://www.mext.go.jp/b_menu/toukei/mext_01087.html',
            'pages_or_tables': 'CSV全行のうち都道府県番号08・学校種D1/D2・設置区分2（公立）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'mext_terms_cc_by_4_compatible_check_needed',
                'summary': '文部科学省サイト利用規約（CC BY 4.0互換）の適用範囲を確認対象とする。',
                'terms_url': 'https://www.mext.go.jp/b_menu/1351168.htm',
                'raw_file_redistribution': 'do_not_redistribute_raw_without_approval',
            },
            'local_raw_path': 'sources/raw/school_codes/mext-school-code-2025-east.csv',
            'notes': 'つくば工科高校の属性情報廃止年月日（2025/5/1）を確認。',
        },
        {
            'source_id': 'SRC-MEXT-CODE-R08',
            'title': '文部科学省 学校コード一覧（令和8年5月1日時点・暫定版・東日本CSV）',
            'issuer': '文部科学省',
            'category': 'school_master',
            'target_years': ['2026'],
            'reference_date': '2026-05-01',
            'url': 'https://www.mext.go.jp/content/20260825-mxt_chousa01-000011635_2-1.csv',
            'index_url': 'https://www.mext.go.jp/b_menu/toukei/mext_01087.html',
            'pages_or_tables': 'CSV全行のうち都道府県番号08・学校種D1/D2・設置区分2（公立）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'mext_terms_cc_by_4_compatible_check_needed',
                'summary': '暫定版。確定版公表時に更新・再検証が必要。',
                'terms_url': 'https://www.mext.go.jp/b_menu/1351168.htm',
                'raw_file_redistribution': 'do_not_redistribute_raw_without_approval',
            },
            'local_raw_path': 'sources/raw/school_codes/mext-school-code-2026-east.csv',
            'notes': '勝田高校の属性情報廃止年月日（2026-05-01）を確認。暫定版である旨をメタデータに保持。',
        },
        {
            'source_id': 'SRC-IBK-EDU-LIST-R08',
            'title': '市町村教育委員会・公立学校等一覧（令和8年5月1日時点）Excel',
            'issuer': '茨城県教育委員会（教育庁総務課 法制・教育統計担当）',
            'category': 'school_enrollment',
            'target_years': ['2026'],
            'reference_date': '2026-05-01',
            'url': 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2026/10/ibaraki-school-list.xlsx',
            'index_url': 'https://kyoiku.pref.ibaraki.jp/about/survey/school-list/',
            'pages_or_tables': 'シート 2-2-1県立中（R8）, 2-2-2県立中等（R8）, 2-2-3県立高全日制（R8）, 2-2-4県立高定時制（R8）, 2-2-5県立高通信制、専攻科（R8）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'unknown_needs_owner_decision',
                'summary': '案内ページに「データとしてご活用ください」と記載あるが、具体的オープンライセンス・再配布条件は未明記。サイト末尾に画像の無許可二次利用禁止あり。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': 'sources/raw/school_list/ibaraki-school-list-r8.xlsx',
            'notes': '令和4〜7年度の過年度版は県教委サイト上では確認できず（最新年度上書き型）。全校共通の学年別生徒数列はなし。',
        },
    ]

    # Admissions PDFs R4-R8
    adm_meta = [
        ('R04', '2022', '令和4年度 茨城県立高等学校入学者選抜実施状況報告書', 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2023/02/0610houkoku.pdf', 'https://kyoiku.pref.ibaraki.jp/post-16203/', 'r04_nyushi_houkoku.pdf', '表紙は令和4年5月。附属中からの入学者は日立第一80人。'),
        ('R05', '2023', '令和5年度 茨城県立高等学校入学者選抜実施状況報告書', 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2023/06/262e9e3c78ed6d094605b910ec8145c3.pdf', 'https://kyoiku.pref.ibaraki.jp/post-24691/', 'r05_nyushi_houkoku.pdf', '本文p3(PDF p6)定時制合格者計500人と本文p9(PDF p12)学校別定時制計499人に1人の相違あり（入学者計は496人で一致）。'),
        ('R06', '2024', '令和6年度 茨城県立高等学校入学者選抜実施状況報告書', 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/06/ff5d06eb1c111c7f6567ce78056313be.pdf', 'https://kyoiku.pref.ibaraki.jp/post-30882/', 'r06_nyushi_houkoku.pdf', '通信制水戸南の別表あり。明野高校・太田第一定時制の最終募集年度。'),
        ('R07', '2025', '令和7年度 茨城県立高等学校入学者選抜実施状況報告書', 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2025/06/pdf20250618defbsdv.pdf', 'https://kyoiku.pref.ibaraki.jp/gakko/nyushi/highschool/', 'r07_nyushi_houkoku.pdf', '附属中からの入学予定者507人・実入学505人。定時制は追加入学を含むため入学者数483人が合格者計482人を上回る。'),
        ('R08', '2026', '令和8年度 茨城県立高等学校入学者選抜実施状況報告書', 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2026/05/0410ad7676a75e78278710e65813054d.pdf', 'https://kyoiku.pref.ibaraki.jp/post-40203/', 'r08_nyushi_houkoku.pdf', '公開ページ令和8年5月29日付。明野高校・太田第一定時制・勝田高校は募集なし。'),
    ]
    for rc, fy, title, url, idx_url, fname, note in adm_meta:
        entries.append({
            'source_id': f'SRC-IBK-EDU-ADM-{rc}',
            'title': title,
            'issuer': '茨城県教育委員会',
            'category': 'school_admissions',
            'target_years': [fy],
            'reference_date': f'{fy}-04 (入学者選抜・入学実績、統一基準日未記載)',
            'url': url,
            'index_url': idx_url,
            'pages_or_tables': 'PDF p4(本文p1)募集定員, p5(p2)一般入学, p6(p3)連携型・第2次募集・入学者数, p7-11(p4-8)学校別全日制, p12(p9)学校別定時制・課程学科別集計・備考',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'unknown_needs_owner_decision',
                'summary': '統計表の再配布ライセンス未明記。序文に進路指導等への活用を推奨する記載あり。PDF原本の再配布は不可とし、出典明示による事実数値の構造化可否をオーナー確認対象とする。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': f'sources/raw/admissions/{fname}',
            'notes': note,
        })

    # Pref School Basic Survey Excel (R4-R7) + R8 confirmed HTML + errata
    kihon_meta = [
        ('R04', '2022', 'gakucho2022k', '2022', '第28〜32表（入学・学年別・学科別）、第50〜55表（卒業後進路）', '令和4年5月1日現在（卒業後状況は令和4年3月卒・5月1日現在）'),
        ('R05', '2023', 'gakucho2023', '2023', '第28〜32表（入学・学年別・学科別）、第51〜56表（卒業後進路）', '令和5年5月1日現在（卒業後状況は令和5年3月卒・5月1日現在）'),
        ('R06', '2024', 'gakucho2024', '2024', '第28〜32表（入学・学年別・学科別）、第51〜56表（卒業後進路）', '令和6年5月1日現在（卒業後状況は令和6年3月卒・5月1日現在）'),
        ('R07', '2025', 'gakucho2025', '2025', '第28〜32表（入学・学年別・学科別）、第51〜56表（卒業後進路）。※第33表生徒数に#REF!セルを確認。', '令和7年5月1日現在（卒業後状況は令和7年3月卒・5月1日現在）'),
    ]
    for rc, fy, slug, yr_s, tbl_desc, ref_d in kihon_meta:
        entries.append({
            'source_id': f'SRC-IBK-STAT-KIHON-{rc}-HYOU7',
            'title': f'令和{int(rc[1:])}年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕統計表（hyou7.xlsx）',
            'issuer': '茨城県政策企画部統計課',
            'category': 'pref_school_basic_survey',
            'target_years': [fy],
            'reference_date': f'{fy}-05-01',
            'url': f'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/{slug}/documents/hyou7.xlsx',
            'index_url': f'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/{slug}/hyou.html',
            'pages_or_tables': tbl_desc.split('、')[0],
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'pref_site_policy_restricted_check_needed',
                'summary': '茨城県サイトポリシーは著作物の無断転用を禁止。統計データ固有のオープンライセンス表記なし。原Excel再配布は行わない。なお文部科学省e-Stat側（CC BY 4.0互換）にも県計同等表が存在する。',
                'terms_url': 'https://www.pref.ibaraki.jp/bugai/koho/kenmin/misc/shitepolicy.html',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': f'sources/raw/pref_kihon/{yr_s}-hyou7.xlsx',
            'notes': f'{ref_d}。国立学校は報告書本文から除外。公立は文科省学校コード5年全件照合により茨城県立高校のみ（市町村立0校）であることを確認済みだが、原分類名「公立」をそのまま保持する。',
        })
        entries.append({
            'source_id': f'SRC-IBK-STAT-KIHON-{rc}-HYOU15',
            'title': f'令和{int(rc[1:])}年度茨城の学校統計（学校基本調査結果報告書）高等学校〔全日制・定時制〕卒業後の状況調査（hyou15.xlsx）',
            'issuer': '茨城県政策企画部統計課',
            'category': 'pref_graduate_destination',
            'target_years': [fy],
            'reference_date': f'{fy}-05-01 (対象：{fy}年3月卒業者)',
            'url': f'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/{slug}/documents/hyou15.xlsx',
            'index_url': f'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/{slug}/hyou.html',
            'pages_or_tables': tbl_desc.split('、')[1] if '、' in tbl_desc else tbl_desc,
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'pref_site_policy_restricted_check_needed',
                'summary': '茨城県サイトポリシー適用。原Excel再配布不可。',
                'terms_url': 'https://www.pref.ibaraki.jp/bugai/koho/kenmin/misc/shitepolicy.html',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': f'sources/raw/pref_kihon/{yr_s}-hyou15.xlsx',
            'notes': f'{ref_d}。令和4年度は第50表、令和5〜7年度は第51表に表番号が変更。令和6年度第52表の公私別一般課程等に秘匿/不詳記号「*」あり。',
        })

    entries.extend([
        {
            'source_id': 'SRC-IBK-STAT-KIHON-R07-ERRATA',
            'title': '令和7年度学校基本調査結果報告書 正誤表（参考・年次統計 2026年7月15日）',
            'issuer': '茨城県政策企画部統計課',
            'category': 'errata',
            'target_years': ['2025'],
            'reference_date': '未記載（2026-07-15訂正案内）',
            'url': 'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/nenji-260715.pdf',
            'index_url': 'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/index.html',
            'pages_or_tables': '175ページ 参考（年次統計）2 令和7年3月卒 就職者等計 43→4,086',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'pref_site_policy_restricted_check_needed',
                'summary': '茨城県サイトポリシー適用。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': 'sources/raw/pref_kihon/r7-nenji-errata-260715.pdf',
            'notes': '年次統計の誤植訂正記録として保持。hyou15.xlsx第51表の実数（自営69+無期3,847+有期18+臨時152=4,086）とは整合。',
        },
        {
            'source_id': 'SRC-IBK-STAT-KIHON-R07-ERRATA-AUG',
            'title': '令和7年度学校基本調査結果 正誤表（2026年8月24日掲載）',
            'issuer': '茨城県政策企画部統計課',
            'category': 'errata',
            'target_years': ['2025'],
            'reference_date': '未記載（2026-08-24掲載・PDF作成2026-08-21）',
            'url': 'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/documents/r7seigohyou.pdf',
            'index_url': 'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2025/index.html',
            'pages_or_tables': '全16ページ（p4, 6, 11, 12, 14, 30表33, 49第1表総括, 55-60第4・5表, 117第45・46表, 147-148年次統計：すべて下妻市の私立幼保連携型認定こども園1園の訂正）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'pref_site_policy_restricted_check_needed',
                'summary': '茨城県サイトポリシー適用。原PDF再配布不可。',
                'terms_url': 'https://www.pref.ibaraki.jp/bugai/koho/kenmin/misc/shitepolicy.html',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': 'sources/raw/pref_kihon/r7-seigohyou-260824.pdf',
            'notes': 'v0.2確認候補2の精査結果：全16ページ（画像埋め込みp11・p12・p49含む）を確認し、訂正対象はすべて私立幼保連携型認定こども園（下妻市1園減・在園者22人減等）であり、本DB収録対象の高等学校統計（第28〜36表・第50〜51表等）への影響がないことを確認。同一報告書の公式正誤表として来歴追跡のため台帳登録。',
        },
        {
            'source_id': 'SRC-IBK-STAT-KIHON-R08-CONFIRMED',
            'title': '令和8年度学校基本調査結果（確報）',
            'issuer': '茨城県政策企画部統計課',
            'category': 'pref_school_basic_survey',
            'target_years': ['2026'],
            'reference_date': '2026-05-01 (卒業後状況は2026年3月卒・5月1日現在)',
            'url': 'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2026k/index.html',
            'index_url': 'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/kyoiku/gakucho2026k/index.html',
            'pages_or_tables': '本文およびHTML表4〜5（高校全日制・定時制卒業後状況）、表6〜7（通信制）、表10〜11（中等教育学校後期課程）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_html',
            'rights_and_redistribution': {
                'status': 'pref_site_policy_restricted_check_needed',
                'summary': '茨城県サイトポリシー適用。2026年12月16日公表。詳細報告書（公私別・市町村別・学年別Excel）は令和9年2月目途公表予定。',
                'terms_url': 'https://www.pref.ibaraki.jp/bugai/koho/kenmin/misc/shitepolicy.html',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': 'sources/raw/pref_kihon/2026k-index.html',
            'notes': '速報（2026-08-26）を更新した確報値。公私別・市町村別・学年別詳細はこのページでは未公表。',
        },
        {
            'source_id': 'SRC-MEXT-KIHON-R08-ESTAT',
            'title': '令和8年度学校基本調査（確報）結果の概要およびe-Stat統計表一覧',
            'issuer': '文部科学省',
            'category': 'pref_school_basic_survey',
            'target_years': ['2026'],
            'reference_date': '2026-05-01 (卒業後状況は2026年3月卒・5月1日現在)',
            'url': 'https://www.e-stat.go.jp/stat-search/files?page=1&toukei=00400001&tstat=000001011528&cycle=0',
            'index_url': 'https://www.mext.go.jp/b_menu/toukei/chousa01/kihon/kekka/k_detail/2026_00001.htm',
            'pages_or_tables': 'e-Stat令和8年度確報（2026-12-16公開）：学校調査票（高等学校 全日制・定時制）110表、卒業後の状況調査票（高等学校 全日制・定時制）39表等（全国・都道府県別・設置者別に加え、市町村別表あり。2026-12-22に茨城県44市町村の卒業後進路（全日制・定時制、全設置者、男女計・男・女）を原Excelで確認。学年別在籍の市町村別表も一覧で確認済みだが原Excel照合は未実施）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_web_portal',
            'rights_and_redistribution': {
                'status': 'mext_estat_cc_by_4_compatible_check_needed',
                'summary': '文部科学省サイト利用規約・e-Stat利用規約（CC BY 4.0互換・出典明記）の適用範囲を確認対象とする。',
                'terms_url': 'https://www.e-stat.go.jp/terms-of-use',
                'raw_file_redistribution': 'do_not_redistribute_raw_without_approval',
            },
            'local_raw_path': None,
            'notes': '2026-12-17確認時、茨城県側の詳細報告書「令和8年度茨城の学校統計」は令和9年2月目途公表予定。2026-12-22追加確認により、国（文科省・e-Stat）の令和8年度確報に茨城県44市町村別の卒業後進路表が存在することを確認し、旧注記を訂正。表eyx-235・239・243（全設置者）の原Excel IDは000040547642・000040547646・000040547650。県計と市町村行の合計及び男女計の整合を確認し、県確報の卒業者数・大学等進学者数と一致。県詳細報告書との市町村別照合は未実施。正本の観測値・収録年度は変更せず、別出典として先行補完するかはオーナー判断。詳細はdocs/estat_municipal_tables_verification_20261222.mdを参照。',
        },
        {
            'source_id': 'SRC-IBK-EDU-GRAD-R05',
            'title': 'Ⅱ 高等学校等生徒の卒業後の進路状況調査（令和5年3月卒）',
            'issuer': '茨城県教育委員会',
            'category': 'pref_graduate_destination',
            'target_years': ['2023', '2022'],
            'reference_date': '2023-05-01',
            'url': 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/02/kousotsu-r5.pdf',
            'index_url': 'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/02/kousotsu-r5.pdf',
            'pages_or_tables': '表1〜17（県立・私立別、全日制・定時制別、学部系統別、産業別等）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'unknown_needs_owner_decision',
                'summary': '再配布条件未明記。原PDF再配布不可。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': 'sources/raw/graduate_board/kousotsu-r5.pdf',
            'notes': '学校基本調査と併せて実施。本文17.5%と表2・9の17.6%の表記揺れ、および製造業就職者2,103人（県統計課HTMLは2,110人）の資料間不一致を保持。',
        },
    ])

    # e-Stat Dropout R3-R7
    estat_meta = [
        ('R03', '2021', '000032250627', '000032250628', 'r03_6-8_dropout.xlsx', 'r03_6-9_reason.xlsx', '2022-10-27'),
        ('R04', '2022', '000040108404', '000040108405', 'r04_6-8_dropout.xlsx', 'r04_6-9_reason.xlsx', '2023-10-06'),
        ('R05', '2023', '000040221447', '000040221448', 'r05_6-8_dropout.xlsx', 'r05_6-9_reason.xlsx', '2024-10-31'),
        ('R06', '2024', '000040366395', '000040366396', 'r06_6-8_dropout.xlsx', 'r06_6-9_reason.xlsx', '2025-10-31'),
        ('R07', '2025', '000040534308', '000040534310', 'r07_6-8_dropout.xlsx', 'r07_6-9_reason_hs.xlsx', '2026-12-16'),
    ]
    for rc, fy, id8, id9, f8, f9, pub_d in estat_meta:
        entries.append({
            'source_id': f'SRC-ESTAT-DROPOUT-{rc}',
            'title': f'児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査（令和{int(rc[1:])}年度）表6-8・表6-9 都道府県別中途退学者数・事由別（国公私立高等学校）',
            'issuer': '文部科学省（掲載：政府統計の総合窓口 e-Stat）',
            'category': 'pref_dropout',
            'target_years': [fy],
            'reference_date': f'{fy}-04-01 在籍者数分母／{fy}年度間（{fy}-04-01〜{int(fy)+1}-03-31）中途退学者数',
            'url': f'https://www.e-stat.go.jp/stat-search/files?stat_infid={id8}',
            'secondary_url': f'https://www.e-stat.go.jp/stat-search/files?stat_infid={id9}',
            'index_url': 'https://www.e-stat.go.jp/stat-search/files?page=1&toukei=00400304&tstat=000001112655',
            'pages_or_tables': f'表6-8 (statInfId={id8}) および 表6-9 (statInfId={id9})、茨城県行（コード08）',
            'retrieved_at': RETRIEVED_AT,
            'published_or_updated_at': pub_d,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'cc_by_4_compatible_estat',
                'summary': 'e-Stat利用規約により、出典・加工明記で複製・公衆送信・商用利用・再配布可能（CC BY 4.0互換）。数値データ・簡単な表は著作権対象外。',
                'terms_url': 'https://www.e-stat.go.jp/terms-of-use',
                'raw_file_redistribution': 'allowed_with_attribution',
            },
            'local_raw_path': f'sources/raw/estat_dropout/{f8}',
            'local_raw_path_secondary': f'sources/raw/estat_dropout/{f9}',
            'notes': '対象は国公私立高等学校（全日制・定時制・通信制および中等教育学校後期課程を含む）。広域通信制高校を含むため在籍者数分母が約9〜10.6万人となる。令和7年度表6-8は特別支援学校高等部を併記するが高等学校列のみ分離収録。',
        })

    # Reference & Region & Reorganization sources
    entries.extend([
        {
            'source_id': 'SRC-IBK-PREF-5REGION',
            'title': '茨城県 5地域区分（県北・県央・鹿行・県南・県西）市町村対応表（茨城県景気ウォッチャー調査概要／県内の市町村）',
            'issuer': '茨城県政策企画部統計課・総務部知事公室広報広聴課',
            'category': 'regional_classification',
            'target_years': ['2022', '2023', '2024', '2025', '2026'],
            'reference_date': '2015-04-01（現行44市町村体制と整合確認済：2026-12-17）',
            'url': 'https://www.pref.ibaraki.jp/kikaku/tokei/fukyu/tokei/betsu/bukka/watch/chogai.html',
            'secondary_url': 'https://www.pref.ibaraki.jp/towns/',
            'pages_or_tables': '本文「地域・市町村対応表」全44市町村',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_html',
            'rights_and_redistribution': {
                'status': 'pref_site_policy_restricted_check_needed',
                'summary': '行政上の地域対応事実（44市町村区分）。原HTML再配布は不可。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': 'sources/raw/regions/chogai.html',
            'notes': '県北6（常陸大宮市・大子町含む）・県央9・鹿行5・県南14・県西10＝計44市町村。',
        },
        {
            'source_id': 'SRC-IBK-EDU-SEARCH-AREA',
            'title': '茨城県教育委員会 県立高校検索（5地区別検索結果：県北・鹿行・水戸・県南・県西）',
            'issuer': '茨城県教育委員会',
            'category': 'regional_classification',
            'target_years': ['2026'],
            'reference_date': '未記載（2026-12-17時点取得）',
            'url': 'https://kyoiku.pref.ibaraki.jp/gakko/highschool/high-school-guide/search-highschool/',
            'pages_or_tables': '検索結果全100件（県北16・鹿行10・水戸23・県南28・県西23、課程別延べ掲載）',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_html',
            'rights_and_redistribution': {
                'status': 'unknown_needs_owner_decision',
                'summary': 'テキスト・区分名の再配布条件未明記。画像は無許可二次利用禁止。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': 'sources/raw/regions/kenritsu_search_areas_parsed.json',
            'notes': '全100件実校照合の結果、常陸大宮市・大子町は「県北」に属し、「水戸」地区は県庁「県央」地域と地理境界が一致。法的通学区域の定義とは確認できず。',
        },
        {
            'source_id': 'SRC-IBK-EDU-OFFICE',
            'title': '教育事務所―県内教育事務所と管轄市町村',
            'issuer': '茨城県教育委員会',
            'category': 'regional_classification',
            'target_years': ['2022', '2023', '2024', '2025', '2026'],
            'reference_date': '未記載（2026-12-17時点確認）',
            'url': 'https://kyoiku.pref.ibaraki.jp/about/iinkai/organization/kyoiku-jimusho/',
            'pages_or_tables': '県内5教育事務所と管轄44市町村一覧',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_html',
            'rights_and_redistribution': {
                'status': 'unknown_needs_owner_decision',
                'summary': '行政管轄の事実。テキスト再配布条件未明記。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': None,
            'notes': '主に市町村立学校の行政管轄。常陸大宮市・大子町を「水戸教育事務所」に含める点が県庁5地域区分・県立高校検索と異なる。',
        },
        {
            'source_id': 'SRC-IBK-EDU-CHANGES',
            'title': '学校の新設・廃止等の情報（令和2年度末〜令和7年度末・令和8年度当初）',
            'issuer': '茨城県教育委員会',
            'category': 'school_reorganization',
            'target_years': ['2021', '2022', '2023', '2024', '2025', '2026'],
            'reference_date': '各学校の異動年月日を個別記載',
            'url': 'https://kyoiku.pref.ibaraki.jp/about/survey/changes/',
            'secondary_urls': [
                'https://kyoiku.pref.ibaraki.jp/about/survey/changes/changes2023/',
                'https://kyoiku.pref.ibaraki.jp/about/survey/changes/changes2022/',
                'https://kyoiku.pref.ibaraki.jp/about/survey/changes/changes2021/',
            ],
            'pages_or_tables': '新設・廃止・変更・休止の各表',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_html',
            'rights_and_redistribution': {
                'status': 'unknown_needs_owner_decision',
                'summary': '学校設置廃止の公的事実。サイト共通で画像二次利用禁止。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': None,
            'notes': 'changes2024/およびchanges2025/は404（非掲載）。勝田閉校(R8.3.31)、つくば工科→つくばサイエンス・友部→IT未来(R5.4.1)、岩井・坂東総合→坂東清風(R4.3.31)、太田第二・佐竹→太田西山(R3.3.31)を確認。',
        },
        {
            'source_id': 'SRC-IBK-EDU-REFORM-II',
            'title': '県立高等学校改革プラン 実施プランⅡ期（令和6年1月）',
            'issuer': '茨城県教育委員会（高校教育課 高校教育改革推進室）',
            'category': 'school_reorganization',
            'target_years': ['2024', '2025', '2026', '2027'],
            'reference_date': '2024-01',
            'url': 'https://kyoiku.pref.ibaraki.jp/gakko/highschool/restructure/kaikaku-plan/',
            'secondary_urls': [
                'https://kyoiku.pref.ibaraki.jp/wp-content/uploads/2024/01/7cb30805cf519abb3791470a9134476b.pdf',
                'https://kyoiku.pref.ibaraki.jp/kaiken/kaiken-32448/',
            ],
            'pages_or_tables': '概要版PDF p.1「2 再編の定義」（改編統合と機能統合の区分）、p.2「3 実施内容（1）統合（機能統合：明野→真壁）・（2）閉課程（太田第一定時制）・（3）学校連携型キャンパス制（結城第一・鬼怒商業）」、公式ページ「県立高等学校改革プラン 実施プランⅡ期」、令和6年10月3日教育長定例記者会見要旨',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_html',
            'rights_and_redistribution': {
                'status': 'unknown_needs_owner_decision',
                'summary': '計画公表事実。原ページ・PDF再配布不可。',
                'raw_file_redistribution': 'do_not_redistribute_raw',
            },
            'local_raw_path': None,
            'notes': '「機能統合」は対象校の特色ある取組を統合先へ継承・発展させるもので原則課程・学科改編を伴わない（2校統合で新校設置する「改編統合」とは別定義）。明野高校（筑西市）は令和7年度より真壁高校（桜川市）へ機能統合（令和6年度入学者選抜まで募集・令和7年度募集停止、令和8年度末［2027年3月］閉校予定）。太田第一定時制は令和6年度入学者選抜まで募集・令和7年度募集停止・令和9年度末（2028年3月）閉課程予定。',
        },
        {
            'source_id': 'SRC-MEXT-KIHON-MANUAL-R07',
            'title': '令和7年度 学校基本調査の手引（高等学校）および e-Stat都道府県別統計表（参考・照合源）',
            'issuer': '文部科学省',
            'category': 'methodology_and_reference',
            'target_years': ['2025'],
            'reference_date': '2025-05-01',
            'url': 'https://www.mext.go.jp/content/20250305-mxt_chousa01-000040750_05.pdf',
            'secondary_urls': [
                'https://www.e-stat.go.jp/stat-search/files?stat_infid=000040393794',
                'https://www.e-stat.go.jp/stat-search/files?stat_infid=000040393253',
                'https://www.e-stat.go.jp/stat-search/files?stat_infid=000040393374',
                'https://www.e-stat.go.jp/stat-search/files?stat_infid=000040393814',
            ],
            'pages_or_tables': '手引p10-11(入学・在籍定義), p17-18(通信制), p19-23(卒業後状況排他区分A-Gと再掲), e-Stat表141/ey-168/ey-289/表161',
            'retrieved_at': RETRIEVED_AT,
            'availability': 'public_direct_download',
            'rights_and_redistribution': {
                'status': 'cc_by_4_compatible_estat',
                'summary': '文部科学省・e-Stat利用規約（CC BY 4.0互換）。',
                'terms_url': 'https://www.e-stat.go.jp/terms-of-use',
                'raw_file_redistribution': 'allowed_with_attribution',
            },
            'local_raw_path': None,
            'notes': '公式統計定義・統計符号（「－」「…」「0.0」）の一次根拠。県統計課公表値との照合にも使用。',
        },
    ]
    )

    for e in entries:
        lp = e.get('local_raw_path')
        if lp:
            e['sha256'] = sha256_file(ROOT / lp)
        lp2 = e.get('local_raw_path_secondary')
        if lp2:
            e['sha256_secondary'] = sha256_file(ROOT / lp2)

    reg = {
        'schema_version': '0.1.0',
        'database': '茨城県高等学校在学動態・進路統計データベース',
        'generated_at': RETRIEVED_AT,
        'total_sources': len(entries),
        'redistribution_policy_note': '権利・再配布条件が確認中の原資料（茨城県・茨城県教育委員会・個別高校）はローカル検証専用とし、オーナー承認なしに公開リポジトリへ再配布しない。',
        'sources': entries,
    }
    dump_yaml(ROOT / 'sources' / 'source_registry.yaml', reg)
    return reg


# ---------------------------------------------------------------------------
# 2. REGIONS (data/master/regions.yaml)
# ---------------------------------------------------------------------------
# Official JIS X 0402 5-digit municipality codes for Ibaraki (pref 08, 44 municipalities)
IBARAKI_MUNICIPALITIES = [
    ('08201', '水戸市', '県央地域', '水戸', '水戸教育事務所'),
    ('08202', '日立市', '県北地域', '県北', '県北教育事務所'),
    ('08203', '土浦市', '県南地域', '県南', '県南教育事務所'),
    ('08204', '古河市', '県西地域', '県西', '県西教育事務所'),
    ('08205', '石岡市', '県南地域', '県南', '県南教育事務所'),
    ('08207', '結城市', '県西地域', '県西', '県西教育事務所'),
    ('08208', '龍ケ崎市', '県南地域', '県南', '県南教育事務所'),
    ('08210', '下妻市', '県西地域', '県西', '県西教育事務所'),
    ('08211', '常総市', '県西地域', '県西', '県西教育事務所'),
    ('08212', '常陸太田市', '県北地域', '県北', '県北教育事務所'),
    ('08214', '高萩市', '県北地域', '県北', '県北教育事務所'),
    ('08215', '北茨城市', '県北地域', '県北', '県北教育事務所'),
    ('08216', '笠間市', '県央地域', '水戸', '水戸教育事務所'),
    ('08217', '取手市', '県南地域', '県南', '県南教育事務所'),
    ('08219', '牛久市', '県南地域', '県南', '県南教育事務所'),
    ('08220', 'つくば市', '県南地域', '県南', '県南教育事務所'),
    ('08221', 'ひたちなか市', '県央地域', '水戸', '水戸教育事務所'),
    ('08222', '鹿嶋市', '鹿行地域', '鹿行', '鹿行教育事務所'),
    ('08223', '潮来市', '鹿行地域', '鹿行', '鹿行教育事務所'),
    ('08224', '守谷市', '県南地域', '県南', '県南教育事務所'),
    ('08225', '常陸大宮市', '県北地域', '県北', '水戸教育事務所'),
    ('08226', '那珂市', '県央地域', '水戸', '水戸教育事務所'),
    ('08227', '筑西市', '県西地域', '県西', '県西教育事務所'),
    ('08228', '坂東市', '県西地域', '県西', '県西教育事務所'),
    ('08229', '稲敷市', '県南地域', '県南', '県南教育事務所'),
    ('08230', 'かすみがうら市', '県南地域', '県南', '県南教育事務所'),
    ('08231', '桜川市', '県西地域', '県西', '県西教育事務所'),
    ('08232', '神栖市', '鹿行地域', '鹿行', '鹿行教育事務所'),
    ('08233', '行方市', '鹿行地域', '鹿行', '鹿行教育事務所'),
    ('08234', '鉾田市', '鹿行地域', '鹿行', '鹿行教育事務所'),
    ('08235', 'つくばみらい市', '県南地域', '県南', '県南教育事務所'),
    ('08236', '小美玉市', '県央地域', '水戸', '水戸教育事務所'),
    ('08302', '茨城町', '県央地域', '水戸', '水戸教育事務所'),
    ('08309', '大洗町', '県央地域', '水戸', '水戸教育事務所'),
    ('08310', '城里町', '県央地域', '水戸', '水戸教育事務所'),
    ('08341', '東海村', '県央地域', '水戸', '水戸教育事務所'),
    ('08364', '大子町', '県北地域', '県北', '水戸教育事務所'),
    ('08442', '美浦村', '県南地域', '県南', '県南教育事務所'),
    ('08443', '阿見町', '県南地域', '県南', '県南教育事務所'),
    ('08447', '河内町', '県南地域', '県南', '県南教育事務所'),
    ('08521', '八千代町', '県西地域', '県西', '県西教育事務所'),
    ('08542', '五霞町', '県西地域', '県西', '県西教育事務所'),
    ('08546', '境町', '県西地域', '県西', '県西教育事務所'),
    ('08564', '利根町', '県南地域', '県南', '県南教育事務所'),
]

MUNI_BY_NAME = {m[1]: m for m in IBARAKI_MUNICIPALITIES}


def extract_municipality_from_address(addr: str) -> tuple[str | None, str | None]:
    a = norm_str(addr)
    # Handle 龍ケ崎 vs 竜ヶ崎 spelling variants
    a_norm = a.replace('竜ヶ崎市', '龍ケ崎市').replace('竜ケ崎市', '龍ケ崎市').replace('龍ヶ崎市', '龍ケ崎市')
    for code, name, *_ in sorted(IBARAKI_MUNICIPALITIES, key=lambda x: -len(x[1])):
        if name in a_norm:
            return code, name
    return None, None


def build_regions() -> dict[str, Any]:
    data = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'prefecture': {'jis_code': '08', 'name': '茨城県'},
        'schemes': [
            {
                'scheme_id': 'pref_5region',
                'name': '茨城県5地域区分',
                'issuer': '茨城県（政策企画部統計課・総務部広報広聴課）',
                'source_id': 'SRC-IBK-PREF-5REGION',
                'applicable_years': 'FY2022–FY2026（現行44市町村体制・行政区画変更なし）',
                'categories': ['県北地域', '県央地域', '鹿行地域', '県南地域', '県西地域'],
                'notes': 'v1地域集計の主軸候補。常陸大宮市・大子町を「県北地域」に含む。',
            },
            {
                'scheme_id': 'board_search_area',
                'name': '茨城県教育委員会 県立高校検索5地区',
                'issuer': '茨城県教育委員会',
                'source_id': 'SRC-IBK-EDU-SEARCH-AREA',
                'applicable_years': '2026-12-17取得時点（公式ページ対象年度未記載）',
                'categories': ['県北', '水戸', '鹿行', '県南', '県西'],
                'notes': '全100件実校照合の結果、地理境界は県庁5地域区分と完全一致するが「県央地域」が「水戸」と表記される。法的通学区域とは確認できず。',
            },
            {
                'scheme_id': 'edu_office_jurisdiction',
                'name': '茨城県教育事務所管轄区域',
                'issuer': '茨城県教育委員会',
                'source_id': 'SRC-IBK-EDU-OFFICE',
                'applicable_years': '2026-12-17確認時点',
                'categories': ['県北教育事務所', '水戸教育事務所', '鹿行教育事務所', '県南教育事務所', '県西教育事務所'],
                'notes': '主に市町村立学校の行政管轄。常陸大宮市・大子町を「水戸教育事務所」に含む点がpref_5regionおよびboard_search_areaと異なるため、機械的統一を禁止する。',
            },
        ],
        'boundary_differences': [
            {
                'municipalities': ['常陸大宮市', '大子町'],
                'pref_5region': '県北地域',
                'board_search_area': '県北',
                'edu_office_jurisdiction': '水戸教育事務所',
                'affected_prefectural_high_schools': ['茨城県立常陸大宮高等学校', '茨城県立小瀬高等学校', '茨城県立大子清流高等学校'],
            }
        ],
        'municipalities': [
            {
                'jis_code': c,
                'name': n,
                'pref_5region': r5,
                'board_search_area': bsa,
                'edu_office_jurisdiction': eo,
            }
            for c, n, r5, bsa, eo in IBARAKI_MUNICIPALITIES
        ],
    }
    dump_yaml(MASTER / 'regions.yaml', data)
    return data


# ---------------------------------------------------------------------------
# 3. CLASSIFICATIONS (data/master/classifications.yaml)
# ---------------------------------------------------------------------------
def build_classifications() -> dict[str, Any]:
    data = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'value_status_codes': {
            'observed': '一次資料に実数値として記載された観測値（0以外の数値）',
            'zero': '一次資料に明示的に数値 0（または 0.0）として記載された値',
            'zero_or_not_applicable': '一次資料の記号「－」「-」（学校基本調査では「零又は該当なし／計数なし」、入試報告書では未実施・非該当等）を原文意味のまま保持',
            'missing': '原資料セルが空欄（結合セル由来でない欠損を含む）で数値が確認できない状態',
            'not_disclosed': '一次資料の秘匿・不詳・未集計記号（「＊」「*」「x」等）',
            'not_applicable': '構造上該当しない項目（例：閉校後・募集停止後・通信制学級数等）',
            'not_surveyed': '一次資料の「…」記号（調査せず・計数出現があり得ない・調査対象外）',
            'source_error': '原資料Excel自体のエラー値（例：令和7年度hyou7.xlsx第33表の#REF!）',
        },
        'course_unified': {
            'full_time': {'ja': '全日制', 'scope_v1': 'included_primary', 'raw_labels': ['全日制', '全日', '高等学校（全日制）']},
            'part_time': {'ja': '定時制', 'scope_v1': 'included_separated', 'raw_labels': ['定時制', '定時', '高等学校（定時制）']},
            'correspondence': {'ja': '通信制', 'scope_v1': 'reference_boundary_only', 'raw_labels': ['通信制', '高等学校（通信制）']},
            'advanced_course': {'ja': '専攻科', 'scope_v1': 'reference_boundary_only', 'raw_labels': ['専攻科']},
            'secondary_upper': {'ja': '中等教育学校後期課程', 'scope_v1': 'reference_boundary_only', 'raw_labels': ['後期課程', '中等教育学校後期課程']},
            'secondary_lower': {'ja': '中等教育学校前期課程', 'scope_v1': 'out_of_scope_reference', 'raw_labels': ['前期課程']},
        },
        'department_unified_mapping': [
            {'unified_code': 'general', 'unified_ja': '普通', 'raw_patterns': ['普通', '普通科', '(普)コース系']},
            {'unified_code': 'general_bundled_science', 'unified_ja': '普通・理数／サイエンス（くくり募集）', 'raw_patterns': ['普通、サイエンス', '普通、理数', '普通・サイエンス', '普通・理数', '共通（第１学年）', '共通（第1学年）'], 'note': '入試報告書では普通科集計に算入されるが、学校一覧では共通第1学年と専門学科に分掲されるため、単純結合を禁止する。'},
            {'unified_code': 'general_bundled_international', 'unified_ja': '普通・国際（くくり募集）', 'raw_patterns': ['普通、国際', '普通・国際'], 'note': '竹園高校のくくり募集。入試報告書では普通科計に算入。'},
            {'unified_code': 'agriculture', 'unified_ja': '農業に関する学科', 'raw_patterns': ['農業', '園芸', '畜産', '食品化学', '食品技術', '農林科学', '農と食', '造園', '生物', '環境緑地', '森林', 'アグリ', '生活科学（水戸農業）'], 'note': '水戸農業高校「生活科学科」は県教委公式学科別集計で「農業」に分類されることを確認済み。'},
            {'unified_code': 'industry', 'unified_ja': '工業に関する学科', 'raw_patterns': ['工業', '総合工学', '科学技術', '建設工学', '機械', '電気', '電子', '建築', '土木', 'デザイン', '材料', '染織', 'ロボット', '化学', 'システム', '情報技術']},
            {'unified_code': 'information', 'unified_ja': '情報に関する学科', 'raw_patterns': ['ＩＴ', 'IT', '情報（定時制）'], 'note': 'IT未来高校定時制のIT科は県教委公式学科別集計で「情報」に分類。'},
            {'unified_code': 'commerce', 'unified_ja': '商業に関する学科', 'raw_patterns': ['商業', '情報処理', '会計', 'ビジネス', '国際経済', '流通']},
            {'unified_code': 'fishery', 'unified_ja': '水産に関する学科', 'raw_patterns': ['水産', '海洋', '機関', '食品（海洋）']},
            {'unified_code': 'home_economics', 'unified_ja': '家庭に関する学科', 'raw_patterns': ['家庭', '家政', '生活デザイン', '人間科学', '人間文化', '服飾', '食物', '調理', 'ライフデザイン']},
            {'unified_code': 'nursing', 'unified_ja': '看護に関する学科', 'raw_patterns': ['看護', '衛生看護']},
            {'unified_code': 'welfare', 'unified_ja': '福祉に関する学科', 'raw_patterns': ['福祉']},
            {'unified_code': 'science_math', 'unified_ja': '理数に関する学科', 'raw_patterns': ['理数', 'サイエンス科']},
            {'unified_code': 'music', 'unified_ja': '音楽に関する学科', 'raw_patterns': ['音楽']},
            {'unified_code': 'art', 'unified_ja': '美術に関する学科', 'raw_patterns': ['美術', 'メディア芸術']},
            {'unified_code': 'international', 'unified_ja': '国際関係に関する学科', 'raw_patterns': ['国際']},
            {'unified_code': 'integrated', 'unified_ja': '総合学科', 'raw_patterns': ['総合', '総合学科'], 'note': '勝田工業「総合工学」は工業に関する学科（industry）であり総合学科ではない。'},
        ],
        'graduate_destination_mapping': {
            'exclusive_categories_note': '学校基本調査のA〜Gは排他区分（重複時はA→B→C→D→E優先）。A+B+C+D+E+F+G＝卒業者総数。再掲列（就職進学者等）を排他区分に加算してはならない。',
            'categories': [
                {'code': 'A_university_etc', 'ja': '大学等進学者', 'raw': '大学等進学者（Ａ）', 'includes': '大学学部・短期大学本科・大学/短大通信教育部・別科・高等学校専攻科等（就職進学者を含む）'},
                {'code': 'B_vocational_specialized', 'ja': '専修学校（専門課程）進学者', 'raw': '専修学校(専門課程)進学者（Ｂ）', 'includes': '就職進学者を含む'},
                {'code': 'C_vocational_general_etc', 'ja': '専修学校（一般課程）等入学者', 'raw': '専修学校(一般課程)等入学者（Ｃ）', 'includes': '専修学校一般課程・各種学校・外国の大学等（就職進学者を含む）'},
                {'code': 'D_public_vocational_training', 'ja': '公共職業能力開発施設等入学者', 'raw': '公共職業能力開発施設等入学者（Ｄ）', 'includes': '就職進学者を含む'},
                {'code': 'E_employment_total', 'ja': '就職者等（Ｅ）', 'raw': '就職者等（Ｅ）', 'subcategories': ['E1_self_employed (自営業主等)', 'E2_permanent (無期雇用労働者)', 'E3_fixed_term (有期雇用労働者・1か月以上)', 'E4_temporary (臨時労働者)']},
                {'code': 'F_other', 'ja': '左記以外の者（Ｆ）', 'raw': '左記以外の者（Ｆ）', 'includes': '進学準備中・家事手伝い・進路未定等'},
                {'code': 'G_unknown_or_deceased', 'ja': '不詳・死亡の者（Ｇ）', 'raw': '不詳・死亡の者（Ｇ）'},
            ],
            'reposted_non_additive': [
                {'code': 'R1_employed_among_ABCD', 'ja': '左記(A)(B)(C)(D)のうち就職している者（再掲）', 'warning': 'A〜Dの内数。卒業者総数算出に加算禁止。'},
                {'code': 'R2_fixed_term_1yr_fulltime', 'ja': '左記E有期雇用労働者のうち1年以上フルタイム相当（再掲）', 'warning': 'E3の内数。'},
            ],
        },
        'anti_conflation_rules': [
            '合格者数（passers）と実入学者数（actual_entrants）を厳密に分離する。',
            '募集定員（recruitment_capacity／入学定員）と実入学者数（actual_entrants）を混同しない。',
            '4月入学者実績（入試報告書）と5月1日第1学年在籍者数（学校基本調査）を同一視しない。',
            '学校基本調査の「公立」原分類は「公立」のまま保持し、令和4〜8年の茨城県で市町村立高校が0校である事実は別フィールドの検証注記として付す。',
            '現役卒業生と既卒生、単年度と複数年度累計、延べ人数と実人数を混同しない。',
            '産業分類と職業分類、学校所在地と生徒居住地を混同しない。',
            '疑似コホートの学年純減を中退者数と解釈しない（転入・転出・原級留置・学校再編等の未観測要因を必ず併記）。',
        ],
    }
    dump_yaml(MASTER / 'classifications.yaml', data)
    return data


# ---------------------------------------------------------------------------
# 4. SCHOOLS MASTER (data/master/schools.yaml)
# ---------------------------------------------------------------------------
def normalize_short_name(name: str) -> str:
    s = unicodedata.normalize('NFKC', norm_str(name))
    s = re.sub(r'\([^)]*\)', '', s).strip()
    s = s.replace('茨城県立', '').replace('県立', '')
    s = s.replace('高等学校', '').replace('中等教育学校', '').replace('高校', '')
    s = s.replace('竜ヶ崎', '竜ケ崎').replace('龍ケ崎', '竜ケ崎').replace('龍ヶ崎', '竜ケ崎')
    s = s.replace(' ', '')
    return s


def build_schools_master() -> tuple[dict[str, Any], dict[str, str]]:
    """Build schools.yaml from MEXT school codes (2022-2026) + R8 school list + 5-area search + reorganization events."""
    yearly_records: dict[int, dict[str, dict[str, Any]]] = {}
    for yr in [2022, 2023, 2024, 2025, 2026]:
        p = RAW / f'school_codes/mext-school-code-{yr}-east.csv'
        raw = p.read_bytes()
        txt = None
        for enc in ['utf-8-sig', 'cp932', 'utf-8']:
            try:
                txt = raw.decode(enc)
                break
            except Exception:
                pass
        assert txt is not None
        rows = list(csv.reader(txt.splitlines()))
        h_idx = next(i for i, r in enumerate(rows[:10]) if any('学校コード' in c for c in r))
        d = {}
        for r in rows[h_idx + 1 :]:
            if len(r) < 7:
                continue
            stype = r[1].split('(')[0].strip()
            pref = r[2].split('(')[0].strip().zfill(2)
            setter = r[3].split('(')[0].strip()
            if pref == '08' and stype in ('D1', 'D2') and setter == '2':
                code = r[0].strip()
                d[code] = {
                    'school_code': code,
                    'school_type_code': stype,
                    'school_type_ja': '高等学校' if stype == 'D1' else '中等教育学校',
                    'setter_raw': '公立',
                    'branch_type': '本校' if r[4].split('(')[0].strip() == '1' else '分校',
                    'official_name': r[5].strip(),
                    'address': r[6].strip(),
                    'postal_code': r[7].strip() if len(r) > 7 else '',
                    'mext_attr_set_date': r[8].strip() if len(r) > 8 else '',
                    'mext_attr_abolish_date': r[9].strip() if len(r) > 9 else '',
                    'old_survey_no': r[10].strip() if len(r) > 10 else '',
                    'migrated_to_code': r[11].strip() if len(r) > 11 else '',
                }
        yearly_records[yr] = d

    # Load 県立高校検索 5地区 parsed JSON
    search_areas = json.loads((RAW / 'regions/kenritsu_search_areas_parsed.json').read_text(encoding='utf-8'))
    search_by_short: dict[str, dict[str, Any]] = {}
    for area_name, items in search_areas.items():
        for it in items:
            sn = normalize_short_name(it['school_name'])
            rec = search_by_short.setdefault(sn, {'areas': set(), 'courses': [], 'raw_names': set()})
            rec['areas'].add(area_name)
            rec['courses'].append(it['course'])
            rec['raw_names'].add(it['school_name'])

    # Load R8 school list Excel to inspect courses offered in R8
    wb_r8 = openpyxl.load_workbook(RAW / 'school_list/ibaraki-school-list-r8.xlsx', data_only=True)
    r8_courses_by_short: dict[str, set[str]] = {}
    r8_short_raw_by_short: dict[str, str] = {}
    for sheet_name, c_code in [
        ('2-2-3県立高全日制（R8）', 'full_time'),
        ('2-2-4県立高定時制（R8）', 'part_time'),
        ('2-2-5県立高通信制、専攻科（R8）', 'correspondence_or_adv'),
        ('2-2-2県立中等（R8）', 'secondary_education'),
    ]:
        ws = wb_r8[sheet_name]
        cur_section = c_code
        for r in range(2, ws.max_row + 1):
            v0 = norm_str(ws.cell(r, 1).value)
            if '専攻科' in v0:
                cur_section = 'advanced_course'
                continue
            if '通信制' in v0:
                cur_section = 'correspondence'
                continue
            if not v0 or v0 in ('学校名',) or v0.endswith('計') or v0.startswith('【') or v0.startswith('高等学校') or v0.startswith('中等教育'):
                continue
            sn = normalize_short_name(v0)
            r8_courses_by_short.setdefault(sn, set()).add(cur_section)
            r8_short_raw_by_short[sn] = v0

    # Reorganization events with verified primary sources
    reorg_events = {
        'D108221200021': {'status': 'closed', 'actual_event_date': '2021-03-31', 'event_type': 'merged_into', 'successor_codes': ['D108221200049'], 'note': '令和3年3月31日閉校。太田西山高等学校に統合。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108221200030': {'status': 'closed', 'actual_event_date': '2021-03-31', 'event_type': 'merged_into', 'successor_codes': ['D108221200049'], 'note': '令和3年3月31日閉校。太田西山高等学校に統合。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108222800014': {'status': 'closed', 'actual_event_date': '2022-03-31', 'event_type': 'merged_into', 'successor_codes': ['D108222800032'], 'note': '令和4年3月31日閉校。坂東清風高等学校に統合。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108222800023': {'status': 'closed', 'actual_event_date': '2022-03-31', 'event_type': 'merged_into', 'successor_codes': ['D108222800032'], 'note': '令和4年3月31日閉校。坂東清風高等学校に統合。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108221600027': {'status': 'closed', 'actual_event_date': '2024-03-31_or_mext_2024-05-01', 'event_type': 'reorganized_into', 'successor_codes': ['D108221600036'], 'note': '令和5年4月1日に県立IT未来高等学校へ改編（友部高校は文科省コード上2024-05-01属性情報廃止）。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108221600036': {'status': 'active', 'actual_event_date': '2023-04-01', 'event_type': 'reorganized_from', 'predecessor_codes': ['D108221600027'], 'note': '令和5年4月1日開校（県立友部高等学校の改編）。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108222000030': {'status': 'closed', 'actual_event_date': '2025-03-31_or_mext_2025-05-01', 'event_type': 'reorganized_into', 'successor_codes': ['D108222000058'], 'note': '令和5年4月1日に県立つくばサイエンス高等学校へ改編（つくば工科高校は文科省コード上2025-05-01属性情報廃止）。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108222000058': {'status': 'active', 'actual_event_date': '2023-04-01', 'event_type': 'reorganized_from', 'predecessor_codes': ['D108222000030'], 'note': '令和5年4月1日開校（県立つくば工科高等学校の改編）。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
        'D108222100011': {'status': 'closed', 'actual_event_date': '2026-03-31', 'event_type': 'transitioned_to_secondary_ed', 'successor_codes': ['D208222100019'], 'note': '令和8年3月31日閉校。勝田中等教育学校の新設（令和3年4月1日）に伴う。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'},
    }

    all_codes = sorted(set().union(*[set(d.keys()) for d in yearly_records.values()]))
    schools_list = []
    short_to_code: dict[str, str] = {}

    for code in all_codes:
        # Latest record for metadata
        present_years = [yr for yr in [2022, 2023, 2024, 2025, 2026] if code in yearly_records[yr]]
        latest = yearly_records[present_years[-1]][code]
        muni_code, muni_name = extract_municipality_from_address(latest['address'])
        assert muni_code is not None, f'Could not extract municipality for {code} {latest["official_name"]} {latest["address"]}'
        _, _, pref_5reg, bsa_by_muni, edu_off = MUNI_BY_NAME[muni_name]

        sn = normalize_short_name(latest['official_name'])
        # Distinguish 勝田(D1高校) vs 勝田中等(D2中等教育学校)
        if latest['school_type_code'] == 'D2':
            short_key = sn + '中等'
        else:
            short_key = sn
        short_to_code[short_key] = code

        # Check 県立高校検索 match
        s_match = search_by_short.get(sn) if latest['school_type_code'] == 'D1' else None
        verified_search_area = sorted(s_match['areas'])[0] if s_match else None

        reorg = reorg_events.get(code)
        # Check 明野機能統合 / 太田第一定時制閉課程
        if '明野高等学校' in latest['official_name']:
            reorg = {
                'status': 'phasing_out',
                'actual_event_date': '2025-04-01 (recruitment_stopped) / 2027-03-31 (planned_closure)',
                'event_type': 'functional_integration_into',
                'successor_codes': ['D108223100028'],
                'successor_note': '令和7年度より真壁高等学校（桜川市）へ機能統合（令和6年度入学者選抜まで募集・令和7年度募集停止、令和8年度末［2027年3月］閉校予定）',
                'evidence_source_id': 'SRC-IBK-EDU-REFORM-II',
            }
        elif '真壁高等学校' in latest['official_name']:
            reorg = {
                'status': 'active',
                'actual_event_date': '2025-04-01',
                'event_type': 'functional_integration_receiver',
                'predecessor_codes': ['D108222700042'],
                'note': '令和7年度より明野高等学校（筑西市）の特色ある教育活動を継承する機能統合先（原則として課程・学科改編を伴わない機能統合）。',
                'evidence_source_id': 'SRC-IBK-EDU-REFORM-II',
            }
        elif '太田第一高等学校' in latest['official_name']:
            reorg = {
                'status': 'active_part_time_phasing_out',
                'actual_event_date': '2025-04-01 (part_time_recruitment_stopped) / 2028-03-31 (part_time_planned_closure)',
                'event_type': 'course_closure_planned',
                'note': '全日制は存続。定時制課程は令和6年度入試まで募集、令和9年度末閉課程予定。',
                'evidence_source_id': 'SRC-IBK-EDU-REFORM-II',
            }
        elif '結城第一高等学校' in latest['official_name'] or '鬼怒商業高等学校' in latest['official_name']:
            reorg = {
                'status': 'active_campus_partnership',
                'actual_event_date': '2025-04-01',
                'event_type': 'school_partnership_campus',
                'note': '令和7年度より結城第一・鬼怒商業間で学校連携型キャンパス制を実施（統合なし）。',
                'evidence_source_id': 'SRC-IBK-EDU-REFORM-II',
            }

        # Check active status in R8
        is_abolished_r8 = bool(latest['mext_attr_abolish_date'])
        status_r8 = 'closed' if is_abolished_r8 else (reorg['status'] if reorg else 'active')

        # Courses confirmed in R8 school list
        c_key = sn if latest['school_type_code'] == 'D1' else sn
        r8_c = sorted(r8_courses_by_short.get(c_key, set())) if not is_abolished_r8 else []

        schools_list.append({
            'school_code': code,
            'school_type_code': latest['school_type_code'],
            'school_type_ja': latest['school_type_ja'],
            'setter_raw': latest['setter_raw'],
            'setter_verified_ja': '茨城県立',
            'branch_type': latest['branch_type'],
            'official_name': latest['official_name'],
            'short_name_canonical': r8_short_raw_by_short.get(sn, sn) if latest['school_type_code'] == 'D1' else (sn + '中等教育学校'),
            'address': latest['address'],
            'postal_code': latest['postal_code'],
            'municipality_jis_code': muni_code,
            'municipality_name': muni_name,
            'regions': {
                'pref_5region': pref_5reg,
                'board_search_area_by_muni': bsa_by_muni,
                'board_search_area_observed': verified_search_area,
                'edu_office_jurisdiction': edu_off,
            },
            'status_fy2026': status_r8,
            'courses_in_fy2026_school_list': r8_c,
            'mext_code_presence_years': present_years,
            'mext_attr_set_date': latest['mext_attr_set_date'] or None,
            'mext_attr_abolish_date': latest['mext_attr_abolish_date'] or None,
            'reorganization_history': reorg,
            'source_ids': [f'SRC-MEXT-CODE-R0{yr-2018}' for yr in present_years] + (['SRC-IBK-EDU-LIST-R08'] if r8_c else []),
        })

    # Link predecessor/successor codes for 太田西山 and 坂東清風
    name_to_code = {s['official_name']: s['school_code'] for s in schools_list}
    for s in schools_list:
        if s['school_code'] in ('D108221200021', 'D108221200030') and s['reorganization_history']:
            s['reorganization_history']['successor_codes'] = [name_to_code.get('茨城県立太田西山高等学校')]
        if s['school_code'] in ('D108222800014', 'D108222800023') and s['reorganization_history']:
            s['reorganization_history']['successor_codes'] = [name_to_code.get('茨城県立坂東清風高等学校')]
        if s['official_name'] == '茨城県立勝田高等学校' and s['reorganization_history']:
            s['reorganization_history']['successor_codes'] = [name_to_code.get('茨城県立勝田中等教育学校')]
        if s['official_name'] == '茨城県立太田西山高等学校':
            s['reorganization_history'] = {'status': 'active', 'actual_event_date': '2021-04-01', 'event_type': 'merged_from', 'predecessor_codes': ['D108221200021', 'D108221200030'], 'note': '太田第二高校・佐竹高校を統合。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'}
        if s['official_name'] == '茨城県立坂東清風高等学校':
            s['reorganization_history'] = {'status': 'active', 'actual_event_date': '2022-04-01', 'event_type': 'merged_from', 'predecessor_codes': ['D108222800014', 'D108222800023'], 'note': '岩井高校・坂東総合高校を統合。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'}
        if s['official_name'] == '茨城県立勝田中等教育学校':
            s['reorganization_history'] = {'status': 'active', 'actual_event_date': '2021-04-01', 'event_type': 'transitioned_from_high_school', 'predecessor_codes': ['D108222100011'], 'note': '令和3年4月1日新設。勝田高校は令和8年3月31日閉校。', 'evidence_source_id': 'SRC-IBK-EDU-CHANGES'}

    master = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'scope_note': '文部科学省学校コード（令和4〜8年東日本CSV）から抽出した茨城県内の全公立高等学校（D1）・公立中等教育学校（D2）。5年間すべてで市町村立は0校であり、全102コードが茨城県立。うち令和8年5月1日時点で存続中の県立高校（D1）は92校、県立中等教育学校（D2）は3校、廃止済みコードは7校。',
        'counts': {
            'total_codes_fy2022_fy2026': len(schools_list),
            'active_d1_high_schools_fy2026': sum(1 for s in schools_list if s['school_type_code'] == 'D1' and not s['mext_attr_abolish_date']),
            'active_d2_secondary_ed_fy2026': sum(1 for s in schools_list if s['school_type_code'] == 'D2' and not s['mext_attr_abolish_date']),
            'abolished_codes_by_fy2026': sum(1 for s in schools_list if s['mext_attr_abolish_date']),
        },
        'schools': schools_list,
    }
    write_school_code_definitions()
    dump_yaml(MASTER / 'schools.yaml', master, header=SCHOOL_MASTER_HEADER)
    return master, short_to_code


# ---------------------------------------------------------------------------
# 5. SCHOOL ADMISSIONS R4-R8 (data/master/school_admissions_r04_r08.yaml)
# ---------------------------------------------------------------------------
def classify_department(dept_raw: str) -> str:
    d = unicodedata.normalize('NFKC', norm_str(dept_raw))
    if ('普通' in d and 'サイエンス' in d) or ('普通' in d and '理数' in d) or ('共通' in d and '第1学年' in d):
        return 'general_bundled_science'
    if '普通' in d and '国際' in d:
        return 'general_bundled_international'
    if d.startswith('普通') or d.startswith('(普)'):
        return 'general'
    if d in ('総合', '総合学科'):
        return 'integrated'
    if any(k in d for k in ['海洋', '水産']):
        return 'fishery'
    if any(k in d for k in ['看護']):
        return 'nursing'
    if any(k in d for k in ['福祉']):
        return 'welfare'
    if any(k in d for k in ['音楽']):
        return 'music'
    if any(k in d for k in ['美術', 'メディア芸術']):
        return 'art'
    if d.startswith('IT') or d in ('情報', '情報科'):
        return 'information'
    if any(k in d for k in ['農業', '農林科学', '農と食', '園芸', '畜産', '造園', '生物', '環境緑地', '森林', 'アグリ', '食品化学', '食品科学', '食品技術', '緑地', '生活科学']):
        return 'agriculture'
    if any(k in d for k in ['家庭', '家政', '生活デザイン', '人間科学', '人間文化', '服飾', '食物', '調理', 'ライフデザイン']):
        return 'home_economics'
    if any(k in d for k in ['商業', '情報処理', '会計', 'ビジネス', '流通', '国際経済']):
        return 'commerce'
    if any(k in d for k in ['工業', '総合工学', '科学技術', '建設工学', '機械', '電気', '電子', '建築', '土木', 'デザイン', '材料', '染織', 'ロボット', '化学', 'システム', '情報技術']):
        return 'industry'
    if '理数' in d or 'サイエンス' in d:
        return 'science_math'
    if '国際' in d:
        return 'international'
    return 'other_unclassified'


def parse_admissions_pdf(pdf_path: Path, fy: int, source_id: str, short_to_code: dict[str, str]) -> dict[str, Any]:
    """Parse p7-p11 (全日制) and p12 (定時制 + official course summary) + p6 (official summary) for 1 year."""
    records = []
    official_totals: dict[str, Any] = {}
    discrepancies = []

    with pdfplumber.open(pdf_path) as pdf:
        # 1) Parse p6 (本文p3) official 入学者数 table for cross-check
        p6_txt = pdf.pages[5].extract_text() or ''
        p6_totals = {}
        sec5_idx = p6_txt.find('（５）')
        if sec5_idx == -1:
            sec5_idx = p6_txt.find('(5)')
        sec5_txt = p6_txt[sec5_idx:] if sec5_idx != -1 else p6_txt
        kei_seen = 0
        for line in sec5_txt.splitlines():
            ls = nfkc_num_str(line)
            if ls.startswith('計 ') or ls.startswith('総計 '):
                nums = re.findall(r'\d[\d,]*\.?\d*', ls)
                if len(nums) >= 4:
                    if ls.startswith('総計 '):
                        key = 'grand_total'
                    else:
                        kei_seen += 1
                        key = 'full_time' if kei_seen == 1 else 'part_time'
                    p6_totals[key] = {
                        'pdf_page': 6,
                        'doc_page': 3,
                        'raw_line': line.strip(),
                        'recruitment_capacity': int(nums[0].replace(',', '')),
                        'passers_total': int(nums[1].replace(',', '')),
                        'actual_entrants': int(nums[2].replace(',', '')),
                        'shortfall': int(nums[3].replace(',', '')),
                        'fulfillment_rate_pct': float(nums[4]) if len(nums) >= 5 else None,
                    }
        official_totals['p6_summary_table_5'] = p6_totals

        # 2) Parse school-level tables: p7..p11 (全日制), p12 table[0] (定時制)
        def process_school_table(tb: list[list[Any]], course: str, pdf_page: int, doc_page: int):
            cur_school_raw = None
            last_rec = None
            for r_idx, row in enumerate(tb):
                if len(row) < 14:
                    continue
                c0 = norm_str(row[0])
                c1 = norm_str(row[1])
                c2 = norm_str(row[2])
                c3 = norm_str(row[3])
                # Skip header rows
                if c0 in ('学校名', '課程') or c2 in ('募集定員等', '学級 数', '学級数') or '募集人員' in norm_str(row[4]):
                    continue
                # Check total row
                if c0 in ('全日制計', '定時制計', '計', '総計') or ('計' in c0 and c1 == ''):
                    official_totals[f'{course}_school_table_total'] = {
                        'pdf_page': pdf_page,
                        'doc_page': doc_page,
                        'raw_label': c0,
                        'classes': parse_cell_value(row[2])['value'],
                        'recruitment_capacity': parse_cell_value(row[3])['value'],
                        'general_applicants': parse_cell_value(row[4])['value'],
                        'second_round_applicants': parse_cell_value(row[8])['value'],
                        'passers_general': parse_cell_value(row[9])['value'],
                        'passers_second_round': parse_cell_value(row[11])['value'],
                        'passers_total': parse_cell_value(row[12])['value'],
                        'actual_entrants': parse_cell_value(row[13])['value'],
                    }
                    continue
                # Detect sub-row (附属中入学予定者/合格者 OR 小瀬高校の連携型入学者選抜)
                if c0 == '' and c1 == '' and c2 == '' and c3 == '':
                    if last_rec is not None:
                        c4_v = parse_cell_value(row[4])
                        c5_v = parse_cell_value(row[5])
                        c6_v = parse_cell_value(row[6])
                        c9_v = parse_cell_value(row[9])
                        c10_v = parse_cell_value(row[10])
                        # Distinguish 連携型 (cols 5,6,10 populated for 小瀬) vs 附属中 (cols 4,9 populated)
                        if c5_v['value'] is not None or c6_v['value'] is not None or c10_v['value'] is not None:
                            last_rec['affiliated_or_linked_subrow'] = {
                                'subrow_type': 'linked_admission_selection',
                                'linked_capacity': c5_v,
                                'linked_applicants': c6_v,
                                'linked_passers': c10_v,
                                'note': '連携型入学者選抜（内数）。一般入学行と重複加算しない。',
                            }
                        elif c4_v['value'] is not None or c9_v['value'] is not None:
                            last_rec['affiliated_or_linked_subrow'] = {
                                'subrow_type': 'affiliated_jhs_internal_entrants',
                                'affiliated_jhs_planned_entrants': c4_v,
                                'affiliated_jhs_passers_or_entrants': c9_v,
                                'note': '併設型中高一貫校の附属中学校からの入学予定者／合格者。合格者合計・実入学者数に含まれる。',
                            }
                    continue

                if c0 != '':
                    cur_school_raw = c0
                assert cur_school_raw is not None, f'Missing school name on {fy} p{pdf_page} r{r_idx}: {row}'
                sn = normalize_short_name(cur_school_raw)
                scode = short_to_code.get(sn)
                if scode is None:
                    raise ValueError(f'Unmatched school name "{cur_school_raw}" (norm="{sn}") in FY{fy} p{pdf_page}')

                rec = {
                    'record_id': f'ADM-{fy}-{scode}-{course}-{len(records)+1:03d}',
                    'fiscal_year': fy,
                    'course': course,
                    'school_code': scode,
                    'school_name_raw': cur_school_raw,
                    'department_raw': c1,
                    'department_unified': classify_department(c1),
                    'metrics': {
                        'recruitment_classes': parse_cell_value(row[2]),
                        'recruitment_capacity': parse_cell_value(row[3]),
                        'general_applicants': parse_cell_value(row[4]),
                        'tokushoku_capacity_included': parse_cell_value(row[5]),
                        'tokushoku_applicants_included': parse_cell_value(row[6]),
                        'second_round_capacity': parse_cell_value(row[7]),
                        'second_round_applicants': parse_cell_value(row[8]),
                        'passers_general': parse_cell_value(row[9]),
                        'passers_tokushoku_included': parse_cell_value(row[10]),
                        'passers_second_round': parse_cell_value(row[11]),
                        'passers_total': parse_cell_value(row[12]),
                        'actual_entrants': parse_cell_value(row[13]),
                    },
                    'affiliated_or_linked_subrow': None,
                    'source_id': source_id,
                    'source_locator': f'PDF p.{pdf_page} (本文 p.{doc_page}), row {r_idx+1}',
                    'observation_period': f'{fy}年度入学者選抜・入学実績（4月入学）',
                    'retrieved_at': RETRIEVED_AT,
                }
                records.append(rec)
                last_rec = rec

        for pno in range(7, 12):
            tbs = pdf.pages[pno - 1].extract_tables()
            assert len(tbs) >= 1, f'No table on {fy} p{pno}'
            process_school_table(tbs[0], 'full_time', pno, pno - 3)

        tbs12 = pdf.pages[11].extract_tables()
        assert len(tbs12) >= 1, f'No table on {fy} p12'
        process_school_table(tbs12[0], 'part_time', 12, 9)

        # Also capture official p12 course summary table (table[1]) for cross-check
        if len(tbs12) >= 2:
            for row in tbs12[1]:
                c0 = norm_str(row[0]) if row else ''
                c1 = norm_str(row[1]) if len(row) > 1 else ''
                if c1 == '計' or c0 == '総計':
                    key = 'grand_total' if c0 == '総計' else ('full_time_dept_sum' if 'full_time_dept_sum' not in official_totals else 'part_time_dept_sum')
                    official_totals[key] = {
                        'pdf_page': 12,
                        'doc_page': 9,
                        'classes': parse_cell_value(row[2])['value'] if len(row) > 2 else None,
                        'recruitment_capacity': parse_cell_value(row[3])['value'] if len(row) > 3 else None,
                        'passers_total': parse_cell_value(row[12])['value'] if len(row) > 12 else None,
                        'actual_entrants': parse_cell_value(row[13])['value'] if len(row) > 13 else None,
                    }

    if fy == 2023:
        discrepancies.append({
            'discrepancy_id': 'DISC-ADM-R05-PT-PASSERS',
            'fiscal_year': 2023,
            'course': 'part_time',
            'metric': 'passers_total',
            'source_a': 'PDF p.6 (本文 p.3) （５）入学者数 表：定時制合格者数 = 500',
            'source_b': 'PDF p.12 (本文 p.9) 学校別表 定時制計および学校別合算 = 499',
            'adoption_policy': '学校別明細の合算値499と本文p.3記載値500の双方を保持し、無根拠に片方を削除しない。なお実入学者数は双方とも496で完全一致。',
        })
    if fy == 2025:
        discrepancies.append({
            'discrepancy_id': 'DISC-ADM-R07-PT-ADDITIONAL',
            'fiscal_year': 2025,
            'course': 'part_time',
            'metric': 'actual_entrants_gt_passers_total',
            'source_a': 'PDF p.12 (本文 p.9) 学校別表 定時制計：合格者数合計 = 482（一般＋2次）、実入学者数 = 483（追加入学含む）',
            'source_b': 'PDF p.6 (本文 p.3) （５）入学者数表 定時制計：合格者数 = 484、入学者数 = 483（備考：一般、2次及び追加入学を集計）',
            'adoption_policy': '異常値ではなく追加入学の計上範囲差による公式仕様であることを明示し、p.6総括値（484）とp.12学校別合算値（482）の双方を保持。',
        })

    return {
        'fiscal_year': fy,
        'japanese_era_year': f'令和{fy-2018}年度',
        'source_id': source_id,
        'record_count': len(records),
        'full_time_records': sum(1 for r in records if r['course'] == 'full_time'),
        'part_time_records': sum(1 for r in records if r['course'] == 'part_time'),
        'official_summary_totals': official_totals,
        'source_discrepancies_and_notes': discrepancies,
        'records': records,
    }


def build_school_admissions(short_to_code: dict[str, str]) -> dict[str, Any]:
    years_data = []
    for rc, fy in [('r04', 2022), ('r05', 2023), ('r06', 2024), ('r07', 2025), ('r08', 2026)]:
        yd = parse_admissions_pdf(
            RAW / f'admissions/{rc}_nyushi_houkoku.pdf',
            fy,
            f'SRC-IBK-EDU-ADM-{rc.upper()}',
            short_to_code,
        )
        years_data.append(yd)
    out = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'unit': '人（学級数は学級）',
        'granularity': '県立高校別 × 課程別（全日制・定時制） × 学科・募集単位別',
        'important_caveats': [
            '合格者数（passers_total）と実入学者数（actual_entrants）は別指標として厳密に分離収録。',
            '特色選抜・連携型選抜は一般入学の内数であり、一般入学と重複加算してはならない。',
            '併設型中高一貫校の附属中学校からの入学予定者／合格者は subrow として別保持し、合格者合計・実入学者数への内包関係を明示。',
            '定時制課程の入学者数には追加入学を含む年度がある（令和7年度は入学者483＞合格者482）。',
            '本データは4月の選抜・入学実績であり、5月1日時点の第1学年在籍者数とは別定義。',
        ],
        'years': years_data,
    }
    dump_yaml(MASTER / 'school_admissions_r04_r08.yaml', out)
    return out


# ---------------------------------------------------------------------------
# 6. SCHOOL ENROLLMENT R8 (data/master/school_enrollment_r08.yaml)
# ---------------------------------------------------------------------------
def build_school_enrollment_r08(short_to_code: dict[str, str]) -> dict[str, Any]:
    wb = openpyxl.load_workbook(RAW / 'school_list/ibaraki-school-list-r8.xlsx', data_only=True)
    source_id = 'SRC-IBK-EDU-LIST-R08'
    records = []
    official_totals = {}

    def parse_course_sheet(sheet_name: str, course_code: str):
        ws = wb[sheet_name]
        cur_school_raw = None
        cur_scode = None
        cur_addr = None
        for r in range(4, ws.max_row + 1):
            c0 = norm_str(ws.cell(r, 1).value)
            c1 = norm_str(ws.cell(r, 2).value)
            c5 = norm_str(ws.cell(r, 6).value)  # 学科名
            v_cls = ws.cell(r, 7).value
            v_stu = ws.cell(r, 8).value
            v_tch = ws.cell(r, 9).value
            v_stf = ws.cell(r, 10).value
            if c0 == '' and c5 == '' and v_stu is None and v_cls is None:
                continue
            # Course total row
            if '計' in c0 and ('全日制' in c0 or '定時制' in c0 or '通信制' in c0 or '専攻科' in c0 or '高等学校' in c0):
                official_totals[course_code] = {
                    'sheet': sheet_name,
                    'row': r,
                    'raw_label': c0,
                    'classes': parse_cell_value(v_cls)['value'],
                    'students': parse_cell_value(v_stu)['value'],
                    'teachers': parse_cell_value(v_tch)['value'],
                    'staff': parse_cell_value(v_stf)['value'],
                }
                continue
            if c0 != '':
                cur_school_raw = c0
                cur_addr = c1
                sn = normalize_short_name(c0)
                cur_scode = short_to_code.get(sn)
                if cur_scode is None:
                    raise ValueError(f'Unmatched R8 list school "{c0}" (norm="{sn}") in {sheet_name} r{r}')
            # Determine if this row is a school total row (c5 is '計' or '' when multiple depts) vs department row
            is_school_total = (c5 in ('計', '小計', ''))
            # If single-department school (has c5 != '' AND teachers is populated), it is BOTH department row AND school total!
            if not is_school_total and v_tch is not None:
                records.append({
                    'record_id': f'ENR-2026-{cur_scode}-{course_code}-DEPT-{r}',
                    'record_scope': 'department_and_single_school_total',
                    'fiscal_year': 2026,
                    'reference_date': '2026-05-01',
                    'course': course_code,
                    'school_code': cur_scode,
                    'school_name_raw': cur_school_raw,
                    'department_raw': c5,
                    'department_unified': classify_department(c5),
                    'classes': parse_cell_value(v_cls),
                    'students': parse_cell_value(v_stu),
                    'teachers': parse_cell_value(v_tch),
                    'staff': parse_cell_value(v_stf),
                    'source_id': source_id,
                    'source_locator': f'sheet "{sheet_name}", row {r}',
                    'retrieved_at': RETRIEVED_AT,
                })
            elif not is_school_total and v_tch is None:
                records.append({
                    'record_id': f'ENR-2026-{cur_scode}-{course_code}-DEPT-{r}',
                    'record_scope': 'department_only',
                    'fiscal_year': 2026,
                    'reference_date': '2026-05-01',
                    'course': course_code,
                    'school_code': cur_scode,
                    'school_name_raw': cur_school_raw,
                    'department_raw': c5,
                    'department_unified': classify_department(c5),
                    'classes': parse_cell_value(v_cls),
                    'students': parse_cell_value(v_stu),
                    'teachers': {'value': None, 'value_status': 'not_applicable', 'raw_value': None},
                    'staff': {'value': None, 'value_status': 'not_applicable', 'raw_value': None},
                    'source_id': source_id,
                    'source_locator': f'sheet "{sheet_name}", row {r}',
                    'retrieved_at': RETRIEVED_AT,
                })
            else:
                records.append({
                    'record_id': f'ENR-2026-{cur_scode}-{course_code}-TOTAL-{r}',
                    'record_scope': 'multi_dept_school_total',
                    'fiscal_year': 2026,
                    'reference_date': '2026-05-01',
                    'course': course_code,
                    'school_code': cur_scode,
                    'school_name_raw': cur_school_raw,
                    'department_raw': c5 or '計（空欄）',
                    'department_unified': None,
                    'classes': parse_cell_value(v_cls),
                    'students': parse_cell_value(v_stu),
                    'teachers': parse_cell_value(v_tch),
                    'staff': parse_cell_value(v_stf),
                    'source_id': source_id,
                    'source_locator': f'sheet "{sheet_name}", row {r}',
                    'retrieved_at': RETRIEVED_AT,
                })

    parse_course_sheet('2-2-3県立高全日制（R8）', 'full_time')
    parse_course_sheet('2-2-4県立高定時制（R8）', 'part_time')

    # Parse 2-2-5 通信制・専攻科 (boundary reference)
    ws5 = wb['2-2-5県立高通信制、専攻科（R8）']
    cur_sec = 'correspondence'
    cur_school_raw = None
    cur_scode = None
    for r in range(2, ws5.max_row + 1):
        c0 = norm_str(ws5.cell(r, 1).value)
        c5 = norm_str(ws5.cell(r, 6).value)
        v_cls = ws5.cell(r, 7).value
        v_stu = ws5.cell(r, 8).value
        v_tch = ws5.cell(r, 9).value
        v_stf = ws5.cell(r, 10).value
        if '通信制' in c0 and '計' not in c0:
            cur_sec = 'correspondence'
            continue
        if '専攻科' in c0 and '計' not in c0:
            cur_sec = 'advanced_course'
            continue
        if c0 in ('学校名', '【県立】', '【私立】') or c5 in ('学科名', '小学科名'):
            continue
        if c0 == '' and c5 == '' and v_stu is None:
            continue
        if '計' in c0:
            official_totals[cur_sec] = {'sheet': '2-2-5県立高通信制、専攻科（R8）', 'row': r, 'raw_label': c0, 'students': parse_cell_value(v_stu)['value']}
            continue
        if c0 != '':
            cur_school_raw = c0
            cur_scode = short_to_code.get(normalize_short_name(c0))
        is_tot = (c5 in ('計', ''))
        scope = 'multi_dept_school_total' if is_tot else ('department_and_single_school_total' if v_tch is not None else 'department_only')
        records.append({
            'record_id': f'ENR-2026-{cur_scode}-{cur_sec}-R{r}',
            'record_scope': scope,
            'fiscal_year': 2026,
            'reference_date': '2026-05-01',
            'course': cur_sec,
            'school_code': cur_scode,
            'school_name_raw': cur_school_raw,
            'department_raw': c5 or '計（空欄）',
            'department_unified': None if is_tot else classify_department(c5),
            'classes': parse_cell_value(v_cls, 'not_applicable'),
            'students': parse_cell_value(v_stu),
            'teachers': parse_cell_value(v_tch) if v_tch is not None else {'value': None, 'value_status': 'not_applicable', 'raw_value': None},
            'staff': parse_cell_value(v_stf) if v_stf is not None else {'value': None, 'value_status': 'not_applicable', 'raw_value': None},
            'source_id': source_id,
            'source_locator': f'sheet "2-2-5県立高通信制、専攻科（R8）", row {r}',
            'retrieved_at': RETRIEVED_AT,
        })

    # Parse 2-2-2 県立中等教育学校（境界参照用：勝田・並木・古河）
    ws2 = wb['2-2-2県立中等（R8）']
    secondary_ed_records = []
    for r in range(4, ws2.max_row + 1):
        c0 = norm_str(ws2.cell(r, 1).value)
        if not c0:
            continue
        if '計' in c0:
            official_totals['secondary_education'] = {
                'sheet': '2-2-2県立中等（R8）',
                'row': r,
                'raw_label': c0,
                'lower_students': parse_cell_value(ws2.cell(r, 7).value)['value'],
                'upper_students': parse_cell_value(ws2.cell(r, 9).value)['value'],
            }
            continue
        sn = normalize_short_name(c0) + '中等'
        scode = short_to_code.get(sn)
        secondary_ed_records.append({
            'school_code': scode,
            'school_name_raw': c0,
            'lower_classes': parse_cell_value(ws2.cell(r, 6).value),
            'lower_students': parse_cell_value(ws2.cell(r, 7).value),
            'upper_classes': parse_cell_value(ws2.cell(r, 8).value),
            'upper_students': parse_cell_value(ws2.cell(r, 9).value),
            'teachers': parse_cell_value(ws2.cell(r, 10).value),
            'staff': parse_cell_value(ws2.cell(r, 11).value),
            'source_id': source_id,
            'source_locator': f'sheet "2-2-2県立中等（R8）", row {r}',
        })

    out = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'fiscal_year': 2026,
        'reference_date': '2026-05-01',
        'source_id': source_id,
        'double_counting_guard': '集計時は record_scope が department_only + department_and_single_school_total のみを用いるか、multi_dept_school_total + department_and_single_school_total のみを用いること。全行の単純合算は二重計上となる。',
        'official_course_totals': official_totals,
        'high_school_records': records,
        'secondary_education_reference_records': secondary_ed_records,
    }
    dump_yaml(MASTER / 'school_enrollment_r08.yaml', out)
    return out


# ---------------------------------------------------------------------------
# 7. PREF SCHOOL BASIC SURVEY R4-R8 (data/master/pref_school_basic_survey_r04_r08.yaml)
# ---------------------------------------------------------------------------
def build_pref_school_basic_survey() -> dict[str, Any]:
    admissions_rows = []
    grade_enrollment_ft_rows = []
    grade_enrollment_pt_rows = []
    graduate_dest_rows = []
    known_source_errors = []

    for rc, fy in [('R04', 2022), ('R05', 2023), ('R06', 2024), ('R07', 2025)]:
        src7 = f'SRC-IBK-STAT-KIHON-{rc}-HYOU7'
        src15 = f'SRC-IBK-STAT-KIHON-{rc}-HYOU15'
        wb7 = openpyxl.load_workbook(RAW / f'pref_kihon/{fy}-hyou7.xlsx', data_only=True)
        wb15 = openpyxl.load_workbook(RAW / f'pref_kihon/{fy}-hyou15.xlsx', data_only=True)

        # Check R7 Table 33 #REF!
        if fy == 2025 and '第33表' in wb7.sheetnames:
            ws33 = wb7['第33表']
            ref_cells = []
            for r in range(1, ws33.max_row + 1):
                for c in range(1, ws33.max_column + 1):
                    v = ws33.cell(r, c).value
                    if isinstance(v, str) and v.startswith('#'):
                        ref_cells.append(f'R{r}C{c}={v}')
            if ref_cells:
                known_source_errors.append({
                    'source_id': src7,
                    'sheet': '第33表',
                    'error_cells': ref_cells[:20],
                    'total_error_cells': len(ref_cells),
                    'note': '原Excel第33表にExcel数式エラー（#REF!）が存在。0や欠測と混同しない。',
                })

        def classify_entity(label: str) -> tuple[str | None, str | None, str]:
            l = norm_str(label).replace(' ', '')
            if l == f'令和{fy-2018}年度' or l == f'令和{fy-2018}年3月':
                return 'prefecture_total', '08', '茨城県計（公私計・国立除く）'
            if l == '公立':
                return 'setter_public', '08-public', '公立（令和4〜8年茨城県では市町村立0校・全校県立）'
            if l == '私立':
                return 'setter_private', '08-private', '私立'
            l_norm = l.replace('竜ヶ崎市', '龍ケ崎市').replace('竜ケ崎市', '龍ケ崎市')
            if l_norm in MUNI_BY_NAME:
                return 'municipality', MUNI_BY_NAME[l_norm][0], l_norm
            return None, None, l

        # 第28表 入学状況（全日制・定時制合算・本科）
        ws28 = wb7['第28表']
        for r in range(8, ws28.max_row + 1):
            lbl = norm_str(ws28.cell(r, 2).value)
            etype, eid, ename = classify_entity(lbl)
            if etype is None:
                continue
            admissions_rows.append({
                'fiscal_year': fy,
                'reference_date': f'{fy}-05-01',
                'entity_level': etype,
                'entity_id': eid,
                'entity_name': ename,
                'raw_label': lbl,
                'course_scope': 'full_time_and_part_time_combined_regular',
                'enrollment_capacity': parse_cell_value(ws28.cell(r, 4).value),
                'applicants_male': parse_cell_value(ws28.cell(r, 5).value),
                'applicants_female': parse_cell_value(ws28.cell(r, 6).value),
                'entrants_male': parse_cell_value(ws28.cell(r, 7).value),
                'entrants_female': parse_cell_value(ws28.cell(r, 8).value),
                'entrants_from_other_pref_male': parse_cell_value(ws28.cell(r, 9).value),
                'entrants_from_other_pref_female': parse_cell_value(ws28.cell(r, 10).value),
                'entrants_past_grad_male': parse_cell_value(ws28.cell(r, 11).value),
                'entrants_past_grad_female': parse_cell_value(ws28.cell(r, 12).value),
                'source_id': src7,
                'source_locator': f'第28表, row {r}',
                'retrieved_at': RETRIEVED_AT,
            })

        # 第29表 全日制 学年別生徒数（本科1-3学年＋専攻科）
        ws29 = wb7['第29表']
        for r in range(8, ws29.max_row + 1):
            lbl = norm_str(ws29.cell(r, 2).value)
            etype, eid, ename = classify_entity(lbl)
            if etype is None:
                continue
            grade_enrollment_ft_rows.append({
                'fiscal_year': fy,
                'reference_date': f'{fy}-05-01',
                'course': 'full_time',
                'entity_level': etype,
                'entity_id': eid,
                'entity_name': ename,
                'raw_label': lbl,
                'total_all': parse_cell_value(ws29.cell(r, 4).value),
                'total_male': parse_cell_value(ws29.cell(r, 5).value),
                'total_female': parse_cell_value(ws29.cell(r, 6).value),
                'regular_male': parse_cell_value(ws29.cell(r, 7).value),
                'regular_female': parse_cell_value(ws29.cell(r, 8).value),
                'grade1_male': parse_cell_value(ws29.cell(r, 9).value),
                'grade1_female': parse_cell_value(ws29.cell(r, 10).value),
                'grade2_male': parse_cell_value(ws29.cell(r, 11).value),
                'grade2_female': parse_cell_value(ws29.cell(r, 12).value),
                'grade3_male': parse_cell_value(ws29.cell(r, 13).value),
                'grade3_female': parse_cell_value(ws29.cell(r, 14).value),
                'advanced_course_male': parse_cell_value(ws29.cell(r, 15).value),
                'advanced_course_female': parse_cell_value(ws29.cell(r, 16).value),
                'source_id': src7,
                'source_locator': f'第29表, row {r}',
                'retrieved_at': RETRIEVED_AT,
            })

        # 第30表 定時制 学年別生徒数（本科1-4学年）
        ws30 = wb7['第30表']
        for r in range(8, ws30.max_row + 1):
            lbl = norm_str(ws30.cell(r, 2).value)
            etype, eid, ename = classify_entity(lbl)
            if etype is None:
                continue
            grade_enrollment_pt_rows.append({
                'fiscal_year': fy,
                'reference_date': f'{fy}-05-01',
                'course': 'part_time',
                'entity_level': etype,
                'entity_id': eid,
                'entity_name': ename,
                'raw_label': lbl,
                'total_all': parse_cell_value(ws30.cell(r, 4).value),
                'total_male': parse_cell_value(ws30.cell(r, 5).value),
                'total_female': parse_cell_value(ws30.cell(r, 6).value),
                'grade1_male': parse_cell_value(ws30.cell(r, 7).value),
                'grade1_female': parse_cell_value(ws30.cell(r, 8).value),
                'grade2_male': parse_cell_value(ws30.cell(r, 9).value),
                'grade2_female': parse_cell_value(ws30.cell(r, 10).value),
                'grade3_male': parse_cell_value(ws30.cell(r, 11).value),
                'grade3_female': parse_cell_value(ws30.cell(r, 12).value),
                'grade4_male': parse_cell_value(ws30.cell(r, 13).value),
                'grade4_female': parse_cell_value(ws30.cell(r, 14).value),
                'source_id': src7,
                'source_locator': f'第30表, row {r}',
                'retrieved_at': RETRIEVED_AT,
            })

        # 第50表(2022) / 第51表(2023-2025) 状況別卒業者数
        sh_g = '第50表' if fy == 2022 else '第51表'
        ws_g = wb15[sh_g]
        for r in range(9, ws_g.max_row + 1):
            lbl = norm_str(ws_g.cell(r, 3).value)
            etype, eid, ename = classify_entity(lbl)
            if etype is None:
                continue
            graduate_dest_rows.append({
                'fiscal_year': fy,
                'graduation_cohort': f'{fy}-03卒',
                'reference_date': f'{fy}-05-01',
                'course_scope': 'full_time_and_part_time_combined_regular',
                'entity_level': etype,
                'entity_id': eid,
                'entity_name': ename,
                'raw_label': lbl,
                'graduates_total': parse_cell_value(ws_g.cell(r, 6).value),
                'graduates_male': parse_cell_value(ws_g.cell(r, 7).value),
                'graduates_female': parse_cell_value(ws_g.cell(r, 8).value),
                'exclusive_destinations': {
                    'A_university_etc_male': parse_cell_value(ws_g.cell(r, 9).value),
                    'A_university_etc_female': parse_cell_value(ws_g.cell(r, 10).value),
                    'B_vocational_spec_male': parse_cell_value(ws_g.cell(r, 11).value),
                    'B_vocational_spec_female': parse_cell_value(ws_g.cell(r, 12).value),
                    'C_vocational_gen_male': parse_cell_value(ws_g.cell(r, 13).value),
                    'C_vocational_gen_female': parse_cell_value(ws_g.cell(r, 14).value),
                    'D_public_training_male': parse_cell_value(ws_g.cell(r, 15).value),
                    'D_public_training_female': parse_cell_value(ws_g.cell(r, 16).value),
                    'E1_self_employed_male': parse_cell_value(ws_g.cell(r, 17).value),
                    'E1_self_employed_female': parse_cell_value(ws_g.cell(r, 18).value),
                    'E2_permanent_male': parse_cell_value(ws_g.cell(r, 19).value),
                    'E2_permanent_female': parse_cell_value(ws_g.cell(r, 20).value),
                    'E3_fixed_term_male': parse_cell_value(ws_g.cell(r, 21).value),
                    'E3_fixed_term_female': parse_cell_value(ws_g.cell(r, 22).value),
                    'E4_temporary_male': parse_cell_value(ws_g.cell(r, 23).value),
                    'E4_temporary_female': parse_cell_value(ws_g.cell(r, 24).value),
                    'F_other_male': parse_cell_value(ws_g.cell(r, 25).value),
                    'F_other_female': parse_cell_value(ws_g.cell(r, 26).value),
                    'G_unknown_deceased_male': parse_cell_value(ws_g.cell(r, 27).value),
                    'G_unknown_deceased_female': parse_cell_value(ws_g.cell(r, 28).value),
                },
                'reposted_non_additive': {
                    'R1_employed_among_ABCD_male': parse_cell_value(ws_g.cell(r, 37).value),
                    'R1_employed_among_ABCD_female': parse_cell_value(ws_g.cell(r, 38).value),
                    'R2_fixed_term_1yr_fulltime_male': parse_cell_value(ws_g.cell(r, 39).value),
                    'R2_fixed_term_1yr_fulltime_female': parse_cell_value(ws_g.cell(r, 40).value),
                },
                'official_reported_rates_pct': {
                    'university_etc_advancement_rate': parse_cell_value(ws_g.cell(r, 41).value),
                    'vocational_spec_advancement_rate': parse_cell_value(ws_g.cell(r, 42).value),
                    'employment_ratio_of_graduates': parse_cell_value(ws_g.cell(r, 43).value),
                },
                'source_id': src15,
                'source_locator': f'{sh_g}, row {r}',
                'retrieved_at': RETRIEVED_AT,
            })

    # Add FY2026 (令和8年3月卒) confirmed prefecture-total from 2026k-index.html (Tables 4 & 5)
    sp6 = BeautifulSoup((RAW / 'pref_kihon/2026k-index.html').read_text(encoding='utf-8'), 'html.parser')
    tbs6 = sp6.find_all('table')
    t4_rows = [[c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'])] for tr in tbs6[4].find_all('tr')]
    t5_rows = [[c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'])] for tr in tbs6[5].find_all('tr')]
    r8_t4 = next(r for r in t4_rows if r and '令和8年' in r[0])
    r8_t5 = next(r for r in t5_rows if r and '令和8年' in r[0])
    fy2026_confirmed = {
        'fiscal_year': 2026,
        'graduation_cohort': '2026-03卒',
        'reference_date': '2026-05-01',
        'course_scope': 'full_time_and_part_time_combined_regular',
        'entity_level': 'prefecture_total',
        'entity_id': '08',
        'entity_name': '茨城県計（公私計・国立除く、確報概要）',
        'raw_label': r8_t4[0],
        'graduates_total': parse_cell_value(r8_t4[1]),
        'exclusive_destinations_combined_sex': {
            'A_university_etc': parse_cell_value(r8_t4[2]),
            'B_vocational_spec': parse_cell_value(r8_t4[3]),
            'C_vocational_gen': parse_cell_value(r8_t4[4]),
            'D_public_training': parse_cell_value(r8_t4[5]),
            'E1_self_employed': parse_cell_value(r8_t4[6]),
            'E2_permanent': parse_cell_value(r8_t4[7]),
            'E3_fixed_term': parse_cell_value(r8_t4[8]),
            'E4_temporary': parse_cell_value(r8_t4[9]),
            'F_other': parse_cell_value(r8_t5[1]),
            'G_unknown_deceased': parse_cell_value(r8_t5[2]),
        },
        'reposted_non_additive_combined_sex': {
            'R1_employed_among_ABCD': parse_cell_value(r8_t5[3]),
            'R2_fixed_term_1yr_fulltime': parse_cell_value(r8_t5[4]),
        },
        'official_reported_rates_pct': {
            'university_etc_advancement_rate_ibaraki': parse_cell_value(r8_t5[5]),
            'vocational_spec_advancement_rate_ibaraki': parse_cell_value(r8_t5[7]),
            'employment_ratio_of_graduates_ibaraki': parse_cell_value(r8_t5[9]),
        },
        'source_id': 'SRC-IBK-STAT-KIHON-R08-CONFIRMED',
        'source_locator': 'HTML Table 4 & Table 5 (令和8年3月卒行)',
        'retrieved_at': RETRIEVED_AT,
        'notes': '令和8年度詳細報告書（公私別・市町村別・男女別・学年別Excel）は令和9年2月目途公表予定のため、現時点では県計（男女計）のみ収録。',
    }

    # Cross-source discrepancy record for kousotsu-r5.pdf vs pref kihon R5
    cross_source_discrepancies = [
        {
            'discrepancy_id': 'DISC-GRAD-R05-MANUFACTURING',
            'fiscal_year': 2023,
            'metric': '産業別就職者（製造業）',
            'source_a': 'SRC-IBK-EDU-GRAD-R05 (kousotsu-r5.pdf 表10)：2,103人',
            'source_b': '茨城県統計課 令和5年度学校基本調査結果HTML：2,110人',
            'note': '両資料間で7人の差あり。出典ごとに値を分離保持し、無根拠に統一補正しない。',
        },
        {
            'discrepancy_id': 'DISC-GRAD-R05-EMPLOYMENT-RATE-INTERNAL',
            'fiscal_year': 2023,
            'metric': '卒業者に占める就職者の割合（令和5年3月卒）',
            'source_a': 'SRC-IBK-EDU-GRAD-R05 本文：17.5%',
            'source_b': 'SRC-IBK-EDU-GRAD-R05 表2・表9：17.6%',
            'note': '同一PDF内の本文と表の記述に0.1ポイントの相違あり。',
        },
        {
            'discrepancy_id': 'DISC-GRAD-R07-ERRATA-NENJI',
            'fiscal_year': 2025,
            'metric': '年次統計2 就職者等計（令和7年3月卒）',
            'source_a': '初回公表報告書p.175誤記：43',
            'source_b': 'SRC-IBK-STAT-KIHON-R07-ERRATA（2026-07-15正誤表）およびhyou15.xlsx第51表実数合算：4,086',
            'note': '正誤表および第51表実数（69+3,847+18+152=4,086）と整合確認済み。',
        },
    ]

    out = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'scope_note': '茨城県統計課「茨城の学校統計（学校基本調査結果報告書）」令和4〜7年度詳細Excel（県計・公立・私立・44市町村）および令和8年度確報HTML（県計）。市町村行は県計の内訳であり、公立・私立行と同時合算してはならない。',
        'known_source_errors': known_source_errors,
        'cross_source_discrepancies': cross_source_discrepancies,
        'admissions_table28_r04_r07': admissions_rows,
        'grade_enrollment_full_time_table29_r04_r07': grade_enrollment_ft_rows,
        'grade_enrollment_part_time_table30_r04_r07': grade_enrollment_pt_rows,
        'graduate_destinations_r04_r07': graduate_dest_rows,
        'graduate_destinations_r08_confirmed_pref_total': fy2026_confirmed,
    }
    dump_yaml(MASTER / 'pref_school_basic_survey_r04_r08.yaml', out)
    return out


# ---------------------------------------------------------------------------
# 8. PREF DROPOUT R3-R7 (data/master/pref_dropout_r03_r07.yaml)
# ---------------------------------------------------------------------------
def build_pref_dropout() -> dict[str, Any]:
    rows = []
    reason_keys = [
        ('academic_difficulty', '学業不振'),
        ('school_life_maladjustment', '学校生活・学業不適応'),
        ('career_path_change', '進路変更'),
        ('illness_injury_death', '病気・けが・死亡'),
        ('economic_reason', '経済的理由'),
        ('family_circumstances', '家庭の事情'),
        ('problem_behavior_etc', '問題行動等'),
        ('other_reasons', 'その他の理由'),
    ]
    files = [
        ('R03', 2021, 'r03_6-8_dropout.xlsx', 'r03_6-9_reason.xlsx'),
        ('R04', 2022, 'r04_6-8_dropout.xlsx', 'r04_6-9_reason.xlsx'),
        ('R05', 2023, 'r05_6-8_dropout.xlsx', 'r05_6-9_reason.xlsx'),
        ('R06', 2024, 'r06_6-8_dropout.xlsx', 'r06_6-9_reason.xlsx'),
        ('R07', 2025, 'r07_6-8_dropout.xlsx', 'r07_6-9_reason_hs.xlsx'),
    ]
    for rc, fy, f8, f9 in files:
        wb8 = openpyxl.load_workbook(RAW / 'estat_dropout' / f8, data_only=True)
        ws8 = wb8[wb8.sheetnames[0]]
        ib8_r = next(r for r in range(1, ws8.max_row + 1) if '茨城' in str(ws8.cell(r, 2).value or ''))
        enr_apr1 = parse_cell_value(ws8.cell(ib8_r, 3).value)
        drop_tot = parse_cell_value(ws8.cell(ib8_r, 4).value)
        drop_rate = parse_cell_value(ws8.cell(ib8_r, 5).value)

        wb9 = openpyxl.load_workbook(RAW / 'estat_dropout' / f9, data_only=True)
        ws9 = wb9[wb9.sheetnames[0]]
        ib9_r = next(r for r in range(1, ws9.max_row + 1) if '茨城' in str(ws9.cell(r, 2).value or ''))
        reasons = {}
        for idx, (rk, rja) in enumerate(reason_keys):
            c_cnt = 3 + idx * 2
            c_pct = 4 + idx * 2
            reasons[rk] = {
                'label_ja': rja,
                'count': parse_cell_value(ws9.cell(ib9_r, c_cnt).value),
                'share_pct': parse_cell_value(ws9.cell(ib9_r, c_pct).value),
            }
        reason_total = parse_cell_value(ws9.cell(ib9_r, 19).value)

        rows.append({
            'fiscal_year': fy,
            'japanese_era_year': f'令和{fy-2018}年度',
            'entity_level': 'prefecture_total',
            'entity_id': '08',
            'entity_name': '茨城県（国公私立高等学校計：全日制・定時制・通信制・中等教育学校後期課程含む）',
            'denominator_reference_date': f'{fy}-04-01',
            'observation_period': f'{fy}-04-01〜{fy+1}-03-31',
            'enrolled_apr1_total': enr_apr1,
            'dropouts_total': drop_tot,
            'dropout_rate_pct': drop_rate,
            'reason_table_total_check': reason_total,
            'reasons': reasons,
            'source_id': f'SRC-ESTAT-DROPOUT-{rc}',
            'source_locator': f'表6-8 row {ib8_r} / 表6-9 row {ib9_r}',
            'retrieved_at': RETRIEVED_AT,
            'scope_warning': '広域通信制高校（私立等）を含むため4月1日在籍者数が9〜10.6万人規模。県立全日制・定時制のみの中退数・中退率とは同一視不可。',
        })

    out = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'license_note': 'e-Stat利用規約（CC BY 4.0互換）により出典・加工明記で再利用・再配布可能。',
        'records': rows,
    }
    dump_yaml(MASTER / 'pref_dropout_r03_r07.yaml', out)
    return out


# ---------------------------------------------------------------------------
# 9. COVERAGE MATRIX & PSEUDO-COHORT READINESS
# ---------------------------------------------------------------------------
def build_coverage_and_pseudo_cohort(kihon: dict[str, Any]) -> None:
    coverage = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'recommended_v1_window': '令和4〜8年度（FY2022–FY2026、5年間）。ただし中途退学は令和3〜7年度（FY2021–FY2025、最新公表済5年間）。',
        'part_time_recommendation': '定時制課程は県教委入学者選抜報告書・令和8年度学校一覧・県学校基本調査第30表のすべてに独立表として完備されており、全日制と厳密分離した上でv1.0へ収録する。',
        'layers': [
            {
                'layer_id': 'L1_SCHOOL_MASTER',
                'name': '学校マスタ・改廃履歴・地域区分3系統',
                'granularity': '学校別（文科省13桁学校コード）',
                'years_covered': ['2022', '2023', '2024', '2025', '2026'],
                'coverage_status': 'complete_100pct_prefectural',
                'missing_or_caveat': '2026年学校コードは暫定版。changes2024/2025ページは県教委サイト上404だが、学校コード年次差分および改革プランⅡ期で異動を補完検証済み。',
            },
            {
                'layer_id': 'L2_SCHOOL_ADMISSIONS',
                'name': '県立高校別 募集定員・志願者・合格者・実入学者',
                'granularity': '県立高校別 × 課程（全日制・定時制） × 学科・募集単位別',
                'years_covered': ['2022', '2023', '2024', '2025', '2026'],
                'coverage_status': 'complete_100pct_5years',
                'missing_or_caveat': '令和5年度定時制合格者計の原PDF内1名相違（500 vs 499）を記録保持。実入学者数は完全一致。',
            },
            {
                'layer_id': 'L3_SCHOOL_ENROLLMENT',
                'name': '県立高校別 在籍者数・学級数・教職員数（5月1日）',
                'granularity': '県立高校別 × 課程 × 学科別（学年別列なし）',
                'years_covered': ['2026'],
                'coverage_status': 'partial_latest_year_only',
                'missing_or_caveat': '令和4〜7年度の県教委「公立学校等一覧」過年度ファイルは公式サイト上で確認できず（欠測・未公開）。全校共通の1〜3学年別列もなし。',
            },
            {
                'layer_id': 'L4_PREF_MUNI_ENROLLMENT_AND_GRAD',
                'name': '学校基本調査 県計・公私別・市町村別 入学・学年別在籍・卒業後進路',
                'granularity': '県計・公立・私立・44市町村別 × 課程（全日制・定時制） × 学年／進路区分',
                'years_covered': ['2022', '2023', '2024', '2025', '2026(確報県計のみ)'],
                'coverage_status': 'complete_r04_r07_plus_r08_pref_total',
                'missing_or_caveat': '令和8年度詳細報告書（公私別・市町村別・学年別Excel）は令和9年2月目途公表予定のため現時点未収録。学校名別行は原資料に存在せず。',
            },
            {
                'layer_id': 'L5_PREF_DROPOUT',
                'name': '高等学校中途退学者数・中退率・事由別内訳（e-Stat）',
                'granularity': '県計（国公私立・全日/定時/通信/中等後期計）',
                'years_covered': ['2021', '2022', '2023', '2024', '2025'],
                'coverage_status': 'complete_5years_pref_total_only',
                'missing_or_caveat': '県立のみ・課程別・学校別の県公開一次表は確認できず。広域通信制高校を含むため分母（4月1日在籍約9〜10.6万人）の解釈に注意必須。',
            },
            {
                'layer_id': 'L6_SCHOOL_LEVEL_GRAD_DEST_AND_DROPOUT',
                'name': '個別県立高校別の学年別在籍・卒業者数・実進学者数・中退数',
                'granularity': '学校別',
                'years_covered': [],
                'coverage_status': 'not_collected_in_v1_no_uniform_primary_source',
                'missing_or_caveat': '全県立高校を統一基準で網羅する県集約一次資料は確認できず。8校サンプル調査の結果、合格延べ人数と実進学者数の混在、既卒包含、基準日不統一（3/21・3/31・4/1・未記載）、一部学科限定、著作権制約を確認。v1では推測や異質結合を行わず対象外（未収録理由明記）とする。',
            },
        ],
    }
    dump_yaml(MASTER / 'coverage_matrix.yaml', coverage)

    # Pseudo-cohort structural readiness check (NO premature statistical publishing — structural definition & integrity only!)
    pub_ft = {
        r['fiscal_year']: {
            'g1': r['grade1_male']['value'] + r['grade1_female']['value'],
            'g2': r['grade2_male']['value'] + r['grade2_female']['value'],
            'g3': r['grade3_male']['value'] + r['grade3_female']['value'],
        }
        for r in kihon['grade_enrollment_full_time_table29_r04_r07']
        if r['entity_level'] == 'setter_public'
    }
    pub_pt = {
        r['fiscal_year']: {
            'g1': r['grade1_male']['value'] + r['grade1_female']['value'],
            'g2': r['grade2_male']['value'] + r['grade2_female']['value'],
            'g3': r['grade3_male']['value'] + r['grade3_female']['value'],
            'g4': r['grade4_male']['value'] + r['grade4_female']['value'],
        }
        for r in kihon['grade_enrollment_part_time_table30_r04_r07']
        if r['entity_level'] == 'setter_public'
    }

    pc = {
        'schema_version': '0.1.0',
        'generated_at': RETRIEVED_AT,
        'status': 'v0.2_pre_publication_audit_ready',
        'note': '本ファイルは正本YAML層における疑似コホートの観測グリッド・定義・禁止事項の基準仕様である。導出統計（純増減・水準率等）は scripts/build_statistics.py により data/derived/ へ分離生成し、外部公開は第二次監査・オーナー最終承認後に実施する。',
        'definition': {
            'principle_reference_date': '毎年5月1日現在（学校基本調査 第29表・第30表）',
            'formula_alignment': '入学年度 t のコホートを、t年度1学年（5月1日） → t+1年度2学年（5月1日） → t+2年度3学年（5月1日）［定時制は t+3年度4学年］として対応づける。',
            'strict_prohibitions': [
                '個人の実追跡ではない。学年間の純減（net change）を中途退学者数と解釈・表示してはならない。',
                '転入・転出・休学・復学・原級留置・単位制の便宜的学年区分・学校再編等の未観測要因を必ず付記する。',
                '4月入学実績（県教委入試報告書）と5月1日第1学年在籍者（学校基本調査）は観測日・定義が異なるため、同一系列の無警告接続を禁止する（差分チェックのみ別指標として扱う）。',
                '市町村別の疑似コホートでは、勝田高校閉校（ひたちなか市）・つくば工科→つくばサイエンス（つくば市）・友部→IT未来（笠間市）・明野募集停止（筑西市）など学校再編・募集停止が起きた市町村・年度に警告を付し、比較不能な場合は算出を見合わせる。',
            ],
        },
        'verified_public_full_time_cohort_grids_may1': [
            {
                'entry_cohort_fy': 2022,
                'scope': '茨城県・公立（実態：県立全校）・全日制本科（専攻科除く）',
                'observed_grid': {
                    'fy2022_g1_may1': pub_ft[2022]['g1'],
                    'fy2023_g2_may1': pub_ft[2023]['g2'],
                    'fy2024_g3_may1': pub_ft[2024]['g3'],
                },
                'completeness': '3_grades_complete',
                'comparability_status': 'comparable_with_standard_pseudo_cohort_caveats',
            },
            {
                'entry_cohort_fy': 2023,
                'scope': '茨城県・公立（実態：県立全校）・全日制本科（専攻科除く）',
                'observed_grid': {
                    'fy2023_g1_may1': pub_ft[2023]['g1'],
                    'fy2024_g2_may1': pub_ft[2024]['g2'],
                    'fy2025_g3_may1': pub_ft[2025]['g3'],
                },
                'completeness': '3_grades_complete',
                'comparability_status': 'comparable_with_standard_pseudo_cohort_caveats',
            },
            {
                'entry_cohort_fy': 2024,
                'scope': '茨城県・公立（実態：県立全校）・全日制本科（専攻科除く）',
                'observed_grid': {
                    'fy2024_g1_may1': pub_ft[2024]['g1'],
                    'fy2025_g2_may1': pub_ft[2025]['g2'],
                    'fy2026_g3_may1': None,
                },
                'completeness': '2_grades_only_awaiting_fy2026_detail_report_feb2027',
                'comparability_status': 'partial_g1_to_g2_only',
            },
        ],
        'verified_public_part_time_cohort_grids_may1': [
            {
                'entry_cohort_fy': 2022,
                'scope': '茨城県・公立（実態：県立全校）・定時制本科',
                'observed_grid': {
                    'fy2022_g1_may1': pub_pt[2022]['g1'],
                    'fy2023_g2_may1': pub_pt[2023]['g2'],
                    'fy2024_g3_may1': pub_pt[2024]['g3'],
                    'fy2025_g4_may1': pub_pt[2025]['g4'],
                },
                'completeness': '4_grades_complete',
                'comparability_status': 'caution_3yr_graduation_and_credit_system_mix',
                'warning': '定時制には3年修業（三部制・単位制等）と4年修業が混在するため、3学年→4学年の急減は中退ではなく3年卒業による減少を含む。4学年接続の単純比率算出は原則見合わせる。',
            },
        ],
        'incomparable_or_blocked_cases': [
            {
                'case': '個別高校別の学年別疑似コホート（令和4〜8年度）',
                'decision': 'withheld_not_computable',
                'reason': '全県立高校の過年度学年別在籍者数の一次資料が確認できないため算出不能。',
            },
            {
                'case': 'ひたちなか市（勝田高校→勝田中等教育学校移行）の市町村別全日制疑似コホート',
                'decision': 'warn_school_type_transition',
                'reason': '勝田高校の令和8年3月閉校と勝田中等教育学校（D2・別表集計）への移行により、高校全日制表上の人数減少に学校種移行が含まれる。',
            },
            {
                'case': '定時制 3学年→4学年 連続純減の残留率算出',
                'decision': 'withheld_structural_incomparability',
                'reason': '3年卒業制度（単位制・多部制）の存在により、4学年在籍者は3年次在籍者の残留者ではない。',
            },
        ],
    }
    dump_yaml(MASTER / 'pseudo_cohort_readiness.yaml', pc)


def main() -> None:
    print('[1/8] Building source_registry.yaml ...')
    reg = build_source_registry()
    print(f'      -> {reg["total_sources"]} sources registered')

    print('[2/8] Building regions.yaml ...')
    build_regions()

    print('[3/8] Building classifications.yaml ...')
    build_classifications()

    print('[4/8] Building schools.yaml ...')
    schools, short_to_code = build_schools_master()
    print(f'      -> {schools["counts"]}')

    print('[5/8] Building school_admissions_r04_r08.yaml ...')
    adm = build_school_admissions(short_to_code)
    print('      -> yearly record counts:', [(y['fiscal_year'], y['full_time_records'], y['part_time_records']) for y in adm['years']])

    print('[6/8] Building school_enrollment_r08.yaml ...')
    enr = build_school_enrollment_r08(short_to_code)
    print(f'      -> high_school_records={len(enr["high_school_records"])}, secondary_ed={len(enr["secondary_education_reference_records"])}')

    print('[7/8] Building pref_school_basic_survey_r04_r08.yaml ...')
    kihon = build_pref_school_basic_survey()
    print(f'      -> table28={len(kihon["admissions_table28_r04_r07"])}, table29={len(kihon["grade_enrollment_full_time_table29_r04_r07"])}, table30={len(kihon["grade_enrollment_part_time_table30_r04_r07"])}, grad={len(kihon["graduate_destinations_r04_r07"])}+1(R8)')

    print('[8/8] Building pref_dropout_r03_r07.yaml, coverage_matrix.yaml, pseudo_cohort_readiness.yaml ...')
    drp = build_pref_dropout()
    build_coverage_and_pseudo_cohort(kihon)
    print(f'      -> dropout_years={len(drp["records"])}')
    print('ALL YAML MASTERS BUILT SUCCESSFULLY.')


if __name__ == '__main__':
    main()
