#!/usr/bin/env python3
"""
Deterministically compute derived statistical aggregations and pseudo-cohort
tables strictly from YAML master files (`data/master/*.yaml` and
`sources/source_registry.yaml`).

Design Principles (Project Spec v0.2):
1. NEVER accesses `sources/raw/`. Input is strictly YAML masters.
2. Strictly separates observed master data (`data/master/`) from derived
   statistics (`data/derived/`).
3. Enforces anti-conflation rules:
   - Full-time vs Part-time strictly separated.
   - Capacity vs Applicants vs Passers vs Actual Entrants strictly separated.
   - Exclusive graduate destinations (A-G, summing to 100%) strictly separated
     from non-additive reposted items (R1, R2).
   - Public-only (FY2022-FY2025) never silently concatenated with
     Public+Private prefecture totals (FY2026 confirmed HTML).
   - Pseudo-cohort net change is NEVER labeled or interpreted as dropout;
     unobserved factors and incomparable cases (e.g., Part-time G3->G4,
     school reorganization / school-type transition in Hitachinaka) are
     explicitly flagged or withheld.
   - No school ranking / stigma indicators are generated.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = ROOT / "sources"
MASTER_DIR = ROOT / "data" / "master"
DERIVED_DIR = ROOT / "data" / "derived"
DERIVED_JSON = DERIVED_DIR / "json"
DERIVED_CSV = DERIVED_DIR / "csv"

REGION_SCHEMES = [
    ("pref_5region", "茨城県5地域区分（県北・県央・鹿行・県南・県西）"),
    ("board_search_area", "県教委 学校検索5地域区分"),
    ("edu_office_jurisdiction", "県教委 教育事務所管内区分（5管内）"),
]

REGION_ORDER_MAP = {
    "pref_5region": ["県北地域", "県央地域", "鹿行地域", "県南地域", "県西地域"],
    "board_search_area": ["県北", "水戸", "鹿行", "県南", "県西"],
    "edu_office_jurisdiction": ["水戸教育事務所", "県北教育事務所", "鹿行教育事務所", "県南教育事務所", "県西教育事務所"],
}

REORG_EVENT_SEVERITY = {
    "transitioned_to_secondary_ed": "high",
    "transitioned_from_high_school": "high",
    "reorganized_into": "medium",
    "reorganized_from": "medium",
    "functional_integration_into": "medium",
    "course_closure_planned": "low",
    "merged_into": "low",
    "merged_from": "low",
    "functional_integration_receiver": "low",
    "school_partnership_campus": "low",
}

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}


def build_municipal_reorg_warnings(
    schools_doc: dict[str, Any],
    muni_by_jis: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Dynamically derive municipality-level reorganization notes strictly from data/master/schools.yaml."""
    schools_by_code = {s["school_code"]: s for s in schools_doc["schools"]}
    by_muni: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in schools_doc["schools"]:
        rh = s.get("reorganization_history")
        if isinstance(rh, dict) and rh:
            by_muni[s["municipality_jis_code"]].append(s)

    warnings_map: dict[str, dict[str, Any]] = {}
    for jis, slist in sorted(by_muni.items()):
        mname = muni_by_jis[jis]["name"]
        slist_sorted = sorted(slist, key=lambda x: x["school_code"])
        max_sev = "low"
        event_types: list[str] = []
        evidence_sids: list[str] = []
        parts: list[str] = []
        seen_campus_note = False

        for s in slist_sorted:
            rh = s["reorganization_history"]
            et = rh.get("event_type", "reorganization")
            sev = REORG_EVENT_SEVERITY.get(et, "low")
            if SEVERITY_RANK[sev] > SEVERITY_RANK[max_sev]:
                max_sev = sev
            if et not in event_types:
                event_types.append(et)
            ev_sid = rh.get("evidence_source_id")
            if ev_sid and ev_sid not in evidence_sids:
                evidence_sids.append(ev_sid)

            # Avoid redundant duplicate entries when paired predecessor/successor schools live in the same municipality
            if et in ("transitioned_from_high_school", "reorganized_from", "merged_from"):
                preds = rh.get("predecessor_codes") or []
                if any(schools_by_code.get(pc, {}).get("municipality_jis_code") == jis for pc in preds):
                    continue
            if et == "school_partnership_campus":
                if seen_campus_note:
                    continue
                seen_campus_note = True

            text = rh.get("successor_note") or rh.get("note") or ""
            if et == "transitioned_to_secondary_ed":
                succ_names = [schools_by_code[c]["official_name"] for c in (rh.get("successor_codes") or []) if c in schools_by_code]
                succ_str = "・".join(succ_names) if succ_names else "中等教育学校"
                parts.append(f"{s['official_name']}（D1）の閉校および{succ_str}（D2・別表集計）への移行により高校全日制表上の人数推移に学校種移行が含まれる（{text}）")
            else:
                parts.append(f"{s['official_name']}：{text}")

        sid_suffix = f"［出典: {', '.join(evidence_sids)}］" if evidence_sids else ""
        flag = (
            "school_type_transition_d1_to_d2"
            if max_sev == "high"
            else f"reorganization_{'_'.join(event_types[:2])}"
        )
        warnings_map[jis] = {
            "flag": flag,
            "severity": max_sev,
            "event_types": event_types,
            "evidence_source_ids": evidence_sids,
            "note": f"{mname}：{' ／ '.join(parts)}{sid_suffix}",
        }
    return warnings_map


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fieldnames})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def obs_val(cell: dict[str, Any] | None) -> int | float | None:
    if not isinstance(cell, dict):
        return None
    v = cell.get("value")
    return v


def obs_int(cell: dict[str, Any] | None) -> int:
    v = obs_val(cell)
    return int(v) if isinstance(v, (int, float)) else 0


def safe_pct(num: int | float | None, den: int | float | None, digits: int = 2) -> float | None:
    if num is None or den is None or den == 0:
        return None
    return round((num / den) * 100.0, digits)


def safe_ratio(num: int | float | None, den: int | float | None, digits: int = 2) -> float | None:
    if num is None or den is None or den == 0:
        return None
    return round(num / den, digits)


def build_derived_statistics() -> dict[str, Any]:
    DERIVED_JSON.mkdir(parents=True, exist_ok=True)
    DERIVED_CSV.mkdir(parents=True, exist_ok=True)

    reg = load_yaml(SOURCES_DIR / "source_registry.yaml")
    regions = load_yaml(MASTER_DIR / "regions.yaml")
    classifications = load_yaml(MASTER_DIR / "classifications.yaml")
    schools_doc = load_yaml(MASTER_DIR / "schools.yaml")
    adm_doc = load_yaml(MASTER_DIR / "school_admissions_r04_r08.yaml")
    enr_doc = load_yaml(MASTER_DIR / "school_enrollment_r08.yaml")
    pbs_doc = load_yaml(MASTER_DIR / "pref_school_basic_survey_r04_r08.yaml")
    drp_doc = load_yaml(MASTER_DIR / "pref_dropout_r03_r07.yaml")
    cov_doc = load_yaml(MASTER_DIR / "coverage_matrix.yaml")
    pc_doc = load_yaml(MASTER_DIR / "pseudo_cohort_readiness.yaml")

    dept_ja = {d["unified_code"]: d["unified_ja"] for d in classifications["department_unified_mapping"]}
    muni_by_jis = {m["jis_code"]: m for m in regions["municipalities"]}
    school_by_code = {s["school_code"]: s for s in schools_doc["schools"]}

    csv_counts: dict[str, int] = {}

    # ------------------------------------------------------------------
    # T1. Prefecture-wide Admissions Trends (FY2022-FY2026, FT & PT separated)
    # ------------------------------------------------------------------
    pref_adm_rows: list[dict[str, Any]] = []
    disc_adm_rows: list[dict[str, Any]] = []
    reg_adm_rows: list[dict[str, Any]] = []
    muni_board_cap: dict[tuple[int, str], int] = defaultdict(int)  # (fy, jis_code) -> FT+PT capacity

    # Track school-year admissions for T4
    school_adm_by_code: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for y in adm_doc["years"]:
        fy = y["fiscal_year"]
        era = y["japanese_era_year"]
        sid = y["source_id"]

        for course in ("full_time", "part_time"):
            recs = [r for r in y["records"] if r["course"] == course]
            cap = sum(obs_int(r["metrics"]["recruitment_capacity"]) for r in recs)
            gen_app = sum(obs_int(r["metrics"]["general_applicants"]) for r in recs)
            sec_cap = sum(obs_int(r["metrics"]["second_round_capacity"]) for r in recs)
            sec_app = sum(obs_int(r["metrics"]["second_round_applicants"]) for r in recs)
            pass_gen = sum(obs_int(r["metrics"]["passers_general"]) for r in recs)
            pass_sec = sum(obs_int(r["metrics"]["passers_second_round"]) for r in recs)
            pass_tot = sum(obs_int(r["metrics"]["passers_total"]) for r in recs)
            ent = sum(obs_int(r["metrics"]["actual_entrants"]) for r in recs)
            # affiliated JHS planned entrants & passers/entrants (included in official capacity/entrants)
            aff_planned = sum(
                obs_int((r.get("affiliated_or_linked_subrow") or {}).get("affiliated_jhs_planned_entrants"))
                for r in recs
                if (r.get("affiliated_or_linked_subrow") or {}).get("subrow_type") == "affiliated_jhs_internal_entrants"
            )
            aff_ent = sum(
                obs_int((r.get("affiliated_or_linked_subrow") or {}).get("affiliated_jhs_passers_or_entrants"))
                for r in recs
                if (r.get("affiliated_or_linked_subrow") or {}).get("subrow_type") == "affiliated_jhs_internal_entrants"
            )
            school_set = {r["school_code"] for r in recs}
            underfilled_depts = sum(
                1 for r in recs
                if obs_int(r["metrics"]["recruitment_capacity"]) > 0
                and obs_int(r["metrics"]["actual_entrants"]) < obs_int(r["metrics"]["recruitment_capacity"])
            )
            # External (non-affiliated) capacity for general applicant ratio transparency
            ext_cap = cap - aff_planned

            pref_adm_rows.append({
                "fiscal_year": fy,
                "japanese_era_year": era,
                "course": course,
                "course_ja": "全日制" if course == "full_time" else "定時制",
                "recruiting_schools": len(school_set),
                "department_records": len(recs),
                "recruitment_capacity": cap,
                "affiliated_jhs_planned_included": aff_planned,
                "external_recruitment_capacity": ext_cap,
                "general_applicants": gen_app,
                "second_round_capacity": sec_cap,
                "second_round_applicants": sec_app,
                "passers_general": pass_gen,
                "passers_second_round": pass_sec,
                "passers_total": pass_tot,
                "affiliated_jhs_entrants_included": aff_ent,
                "actual_entrants": ent,
                "general_applicant_to_ext_cap_ratio": safe_ratio(gen_app, ext_cap),
                "fulfillment_rate_pct": safe_pct(ent, cap),
                "passer_yield_rate_pct": safe_pct(ent, pass_tot),
                "shortfall_vs_capacity": ent - cap,
                "underfilled_department_records": underfilled_depts,
                "underfilled_department_share_pct": safe_pct(underfilled_depts, len(recs)),
                "source_id": sid,
            })

            # T2. By unified discipline
            by_disc: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for r in recs:
                by_disc[r["department_unified"]].append(r)
            for dcode, drecs in sorted(by_disc.items()):
                dcap = sum(obs_int(r["metrics"]["recruitment_capacity"]) for r in drecs)
                dapp = sum(obs_int(r["metrics"]["general_applicants"]) for r in drecs)
                dpass = sum(obs_int(r["metrics"]["passers_total"]) for r in drecs)
                dent = sum(obs_int(r["metrics"]["actual_entrants"]) for r in drecs)
                disc_adm_rows.append({
                    "fiscal_year": fy,
                    "japanese_era_year": era,
                    "course": course,
                    "course_ja": "全日制" if course == "full_time" else "定時制",
                    "department_unified": dcode,
                    "department_unified_ja": dept_ja.get(dcode, dcode),
                    "record_count": len(drecs),
                    "school_count": len({r["school_code"] for r in drecs}),
                    "recruitment_capacity": dcap,
                    "general_applicants": dapp,
                    "passers_total": dpass,
                    "actual_entrants": dent,
                    "capacity_share_pct": safe_pct(dcap, cap),
                    "entrants_share_pct": safe_pct(dent, ent),
                    "fulfillment_rate_pct": safe_pct(dent, dcap),
                    "source_id": sid,
                })

            # T3. By 3 official regional schemes
            for scheme_key, scheme_ja in REGION_SCHEMES:
                by_reg: dict[str, list[dict[str, Any]]] = defaultdict(list)
                for r in recs:
                    sc = school_by_code[r["school_code"]]
                    m = muni_by_jis[sc["municipality_jis_code"]]
                    by_reg[m[scheme_key]].append(r)
                for rname in REGION_ORDER_MAP[scheme_key]:
                    rrecs = by_reg.get(rname, [])
                    rcap = sum(obs_int(r["metrics"]["recruitment_capacity"]) for r in rrecs)
                    rapp = sum(obs_int(r["metrics"]["general_applicants"]) for r in rrecs)
                    rpass = sum(obs_int(r["metrics"]["passers_total"]) for r in rrecs)
                    rent = sum(obs_int(r["metrics"]["actual_entrants"]) for r in rrecs)
                    raff = sum(
                        obs_int((r.get("affiliated_or_linked_subrow") or {}).get("affiliated_jhs_planned_entrants"))
                        for r in rrecs
                        if (r.get("affiliated_or_linked_subrow") or {}).get("subrow_type") == "affiliated_jhs_internal_entrants"
                    )
                    reg_adm_rows.append({
                        "fiscal_year": fy,
                        "japanese_era_year": era,
                        "region_scheme": scheme_key,
                        "region_scheme_ja": scheme_ja,
                        "region_name": rname,
                        "course": course,
                        "course_ja": "全日制" if course == "full_time" else "定時制",
                        "recruiting_schools": len({r["school_code"] for r in rrecs}),
                        "department_records": len(rrecs),
                        "recruitment_capacity": rcap,
                        "external_recruitment_capacity": rcap - raff,
                        "general_applicants": rapp,
                        "passers_total": rpass,
                        "actual_entrants": rent,
                        "capacity_share_pct": safe_pct(rcap, cap),
                        "entrants_share_pct": safe_pct(rent, ent),
                        "fulfillment_rate_pct": safe_pct(rent, rcap),
                        "general_applicant_to_ext_cap_ratio": safe_ratio(rapp, rcap - raff),
                        "source_id": sid,
                    })

        # Accumulate municipality board capacity & per-school admissions
        for r in y["records"]:
            sc = school_by_code[r["school_code"]]
            muni_board_cap[(fy, sc["municipality_jis_code"])] += obs_int(r["metrics"]["recruitment_capacity"])
            sr = r.get("affiliated_or_linked_subrow") or {}
            school_adm_by_code[r["school_code"]].append({
                "fiscal_year": fy,
                "japanese_era_year": era,
                "course": r["course"],
                "department_raw": r["department_raw"],
                "department_unified": r["department_unified"],
                "department_unified_ja": dept_ja.get(r["department_unified"], r["department_unified"]),
                "recruitment_classes": obs_val(r["metrics"]["recruitment_classes"]),
                "recruitment_capacity": obs_val(r["metrics"]["recruitment_capacity"]),
                "general_applicants": obs_val(r["metrics"]["general_applicants"]),
                "second_round_capacity": obs_val(r["metrics"]["second_round_capacity"]),
                "second_round_applicants": obs_val(r["metrics"]["second_round_applicants"]),
                "passers_total": obs_val(r["metrics"]["passers_total"]),
                "actual_entrants": obs_val(r["metrics"]["actual_entrants"]),
                "fulfillment_rate_pct": safe_pct(
                    obs_val(r["metrics"]["actual_entrants"]),
                    obs_val(r["metrics"]["recruitment_capacity"]),
                ),
                "subrow_type": sr.get("subrow_type"),
                "affiliated_jhs_planned": obs_val(sr.get("affiliated_jhs_planned_entrants")) if isinstance(sr.get("affiliated_jhs_planned_entrants"), dict) else None,
                "affiliated_jhs_entrants": obs_val(sr.get("affiliated_jhs_passers_or_entrants")) if isinstance(sr.get("affiliated_jhs_passers_or_entrants"), dict) else None,
                "source_id": r["source_id"],
                "source_locator": r["source_locator"],
            })

    # Compute boundary difference specifically for Hitachiomiya & Daigo across schemes
    boundary_diff_summary = []
    for fy in sorted({y["fiscal_year"] for y in adm_doc["years"]}):
        for course in ("full_time", "part_time"):
            recs = [
                r for y in adm_doc["years"] if y["fiscal_year"] == fy
                for r in y["records"]
                if r["course"] == course
                and school_by_code[r["school_code"]]["municipality_jis_code"] in ("08225", "08364")
            ]
            boundary_diff_summary.append({
                "fiscal_year": fy,
                "course": course,
                "affected_municipalities": ["常陸大宮市 (08225)", "大子町 (08364)"],
                "pref_5region_and_board_area": "県北",
                "edu_office_jurisdiction": "水戸（教育事務所管内のみ水戸管内に所属）",
                "school_count": len({r["school_code"] for r in recs}),
                "recruitment_capacity": sum(obs_int(r["metrics"]["recruitment_capacity"]) for r in recs),
                "actual_entrants": sum(obs_int(r["metrics"]["actual_entrants"]) for r in recs),
            })

    t1_doc = {
        "data_layer": "derived_statistics",
        "schema_version": "0.2.0",
        "derived_from": ["data/master/school_admissions_r04_r08.yaml", "data/master/schools.yaml", "data/master/regions.yaml", "data/master/classifications.yaml"],
        "methodology_and_caveats": [
            "全日制と定時制は常に分離して集計しています。",
            "募集定員・志願者数・合格者数・実入学者数を区別し、一般志願倍率は附属中入学予定者枠を除いた外部募集定員（external_recruitment_capacity）を分母としています。",
            "令和5年度・令和7年度の定時制合格者数には原資料p6集計表とp12学校別一覧の間に1〜2名の公式差異が存在します（本集計は学校別レコード合算を採用し、差異は正本YAMLに保持しています）。",
        ],
        "prefecture_trends": pref_adm_rows,
        "discipline_trends": disc_adm_rows,
        "regional_trends": reg_adm_rows,
        "regional_boundary_diff_hitachiomiya_daigo": boundary_diff_summary,
    }
    write_json(DERIVED_JSON / "admissions_trends_r04_r08.json", t1_doc)
    write_csv(DERIVED_CSV / "derived_pref_admissions_r04_r08.csv", list(pref_adm_rows[0].keys()), pref_adm_rows)
    write_csv(DERIVED_CSV / "derived_discipline_admissions_r04_r08.csv", list(disc_adm_rows[0].keys()), disc_adm_rows)
    write_csv(DERIVED_CSV / "derived_regional_admissions_r04_r08.csv", list(reg_adm_rows[0].keys()), reg_adm_rows)
    csv_counts["derived_pref_admissions_r04_r08.csv"] = len(pref_adm_rows)
    csv_counts["derived_discipline_admissions_r04_r08.csv"] = len(disc_adm_rows)
    csv_counts["derived_regional_admissions_r04_r08.csv"] = len(reg_adm_rows)

    # ------------------------------------------------------------------
    # T4. School Profiles (102 MEXT codes: attributes + 5yr admissions + R8 enrollment)
    # ------------------------------------------------------------------
    # Group R8 enrollment cleanly without double-counting using record_scope
    enr_hs_by_code: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in enr_doc["high_school_records"]:
        enr_hs_by_code[r["school_code"]].append(r)
    enr_d2_by_code = {r["school_code"]: r for r in enr_doc["secondary_education_reference_records"]}

    school_profiles: list[dict[str, Any]] = []
    school_summary_csv_rows: list[dict[str, Any]] = []

    for s in schools_doc["schools"]:
        code = s["school_code"]
        m = muni_by_jis[s["municipality_jis_code"]]
        adm_recs = school_adm_by_code.get(code, [])
        enr_recs = enr_hs_by_code.get(code, [])
        d2_rec = enr_d2_by_code.get(code)

        # R8 enrollment summary per course (strictly respecting record_scope!)
        r8_summary: dict[str, Any] = {}
        if enr_recs:
            for ckey in ("full_time", "part_time", "correspondence", "advanced_course"):
                crecs = [r for r in enr_recs if r["course"] == ckey]
                if not crecs:
                    continue
                # Non-overlapping leaf rows for students/classes
                leaf_recs = [r for r in crecs if r["record_scope"] in ("department_only", "department_and_single_school_total")]
                # School-course totals for teachers/staff (if present, else leaf)
                tot_recs = [r for r in crecs if r["record_scope"] == "multi_dept_school_total"]
                staff_src = tot_recs if tot_recs else leaf_recs
                students_sum = sum(obs_int(r["students"]) for r in leaf_recs)
                classes_sum = sum(obs_int(r["classes"]) for r in leaf_recs)
                teachers_sum = sum(obs_int(r["teachers"]) for r in staff_src)
                staff_sum = sum(obs_int(r["staff"]) for r in staff_src)
                r8_summary[ckey] = {
                    "students": students_sum,
                    "classes": classes_sum,
                    "teachers": teachers_sum,
                    "staff": staff_sum,
                    "departments": [
                        {
                            "department_raw": r["department_raw"],
                            "department_unified": r["department_unified"],
                            "department_unified_ja": dept_ja.get(r["department_unified"], r["department_unified"]),
                            "classes": obs_val(r["classes"]),
                            "students": obs_val(r["students"]),
                            "record_scope": r["record_scope"],
                        }
                        for r in leaf_recs
                    ],
                }
        elif d2_rec:
            r8_summary["secondary_education"] = {
                "lower_classes": obs_val(d2_rec["lower_classes"]),
                "lower_students": obs_val(d2_rec["lower_students"]),
                "upper_classes": obs_val(d2_rec["upper_classes"]),
                "upper_students": obs_val(d2_rec["upper_students"]),
                "total_students": obs_int(d2_rec["lower_students"]) + obs_int(d2_rec["upper_students"]),
                "teachers": obs_val(d2_rec["teachers"]),
                "staff": obs_val(d2_rec["staff"]),
            }

        # Aggregate school-level yearly admissions totals per course
        yearly_adm: list[dict[str, Any]] = []
        by_yc: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
        for r in adm_recs:
            by_yc[(r["fiscal_year"], r["course"])].append(r)
        for (fy, course), yrecs in sorted(by_yc.items()):
            ycap = sum(r["recruitment_capacity"] or 0 for r in yrecs)
            yapp = sum(r["general_applicants"] or 0 for r in yrecs)
            ypass = sum(r["passers_total"] or 0 for r in yrecs)
            yent = sum(r["actual_entrants"] or 0 for r in yrecs)
            yearly_adm.append({
                "fiscal_year": fy,
                "course": course,
                "recruitment_capacity": ycap,
                "general_applicants": yapp,
                "passers_total": ypass,
                "actual_entrants": yent,
                "fulfillment_rate_pct": safe_pct(yent, ycap),
                "departments": yrecs,
            })

        # Latest FY2026 FT/PT numbers for flat CSV summary
        fy26_ft = next((x for x in yearly_adm if x["fiscal_year"] == 2026 and x["course"] == "full_time"), None)
        fy26_pt = next((x for x in yearly_adm if x["fiscal_year"] == 2026 and x["course"] == "part_time"), None)

        profile = {
            "school_code": code,
            "school_type_code": s["school_type_code"],
            "school_type_ja": s["school_type_ja"],
            "official_name": s["official_name"],
            "short_name_canonical": s["short_name_canonical"],
            "status_fy2026": s["status_fy2026"],
            "municipality_jis_code": s["municipality_jis_code"],
            "municipality_name": s["municipality_name"],
            "regions": {
                "pref_5region": m["pref_5region"],
                "board_search_area": m["board_search_area"],
                "edu_office_jurisdiction": m["edu_office_jurisdiction"],
            },
            "address": s.get("address"),
            "courses_fy2026": s.get("courses_in_fy2026_school_list") or [],
            "mext_code_presence_years": s.get("mext_code_presence_years") or [],
            "mext_attr_set_date": s.get("mext_attr_set_date"),
            "mext_attr_abolish_date": s.get("mext_attr_abolish_date"),
            "reorganization_history": s.get("reorganization_history"),
            "r8_enrollment_may1": r8_summary if r8_summary else None,
            "admissions_r04_r08_by_year_course": yearly_adm,
            "source_ids": s.get("source_ids") or [],
        }
        school_profiles.append(profile)

        school_summary_csv_rows.append({
            "school_code": code,
            "school_type_code": s["school_type_code"],
            "official_name": s["official_name"],
            "short_name_canonical": s["short_name_canonical"],
            "status_fy2026": s["status_fy2026"],
            "municipality_jis_code": s["municipality_jis_code"],
            "municipality_name": s["municipality_name"],
            "pref_5region": m["pref_5region"],
            "board_search_area": m["board_search_area"],
            "edu_office_jurisdiction": m["edu_office_jurisdiction"],
            "has_reorganization_history": bool(s.get("reorganization_history")),
            "r8_ft_students": (r8_summary.get("full_time") or {}).get("students"),
            "r8_pt_students": (r8_summary.get("part_time") or {}).get("students"),
            "r8_corr_students": (r8_summary.get("correspondence") or {}).get("students"),
            "r8_d2_upper_students": (r8_summary.get("secondary_education") or {}).get("upper_students"),
            "fy2026_ft_capacity": fy26_ft["recruitment_capacity"] if fy26_ft else None,
            "fy2026_ft_entrants": fy26_ft["actual_entrants"] if fy26_ft else None,
            "fy2026_ft_fulfillment_pct": fy26_ft["fulfillment_rate_pct"] if fy26_ft else None,
            "fy2026_pt_capacity": fy26_pt["recruitment_capacity"] if fy26_pt else None,
            "fy2026_pt_entrants": fy26_pt["actual_entrants"] if fy26_pt else None,
            "fy2026_pt_fulfillment_pct": fy26_pt["fulfillment_rate_pct"] if fy26_pt else None,
        })

    t4_doc = {
        "data_layer": "derived_statistics",
        "schema_version": "0.2.0",
        "derived_from": ["data/master/schools.yaml", "data/master/school_admissions_r04_r08.yaml", "data/master/school_enrollment_r08.yaml", "data/master/regions.yaml"],
        "methodology_and_caveats": [
            "文部科学省13桁学校コード（102件：現役高校92・中等教育学校3・廃止7）を基準に、5か年入学者選抜と令和8年5月1日在籍状況を統合しています。",
            "令和8年5月1日在籍者数は record_scope（department_leaf / course_only_leaf / school_course_total）を厳密に区別し、学校計と学科別内訳の二重計上を排除しています。",
            "学校間の序列・ランキング指標は意図的に算出していません。",
        ],
        "total_schools": len(school_profiles),
        "schools": school_profiles,
    }
    write_json(DERIVED_JSON / "school_profiles_r04_r08.json", t4_doc)
    write_csv(DERIVED_CSV / "derived_school_summary_r04_r08.csv", list(school_summary_csv_rows[0].keys()), school_summary_csv_rows)
    csv_counts["derived_school_summary_r04_r08.csv"] = len(school_summary_csv_rows)

    # ------------------------------------------------------------------
    # T5. School Basic Survey Enrollment & Admissions Trends (FY2022-FY2025)
    #     + Objective private-HS presence detection per municipality
    # ------------------------------------------------------------------
    # Index Tables 28, 29, 30 by (fy, entity_level, entity_id)
    t28_idx = {(r["fiscal_year"], r["entity_level"], r["entity_id"]): r for r in pbs_doc["admissions_table28_r04_r07"]}
    t29_idx = {(r["fiscal_year"], r["entity_level"], r["entity_id"]): r for r in pbs_doc["grade_enrollment_full_time_table29_r04_r07"]}
    t30_idx = {(r["fiscal_year"], r["entity_level"], r["entity_id"]): r for r in pbs_doc["grade_enrollment_part_time_table30_r04_r07"]}

    # Detect municipalities where Table 28 (public+private) capacity > Board public (FT+PT) capacity
    muni_has_private: dict[str, dict[str, Any]] = {}
    for m in regions["municipalities"]:
        jis = m["jis_code"]
        diffs = {}
        for fy in (2022, 2023, 2024, 2025):
            t28_r = t28_idx.get((fy, "municipality", jis))
            t28_cap = obs_int(t28_r["enrollment_capacity"]) if t28_r else 0
            pub_cap = muni_board_cap.get((fy, jis), 0)
            diffs[fy] = t28_cap - pub_cap
        max_diff = max(diffs.values())
        muni_has_private[jis] = {
            "private_capacity_detected": max_diff > 0,
            "table28_minus_public_board_capacity_by_fy": diffs,
        }

    # Pref & setter-level enrollment summary (FY2022-FY2025)
    pref_enr_rows: list[dict[str, Any]] = []
    for fy in (2022, 2023, 2024, 2025):
        for level, eid, label in [
            ("prefecture_total", "08", "茨城県計（公私計・国立除く）"),
            ("setter_public", "08-public", "公立（実態：県立全校）"),
            ("setter_private", "08-private", "私立"),
        ]:
            r28 = t28_idx[(fy, level, eid)]
            r29 = t29_idx[(fy, level, eid)]
            r30 = t30_idx[(fy, level, eid)]
            t28_cap = obs_int(r28["enrollment_capacity"])
            t28_ent = obs_int(r28["entrants_male"]) + obs_int(r28["entrants_female"])
            t28_other_pref = obs_int(r28["entrants_from_other_pref_male"]) + obs_int(r28["entrants_from_other_pref_female"])
            t28_past_grad = obs_int(r28["entrants_past_grad_male"]) + obs_int(r28["entrants_past_grad_female"])
            ft_g1 = obs_int(r29["grade1_male"]) + obs_int(r29["grade1_female"])
            ft_g2 = obs_int(r29["grade2_male"]) + obs_int(r29["grade2_female"])
            ft_g3 = obs_int(r29["grade3_male"]) + obs_int(r29["grade3_female"])
            ft_adv = obs_int(r29["advanced_course_male"]) + obs_int(r29["advanced_course_female"])
            ft_tot = obs_int(r29["total_all"])
            pt_g1 = obs_int(r30["grade1_male"]) + obs_int(r30["grade1_female"])
            pt_g2 = obs_int(r30["grade2_male"]) + obs_int(r30["grade2_female"])
            pt_g3 = obs_int(r30["grade3_male"]) + obs_int(r30["grade3_female"])
            pt_g4 = obs_int(r30["grade4_male"]) + obs_int(r30["grade4_female"])
            pt_tot = obs_int(r30["total_all"])
            pref_enr_rows.append({
                "fiscal_year": fy,
                "reference_date": f"{fy}-05-01",
                "entity_level": level,
                "entity_id": eid,
                "entity_name": label,
                "table28_capacity_ft_pt": t28_cap,
                "table28_entrants_ft_pt": t28_ent,
                "table28_other_pref_entrants": t28_other_pref,
                "table28_other_pref_share_pct": safe_pct(t28_other_pref, t28_ent),
                "table28_past_grad_entrants": t28_past_grad,
                "table28_past_grad_share_pct": safe_pct(t28_past_grad, t28_ent),
                "ft_total": ft_tot,
                "ft_g1": ft_g1,
                "ft_g2": ft_g2,
                "ft_g3": ft_g3,
                "ft_advanced": ft_adv,
                "pt_total": pt_tot,
                "pt_g1": pt_g1,
                "pt_g2": pt_g2,
                "pt_g3": pt_g3,
                "pt_g4": pt_g4,
                "ft_plus_pt_total": ft_tot + pt_tot,
                "source_id": r29["source_id"],
            })

    # Municipality-level enrollment & admissions table (44 munis x 4 years = 176 rows)
    reorg_muni_warnings = build_municipal_reorg_warnings(schools_doc, muni_by_jis)
    muni_enr_rows: list[dict[str, Any]] = []
    for fy in (2022, 2023, 2024, 2025):
        for m in regions["municipalities"]:
            jis = m["jis_code"]
            r28 = t28_idx[(fy, "municipality", jis)]
            r29 = t29_idx[(fy, "municipality", jis)]
            r30 = t30_idx[(fy, "municipality", jis)]
            t28_cap = obs_int(r28["enrollment_capacity"])
            t28_ent = obs_int(r28["entrants_male"]) + obs_int(r28["entrants_female"])
            pub_cap = muni_board_cap.get((fy, jis), 0)
            ft_g1 = obs_int(r29["grade1_male"]) + obs_int(r29["grade1_female"])
            ft_g2 = obs_int(r29["grade2_male"]) + obs_int(r29["grade2_female"])
            ft_g3 = obs_int(r29["grade3_male"]) + obs_int(r29["grade3_female"])
            ft_tot = obs_int(r29["total_all"])
            pt_tot = obs_int(r30["total_all"])
            reorg = reorg_muni_warnings.get(jis)
            muni_enr_rows.append({
                "fiscal_year": fy,
                "reference_date": f"{fy}-05-01",
                "jis_code": jis,
                "municipality_name": m["name"],
                "pref_5region": m["pref_5region"],
                "board_search_area": m["board_search_area"],
                "edu_office_jurisdiction": m["edu_office_jurisdiction"],
                "setter_scope": "public_and_private_combined_excl_national",
                "private_hs_presence_detected": muni_has_private[jis]["private_capacity_detected"],
                "board_public_capacity_ft_pt": pub_cap,
                "table28_combined_capacity_ft_pt": t28_cap,
                "implied_private_capacity_diff": t28_cap - pub_cap,
                "table28_combined_entrants_ft_pt": t28_ent,
                "ft_total": ft_tot,
                "ft_g1": ft_g1,
                "ft_g2": ft_g2,
                "ft_g3": ft_g3,
                "pt_total": pt_tot,
                "reorganization_warning_flag": reorg["flag"] if reorg else None,
                "source_id": r29["source_id"],
            })

    t5_doc = {
        "data_layer": "derived_statistics",
        "schema_version": "0.2.0",
        "derived_from": ["data/master/pref_school_basic_survey_r04_r08.yaml", "data/master/school_admissions_r04_r08.yaml", "data/master/regions.yaml"],
        "methodology_and_caveats": [
            "学校基本調査の市町村別データ（第28〜30表）は公立・私立合算（国立除く）であり、県立高校単独ではありません。",
            "private_hs_presence_detected は、学校基本調査第28表（公私合算）の入学定員と県教委入試報告書（県立全日制＋定時制）の募集定員の算術差が正となる市町村を一次資料のみから客観判定したものです。",
            "令和8年度（2026年5月1日）の茨城県計（全日制・定時制 公私合算）は確報HTMLで65,941人（116校）と公表済みですが、設置者別・市町村別・学年別の県詳細報告書は令和9年2月目途の公表予定のため、令和4〜7年度の4か年表とは分離して扱います。",
        ],
        "r8_confirmed_pref_summary_reference": {
            "fiscal_year": 2026,
            "reference_date": "2026-05-01",
            "scope": "茨城県計（公私計・国立除く・全日制＋定時制）",
            "schools_ft_pt": 116,
            "students_ft_pt": 65941,
            "teachers_regular": 5426,
            "staff_regular": 964,
            "secondary_ed_schools": 6,
            "secondary_ed_students": 3626,
            "source_id": "SRC-IBK-STAT-KIHON-R08-CONFIRMED",
        },
        "prefecture_and_setter_enrollment_r04_r07": pref_enr_rows,
        "municipal_enrollment_r04_r07": muni_enr_rows,
    }
    write_json(DERIVED_JSON / "enrollment_trends_r04_r07.json", t5_doc)
    write_csv(DERIVED_CSV / "derived_pref_enrollment_r04_r07.csv", list(pref_enr_rows[0].keys()), pref_enr_rows)
    write_csv(DERIVED_CSV / "derived_municipal_enrollment_r04_r07.csv", list(muni_enr_rows[0].keys()), muni_enr_rows)
    csv_counts["derived_pref_enrollment_r04_r07.csv"] = len(pref_enr_rows)
    csv_counts["derived_municipal_enrollment_r04_r07.csv"] = len(muni_enr_rows)

    # ------------------------------------------------------------------
    # T6. Pseudo-Cohorts (May 1 grid, strict non-conflation & caveats)
    # ------------------------------------------------------------------
    UNOBSERVED_FACTORS = [
        "転入・転出（県内外・他校・他課程への移動）",
        "原級留置（留年）・休学・復学",
        "単位制高校における便宜的学年区分",
        "中途退学（個人追跡データではないため純減と中退者数は一致しない）",
        "学校統廃合・課程再編・募集停止・学校種移行（D1→D2）",
    ]

    def get_ft_grade(fy: int, level: str, eid: str, g: int) -> int | None:
        r = t29_idx.get((fy, level, eid))
        if not r:
            return None
        return obs_int(r[f"grade{g}_male"]) + obs_int(r[f"grade{g}_female"])

    def get_pt_grade(fy: int, level: str, eid: str, g: int) -> int | None:
        r = t30_idx.get((fy, level, eid))
        if not r:
            return None
        return obs_int(r[f"grade{g}_male"]) + obs_int(r[f"grade{g}_female"])

    pref_ft_cohorts: list[dict[str, Any]] = []
    for level, eid, label in [
        ("setter_public", "08-public", "茨城県・公立（実態：県立全校）・全日制本科"),
        ("setter_private", "08-private", "茨城県・私立・全日制本科（参考）"),
        ("prefecture_total", "08", "茨城県計（公私計・国立除く）・全日制本科"),
    ]:
        for cohort_fy in (2022, 2023, 2024):
            g1 = get_ft_grade(cohort_fy, level, eid, 1)
            g2 = get_ft_grade(cohort_fy + 1, level, eid, 2)
            g3 = get_ft_grade(cohort_fy + 2, level, eid, 3)  # None for 2024
            nc_12 = (g2 - g1) if (g1 is not None and g2 is not None) else None
            nc_23 = (g3 - g2) if (g2 is not None and g3 is not None) else None
            nc_13 = (g3 - g1) if (g1 is not None and g3 is not None) else None
            pref_ft_cohorts.append({
                "entry_cohort_fy": cohort_fy,
                "course": "full_time",
                "entity_level": level,
                "entity_id": eid,
                "scope_label": label,
                "reference_date_rule": "毎年5月1日現在（学校基本調査 第29表）",
                "g1_may1": g1,
                "g2_may1": g2,
                "g3_may1": g3,
                "net_change_g1_to_g2": nc_12,
                "net_change_rate_g1_to_g2_pct": safe_pct(nc_12, g1),
                "level_g2_vs_g1_pct": safe_pct(g2, g1),
                "net_change_g2_to_g3": nc_23,
                "net_change_rate_g2_to_g3_pct": safe_pct(nc_23, g2),
                "net_change_g1_to_g3": nc_13,
                "net_change_rate_g1_to_g3_pct": safe_pct(nc_13, g1),
                "level_g3_vs_g1_pct": safe_pct(g3, g1),
                "completeness": "3_grades_complete" if g3 is not None else "2_grades_only_awaiting_fy2026_detail_report_feb2027",
                "comparability_status": "comparable_with_standard_pseudo_cohort_caveats" if g3 is not None else "partial_g1_to_g2_only",
                "non_conflation_warning": "学年次間の純増減は中途退学者数ではありません。転入・転出・休学・復学・原級留置・再編等の未観測要因を含みます。",
            })

    # Part-time public cohort (2022 4-grade grid, 2023 3-grade partial)
    pref_pt_cohorts: list[dict[str, Any]] = []
    for cohort_fy in (2022, 2023):
        g1 = get_pt_grade(cohort_fy, "setter_public", "08-public", 1)
        g2 = get_pt_grade(cohort_fy + 1, "setter_public", "08-public", 2)
        g3 = get_pt_grade(cohort_fy + 2, "setter_public", "08-public", 3)
        g4 = get_pt_grade(cohort_fy + 3, "setter_public", "08-public", 4)
        nc_12 = (g2 - g1) if (g1 is not None and g2 is not None) else None
        nc_23 = (g3 - g2) if (g2 is not None and g3 is not None) else None
        pref_pt_cohorts.append({
            "entry_cohort_fy": cohort_fy,
            "course": "part_time",
            "entity_level": "setter_public",
            "entity_id": "08-public",
            "scope_label": "茨城県・公立（実態：県立全校）・定時制本科",
            "reference_date_rule": "毎年5月1日現在（学校基本調査 第30表）",
            "g1_may1": g1,
            "g2_may1": g2,
            "g3_may1": g3,
            "g4_may1": g4,
            "net_change_g1_to_g2": nc_12,
            "net_change_rate_g1_to_g2_pct": safe_pct(nc_12, g1),
            "level_g2_vs_g1_pct": safe_pct(g2, g1),
            "net_change_g2_to_g3": nc_23,
            "net_change_rate_g2_to_g3_pct": safe_pct(nc_23, g2),
            "level_g3_vs_g1_pct": safe_pct(g3, g1),
            # STRICTLY WITHHELD per Spec v0.2 & pseudo_cohort_readiness.yaml
            "net_change_g3_to_g4": None,
            "level_g4_vs_g1_pct": None,
            "g3_to_g4_status": "withheld_structural_incomparability",
            "warning": "定時制は3年修業（単位制・三部制等）と4年修業が混在するため、3学年→4学年の減少には3年卒業者が含まれます。3学年→4学年の単純純減率・残留率は算出を見合わせています。",
        })

    # Regional (3 schemes) & Municipal FT pseudo-cohorts (2022 & 2023 complete 3-grade cohorts, Public+Private combined!)
    regional_ft_cohorts: list[dict[str, Any]] = []
    for scheme_key, scheme_ja in REGION_SCHEMES:
        for rname in REGION_ORDER_MAP[scheme_key]:
            munis_in_reg = [m["jis_code"] for m in regions["municipalities"] if m[scheme_key] == rname]
            priv_munis = [muni_by_jis[j]["name"] for j in munis_in_reg if muni_has_private[j]["private_capacity_detected"]]
            reorg_munis = [muni_by_jis[j]["name"] for j in munis_in_reg if j in reorg_muni_warnings]
            for cohort_fy in (2022, 2023):
                g1 = sum(get_ft_grade(cohort_fy, "municipality", j, 1) or 0 for j in munis_in_reg)
                g2 = sum(get_ft_grade(cohort_fy + 1, "municipality", j, 2) or 0 for j in munis_in_reg)
                g3 = sum(get_ft_grade(cohort_fy + 2, "municipality", j, 3) or 0 for j in munis_in_reg)
                nc_12 = g2 - g1
                nc_23 = g3 - g2
                nc_13 = g3 - g1
                regional_ft_cohorts.append({
                    "entry_cohort_fy": cohort_fy,
                    "region_scheme": scheme_key,
                    "region_scheme_ja": scheme_ja,
                    "region_name": rname,
                    "setter_scope": "public_and_private_combined_excl_national",
                    "g1_may1": g1,
                    "g2_may1": g2,
                    "g3_may1": g3,
                    "net_change_g1_to_g2": nc_12,
                    "net_change_g2_to_g3": nc_23,
                    "net_change_g1_to_g3": nc_13,
                    "net_change_rate_g1_to_g3_pct": safe_pct(nc_13, g1),
                    "level_g3_vs_g1_pct": safe_pct(g3, g1),
                    "includes_private_hs_municipalities": priv_munis,
                    "includes_reorg_municipalities": reorg_munis,
                    "comparability_warning": "市町村別合算のため公私合算値です。地域間移動・私立校の存在・学校再編の影響を含みます。",
                })

    municipal_ft_cohorts: list[dict[str, Any]] = []
    for m in regions["municipalities"]:
        jis = m["jis_code"]
        reorg = reorg_muni_warnings.get(jis)
        has_priv = muni_has_private[jis]["private_capacity_detected"]
        for cohort_fy in (2022, 2023):
            g1 = get_ft_grade(cohort_fy, "municipality", jis, 1) or 0
            g2 = get_ft_grade(cohort_fy + 1, "municipality", jis, 2) or 0
            g3 = get_ft_grade(cohort_fy + 2, "municipality", jis, 3) or 0
            if g1 == 0 and g2 == 0 and g3 == 0:
                status = "no_full_time_hs_in_municipality"
                nc_13 = None
                nc_rate = None
                lvl_31 = None
            elif reorg and reorg["severity"] == "high":
                # Keep observed values transparent, explicitly warn & flag high-severity transition
                status = "caution_school_type_transition_d1_to_d2"
                nc_13 = g3 - g1
                nc_rate = safe_pct(nc_13, g1)
                lvl_31 = safe_pct(g3, g1)
            elif g1 < 50:
                status = "caution_small_base_n_under_50"
                nc_13 = g3 - g1
                nc_rate = safe_pct(nc_13, g1)
                lvl_31 = safe_pct(g3, g1)
            elif has_priv:
                status = "caution_public_and_private_combined"
                nc_13 = g3 - g1
                nc_rate = safe_pct(nc_13, g1)
                lvl_31 = safe_pct(g3, g1)
            else:
                status = "comparable_with_standard_pseudo_cohort_caveats"
                nc_13 = g3 - g1
                nc_rate = safe_pct(nc_13, g1)
                lvl_31 = safe_pct(g3, g1)

            municipal_ft_cohorts.append({
                "entry_cohort_fy": cohort_fy,
                "jis_code": jis,
                "municipality_name": m["name"],
                "pref_5region": m["pref_5region"],
                "board_search_area": m["board_search_area"],
                "edu_office_jurisdiction": m["edu_office_jurisdiction"],
                "setter_scope": "public_and_private_combined_excl_national",
                "private_hs_presence_detected": has_priv,
                "g1_may1": g1,
                "g2_may1": g2,
                "g3_may1": g3,
                "net_change_g1_to_g3": nc_13,
                "net_change_rate_g1_to_g3_pct": nc_rate,
                "level_g3_vs_g1_pct": lvl_31,
                "comparability_status": status,
                "reorganization_note": reorg["note"] if reorg else None,
            })

    # Reference date alignment check: April Board actual entrants vs May 1 Table 29/30 G1
    apr_vs_may1_check: list[dict[str, Any]] = []
    for fy in (2022, 2023, 2024, 2025):
        ft_board = next(x for x in pref_adm_rows if x["fiscal_year"] == fy and x["course"] == "full_time")
        pt_board = next(x for x in pref_adm_rows if x["fiscal_year"] == fy and x["course"] == "part_time")
        ft_g1 = get_ft_grade(fy, "setter_public", "08-public", 1)
        pt_g1 = get_pt_grade(fy, "setter_public", "08-public", 1)
        t28_pub = t28_idx[(fy, "setter_public", "08-public")]
        t28_ent = obs_int(t28_pub["entrants_male"]) + obs_int(t28_pub["entrants_female"])
        apr_vs_may1_check.append({
            "fiscal_year": fy,
            "board_ft_actual_entrants_apr": ft_board["actual_entrants"],
            "table29_public_ft_g1_may1": ft_g1,
            "ft_may1_minus_apr_diff": (ft_g1 - ft_board["actual_entrants"]) if ft_g1 is not None else None,
            "board_pt_actual_entrants_apr": pt_board["actual_entrants"],
            "table30_public_pt_g1_may1": pt_g1,
            "pt_may1_minus_apr_diff": (pt_g1 - pt_board["actual_entrants"]) if pt_g1 is not None else None,
            "board_ft_pt_entrants_apr": ft_board["actual_entrants"] + pt_board["actual_entrants"],
            "table28_public_entrants_may1": t28_ent,
            "table28_minus_board_entrants_diff": t28_ent - (ft_board["actual_entrants"] + pt_board["actual_entrants"]),
            "note": "4月入学実績（県教委入試報告書）と5月1日第1学年在籍者（学校基本調査）には、4月中の異動・原級留置（1年留年者）・転入等の定義差・基準日差が含まれるため、同一系列としての無警告接続は行いません。",
        })

    t6_doc = {
        "data_layer": "derived_statistics",
        "schema_version": "0.2.0",
        "derived_from": ["data/master/pref_school_basic_survey_r04_r08.yaml", "data/master/pseudo_cohort_readiness.yaml", "data/master/school_admissions_r04_r08.yaml", "data/master/regions.yaml"],
        "definition": pc_doc["definition"],
        "unobserved_factors": UNOBSERVED_FACTORS,
        "incomparable_or_blocked_cases": pc_doc["incomparable_or_blocked_cases"],
        "prefecture_full_time_cohorts": pref_ft_cohorts,
        "prefecture_part_time_cohorts": pref_pt_cohorts,
        "regional_full_time_cohorts_public_private_combined": regional_ft_cohorts,
        "municipal_full_time_cohorts_public_private_combined": municipal_ft_cohorts,
        "april_entrants_vs_may1_g1_alignment_check": apr_vs_may1_check,
    }
    write_json(DERIVED_JSON / "pseudo_cohorts_r04_r07.json", t6_doc)
    write_csv(DERIVED_CSV / "derived_pseudo_cohorts_pref_ft.csv", list(pref_ft_cohorts[0].keys()), pref_ft_cohorts)
    write_csv(DERIVED_CSV / "derived_pseudo_cohorts_pref_pt.csv", list(pref_pt_cohorts[0].keys()), pref_pt_cohorts)
    write_csv(DERIVED_CSV / "derived_pseudo_cohorts_municipal_ft.csv", list(municipal_ft_cohorts[0].keys()), municipal_ft_cohorts)
    csv_counts["derived_pseudo_cohorts_pref_ft.csv"] = len(pref_ft_cohorts)
    csv_counts["derived_pseudo_cohorts_pref_pt.csv"] = len(pref_pt_cohorts)
    csv_counts["derived_pseudo_cohorts_municipal_ft.csv"] = len(municipal_ft_cohorts)

    # ------------------------------------------------------------------
    # T7. Graduate Destinations Trends (R4-R7 setter/muni/region + R8 pref total strictly separated)
    # ------------------------------------------------------------------
    def summarize_grad_r4_r7(r: dict[str, Any]) -> dict[str, Any]:
        tot = obs_int(r["graduates_total"])
        ex = r["exclusive_destinations"]
        rp = r["reposted_non_additive"]
        rt = r["official_reported_rates_pct"]

        A = obs_int(ex["A_university_etc_male"]) + obs_int(ex["A_university_etc_female"])
        B = obs_int(ex["B_vocational_spec_male"]) + obs_int(ex["B_vocational_spec_female"])
        C = obs_int(ex["C_vocational_gen_male"]) + obs_int(ex["C_vocational_gen_female"])
        D = obs_int(ex["D_public_training_male"]) + obs_int(ex["D_public_training_female"])
        E1 = obs_int(ex["E1_self_employed_male"]) + obs_int(ex["E1_self_employed_female"])
        E2 = obs_int(ex["E2_permanent_male"]) + obs_int(ex["E2_permanent_female"])
        E3 = obs_int(ex["E3_fixed_term_male"]) + obs_int(ex["E3_fixed_term_female"])
        E4 = obs_int(ex["E4_temporary_male"]) + obs_int(ex["E4_temporary_female"])
        E_tot = E1 + E2 + E3 + E4
        F = obs_int(ex["F_other_male"]) + obs_int(ex["F_other_female"])
        G = obs_int(ex["G_unknown_deceased_male"]) + obs_int(ex["G_unknown_deceased_female"])

        R1 = obs_int(rp["R1_employed_among_ABCD_male"]) + obs_int(rp["R1_employed_among_ABCD_female"])
        R2 = obs_int(rp["R2_fixed_term_1yr_fulltime_male"]) + obs_int(rp["R2_fixed_term_1yr_fulltime_female"])
        # Official numerator for "卒業者に占める就職者の割合": E1 + E2 + R1 + R2
        emp_official_num = E1 + E2 + R1 + R2
        excl_sum = A + B + C + D + E_tot + F + G

        return {
            "fiscal_year": r["fiscal_year"],
            "graduation_cohort": r["graduation_cohort"],
            "reference_date": r["reference_date"],
            "course_scope": r["course_scope"],
            "entity_level": r["entity_level"],
            "entity_id": r["entity_id"],
            "entity_name": r["entity_name"],
            "graduates_total": tot,
            "exclusive_sum_check": excl_sum,
            "A_university_etc": A,
            "B_vocational_spec": B,
            "C_vocational_gen": C,
            "D_public_training": D,
            "E_employed_total": E_tot,
            "E1_self_employed": E1,
            "E2_permanent": E2,
            "E3_fixed_term": E3,
            "E4_temporary": E4,
            "F_other": F,
            "G_unknown_deceased": G,
            "share_A_pct": safe_pct(A, tot),
            "share_B_pct": safe_pct(B, tot),
            "share_C_pct": safe_pct(C, tot),
            "share_D_pct": safe_pct(D, tot),
            "share_E_pct": safe_pct(E_tot, tot),
            "share_F_pct": safe_pct(F, tot),
            "share_G_pct": safe_pct(G, tot),
            "reposted_non_additive_R1_employed_among_ABCD": R1,
            "reposted_non_additive_R2_fixed_term_1yr_fulltime": R2,
            "recalculated_employment_ratio_pct": safe_pct(emp_official_num, tot, 1),
            "official_univ_advancement_rate_pct": obs_val(rt["university_etc_advancement_rate"]),
            "official_voc_spec_advancement_rate_pct": obs_val(rt["vocational_spec_advancement_rate"]),
            "official_employment_ratio_pct": obs_val(rt["employment_ratio_of_graduates"]),
            "source_id": r["source_id"],
        }

    grad_pref_setter_rows: list[dict[str, Any]] = []
    grad_muni_rows: list[dict[str, Any]] = []

    for r in pbs_doc["graduate_destinations_r04_r07"]:
        srow = summarize_grad_r4_r7(r)
        if r["entity_level"] in ("prefecture_total", "setter_public", "setter_private"):
            grad_pref_setter_rows.append(srow)
        elif r["entity_level"] == "municipality":
            m = muni_by_jis[r["entity_id"]]
            srow["pref_5region"] = m["pref_5region"]
            srow["board_search_area"] = m["board_search_area"]
            srow["edu_office_jurisdiction"] = m["edu_office_jurisdiction"]
            srow["private_hs_presence_detected"] = muni_has_private[r["entity_id"]]["private_capacity_detected"]
            grad_muni_rows.append(srow)

    # R8 confirmed prefecture total (Public+Private combined only)
    r8g = pbs_doc["graduate_destinations_r08_confirmed_pref_total"]
    r8ex = r8g["exclusive_destinations_combined_sex"]
    r8rp = r8g["reposted_non_additive_combined_sex"]
    r8rt = r8g["official_reported_rates_pct"]
    r8_tot = obs_int(r8g["graduates_total"])
    r8_A = obs_int(r8ex["A_university_etc"])
    r8_B = obs_int(r8ex["B_vocational_spec"])
    r8_C = obs_int(r8ex["C_vocational_gen"])
    r8_D = obs_int(r8ex["D_public_training"])
    r8_E1 = obs_int(r8ex["E1_self_employed"])
    r8_E2 = obs_int(r8ex["E2_permanent"])
    r8_E3 = obs_int(r8ex["E3_fixed_term"])
    r8_E4 = obs_int(r8ex["E4_temporary"])
    r8_E = r8_E1 + r8_E2 + r8_E3 + r8_E4
    r8_F = obs_int(r8ex["F_other"])
    r8_G = obs_int(r8ex["G_unknown_deceased"])
    r8_R1 = obs_int(r8rp["R1_employed_among_ABCD"])
    r8_R2 = obs_int(r8rp["R2_fixed_term_1yr_fulltime"])
    r8_emp_num = r8_E1 + r8_E2 + r8_R1 + r8_R2

    grad_r8_pref_row = {
        "fiscal_year": r8g["fiscal_year"],
        "graduation_cohort": r8g["graduation_cohort"],
        "reference_date": r8g["reference_date"],
        "course_scope": r8g["course_scope"],
        "entity_level": "prefecture_total",
        "entity_id": "08",
        "entity_name": r8g["entity_name"],
        "graduates_total": r8_tot,
        "exclusive_sum_check": r8_A + r8_B + r8_C + r8_D + r8_E + r8_F + r8_G,
        "A_university_etc": r8_A,
        "B_vocational_spec": r8_B,
        "C_vocational_gen": r8_C,
        "D_public_training": r8_D,
        "E_employed_total": r8_E,
        "E1_self_employed": r8_E1,
        "E2_permanent": r8_E2,
        "E3_fixed_term": r8_E3,
        "E4_temporary": r8_E4,
        "F_other": r8_F,
        "G_unknown_deceased": r8_G,
        "share_A_pct": safe_pct(r8_A, r8_tot),
        "share_B_pct": safe_pct(r8_B, r8_tot),
        "share_C_pct": safe_pct(r8_C, r8_tot),
        "share_D_pct": safe_pct(r8_D, r8_tot),
        "share_E_pct": safe_pct(r8_E, r8_tot),
        "share_F_pct": safe_pct(r8_F, r8_tot),
        "share_G_pct": safe_pct(r8_G, r8_tot),
        "reposted_non_additive_R1_employed_among_ABCD": r8_R1,
        "reposted_non_additive_R2_fixed_term_1yr_fulltime": r8_R2,
        "recalculated_employment_ratio_pct": safe_pct(r8_emp_num, r8_tot, 1),
        "official_univ_advancement_rate_pct": obs_val(r8rt["university_etc_advancement_rate_ibaraki"]),
        "official_voc_spec_advancement_rate_pct": obs_val(r8rt["vocational_spec_advancement_rate_ibaraki"]),
        "official_employment_ratio_pct": obs_val(r8rt["employment_ratio_of_graduates_ibaraki"]),
        "source_id": r8g["source_id"],
    }

    # Separate 5-year prefecture combined series (R4-R8) from 4-year setter-separated series (R4-R7)
    grad_pref_combined_5yr = [r for r in grad_pref_setter_rows if r["entity_level"] == "prefecture_total"] + [grad_r8_pref_row]
    grad_setter_4yr = [r for r in grad_pref_setter_rows if r["entity_level"] in ("setter_public", "setter_private")]

    # Regional aggregation of municipal graduate destinations (FY2022-FY2025, Public+Private combined)
    grad_regional_rows: list[dict[str, Any]] = []
    for scheme_key, scheme_ja in REGION_SCHEMES:
        for fy in (2022, 2023, 2024, 2025):
            for rname in REGION_ORDER_MAP[scheme_key]:
                mrows = [r for r in grad_muni_rows if r["fiscal_year"] == fy and r[scheme_key] == rname]
                tot = sum(r["graduates_total"] for r in mrows)
                A = sum(r["A_university_etc"] for r in mrows)
                B = sum(r["B_vocational_spec"] for r in mrows)
                C = sum(r["C_vocational_gen"] for r in mrows)
                D = sum(r["D_public_training"] for r in mrows)
                E = sum(r["E_employed_total"] for r in mrows)
                E1 = sum(r["E1_self_employed"] for r in mrows)
                E2 = sum(r["E2_permanent"] for r in mrows)
                F = sum(r["F_other"] for r in mrows)
                G = sum(r["G_unknown_deceased"] for r in mrows)
                R1 = sum(r["reposted_non_additive_R1_employed_among_ABCD"] for r in mrows)
                R2 = sum(r["reposted_non_additive_R2_fixed_term_1yr_fulltime"] for r in mrows)
                grad_regional_rows.append({
                    "fiscal_year": fy,
                    "graduation_cohort": f"{fy}-03卒",
                    "region_scheme": scheme_key,
                    "region_scheme_ja": scheme_ja,
                    "region_name": rname,
                    "setter_scope": "public_and_private_combined_excl_national",
                    "graduates_total": tot,
                    "A_university_etc": A,
                    "B_vocational_spec": B,
                    "C_vocational_gen": C,
                    "D_public_training": D,
                    "E_employed_total": E,
                    "F_other": F,
                    "G_unknown_deceased": G,
                    "share_A_pct": safe_pct(A, tot),
                    "share_B_pct": safe_pct(B, tot),
                    "share_C_pct": safe_pct(C, tot),
                    "share_D_pct": safe_pct(D, tot),
                    "share_E_pct": safe_pct(E, tot),
                    "share_F_pct": safe_pct(F, tot),
                    "share_G_pct": safe_pct(G, tot),
                    "reposted_non_additive_R1": R1,
                    "reposted_non_additive_R2": R2,
                    "recalculated_employment_ratio_pct": safe_pct(E1 + E2 + R1 + R2, tot, 1),
                })

    t7_doc = {
        "data_layer": "derived_statistics",
        "schema_version": "0.2.0",
        "derived_from": ["data/master/pref_school_basic_survey_r04_r08.yaml", "data/master/regions.yaml"],
        "methodology_and_caveats": [
            "排他分類 A〜G（大学等進学・専修専門・専修一般・公共職業能力開発・就職者等E・左記以外F・不詳死亡G）は合算して卒業者総数（100%）に厳密一致します。",
            "再掲項目 R1（A〜Dのうち就職している者）および R2（E有期雇用のうち1年以上フルタイム勤務相当）は非加算であり、A〜Gに重複加算していません。",
            "公式『卒業者に占める就職者の割合』は (E1自営業主等 + E2無期雇用 + R1 + R2) / 卒業者総数 × 100 で算出されます。",
            "令和8年3月卒（確報HTML）は茨城県計（公私合算）のみ公表済みのため、令和4〜7年度の公立・私立別系列とは別テーブルで管理し、公立単体系列への混在を禁止しています。",
            "市町村別および地域別集計は学校基本調査原表の仕様により公立・私立合算（国立除く）です。",
        ],
        "prefecture_combined_5yr_r04_r08": grad_pref_combined_5yr,
        "setter_separated_4yr_r04_r07": grad_setter_4yr,
        "regional_combined_4yr_r04_r07": grad_regional_rows,
        "municipal_combined_4yr_r04_r07": grad_muni_rows,
    }
    write_json(DERIVED_JSON / "graduate_destinations_r04_r08.json", t7_doc)
    write_csv(DERIVED_CSV / "derived_grad_pref_combined_r04_r08.csv", list(grad_pref_combined_5yr[0].keys()), grad_pref_combined_5yr)
    write_csv(DERIVED_CSV / "derived_grad_setter_r04_r07.csv", list(grad_setter_4yr[0].keys()), grad_setter_4yr)
    write_csv(DERIVED_CSV / "derived_grad_municipal_r04_r07.csv", list(grad_muni_rows[0].keys()), grad_muni_rows)
    csv_counts["derived_grad_pref_combined_r04_r08.csv"] = len(grad_pref_combined_5yr)
    csv_counts["derived_grad_setter_r04_r07.csv"] = len(grad_setter_4yr)
    csv_counts["derived_grad_municipal_r04_r07.csv"] = len(grad_muni_rows)

    # ------------------------------------------------------------------
    # T8. MEXT e-Stat Dropout Trends (FY2021-FY2025, all schools incl. correspondence)
    # ------------------------------------------------------------------
    dropout_rows: list[dict[str, Any]] = []
    for r in drp_doc["records"]:
        enr_apr1 = obs_int(r["enrolled_apr1_total"])
        drp_tot = obs_int(r["dropouts_total"])
        row: dict[str, Any] = {
            "fiscal_year": r["fiscal_year"],
            "japanese_era_year": r["japanese_era_year"],
            "denominator_reference_date": r["denominator_reference_date"],
            "observation_period": r["observation_period"],
            "scope": r["entity_name"],
            "enrolled_apr1_total": enr_apr1,
            "dropouts_total": drp_tot,
            "official_dropout_rate_pct": obs_val(r["dropout_rate_pct"]),
            "recalculated_dropout_rate_pct": safe_pct(drp_tot, enr_apr1, 2),
        }
        for rk, rv in r["reasons"].items():
            cnt = obs_int(rv["count"])
            row[f"reason_{rk}_count"] = cnt
            row[f"reason_{rk}_share_pct"] = safe_pct(cnt, drp_tot, 1)
        row["source_id"] = r["source_id"]
        row["scope_warning"] = r.get("scope_warning")
        dropout_rows.append(row)

    reason_labels = {rk: rv["label_ja"] for rk, rv in drp_doc["records"][0]["reasons"].items()}
    t8_doc = {
        "data_layer": "derived_statistics",
        "schema_version": "0.2.0",
        "derived_from": ["data/master/pref_dropout_r03_r07.yaml"],
        "methodology_and_caveats": [
            "文部科学省『児童生徒の問題行動・不登校等生徒指導上の諸課題に関する調査』（e-Stat）に基づく茨城県全高等学校（国公私立・全日制・定時制・通信制・中等教育学校後期課程を含む）の集計です。",
            "分母は毎年4月1日現在の在籍者数であり、5月1日基準の学校基本調査・県立高校全日制疑似コホートとは対象範囲・基準日の双方が異なります。両者を直接引き算・混同しないでください。",
            "令和3〜7年度の在籍者数急増（91,465人→105,850人）には、茨城県内に本部・本校を置く広域通信制高校等の在籍者増加が含まれる点に留意が必要です。",
        ],
        "reason_labels": reason_labels,
        "yearly_trends": dropout_rows,
    }
    write_json(DERIVED_JSON / "dropout_trends_r03_r07.json", t8_doc)
    write_csv(DERIVED_CSV / "derived_dropout_r03_r07.csv", list(dropout_rows[0].keys()), dropout_rows)
    csv_counts["derived_dropout_r03_r07.csv"] = len(dropout_rows)

    # ------------------------------------------------------------------
    # Overview KPI & Metadata Summary
    # ------------------------------------------------------------------
    fy26_ft_pref = next(x for x in pref_adm_rows if x["fiscal_year"] == 2026 and x["course"] == "full_time")
    fy26_pt_pref = next(x for x in pref_adm_rows if x["fiscal_year"] == 2026 and x["course"] == "part_time")
    fy25_pub_grad = next(x for x in grad_setter_4yr if x["fiscal_year"] == 2025 and x["entity_level"] == "setter_public")
    fy25_drp = dropout_rows[-1]
    c2023_pub_ft = next(x for x in pref_ft_cohorts if x["entry_cohort_fy"] == 2023 and x["entity_level"] == "setter_public")
    adm_y26_doc = next(y for y in adm_doc["years"] if y["fiscal_year"] == 2026)
    t29_cohort_2023_sids = sorted({
        r["source_id"]
        for r in pbs_doc["grade_enrollment_full_time_table29_r04_r07"]
        if r["entity_level"] == "setter_public" and r["fiscal_year"] in (2023, 2024, 2025)
    })
    t29_fy25_pub_sid = next(
        r["source_id"]
        for r in pbs_doc["grade_enrollment_full_time_table29_r04_r07"]
        if r["entity_level"] == "setter_public" and r["fiscal_year"] == 2025
    )
    r8_grad_master_sid = pbs_doc["graduate_destinations_r08_confirmed_pref_total"]["source_id"]

    overview_doc = {
        "data_layer": "derived_statistics",
        "schema_version": "0.2.0",
        "database_title_ja": "茨城県高等学校在学動態・進路統計データベース",
        "database_title_en": "Ibaraki High School Enrollment Dynamics and Graduate Destination Database",
        "status_badge": "公開前完成案（第二次独立監査・オーナー最終承認待ち・非公開）",
        "last_verified_date": "2026-12-17",
        "counts": {
            "primary_sources_registered": reg["total_sources"],
            "mext_school_codes_total": len(school_profiles),
            "active_d1_high_schools_fy2026": schools_doc["counts"]["active_d1_high_schools_fy2026"],
            "active_d2_secondary_ed_fy2026": schools_doc["counts"]["active_d2_secondary_ed_fy2026"],
            "abolished_codes_by_fy2026": schools_doc["counts"]["abolished_codes_by_fy2026"],
            "schools_with_reorganization_history": sum(1 for s in school_profiles if s["reorganization_history"]),
            "municipalities": len(regions["municipalities"]),
            "municipalities_with_detected_private_hs": sum(1 for v in muni_has_private.values() if v["private_capacity_detected"]),
        },
        "headline_kpis": [
            {
                "id": "kpi-r8-ft-enrollment",
                "label": "県立高校 全日制在籍者数（令和8年度）",
                "value": enr_doc["official_course_totals"]["full_time"]["students"],
                "unit": "人",
                "scope": "県立高校92校・全日制本科（専攻科64人・通信制923人・定時制1,386人は別途管理）",
                "reference_date": "2026-05-01",
                "source_id": enr_doc["source_id"],
            },
            {
                "id": "kpi-r8-ft-adm",
                "label": "県立全日制 実入学者／募集定員（令和8年度）",
                "value": f"{fy26_ft_pref['actual_entrants']:,} / {fy26_ft_pref['recruitment_capacity']:,}",
                "sub_metric": f"充足率 {fy26_ft_pref['fulfillment_rate_pct']}%（定時制：{fy26_pt_pref['actual_entrants']:,}/{fy26_pt_pref['recruitment_capacity']:,}人・{fy26_pt_pref['fulfillment_rate_pct']}%）",
                "unit": "人",
                "scope": "県立高校 全日制（附属中進学者含む）",
                "reference_date": "2026年4月確定",
                "source_id": adm_y26_doc["source_id"],
            },
            {
                "id": "kpi-cohort-2023",
                "label": "県立全日制 2023入学疑似コホート（1年→3年水準）",
                "value": f"{c2023_pub_ft['level_g3_vs_g1_pct']}%",
                "sub_metric": (
                    f"1年 {c2023_pub_ft['g1_may1']:,}人 → 3年 {c2023_pub_ft['g3_may1']:,}人"
                    f"（差引 {abs(c2023_pub_ft['net_change_g1_to_g3']):,}人"
                    f"{'減' if c2023_pub_ft['net_change_g1_to_g3'] < 0 else '増' if c2023_pub_ft['net_change_g1_to_g3'] > 0 else ''}）"
                    " ※この差は中途退学のほか、転入・転出、留年などの影響も受けるため、中途退学者数は分かりません。"
                ),
                "unit": "%",
                "scope": "茨城県・公立（県立全校）全日制本科・5月1日基準",
                "reference_date": "2023-05-01〜2025-05-01",
                "source_id": t29_fy25_pub_sid,
                "source_ids": t29_cohort_2023_sids,
            },
            {
                "id": "kpi-r8-grad",
                "label": "高校卒業者 大学等進学率／就職者割合（令和8年3月卒・確報）",
                "value": f"{grad_r8_pref_row['official_univ_advancement_rate_pct']}% / {grad_r8_pref_row['official_employment_ratio_pct']}%",
                "sub_metric": f"卒業者 {grad_r8_pref_row['graduates_total']:,}人（県計・公私合算）｜令和7年3月卒・公立単体は進学{fy25_pub_grad['official_univ_advancement_rate_pct']:.1f}%／就職{fy25_pub_grad['official_employment_ratio_pct']:.1f}%",
                "unit": "%",
                "scope": "茨城県計（公私合算・全日制＋定時制・国立除く）",
                "reference_date": "2026-05-01",
                "source_id": r8_grad_master_sid,
            },
            {
                "id": "kpi-r7-dropout",
                "label": "茨城県全高校 中途退学者数・中退率（令和7年度）",
                "value": f"{fy25_drp['dropouts_total']:,}人（{fy25_drp['official_dropout_rate_pct']}%）",
                "sub_metric": f"4月1日在籍者 {fy25_drp['enrolled_apr1_total']:,}人分母 ※国公私立・通信制含む全高校（県立全日制と非同一）",
                "unit": "人/%",
                "scope": "茨城県・国公私立全高校（全日制・定時制・通信制・中等教育学校後期含む）",
                "reference_date": "2025-04-01〜2026-03-31",
                "source_id": fy25_drp["source_id"],
            },
        ],
        "coverage_layers": cov_doc["layers"],
        "known_source_errors": pbs_doc["known_source_errors"],
        "cross_source_discrepancies": pbs_doc["cross_source_discrepancies"],
        "v02_confirmation_candidates": [
            {
                "id": "CAND-01",
                "topic": "令和8年度学校基本調査 確報の公表内容と詳細統計表の公開範囲",
                "verified_at": "2026-12-22",
                "finding": "2026-12-17確認時、茨城県統計課の確報ページ（2026-12-16公表）はHTML概要表のみで、gakucho2026k/hyou.htmlは404 Not Found。44市町村別・設置者別・学年別の詳細報告書『令和8年度茨城の学校統計』は令和9年2月目途の公表予定。一方、文部科学省e-Stat（2026-12-16公開）では令和8年度確報の都道府県別・設置者別の詳細表（高校学校調査110表・卒業後進路39表等）が公開済み。2026-12-22に卒業後進路の市町村別原Excel（全日制・定時制、全設置者、男女計・男・女）を取得し、茨城県44市町村別の行・県計との合計整合・男女計の整合を確認した。県確報の卒業者数21,756人、大学等進学者数12,498人とも一致。学年別在籍の市町村別表は一覧で確認済み、原Excelは未照合。県詳細報告書との市町村別照合は未実施。",
                "action": "情報源台帳（SRC-MEXT-KIHON-R08-ESTAT）の旧注記を訂正。観測値・収録年度は変更しない。e-Statを別出典として先行補完するか、県詳細報告書（令和9年2月目途）公表後に更新するかはオーナー判断事項。",
            },
            {
                "id": "CAND-02",
                "topic": "令和7年度『茨城の学校統計』正誤表（7月分に加え8月分）の影響確認と台帳記録要否",
                "verified_at": "2026-12-17",
                "finding": "2026年8月24日掲載の正誤表PDF（r7seigohyou.pdf、全16ページ、SHA-256 31113e6cf2f9e319...）をテキスト抽出および画像ページ（p11, p12, p49）目視で全件確認した結果、すべての訂正は下妻市の私立幼保連携型認定こども園1園（在園者22人・職員7人等）の修正であり、高等学校の統計表（第28〜36表・第50〜51表等）の数値には一切影響がないことを確認。サーバ上のR7高校関係ExcelのSHA-256も本DB取得済み原資料と100%一致。",
                "action": "正本数値の変更不要。同一報告書の公式正誤表として監査時の来歴追跡性を担保するため、情報源台帳に SRC-IBK-STAT-KIHON-R07-ERRATA-AUG を登録し、高校統計への影響なし確認済みを明記。",
            },
        ],
    }
    write_json(DERIVED_JSON / "overview_summary.json", overview_doc)

    # Manifest with SHA-256
    manifest = {
        "schema_version": "0.2.0",
        "generator": "scripts/build_statistics.py",
        "data_layer": "derived_statistics",
        "derived_json": {
            str(p.relative_to(ROOT)): {"sha256": sha256_file(p), "bytes": p.stat().st_size}
            for p in sorted(DERIVED_JSON.glob("*.json"))
        },
        "derived_csv": {
            str(p.relative_to(ROOT)): {
                "sha256": sha256_file(p),
                "bytes": p.stat().st_size,
                "rows": csv_counts[p.name],
            }
            for p in sorted(DERIVED_CSV.glob("*.csv"))
        },
    }
    write_json(DERIVED_DIR / "manifest.json", manifest)
    print(f"Built {len(manifest['derived_json'])} derived JSON files and {len(manifest['derived_csv'])} derived CSV files strictly from YAML masters.")
    for k, v in csv_counts.items():
        print(f"  CSV {k}: {v} rows")
    return manifest


if __name__ == "__main__":
    build_derived_statistics()
