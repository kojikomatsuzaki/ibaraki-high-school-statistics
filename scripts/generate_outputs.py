#!/usr/bin/env python3
"""
Deterministically generate machine-readable JSON and CSV outputs strictly from
YAML master files (`sources/source_registry.yaml` and `data/master/*.yaml`).

This script NEVER accesses `sources/raw/`. All generated artifacts under
`data/generated/json/` and `data/generated/csv/` are reproducible solely from
the YAML master files.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = ROOT / "sources"
MASTER_DIR = ROOT / "data" / "master"
GEN_JSON_DIR = ROOT / "data" / "generated" / "json"
GEN_CSV_DIR = ROOT / "data" / "generated" / "csv"


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.write_text(text, encoding="utf-8")


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        for r in rows:
            writer.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fieldnames})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def flatten_obs(obs: dict[str, Any] | None, prefix: str) -> dict[str, Any]:
    if not obs:
        return {prefix: None, f"{prefix}_status": "missing"}
    return {
        prefix: obs.get("value"),
        f"{prefix}_status": obs.get("value_status"),
    }


def main() -> None:
    GEN_JSON_DIR.mkdir(parents=True, exist_ok=True)
    GEN_CSV_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load all YAML masters
    yaml_files = [SOURCES_DIR / "source_registry.yaml"] + sorted(MASTER_DIR.glob("*.yaml"))
    loaded: dict[str, Any] = {}
    for yf in yaml_files:
        data = load_yaml(yf)
        loaded[yf.stem] = data
        write_json(GEN_JSON_DIR / f"{yf.stem}.json", data)

    csv_counts: dict[str, int] = {}

    # 2. source_registry.csv
    reg_rows = []
    for s in loaded["source_registry"]["sources"]:
        rr = s.get("rights_and_redistribution") or {}
        reg_rows.append({
            "source_id": s["source_id"],
            "title": s["title"],
            "issuer": s["issuer"],
            "category": s["category"],
            "target_years": "|".join(s.get("target_years") or []),
            "reference_date": s["reference_date"],
            "url": s["url"],
            "pages_or_tables": s["pages_or_tables"],
            "retrieved_at": s["retrieved_at"],
            "availability": s["availability"],
            "rights_status": rr.get("status"),
            "rights_summary": rr.get("summary"),
            "raw_file_redistribution": rr.get("raw_file_redistribution"),
            "rights_terms_url": rr.get("terms_url"),
            "sha256": s.get("sha256"),
        })
    write_csv(
        GEN_CSV_DIR / "source_registry.csv",
        list(reg_rows[0].keys()),
        reg_rows,
    )
    csv_counts["source_registry.csv"] = len(reg_rows)

    # 3. regions_municipalities.csv
    muni_rows = loaded["regions"]["municipalities"]
    write_csv(
        GEN_CSV_DIR / "regions_municipalities.csv",
        ["jis_code", "name", "pref_5region", "board_search_area", "edu_office_jurisdiction"],
        muni_rows,
    )
    csv_counts["regions_municipalities.csv"] = len(muni_rows)

    # 4. schools.csv
    school_rows = []
    for s in loaded["schools"]["schools"]:
        school_rows.append({
            "school_code": s["school_code"],
            "school_type_code": s["school_type_code"],
            "school_type_ja": s["school_type_ja"],
            "setter_verified_ja": s["setter_verified_ja"],
            "official_name": s["official_name"],
            "short_name_canonical": s["short_name_canonical"],
            "municipality_jis_code": s["municipality_jis_code"],
            "municipality_name": s["municipality_name"],
            "pref_5region": s["regions"]["pref_5region"],
            "board_search_area_by_muni": s["regions"]["board_search_area_by_muni"],
            "board_search_area_observed": s["regions"].get("board_search_area_observed"),
            "edu_office_jurisdiction": s["regions"]["edu_office_jurisdiction"],
            "postal_code": s.get("postal_code"),
            "address": s.get("address"),
            "status_fy2026": s["status_fy2026"],
            "courses_in_fy2026_school_list": "|".join(s.get("courses_in_fy2026_school_list") or []),
            "mext_code_presence_years": "|".join(str(y) for y in (s.get("mext_code_presence_years") or [])),
            "mext_attr_set_date": s.get("mext_attr_set_date"),
            "mext_attr_abolish_date": s.get("mext_attr_abolish_date"),
            "has_reorganization_history": bool(s.get("reorganization_history")),
            "source_ids": "|".join(s.get("source_ids") or []),
        })
    write_csv(GEN_CSV_DIR / "schools.csv", list(school_rows[0].keys()), school_rows)
    csv_counts["schools.csv"] = len(school_rows)

    # Map school_code -> region attributes for denormalized convenience
    school_lookup = {s["school_code"]: s for s in loaded["schools"]["schools"]}

    # 5. school_admissions_r04_r08.csv
    adm_rows = []
    metric_keys = [
        "recruitment_classes",
        "recruitment_capacity",
        "general_applicants",
        "tokushoku_capacity_included",
        "tokushoku_applicants_included",
        "second_round_capacity",
        "second_round_applicants",
        "passers_general",
        "passers_tokushoku_included",
        "passers_second_round",
        "passers_total",
        "actual_entrants",
    ]
    for y in loaded["school_admissions_r04_r08"]["years"]:
        for r in y["records"]:
            sc = school_lookup[r["school_code"]]
            row: dict[str, Any] = {
                "record_id": r["record_id"],
                "fiscal_year": r["fiscal_year"],
                "japanese_era_year": y["japanese_era_year"],
                "course": r["course"],
                "school_code": r["school_code"],
                "school_name_raw": r["school_name_raw"],
                "official_name": sc["official_name"],
                "municipality_jis_code": sc["municipality_jis_code"],
                "municipality_name": sc["municipality_name"],
                "pref_5region": sc["regions"]["pref_5region"],
                "board_search_area": sc["regions"]["board_search_area_by_muni"],
                "edu_office_jurisdiction": sc["regions"]["edu_office_jurisdiction"],
                "department_raw": r["department_raw"],
                "department_unified": r["department_unified"],
            }
            for mk in metric_keys:
                row.update(flatten_obs(r["metrics"].get(mk), mk))
            sr = r.get("affiliated_or_linked_subrow") or {}
            row["subrow_type"] = sr.get("subrow_type")
            row["subrow_affiliated_jhs_planned_entrants"] = (
                sr.get("affiliated_jhs_planned_entrants", {}).get("value")
                if isinstance(sr.get("affiliated_jhs_planned_entrants"), dict)
                else None
            )
            row["subrow_affiliated_jhs_passers"] = (
                sr.get("affiliated_jhs_passers_or_entrants", {}).get("value")
                if isinstance(sr.get("affiliated_jhs_passers_or_entrants"), dict)
                else None
            )
            row["subrow_linked_applicants_included"] = (
                sr.get("linked_applicants", {}).get("value")
                if isinstance(sr.get("linked_applicants"), dict)
                else None
            )
            row["subrow_linked_passers_included"] = (
                sr.get("linked_passers", {}).get("value")
                if isinstance(sr.get("linked_passers"), dict)
                else None
            )
            row["observation_period"] = r.get("observation_period")
            row["source_id"] = r["source_id"]
            row["source_locator"] = r["source_locator"]
            row["retrieved_at"] = r["retrieved_at"]
            adm_rows.append(row)
    write_csv(GEN_CSV_DIR / "school_admissions_r04_r08.csv", list(adm_rows[0].keys()), adm_rows)
    csv_counts["school_admissions_r04_r08.csv"] = len(adm_rows)

    # 6. school_enrollment_r08.csv
    enr_rows = []
    for r in loaded["school_enrollment_r08"]["high_school_records"]:
        sc = school_lookup[r["school_code"]]
        row = {
            "record_id": r["record_id"],
            "record_scope": r["record_scope"],
            "fiscal_year": r["fiscal_year"],
            "reference_date": r["reference_date"],
            "course": r["course"],
            "school_code": r["school_code"],
            "school_name_raw": r["school_name_raw"],
            "official_name": sc["official_name"],
            "municipality_jis_code": sc["municipality_jis_code"],
            "municipality_name": sc["municipality_name"],
            "pref_5region": sc["regions"]["pref_5region"],
            "board_search_area": sc["regions"]["board_search_area_by_muni"],
            "edu_office_jurisdiction": sc["regions"]["edu_office_jurisdiction"],
            "department_raw": r["department_raw"],
            "department_unified": r["department_unified"],
        }
        for fk in ["classes", "students", "teachers", "staff"]:
            row.update(flatten_obs(r[fk], fk))
        row["source_id"] = r["source_id"]
        row["source_locator"] = r["source_locator"]
        row["retrieved_at"] = r["retrieved_at"]
        enr_rows.append(row)
    write_csv(GEN_CSV_DIR / "school_enrollment_r08.csv", list(enr_rows[0].keys()), enr_rows)
    csv_counts["school_enrollment_r08.csv"] = len(enr_rows)

    # 7. Pref School Basic Survey CSVs (Table 28, 29, 30, Graduate Destinations R4-R7, R8 confirmed)
    pbs = loaded["pref_school_basic_survey_r04_r08"]
    muni_lookup = {m["jis_code"]: m for m in loaded["regions"]["municipalities"]}

    def entity_region_cols(r: dict[str, Any]) -> dict[str, Any]:
        m = muni_lookup.get(r["entity_id"])
        return {
            "pref_5region": m["pref_5region"] if m else None,
            "board_search_area": m["board_search_area"] if m else None,
            "edu_office_jurisdiction": m["edu_office_jurisdiction"] if m else None,
        }

    # 7a. Table 28
    t28_keys = [
        "enrollment_capacity", "applicants_male", "applicants_female",
        "entrants_male", "entrants_female",
        "entrants_from_other_pref_male", "entrants_from_other_pref_female",
        "entrants_past_grad_male", "entrants_past_grad_female",
    ]
    t28_rows = []
    for r in pbs["admissions_table28_r04_r07"]:
        row = {
            "fiscal_year": r["fiscal_year"],
            "reference_date": r["reference_date"],
            "course_scope": r["course_scope"],
            "entity_level": r["entity_level"],
            "entity_id": r["entity_id"],
            "entity_name": r["entity_name"],
            "raw_label": r["raw_label"],
            **entity_region_cols(r),
        }
        for k in t28_keys:
            row.update(flatten_obs(r[k], k))
        row["source_id"] = r["source_id"]
        row["source_locator"] = r["source_locator"]
        row["retrieved_at"] = r["retrieved_at"]
        t28_rows.append(row)
    write_csv(GEN_CSV_DIR / "pref_admissions_table28_r04_r07.csv", list(t28_rows[0].keys()), t28_rows)
    csv_counts["pref_admissions_table28_r04_r07.csv"] = len(t28_rows)

    # 7b. Table 29 (FT grades 1-3 + advanced)
    t29_keys = [
        "total_all", "total_male", "total_female",
        "regular_male", "regular_female",
        "grade1_male", "grade1_female",
        "grade2_male", "grade2_female",
        "grade3_male", "grade3_female",
        "advanced_course_male", "advanced_course_female",
    ]
    t29_rows = []
    for r in pbs["grade_enrollment_full_time_table29_r04_r07"]:
        row = {
            "fiscal_year": r["fiscal_year"],
            "reference_date": r["reference_date"],
            "course": r["course"],
            "entity_level": r["entity_level"],
            "entity_id": r["entity_id"],
            "entity_name": r["entity_name"],
            "raw_label": r["raw_label"],
            **entity_region_cols(r),
        }
        for k in t29_keys:
            row.update(flatten_obs(r[k], k))
        row["source_id"] = r["source_id"]
        row["source_locator"] = r["source_locator"]
        row["retrieved_at"] = r["retrieved_at"]
        t29_rows.append(row)
    write_csv(GEN_CSV_DIR / "pref_grade_enrollment_full_time_table29_r04_r07.csv", list(t29_rows[0].keys()), t29_rows)
    csv_counts["pref_grade_enrollment_full_time_table29_r04_r07.csv"] = len(t29_rows)

    # 7c. Table 30 (PT grades 1-4)
    t30_keys = [
        "total_all", "total_male", "total_female",
        "grade1_male", "grade1_female",
        "grade2_male", "grade2_female",
        "grade3_male", "grade3_female",
        "grade4_male", "grade4_female",
    ]
    t30_rows = []
    for r in pbs["grade_enrollment_part_time_table30_r04_r07"]:
        row = {
            "fiscal_year": r["fiscal_year"],
            "reference_date": r["reference_date"],
            "course": r["course"],
            "entity_level": r["entity_level"],
            "entity_id": r["entity_id"],
            "entity_name": r["entity_name"],
            "raw_label": r["raw_label"],
            **entity_region_cols(r),
        }
        for k in t30_keys:
            row.update(flatten_obs(r[k], k))
        row["source_id"] = r["source_id"]
        row["source_locator"] = r["source_locator"]
        row["retrieved_at"] = r["retrieved_at"]
        t30_rows.append(row)
    write_csv(GEN_CSV_DIR / "pref_grade_enrollment_part_time_table30_r04_r07.csv", list(t30_rows[0].keys()), t30_rows)
    csv_counts["pref_grade_enrollment_part_time_table30_r04_r07.csv"] = len(t30_rows)

    # 7d. Graduate destinations R4-R7
    grad_rows = []
    for r in pbs["graduate_destinations_r04_r07"]:
        row = {
            "fiscal_year": r["fiscal_year"],
            "graduation_cohort": r["graduation_cohort"],
            "reference_date": r["reference_date"],
            "course_scope": r["course_scope"],
            "entity_level": r["entity_level"],
            "entity_id": r["entity_id"],
            "entity_name": r["entity_name"],
            "raw_label": r["raw_label"],
            **entity_region_cols(r),
        }
        for k in ["graduates_total", "graduates_male", "graduates_female"]:
            row.update(flatten_obs(r[k], k))
        for k, v in r["exclusive_destinations"].items():
            row.update(flatten_obs(v, f"excl_{k}"))
        for k, v in r["reposted_non_additive"].items():
            row.update(flatten_obs(v, f"repost_non_additive_{k}"))
        for k, v in r["official_reported_rates_pct"].items():
            row.update(flatten_obs(v, f"official_pct_{k}"))
        row["source_id"] = r["source_id"]
        row["source_locator"] = r["source_locator"]
        row["retrieved_at"] = r["retrieved_at"]
        grad_rows.append(row)
    write_csv(GEN_CSV_DIR / "pref_graduate_destinations_r04_r07.csv", list(grad_rows[0].keys()), grad_rows)
    csv_counts["pref_graduate_destinations_r04_r07.csv"] = len(grad_rows)

    # 7e. Graduate destinations R8 confirmed prefecture total
    r8g = pbs["graduate_destinations_r08_confirmed_pref_total"]
    r8_row: dict[str, Any] = {
        "fiscal_year": r8g["fiscal_year"],
        "graduation_cohort": r8g["graduation_cohort"],
        "reference_date": r8g["reference_date"],
        "course_scope": r8g["course_scope"],
        "entity_level": r8g["entity_level"],
        "entity_id": r8g["entity_id"],
        "entity_name": r8g["entity_name"],
        "raw_label": r8g["raw_label"],
    }
    r8_row.update(flatten_obs(r8g["graduates_total"], "graduates_total"))
    for k, v in r8g["exclusive_destinations_combined_sex"].items():
        r8_row.update(flatten_obs(v, f"excl_{k}"))
    for k, v in r8g["reposted_non_additive_combined_sex"].items():
        r8_row.update(flatten_obs(v, f"repost_non_additive_{k}"))
    for k, v in r8g["official_reported_rates_pct"].items():
        r8_row.update(flatten_obs(v, f"official_pct_{k}"))
    r8_row["source_id"] = r8g["source_id"]
    r8_row["source_locator"] = r8g["source_locator"]
    r8_row["retrieved_at"] = r8g["retrieved_at"]
    write_csv(GEN_CSV_DIR / "pref_graduate_destinations_r08_confirmed.csv", list(r8_row.keys()), [r8_row])
    csv_counts["pref_graduate_destinations_r08_confirmed.csv"] = 1

    # 8. pref_dropout_r03_r07.csv
    drp_rows = []
    for r in loaded["pref_dropout_r03_r07"]["records"]:
        row = {
            "fiscal_year": r["fiscal_year"],
            "japanese_era_year": r["japanese_era_year"],
            "entity_level": r["entity_level"],
            "entity_id": r["entity_id"],
            "entity_name": r["entity_name"],
            "denominator_reference_date": r["denominator_reference_date"],
            "observation_period": r["observation_period"],
        }
        row.update(flatten_obs(r["enrolled_apr1_total"], "enrolled_apr1_total"))
        row.update(flatten_obs(r["dropouts_total"], "dropouts_total"))
        row.update(flatten_obs(r["dropout_rate_pct"], "dropout_rate_pct"))
        for rk, rv in r["reasons"].items():
            row.update(flatten_obs(rv["count"], f"reason_{rk}"))
        row["source_id"] = r["source_id"]
        row["source_locator"] = r["source_locator"]
        row["retrieved_at"] = r.get("retrieved_at")
        row["scope_warning"] = r.get("scope_warning")
        drp_rows.append(row)
    write_csv(GEN_CSV_DIR / "pref_dropout_r03_r07.csv", list(drp_rows[0].keys()), drp_rows)
    csv_counts["pref_dropout_r03_r07.csv"] = len(drp_rows)

    # 9. coverage_matrix.csv
    cov_rows = []
    for item in loaded["coverage_matrix"]["layers"]:
        cov_rows.append({
            "layer_id": item["layer_id"],
            "name": item["name"],
            "granularity": item["granularity"],
            "years_covered": "|".join(str(x) for x in item["years_covered"]),
            "coverage_status": item["coverage_status"],
            "missing_or_caveat": item["missing_or_caveat"],
        })
    write_csv(GEN_CSV_DIR / "coverage_matrix.csv", list(cov_rows[0].keys()), cov_rows)
    csv_counts["coverage_matrix.csv"] = len(cov_rows)

    # 10. Deterministic manifest with SHA-256 of every YAML master and generated JSON/CSV
    manifest = {
        "schema_version": "0.1.0",
        "generator": "scripts/generate_outputs.py",
        "yaml_masters": {
            str(p.relative_to(ROOT)): {"sha256": sha256_file(p), "bytes": p.stat().st_size}
            for p in yaml_files
        },
        "generated_json": {
            str(p.relative_to(ROOT)): {"sha256": sha256_file(p), "bytes": p.stat().st_size}
            for p in sorted(GEN_JSON_DIR.glob("*.json"))
        },
        "generated_csv": {
            str(p.relative_to(ROOT)): {
                "sha256": sha256_file(p),
                "bytes": p.stat().st_size,
                "rows": csv_counts[p.name],
            }
            for p in sorted(GEN_CSV_DIR.glob("*.csv"))
        },
    }
    write_json(ROOT / "data" / "generated" / "manifest.json", manifest)
    print(f"Generated {len(manifest['generated_json'])} JSON files and {len(manifest['generated_csv'])} CSV files from YAML masters.")
    for name, cnt in csv_counts.items():
        print(f"  CSV {name}: {cnt} rows")


if __name__ == "__main__":
    main()
