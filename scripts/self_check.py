#!/usr/bin/env python3
"""
Exhaustive automated self-check for the Ibaraki High School Enrollment Dynamics
and Graduate Destination Database (pre-audit gate, Mana self-check).

Validates:
1. JSON Schema compliance for all primary YAML masters.
2. Primary key uniqueness & zero duplicate records across all datasets.
3. Referential integrity (school_code, source_id, municipality_jis_code).
4. Exact arithmetic reconciliation against official totals for:
   - School Admissions (FY2022-FY2026, FT & PT, main rows + affiliated subrows, p6 & p11/p12 totals, discipline totals)
   - R8 School Enrollment (FT, PT, correspondence, advanced course, secondary ed, leaf vs school total double-counting guard)
   - Pref School Basic Survey (FY2022-FY2025 Tables 28, 29, 30, 50/51: public+private=pref, 44 munis=pref, male+female=total, grade sums, exclusive A-G=total; plus R8 confirmed HTML A-G=total)
   - Cross-source reconciliation (Admissions FT+PT capacity vs Table 28 public capacity = exact 0 diff in all 4 years; entrants diff documented)
   - MEXT e-Stat Dropout (FY2021-FY2025: reason sums == total, rounded rate == official rate)
5. Value-status discipline (zero vs missing vs zero_or_not_applicable vs not_disclosed vs not_applicable vs source_error).
6. Pseudo-cohort structural readiness & non-conflation verification against Table 29 & Table 30 observations.
7. Deterministic regeneration reproducibility (running generate_outputs.py twice yields 100% byte-identical SHA-256 hashes).

Outputs structured verification report to `audit/self_check_results.yaml`.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = ROOT / "schema"
SOURCES_DIR = ROOT / "sources"
MASTER_DIR = ROOT / "data" / "master"
GEN_DIR = ROOT / "data" / "generated"
DERIVED_DIR = ROOT / "data" / "derived"
SITE_DIR = ROOT / "site"
AUDIT_DIR = ROOT / "audit"

JST = timezone(timedelta(hours=9))


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.loads(f.read())


SRC_ID_REGEX = re.compile(r"\bSRC-[A-Z0-9-]+\b")

PT_REQUIRED_KEYS = (
    "entry_cohort_fy",
    "course",
    "entity_level",
    "entity_id",
    "g1_may1",
    "g2_may1",
    "g3_may1",
    "g4_may1",
    "net_change_g3_to_g4",
    "level_g4_vs_g1_pct",
    "g3_to_g4_status",
    "warning",
)
ALLOWED_PT_G4_KEYS = {
    "g4_may1",
    "net_change_g3_to_g4",
    "level_g4_vs_g1_pct",
    "g3_to_g4_status",
}


def validate_derived_pseudo_cohorts(pc_der: dict[str, Any]) -> list[Any]:
    """Strict validator for AUD-03: no silent .get() pass, explicit separation of G3->G4 vs G4/G1, forbidden G4 metric guard."""
    issues: list[Any] = []
    pt_rows = pc_der.get("prefecture_part_time_cohorts")
    if not isinstance(pt_rows, list) or len(pt_rows) == 0:
        issues.append(("pt_cohorts_missing_or_empty",))
        return issues

    for idx, row in enumerate(pt_rows):
        if not isinstance(row, dict):
            issues.append(("pt_row_not_dict", idx))
            continue
        fy = row.get("entry_cohort_fy")
        missing_keys = [k for k in PT_REQUIRED_KEYS if k not in row]
        if missing_keys:
            issues.append(("pt_missing_required_keys", fy, missing_keys))
        # Explicit, separate checks for G3->G4 change vs G4/G1 level ratio
        if "net_change_g3_to_g4" in row and row["net_change_g3_to_g4"] is not None:
            issues.append(("pt_net_change_g3_to_g4_must_be_null", fy, row["net_change_g3_to_g4"]))
        if "level_g4_vs_g1_pct" in row and row["level_g4_vs_g1_pct"] is not None:
            issues.append(("pt_level_g4_vs_g1_pct_must_be_null", fy, row["level_g4_vs_g1_pct"]))
        if "g3_to_g4_status" in row and row["g3_to_g4_status"] != "withheld_structural_incomparability":
            issues.append(("pt_unexpected_g3_to_g4_status", fy, row["g3_to_g4_status"]))
        # Guard against accidentally adding/computing any forbidden 4th-grade derived metrics
        for k, v in row.items():
            kl = str(k).lower()
            if ("g4" in kl or "g3_to_g4" in kl) and k not in ALLOWED_PT_G4_KEYS:
                issues.append(("pt_forbidden_g4_metric_key_present", fy, k, v))

    ft_rows = pc_der.get("prefecture_full_time_cohorts")
    if not isinstance(ft_rows, list) or len(ft_rows) == 0:
        issues.append(("ft_cohorts_missing_or_empty",))
        return issues
    ft_2024 = [r for r in ft_rows if isinstance(r, dict) and r.get("entry_cohort_fy") == 2024]
    if not ft_2024:
        issues.append(("ft_2024_cohort_rows_missing",))
    for row in ft_2024:
        ent = row.get("entity_level")
        for k in ("g3_may1", "net_change_g1_to_g3", "level_g3_vs_g1_pct"):
            if k not in row:
                issues.append(("ft_2024_missing_key", ent, k))
            elif row[k] is not None:
                issues.append(("ft_2024_unpublished_g3_metric_must_be_null", ent, k, row[k]))
    return issues


def _extract_mentioned_school_codes(note_text: str, schools_list: list[dict[str, Any]]) -> set[str]:
    """Identify schools explicitly referenced as school names within a single reorganization note string."""
    mentioned: set[str] = set()
    if not note_text:
        return mentioned
    # Match official_name or explicit '<short_name>(高校|高等学校|中等教育学校)' variants to avoid false positives on generic words
    for s in schools_list:
        code = s["school_code"]
        official = s["official_name"]
        short = s["short_name_canonical"]
        candidates = {official, official.replace("茨城県立", "")}
        if short:
            if short.endswith("中等教育学校") or short.endswith("高校") or short.endswith("高等学校"):
                candidates.add(short)
            else:
                candidates.add(f"{short}高校")
                candidates.add(f"{short}高等学校")
                candidates.add(f"{short}中等教育学校")
                # Also catch half-width/full-width IT未来 variant
                if "ＩＴ" in short:
                    asc = short.replace("ＩＴ", "IT")
                    candidates.add(f"{asc}高校")
                    candidates.add(f"{asc}高等学校")
        if any(c and c in note_text for c in candidates):
            mentioned.add(code)
    return mentioned


def validate_reorganization_consistency(
    schools_doc: dict[str, Any],
    pc_der: dict[str, Any],
    bundle_obj: dict[str, Any],
    valid_sids: set[str],
) -> list[Any]:
    """Structured cross-check for AUD-01: validates master reorganization graph and per-municipality note mentions without file-wide co-occurrence false positives."""
    issues: list[Any] = []
    schools_list = schools_doc["schools"]
    by_code = {s["school_code"]: s for s in schools_list}

    # 1. Master reorganization graph integrity
    reorg_by_muni: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in schools_list:
        rh = s.get("reorganization_history")
        if not isinstance(rh, dict) or not rh:
            continue
        code = s["school_code"]
        reorg_by_muni[s["municipality_jis_code"]].append(s)
        ev_sid = rh.get("evidence_source_id")
        if not ev_sid or ev_sid not in valid_sids:
            issues.append(("master_invalid_evidence_source_id", code, ev_sid))
        for sc in (rh.get("successor_codes") or []):
            if sc not in by_code:
                issues.append(("master_unknown_successor_code", code, sc))
            else:
                s_rh = by_code[sc].get("reorganization_history") or {}
                if code not in (s_rh.get("predecessor_codes") or []):
                    issues.append(("master_asymmetric_successor_link", code, sc))
        for pc in (rh.get("predecessor_codes") or []):
            if pc not in by_code:
                issues.append(("master_unknown_predecessor_code", code, pc))
            else:
                p_rh = by_code[pc].get("reorganization_history") or {}
                if code not in (p_rh.get("successor_codes") or []):
                    issues.append(("master_asymmetric_predecessor_link", code, pc))

    # 2. Per-record note verification in derived JSON and Web bundle
    targets = [
        ("derived_pseudo_cohorts", pc_der.get("municipal_full_time_cohorts_public_private_combined", [])),
        ("site_bundle_pseudo_cohorts", (bundle_obj.get("pseudo_cohorts") or {}).get("municipal_full_time_cohorts_public_private_combined", [])),
    ]
    for label, rows in targets:
        for r in rows:
            jis = r.get("jis_code")
            note = r.get("reorganization_note")
            muni_reorg_schools = reorg_by_muni.get(jis, [])
            if muni_reorg_schools and not note:
                issues.append((label, "missing_reorg_note_for_muni_with_master_history", jis, r.get("entry_cohort_fy")))
                continue
            if not note:
                continue
            allowed_codes: set[str] = set()
            for ms in muni_reorg_schools:
                allowed_codes.add(ms["school_code"])
                mrh = ms["reorganization_history"]
                allowed_codes.update(mrh.get("successor_codes") or [])
                allowed_codes.update(mrh.get("predecessor_codes") or [])
            mentioned = _extract_mentioned_school_codes(note, schools_list)
            unexpected = sorted(mentioned - allowed_codes)
            if unexpected:
                issues.append((
                    label,
                    "unrelated_school_mentioned_in_reorg_note",
                    jis,
                    r.get("entry_cohort_fy"),
                    [(c, by_code[c]["official_name"]) for c in unexpected],
                    note,
                ))
            # Functional integration terminology & successor check
            for ms in muni_reorg_schools:
                mrh = ms["reorganization_history"]
                if mrh.get("event_type") == "functional_integration_into":
                    if "機能統合" not in note:
                        issues.append((label, "missing_functional_integration_term", jis, ms["school_code"], note))
                    for sc in (mrh.get("successor_codes") or []):
                        if sc not in mentioned:
                            issues.append((label, "missing_master_successor_in_note", jis, ms["school_code"], sc, note))
    return issues


def _collect_structured_source_ids(obj: Any, path_prefix: str, out: list[tuple[str, str]]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path_prefix}.{k}" if path_prefix else k
            if k in ("source_id", "evidence_source_id"):
                if isinstance(v, str):
                    out.append((p, v))
                elif v is not None:
                    out.append((p, str(v)))
            elif k == "source_ids" and isinstance(v, list):
                for idx, item in enumerate(v):
                    out.append((f"{p}[{idx}]", str(item)))
            else:
                _collect_structured_source_ids(v, p, out)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _collect_structured_source_ids(item, f"{path_prefix}[{idx}]", out)


def validate_downstream_source_ids(root: Path, valid_sids: set[str]) -> tuple[list[Any], dict[str, Any]]:
    """Exhaustive AUD-02 validator for all structured source_id keys and SRC-* text references across data/ and site/."""
    scan_dirs = [
        root / "data" / "master",
        root / "data" / "generated",
        root / "data" / "derived",
        root / "site",
    ]
    text_exts = {".yaml", ".yml", ".json", ".csv", ".js", ".html", ".css"}
    issues: list[Any] = []
    files_scanned = 0
    structured_refs_checked = 0
    regex_refs_checked = 0

    for sdir in scan_dirs:
        if not sdir.exists():
            continue
        for p in sorted(sdir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in text_exts:
                continue
            files_scanned += 1
            rel = str(p.relative_to(root))
            txt = p.read_text(encoding="utf-8", errors="replace")
            # 1. Regex text scan for actual SRC-* tokens
            found = sorted(set(SRC_ID_REGEX.findall(txt)))
            regex_refs_checked += len(found)
            for sid in found:
                if sid not in valid_sids:
                    issues.append({"file": rel, "kind": "regex_text_ref", "unregistered_source_id": sid})
            # 2. Structured key scan for YAML/JSON
            if p.suffix.lower() in (".yaml", ".yml", ".json"):
                try:
                    doc = yaml.safe_load(txt) if p.suffix.lower() in (".yaml", ".yml") else json.loads(txt)
                except Exception as exc:
                    issues.append({"file": rel, "kind": "parse_error", "error": str(exc)})
                    continue
                refs: list[tuple[str, str]] = []
                _collect_structured_source_ids(doc, "", refs)
                structured_refs_checked += len(refs)
                for kpath, sid in refs:
                    if not sid or sid not in valid_sids:
                        issues.append({"file": rel, "kind": "structured_key_ref", "key_path": kpath, "unregistered_source_id": sid})

    meta = {
        "scanned_directories": ["data/master", "data/generated", "data/derived", "site"],
        "excluded_directories_and_reason": {
            "scripts/": "Contains dynamic f-string prefixes (e.g., f'SRC-ESTAT-DROPOUT-{rc}') rather than literal runtime references.",
            "audit/, docs/, logs/": "Audit reports and change logs may intentionally quote historical invalid IDs as illustrative examples.",
        },
        "files_scanned": files_scanned,
        "structured_refs_checked": structured_refs_checked,
        "regex_refs_checked": regex_refs_checked,
    }
    return issues, meta


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class SelfChecker:
    def __init__(self) -> None:
        self.checks: list[dict[str, Any]] = []
        self.failures: list[str] = []

    def record(self, check_id: str, category: str, passed: bool, summary: str, details: Any = None) -> None:
        entry: dict[str, Any] = {
            "check_id": check_id,
            "category": category,
            "status": "PASS" if passed else "FAIL",
            "summary": summary,
        }
        if details is not None:
            entry["details"] = details
        self.checks.append(entry)
        if not passed:
            self.failures.append(f"[{check_id}] {summary}")

    def run_all(self) -> dict[str, Any]:
        reg = load_yaml(SOURCES_DIR / "source_registry.yaml")
        regions = load_yaml(MASTER_DIR / "regions.yaml")
        classifications = load_yaml(MASTER_DIR / "classifications.yaml")
        schools = load_yaml(MASTER_DIR / "schools.yaml")
        adm = load_yaml(MASTER_DIR / "school_admissions_r04_r08.yaml")
        enr = load_yaml(MASTER_DIR / "school_enrollment_r08.yaml")
        pbs = load_yaml(MASTER_DIR / "pref_school_basic_survey_r04_r08.yaml")
        drp = load_yaml(MASTER_DIR / "pref_dropout_r03_r07.yaml")
        cov = load_yaml(MASTER_DIR / "coverage_matrix.yaml")
        pc = load_yaml(MASTER_DIR / "pseudo_cohort_readiness.yaml")

        # ------------------------------------------------------------------
        # 1. JSON Schema Validation
        # ------------------------------------------------------------------
        schema_pairs = [
            ("CHK-SCHEMA-01", "source_registry.yaml", reg, "source_registry.schema.json"),
            ("CHK-SCHEMA-02", "regions.yaml", regions, "regions.schema.json"),
            ("CHK-SCHEMA-03", "schools.yaml", schools, "schools.schema.json"),
            ("CHK-SCHEMA-04", "school_admissions_r04_r08.yaml", adm, "school_admissions.schema.json"),
            ("CHK-SCHEMA-05", "school_enrollment_r08.yaml", enr, "school_enrollment_r08.schema.json"),
            ("CHK-SCHEMA-06", "pref_school_basic_survey_r04_r08.yaml", pbs, "pref_school_basic_survey.schema.json"),
            ("CHK-SCHEMA-07", "pref_dropout_r03_r07.yaml", drp, "pref_dropout.schema.json"),
        ]
        for cid, fname, data, sname in schema_pairs:
            schema = load_json(SCHEMA_DIR / sname)
            try:
                jsonschema.validate(instance=data, schema=schema)
                self.record(cid, "schema_validation", True, f"{fname} passed {sname}")
            except jsonschema.ValidationError as e:
                self.record(cid, "schema_validation", False, f"{fname} failed {sname}: {e.message}", {"path": list(e.path)})

        # ------------------------------------------------------------------
        # 2. Primary Key Uniqueness & Referential Integrity
        # ------------------------------------------------------------------
        source_ids = [s["source_id"] for s in reg["sources"]]
        dup_sids = [k for k, v in Counter(source_ids).items() if v > 1]
        self.record(
            "CHK-ID-01", "uniqueness",
            len(dup_sids) == 0 and len(source_ids) == reg["total_sources"],
            f"source_registry has {len(source_ids)} unique source_ids (duplicates={len(dup_sids)})",
            {"duplicates": dup_sids},
        )
        valid_sids = set(source_ids)

        muni_codes = [m["jis_code"] for m in regions["municipalities"]]
        dup_munis = [k for k, v in Counter(muni_codes).items() if v > 1]
        self.record(
            "CHK-ID-02", "uniqueness",
            len(dup_munis) == 0 and len(muni_codes) == 44,
            f"regions has exactly {len(muni_codes)} unique Ibaraki municipalities",
        )
        valid_munis = set(muni_codes)

        school_codes = [s["school_code"] for s in schools["schools"]]
        dup_schools = [k for k, v in Counter(school_codes).items() if v > 1]
        self.record(
            "CHK-ID-03", "uniqueness",
            len(dup_schools) == 0 and len(school_codes) == 102,
            f"schools.yaml has {len(school_codes)} unique MEXT 13-digit school codes (duplicates={len(dup_schools)})",
        )
        valid_schools = set(school_codes)

        adm_rids = [r["record_id"] for y in adm["years"] for r in y["records"]]
        dup_adm = [k for k, v in Counter(adm_rids).items() if v > 1]
        self.record(
            "CHK-ID-04", "uniqueness",
            len(dup_adm) == 0,
            f"school_admissions_r04_r08 has {len(adm_rids)} unique record_ids (duplicates={len(dup_adm)})",
        )

        enr_rids = [r["record_id"] for r in enr["high_school_records"]]
        dup_enr = [k for k, v in Counter(enr_rids).items() if v > 1]
        self.record(
            "CHK-ID-05", "uniqueness",
            len(dup_enr) == 0,
            f"school_enrollment_r08 has {len(enr_rids)} unique record_ids (duplicates={len(dup_enr)})",
        )

        # Referential integrity: all school_code, municipality_jis_code, source_id
        bad_school_refs = []
        bad_source_refs = []
        bad_muni_refs = []

        for s in schools["schools"]:
            if s["municipality_jis_code"] not in valid_munis:
                bad_muni_refs.append(("schools.yaml", s["school_code"], s["municipality_jis_code"]))
            for sid in s["source_ids"]:
                if sid not in valid_sids:
                    bad_source_refs.append(("schools.yaml", s["school_code"], sid))

        for y in adm["years"]:
            if y["source_id"] not in valid_sids:
                bad_source_refs.append(("admissions", y["fiscal_year"], y["source_id"]))
            for r in y["records"]:
                if r["school_code"] not in valid_schools:
                    bad_school_refs.append(("admissions", r["record_id"], r["school_code"]))
                if r["source_id"] not in valid_sids:
                    bad_source_refs.append(("admissions", r["record_id"], r["source_id"]))

        for r in enr["high_school_records"]:
            if r["school_code"] not in valid_schools:
                bad_school_refs.append(("enrollment_r08", r["record_id"], r["school_code"]))
            if r["source_id"] not in valid_sids:
                bad_source_refs.append(("enrollment_r08", r["record_id"], r["source_id"]))

        for r in enr["secondary_education_reference_records"]:
            if r["school_code"] not in valid_schools:
                bad_school_refs.append(("enrollment_r08_d2", r["school_name_raw"], r["school_code"]))
            if r["source_id"] not in valid_sids:
                bad_source_refs.append(("enrollment_r08_d2", r["school_name_raw"], r["source_id"]))

        for tkey in [
            "admissions_table28_r04_r07",
            "grade_enrollment_full_time_table29_r04_r07",
            "grade_enrollment_part_time_table30_r04_r07",
            "graduate_destinations_r04_r07",
        ]:
            for r in pbs[tkey]:
                if r["source_id"] not in valid_sids:
                    bad_source_refs.append((tkey, r["fiscal_year"], r["source_id"]))
                if r["entity_level"] == "municipality" and r["entity_id"] not in valid_munis:
                    bad_muni_refs.append((tkey, r["fiscal_year"], r["entity_id"]))

        if pbs["graduate_destinations_r08_confirmed_pref_total"]["source_id"] not in valid_sids:
            bad_source_refs.append(("grad_r08", 2026, pbs["graduate_destinations_r08_confirmed_pref_total"]["source_id"]))

        for r in drp["records"]:
            if r["source_id"] not in valid_sids:
                bad_source_refs.append(("dropout", r["fiscal_year"], r["source_id"]))

        self.record(
            "CHK-REF-01", "referential_integrity",
            len(bad_school_refs) == 0 and len(bad_source_refs) == 0 and len(bad_muni_refs) == 0,
            f"All foreign keys valid (bad_school={len(bad_school_refs)}, bad_source={len(bad_source_refs)}, bad_muni={len(bad_muni_refs)})",
            {"bad_school": bad_school_refs, "bad_source": bad_source_refs, "bad_muni": bad_muni_refs},
        )

        reg_mismatches = [
            (s["school_code"], s["official_name"], s["regions"]["board_search_area_by_muni"], s["regions"].get("board_search_area_observed"))
            for s in schools["schools"]
            if s["regions"].get("board_search_area_observed")
            and s["regions"]["board_search_area_observed"] != s["regions"]["board_search_area_by_muni"]
        ]
        obs_count = sum(1 for s in schools["schools"] if s["regions"].get("board_search_area_observed"))
        self.record(
            "CHK-REG-01", "regional_classification",
            len(reg_mismatches) == 0 and obs_count >= 90,
            f"Board search area empirical observation matches municipality-derived pref_5region boundary for all {obs_count} observed schools (mismatches={len(reg_mismatches)})",
            {"observed_schools": obs_count, "mismatches": reg_mismatches},
        )

        # ------------------------------------------------------------------
        # 3. Admissions Reconciliation (FY2022-FY2026)
        # ------------------------------------------------------------------
        adm_issues = []
        adm_year_summary = {}
        for y in adm["years"]:
            fy = y["fiscal_year"]
            y_info = {}
            for course, off_key in [
                ("full_time", "full_time_school_table_total"),
                ("part_time", "part_time_school_table_total"),
            ]:
                crecs = [r for r in y["records"] if r["course"] == course]
                off = y["official_summary_totals"][off_key]
                p6 = y["official_summary_totals"]["p6_summary_table_5"][course]

                # Main row sums
                s_cap = sum(r["metrics"]["recruitment_capacity"]["value"] or 0 for r in crecs)
                s_ga = sum(r["metrics"]["general_applicants"]["value"] or 0 for r in crecs)
                s_2a = sum(r["metrics"]["second_round_applicants"]["value"] or 0 for r in crecs)
                s_pg = sum(r["metrics"]["passers_general"]["value"] or 0 for r in crecs)
                s_p2 = sum(r["metrics"]["passers_second_round"]["value"] or 0 for r in crecs)
                s_pt = sum(r["metrics"]["passers_total"]["value"] or 0 for r in crecs)
                s_ae = sum(r["metrics"]["actual_entrants"]["value"] or 0 for r in crecs)

                # Affiliated JHS subrows (separate rows in PDF included in official general_applicants & passers_general)
                aff_ga = sum(
                    (r["affiliated_or_linked_subrow"].get("affiliated_jhs_planned_entrants", {}).get("value") or 0)
                    for r in crecs
                    if r.get("affiliated_or_linked_subrow")
                    and r["affiliated_or_linked_subrow"].get("subrow_type") == "affiliated_jhs_internal_entrants"
                )
                aff_pg = sum(
                    (r["affiliated_or_linked_subrow"].get("affiliated_jhs_passers_or_entrants", {}).get("value") or 0)
                    for r in crecs
                    if r.get("affiliated_or_linked_subrow")
                    and r["affiliated_or_linked_subrow"].get("subrow_type") == "affiliated_jhs_internal_entrants"
                )

                checks_map = [
                    ("recruitment_capacity", s_cap, off["recruitment_capacity"]),
                    ("general_applicants_plus_aff", s_ga + aff_ga, off["general_applicants"]),
                    ("second_round_applicants", s_2a, off["second_round_applicants"]),
                    ("passers_general_plus_aff", s_pg + aff_pg, off["passers_general"]),
                    ("passers_second_round", s_p2, off["passers_second_round"]),
                    ("passers_total", s_pt, off["passers_total"]),
                    ("actual_entrants", s_ae, off["actual_entrants"]),
                    ("p6_capacity", s_cap, p6["recruitment_capacity"]),
                    ("p6_actual_entrants", s_ae, p6["actual_entrants"]),
                ]
                for lbl, calc, exp in checks_map:
                    if calc != exp:
                        adm_issues.append((fy, course, lbl, calc, exp))

                # p6 passers_total vs p12 passers_total: check documented official discrepancies
                if s_pt != p6["passers_total"]:
                    if not ((fy == 2023 and course == "part_time" and s_pt == 499 and p6["passers_total"] == 500)
                            or (fy == 2025 and course == "part_time" and s_pt == 482 and p6["passers_total"] == 484)):
                        adm_issues.append((fy, course, "p6_passers_undocumented_diff", s_pt, p6["passers_total"]))

                y_info[course] = {
                    "records": len(crecs),
                    "capacity": s_cap,
                    "passers_p11_p12": s_pt,
                    "passers_p6": p6["passers_total"],
                    "actual_entrants": s_ae,
                }
            adm_year_summary[fy] = y_info

        uncls_adm = [r["record_id"] for y in adm["years"] for r in y["records"] if r["department_unified"] == "other_unclassified"]
        self.record(
            "CHK-ARITH-ADM-01", "arithmetic_reconciliation",
            len(adm_issues) == 0 and len(uncls_adm) == 0,
            f"All 5 years (FY2022-FY2026) FT & PT admissions reconcile 100% with official p11/p12 and p6 totals (2 documented official PT passers discrepancies preserved; 0 unclassified depts)",
            {"issues": adm_issues, "yearly_summary": adm_year_summary},
        )

        # ------------------------------------------------------------------
        # 4. R8 Enrollment Reconciliation & Double-Counting Guard
        # ------------------------------------------------------------------
        enr_issues = []
        enr_summary = {}
        for course in ["full_time", "part_time"]:
            crecs = [r for r in enr["high_school_records"] if r["course"] == course]
            leaves = [r for r in crecs if r["record_scope"] in ("department_only", "department_and_single_school_total")]
            schs = [r for r in crecs if r["record_scope"] in ("multi_dept_school_total", "department_and_single_school_total")]
            off = enr["official_course_totals"][course]

            leaf_stu = sum(r["students"]["value"] or 0 for r in leaves)
            leaf_cls = sum(r["classes"]["value"] or 0 for r in leaves)
            sch_stu = sum(r["students"]["value"] or 0 for r in schs)
            sch_cls = sum(r["classes"]["value"] or 0 for r in schs)
            sch_tch = sum(r["teachers"]["value"] or 0 for r in schs)
            sch_stf = sum(r["staff"]["value"] or 0 for r in schs)

            if not (leaf_stu == sch_stu == off["students"]):
                enr_issues.append((course, "students", leaf_stu, sch_stu, off["students"]))
            if not (leaf_cls == sch_cls == off["classes"]):
                enr_issues.append((course, "classes", leaf_cls, sch_cls, off["classes"]))
            if sch_tch != off["teachers"]:
                enr_issues.append((course, "teachers", sch_tch, off["teachers"]))
            if sch_stf != off["staff"]:
                enr_issues.append((course, "staff", sch_stf, off["staff"]))

            # Per-school multi-dept check
            by_sc = defaultdict(list)
            for r in crecs:
                by_sc[r["school_code"]].append(r)
            for scode, srecs in by_sc.items():
                tots = [r for r in srecs if r["record_scope"] == "multi_dept_school_total"]
                depts = [r for r in srecs if r["record_scope"] == "department_only"]
                if tots or depts:
                    if len(tots) != 1:
                        enr_issues.append((course, scode, "bad_multi_dept_total_count", len(tots)))
                    else:
                        dsum = sum(r["students"]["value"] or 0 for r in depts)
                        if dsum != tots[0]["students"]["value"]:
                            enr_issues.append((course, scode, "dept_sum_vs_school_total", dsum, tots[0]["students"]["value"]))
            enr_summary[course] = {"schools": len(by_sc), "leaf_depts": len(leaves), "students": sch_stu, "classes": sch_cls}

        # Correspondence & advanced course & secondary ed
        corr_leaves = [r for r in enr["high_school_records"] if r["course"] == "correspondence" and r["record_scope"] == "department_only"]
        corr_tot = [r for r in enr["high_school_records"] if r["course"] == "correspondence" and r["record_scope"] == "multi_dept_school_total"]
        if sum(r["students"]["value"] or 0 for r in corr_leaves) != 923 or corr_tot[0]["students"]["value"] != 923:
            enr_issues.append(("correspondence", "students_mismatch"))
        adv_recs = [r for r in enr["high_school_records"] if r["course"] == "advanced_course"]
        if sum(r["students"]["value"] or 0 for r in adv_recs) != 64:
            enr_issues.append(("advanced_course", "students_mismatch"))
        sec_lo = sum(r["lower_students"]["value"] or 0 for r in enr["secondary_education_reference_records"])
        sec_hi = sum(r["upper_students"]["value"] or 0 for r in enr["secondary_education_reference_records"])
        if sec_lo != enr["official_course_totals"]["secondary_education"]["lower_students"] or sec_hi != enr["official_course_totals"]["secondary_education"]["upper_students"]:
            enr_issues.append(("secondary_education", sec_lo, sec_hi))

        enr_summary["correspondence_students"] = 923
        enr_summary["advanced_course_students"] = 64
        enr_summary["secondary_ed_lower_upper"] = [sec_lo, sec_hi]

        self.record(
            "CHK-ARITH-ENR-01", "arithmetic_reconciliation",
            len(enr_issues) == 0,
            f"R8 (2026-05-01) enrollment reconciles 100% across FT (44,978), PT (1,386), correspondence (923), advanced (64), and secondary ed (1,188/1,144) with zero double-counting",
            {"issues": enr_issues, "summary": enr_summary},
        )

        # ------------------------------------------------------------------
        # 5. Prefectural School Basic Survey Reconciliation (FY2022-FY2025 + R8)
        # ------------------------------------------------------------------
        pbs_issues = []
        for tkey in [
            "admissions_table28_r04_r07",
            "grade_enrollment_full_time_table29_r04_r07",
            "grade_enrollment_part_time_table30_r04_r07",
        ]:
            by_y = defaultdict(list)
            for r in pbs[tkey]:
                by_y[r["fiscal_year"]].append(r)
            for fy, yrecs in sorted(by_y.items()):
                pref = next(r for r in yrecs if r["entity_id"] == "08")
                pub = next(r for r in yrecs if r["entity_id"] == "08-public")
                prv = next(r for r in yrecs if r["entity_id"] == "08-private")
                munis = [r for r in yrecs if r["entity_level"] == "municipality"]
                if len(munis) != 44:
                    pbs_issues.append((tkey, fy, "muni_count", len(munis)))
                num_keys = [k for k, v in pref.items() if isinstance(v, dict) and "value" in v]
                for k in num_keys:
                    pv = pref[k]["value"] or 0
                    pp = (pub[k]["value"] or 0) + (prv[k]["value"] or 0)
                    ms = sum(m[k]["value"] or 0 for m in munis)
                    if pp != pv:
                        pbs_issues.append((tkey, fy, k, "pub+prv!=pref", pp, pv))
                    if ms != pv:
                        pbs_issues.append((tkey, fy, k, "sum_muni!=pref", ms, pv))
                if tkey == "grade_enrollment_full_time_table29_r04_r07":
                    for r in yrecs:
                        if (r["total_male"]["value"] or 0) + (r["total_female"]["value"] or 0) != (r["total_all"]["value"] or 0):
                            pbs_issues.append((tkey, fy, r["entity_id"], "m+f!=all"))
                        gm = sum(r[f"grade{g}_male"]["value"] or 0 for g in (1, 2, 3))
                        gf = sum(r[f"grade{g}_female"]["value"] or 0 for g in (1, 2, 3))
                        if gm != (r["regular_male"]["value"] or 0) or gf != (r["regular_female"]["value"] or 0):
                            pbs_issues.append((tkey, fy, r["entity_id"], "grade_sum!=regular"))
                if tkey == "grade_enrollment_part_time_table30_r04_r07":
                    for r in yrecs:
                        if (r["total_male"]["value"] or 0) + (r["total_female"]["value"] or 0) != (r["total_all"]["value"] or 0):
                            pbs_issues.append((tkey, fy, r["entity_id"], "m+f!=all"))
                        gm = sum(r[f"grade{g}_male"]["value"] or 0 for g in (1, 2, 3, 4))
                        gf = sum(r[f"grade{g}_female"]["value"] or 0 for g in (1, 2, 3, 4))
                        if gm != (r["total_male"]["value"] or 0) or gf != (r["total_female"]["value"] or 0):
                            pbs_issues.append((tkey, fy, r["entity_id"], "grade_sum!=total"))

        # Graduate destinations R4-R7
        by_y_grad = defaultdict(list)
        for r in pbs["graduate_destinations_r04_r07"]:
            by_y_grad[r["fiscal_year"]].append(r)
        for fy, yrecs in sorted(by_y_grad.items()):
            pref = next(r for r in yrecs if r["entity_id"] == "08")
            pub = next(r for r in yrecs if r["entity_id"] == "08-public")
            prv = next(r for r in yrecs if r["entity_id"] == "08-private")
            munis = [r for r in yrecs if r["entity_level"] == "municipality"]
            if (pub["graduates_total"]["value"] or 0) + (prv["graduates_total"]["value"] or 0) != (pref["graduates_total"]["value"] or 0):
                pbs_issues.append(("grad", fy, "pub+prv!=pref"))
            if sum(m["graduates_total"]["value"] or 0 for m in munis) != (pref["graduates_total"]["value"] or 0):
                pbs_issues.append(("grad", fy, "sum_muni!=pref"))
            for r in yrecs:
                gt = r["graduates_total"]["value"] or 0
                mf = (r["graduates_male"]["value"] or 0) + (r["graduates_female"]["value"] or 0)
                esum = sum(v["value"] or 0 for v in r["exclusive_destinations"].values())
                if mf != gt or esum != gt:
                    pbs_issues.append(("grad", fy, r["entity_id"], gt, mf, esum))

        # R8 confirmed HTML check
        r8g = pbs["graduate_destinations_r08_confirmed_pref_total"]
        r8_gt = r8g["graduates_total"]["value"]
        r8_esum = sum(v["value"] or 0 for v in r8g["exclusive_destinations_combined_sex"].values())
        if r8_esum != r8_gt:
            pbs_issues.append(("grad_r08_confirmed", r8_gt, r8_esum))

        self.record(
            "CHK-ARITH-PBS-01", "arithmetic_reconciliation",
            len(pbs_issues) == 0,
            f"Pref School Basic Survey Tables 28/29/30/50-51 (752 records, FY2022-FY2025) + R8 confirmed (21,756 grads) reconcile 100% across public+private, 44 municipalities, sex, grades, and exclusive A-G destinations",
            {"issues": pbs_issues, "r8_confirmed_total": r8_gt, "r8_exclusive_sum": r8_esum},
        )

        # ------------------------------------------------------------------
        # 6. Cross-Source Check: Board Admissions vs Stat Div Table 28 Public
        # ------------------------------------------------------------------
        cross_cap_issues = []
        cross_summary = {}
        t28_pub = {r["fiscal_year"]: r for r in pbs["admissions_table28_r04_r07"] if r["entity_id"] == "08-public"}
        for y in adm["years"]:
            fy = y["fiscal_year"]
            if fy not in t28_pub:
                continue
            ft = y["official_summary_totals"]["full_time_school_table_total"]
            pt = y["official_summary_totals"]["part_time_school_table_total"]
            adm_cap = ft["recruitment_capacity"] + pt["recruitment_capacity"]
            adm_ent = ft["actual_entrants"] + pt["actual_entrants"]
            t28 = t28_pub[fy]
            t28_cap = t28["enrollment_capacity"]["value"]
            t28_ent = (t28["entrants_male"]["value"] or 0) + (t28["entrants_female"]["value"] or 0)
            if adm_cap != t28_cap:
                cross_cap_issues.append((fy, adm_cap, t28_cap))
            cross_summary[fy] = {
                "board_admissions_capacity_ft_plus_pt": adm_cap,
                "stat_table28_public_capacity": t28_cap,
                "capacity_diff": t28_cap - adm_cap,
                "board_admissions_actual_entrants_apr": adm_ent,
                "stat_table28_public_entrants_may1": t28_ent,
                "entrants_date_definition_diff": t28_ent - adm_ent,
            }
        self.record(
            "CHK-CROSS-01", "cross_source_reconciliation",
            len(cross_cap_issues) == 0,
            "Board Admissions (FT+PT) capacity matches Statistics Division Table 28 Public capacity with 0 diff across all 4 overlapping years (FY2022-FY2025); April vs May-1 entrant diffs (+2, -6, -1, +1) documented without conflation",
            cross_summary,
        )

        # ------------------------------------------------------------------
        # 7. MEXT e-Stat Dropout Reconciliation (FY2021-FY2025)
        # ------------------------------------------------------------------
        drp_issues = []
        drp_summary = {}
        for r in drp["records"]:
            fy = r["fiscal_year"]
            enr_v = r["enrolled_apr1_total"]["value"]
            drp_v = r["dropouts_total"]["value"]
            rate_v = r["dropout_rate_pct"]["value"]
            rsum = sum(v["count"]["value"] or 0 for v in r["reasons"].values())
            calc_rate = round(drp_v / enr_v * 100, 1)
            if rsum != drp_v:
                drp_issues.append((fy, "reason_sum!=total", rsum, drp_v))
            if calc_rate != rate_v:
                drp_issues.append((fy, "rate_mismatch", calc_rate, rate_v))
            drp_summary[fy] = {"enrolled_apr1": enr_v, "dropouts": drp_v, "rate_pct": rate_v, "reasons_sum": rsum}
        self.record(
            "CHK-ARITH-DRP-01", "arithmetic_reconciliation",
            len(drp_issues) == 0,
            "MEXT e-Stat Ibaraki dropout totals, rates, and reason breakdowns reconcile 100% across all 5 years (FY2021-FY2025)",
            {"issues": drp_issues, "summary": drp_summary},
        )

        # ------------------------------------------------------------------
        # 8. Value-Status Discipline (0 vs missing vs non-applicable vs source_error)
        # ------------------------------------------------------------------
        status_counts: Counter[str] = Counter()
        status_violations = []

        def scan_obs(obj: Any, path: str) -> None:
            if isinstance(obj, dict):
                if set(obj.keys()) >= {"value", "value_status", "raw_value"}:
                    st = obj["value_status"]
                    val = obj["value"]
                    status_counts[st] += 1
                    if st == "zero" and val != 0:
                        status_violations.append((path, "zero_status_but_non_zero", val))
                    if st == "observed" and (val is None or val == 0):
                        status_violations.append((path, "observed_status_but_null_or_zero", val))
                    if st in ("missing", "not_disclosed", "not_applicable", "not_surveyed", "source_error") and val is not None:
                        status_violations.append((path, f"{st}_but_has_numeric_value", val))
                    return
                for k, v in obj.items():
                    scan_obs(v, f"{path}.{k}")
            elif isinstance(obj, list):
                for idx, v in enumerate(obj):
                    scan_obs(v, f"{path}[{idx}]")

        for name, obj in [("adm", adm), ("enr", enr), ("pbs", pbs), ("drp", drp)]:
            scan_obs(obj, name)

        has_r7_t33_error_recorded = any(e.get("sheet") == "第33表" for e in pbs.get("known_source_errors", []))
        self.record(
            "CHK-STATUS-01", "value_status_discipline",
            len(status_violations) == 0 and has_r7_t33_error_recorded,
            f"All {sum(status_counts.values())} observation cells strictly separate observed / zero / zero_or_not_applicable / missing / not_applicable; R7 Table 33 #REF! preserved as known source_error",
            {"status_distribution": dict(status_counts), "violations": status_violations[:20]},
        )

        # ------------------------------------------------------------------
        # 9. Pseudo-Cohort Structural Verification against Table 29 & 30
        # ------------------------------------------------------------------
        t29_pub = {r["fiscal_year"]: r for r in pbs["grade_enrollment_full_time_table29_r04_r07"] if r["entity_id"] == "08-public"}
        t30_pub = {r["fiscal_year"]: r for r in pbs["grade_enrollment_part_time_table30_r04_r07"] if r["entity_id"] == "08-public"}
        pc_issues = []
        for cgrid in pc["verified_public_full_time_cohort_grids_may1"]:
            fy0 = cgrid["entry_cohort_fy"]
            g = cgrid["observed_grid"]
            for offset, gnum in [(0, 1), (1, 2), (2, 3)]:
                key = f"fy{fy0+offset}_g{gnum}_may1"
                if fy0 + offset in t29_pub:
                    exp = (t29_pub[fy0 + offset][f"grade{gnum}_male"]["value"] or 0) + (t29_pub[fy0 + offset][f"grade{gnum}_female"]["value"] or 0)
                    if g.get(key) != exp:
                        pc_issues.append(("FT", fy0, key, g.get(key), exp))
                else:
                    if g.get(key) is not None:
                        pc_issues.append(("FT", fy0, key, "expected_null_for_unpublished_year", g.get(key)))
        for cgrid in pc["verified_public_part_time_cohort_grids_may1"]:
            fy0 = cgrid["entry_cohort_fy"]
            g = cgrid["observed_grid"]
            for offset, gnum in [(0, 1), (1, 2), (2, 3), (3, 4)]:
                key = f"fy{fy0+offset}_g{gnum}_may1"
                if fy0 + offset in t30_pub:
                    exp = (t30_pub[fy0 + offset][f"grade{gnum}_male"]["value"] or 0) + (t30_pub[fy0 + offset][f"grade{gnum}_female"]["value"] or 0)
                    if g.get(key) != exp:
                        pc_issues.append(("PT", fy0, key, g.get(key), exp))

        self.record(
            "CHK-COHORT-01", "pseudo_cohort_readiness",
            len(pc_issues) == 0,
            "Pseudo-cohort May-1 observed grids match Table 29 (FT grades 1-3) and Table 30 (PT grades 1-4) 100%, with unpublished FY2026 cells kept null and non-conflation prohibitions explicitly encoded",
            {"issues": pc_issues},
        )

        # ------------------------------------------------------------------
        # 10. Deterministic Regeneration Reproducibility (YAML -> JSON/CSV)
        # ------------------------------------------------------------------
        res1 = subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_outputs.py")], capture_output=True, text=True)
        m1 = load_json(GEN_DIR / "manifest.json")
        res2 = subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_outputs.py")], capture_output=True, text=True)
        m2 = load_json(GEN_DIR / "manifest.json")
        repro_ok = (res1.returncode == 0 and res2.returncode == 0 and m1 == m2)
        self.record(
            "CHK-REPRO-01", "reproducibility",
            repro_ok,
            f"Two independent runs of scripts/generate_outputs.py from YAML masters produced 100% byte-identical SHA-256 hashes across {len(m2['generated_json'])} JSON and {len(m2['generated_csv'])} CSV files",
            {"json_count": len(m2["generated_json"]), "csv_count": len(m2["generated_csv"])},
        )

        # ------------------------------------------------------------------
        # 11. v0.2 Derived Statistics & Pseudo-Cohort Verification
        # ------------------------------------------------------------------
        adm_der = load_json(DERIVED_DIR / "json" / "admissions_trends_r04_r08.json")
        pc_der = load_json(DERIVED_DIR / "json" / "pseudo_cohorts_r04_r07.json")
        grad_der = load_json(DERIVED_DIR / "json" / "graduate_destinations_r04_r08.json")
        enr_der = load_json(DERIVED_DIR / "json" / "enrollment_trends_r04_r07.json")
        ov_der = load_json(DERIVED_DIR / "json" / "overview_summary.json")

        # 11a. Regional 3-scheme sums == prefecture admissions totals across all 5 years & 2 courses
        reg_der_issues = []
        pref_adm_map = {(r["fiscal_year"], r["course"]): r for r in adm_der["prefecture_trends"]}
        for scheme in ("pref_5region", "board_search_area", "edu_office_jurisdiction"):
            for fy in (2022, 2023, 2024, 2025, 2026):
                for course in ("full_time", "part_time"):
                    srows = [r for r in adm_der["regional_trends"] if r["region_scheme"] == scheme and r["fiscal_year"] == fy and r["course"] == course]
                    p = pref_adm_map[(fy, course)]
                    if sum(r["recruitment_capacity"] for r in srows) != p["recruitment_capacity"]:
                        reg_der_issues.append([scheme, fy, course, "capacity_sum"])
                    if sum(r["actual_entrants"] for r in srows) != p["actual_entrants"]:
                        reg_der_issues.append([scheme, fy, course, "entrants_sum"])
        # Boundary diff sanity: Hitachiomiya + Daigo FT 2026 > 0
        bdiff_26 = next((b for b in adm_der["regional_boundary_diff_hitachiomiya_daigo"] if b["fiscal_year"] == 2026 and b["course"] == "full_time"), None)
        if not bdiff_26 or bdiff_26["school_count"] <= 0:
            reg_der_issues.append(["boundary_diff_2026_ft_missing", bdiff_26])
        self.record(
            "CHK-DERIVED-01", "derived_statistics",
            len(reg_der_issues) == 0,
            "All 3 official regional schemes sum identically to prefecture admissions totals across FY2022-FY2026 (FT & PT), with Hitachiomiya/Daigo boundary diff quantified",
            {"issues": reg_der_issues, "boundary_diff_2026_ft": bdiff_26},
        )

        # 11b. Pseudo-cohort strict non-conflation & PT G3->G4 withheld
        pc_der_issues = validate_derived_pseudo_cohorts(pc_der)
        self.record(
            "CHK-DERIVED-02", "derived_statistics",
            len(pc_der_issues) == 0,
            "Derived pseudo-cohorts strictly verify explicit key presence, separate null enforcement for PT net_change_g3_to_g4 and level_g4_vs_g1_pct, reject forbidden G4 keys, and keep unpublished FY2026 G3 null",
            {"issues": pc_der_issues, "required_pt_keys": list(PT_REQUIRED_KEYS), "allowed_pt_g4_keys": sorted(ALLOWED_PT_G4_KEYS)},
        )

        # 11c. Graduate destinations exclusive A-G == 100%, R1/R2 non-conflation & official employment ratio match
        grad_der_issues = []
        for grp_name in ("prefecture_combined_5yr_r04_r08", "setter_separated_4yr_r04_r07"):
            for r in grad_der[grp_name]:
                esum = sum(r[k] for k in ("A_university_etc", "B_vocational_spec", "C_vocational_gen", "D_public_training", "E_employed_total", "F_other", "G_unknown_deceased"))
                if esum != r["graduates_total"]:
                    grad_der_issues.append((grp_name, r["fiscal_year"], r["entity_level"], "excl_sum!=total"))
                if r["official_employment_ratio_pct"] is not None:
                    if abs(r["recalculated_employment_ratio_pct"] - r["official_employment_ratio_pct"]) > 0.11:
                        grad_der_issues.append((grp_name, r["fiscal_year"], r["entity_level"], "emp_ratio_mismatch", r["recalculated_employment_ratio_pct"], r["official_employment_ratio_pct"]))
        self.record(
            "CHK-DERIVED-03", "derived_statistics",
            len(grad_der_issues) == 0,
            "Derived graduate destinations keep A-G strictly exclusive (sum==total) and match official employment ratios via (E1+E2+R1+R2)/grads within 0.1%",
            {"issues": grad_der_issues},
        )

        # 11d. Private HS presence detection in 44 municipalities (objective Table28 - Board cap > 0)
        priv_munis_25 = sorted({r["municipality_name"] for r in enr_der["municipal_enrollment_r04_r07"] if r["fiscal_year"] == 2025 and r["private_hs_presence_detected"]})
        self.record(
            "CHK-DERIVED-04", "derived_statistics",
            len(priv_munis_25) == 12,
            f"Municipal public+private mixing detection objectively flagged {len(priv_munis_25)} municipalities with positive private capacity diff in FY2025",
            {"flagged_municipalities_fy2025": priv_munis_25},
        )

        # 11e. Derived school profiles R8 enrollment sums == official course totals
        sp_der = load_json(DERIVED_DIR / "json" / "school_profiles_r04_r08.json")
        sp_ft = sum((s["r8_enrollment_may1"].get("full_time") or {}).get("students", 0) for s in sp_der["schools"] if s.get("r8_enrollment_may1"))
        sp_pt = sum((s["r8_enrollment_may1"].get("part_time") or {}).get("students", 0) for s in sp_der["schools"] if s.get("r8_enrollment_may1"))
        sp_corr = sum((s["r8_enrollment_may1"].get("correspondence") or {}).get("students", 0) for s in sp_der["schools"] if s.get("r8_enrollment_may1"))
        sp_adv = sum((s["r8_enrollment_may1"].get("advanced_course") or {}).get("students", 0) for s in sp_der["schools"] if s.get("r8_enrollment_may1"))
        sp_d2_up = sum((s["r8_enrollment_may1"].get("secondary_education") or {}).get("upper_students", 0) for s in sp_der["schools"] if s.get("r8_enrollment_may1"))
        sp_ok = (sp_ft == 44978 and sp_pt == 1386 and sp_corr == 923 and sp_adv == 64 and sp_d2_up == 1144)
        self.record(
            "CHK-DERIVED-05", "derived_statistics",
            sp_ok,
            f"Derived 102 school profiles R8 enrollment totals reconcile 100% (FT={sp_ft}, PT={sp_pt}, corr={sp_corr}, adv={sp_adv}, D2_upper={sp_d2_up})",
            {"ft": sp_ft, "pt": sp_pt, "correspondence": sp_corr, "advanced": sp_adv, "d2_upper": sp_d2_up},
        )

        # ------------------------------------------------------------------
        # 12. v0.2 Static Site Integrity & Deterministic Reproducibility
        # ------------------------------------------------------------------
        site_issues = []
        for req in ("index.html", "styles.css", "app.js", "data/bundle.json", "data/site_manifest.json"):
            if not (SITE_DIR / req).is_file():
                site_issues.append(f"missing:{req}")
        bundle_txt = (SITE_DIR / "data" / "bundle.json").read_text(encoding="utf-8") if (SITE_DIR / "data" / "bundle.json").is_file() else ""
        if "local_raw_path" in bundle_txt or "sources/raw/" in bundle_txt:
            site_issues.append("raw_path_leaked_in_site_bundle")
        bundle_obj = json.loads(bundle_txt) if bundle_txt else {}
        req_bundle_keys = {"overview", "regions", "classifications", "admissions", "schools", "enrollment", "pseudo_cohorts", "destinations", "dropout", "sources"}
        if not req_bundle_keys.issubset(set(bundle_obj.keys())):
            site_issues.append(f"missing_bundle_keys:{sorted(req_bundle_keys - set(bundle_obj.keys()))}")
        if bundle_obj.get("sources", {}).get("total_sources") != reg["total_sources"]:
            site_issues.append("bundle_source_count_mismatch")
        if bundle_obj.get("schools", {}).get("total_schools") != 102:
            site_issues.append("bundle_school_count_mismatch")

        self.record(
            "CHK-SITE-01", "site_integrity",
            len(site_issues) == 0,
            f"Static Web site bundle contains all required datasets ({reg['total_sources']} sources, 102 schools) with zero raw local file path leaks",
            {"issues": site_issues, "bundle_bytes": len(bundle_txt.encode("utf-8"))},
        )

        # 12b. AUD-01: Master-to-Derived-to-Web Reorganization Note Consistency (record-level, no file-wide co-occurrence false positives)
        reorg_issues = validate_reorganization_consistency(schools, pc_der, bundle_obj, valid_sids)
        self.record(
            "CHK-REORG-01", "reorganization_integrity",
            len(reorg_issues) == 0,
            "Master reorganization links are bidirectional and all derived/Web municipal reorganization notes reference strictly master-linked schools with accurate functional integration wording",
            {"issues": reorg_issues},
        )

        # 12c. AUD-02: Exhaustive Downstream Source ID Verification across data/ and site/
        src_ref_issues, src_ref_meta = validate_downstream_source_ids(ROOT, valid_sids)
        self.record(
            "CHK-SRC-REF-02", "referential_integrity",
            len(src_ref_issues) == 0,
            f"All structured source_id keys ({src_ref_meta['structured_refs_checked']}) and SRC-* text tokens across {src_ref_meta['files_scanned']} data/ and site/ files resolve to registered sources",
            {"issues": src_ref_issues, **src_ref_meta},
        )

        # Deterministic reproducibility for build_statistics.py and build_site.py
        bs1 = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_statistics.py")], capture_output=True, text=True)
        st1 = load_json(DERIVED_DIR / "manifest.json")
        bs2 = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_statistics.py")], capture_output=True, text=True)
        st2 = load_json(DERIVED_DIR / "manifest.json")

        ws1 = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py")], capture_output=True, text=True)
        sm1 = load_json(SITE_DIR / "data" / "site_manifest.json")
        ws2 = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py")], capture_output=True, text=True)
        sm2 = load_json(SITE_DIR / "data" / "site_manifest.json")

        repro_v02_ok = (
            bs1.returncode == 0 and bs2.returncode == 0 and st1 == st2
            and ws1.returncode == 0 and ws2.returncode == 0 and sm1 == sm2
        )
        self.record(
            "CHK-REPRO-02", "reproducibility",
            repro_v02_ok,
            f"Two independent runs of build_statistics.py ({len(st2['derived_json'])} JSON, {len(st2['derived_csv'])} CSV) and build_site.py produced 100% byte-identical SHA-256 hashes",
            {"derived_json": len(st2["derived_json"]), "derived_csv": len(st2["derived_csv"]), "bundle_sha256": sm2["files"]["site/data/bundle.json"]["sha256"]},
        )

        # ------------------------------------------------------------------
        # Final Report Object
        # ------------------------------------------------------------------
        total = len(self.checks)
        passed = sum(1 for c in self.checks if c["status"] == "PASS")
        report = {
            "schema_version": "0.2.0",
            "executed_at": datetime.now(JST).isoformat(timespec="seconds"),
            "executor": "草場まな (Mana Kusaba)",
            "gate": "v0.2 End-to-End Self-Check (YAML Masters + Derived Statistics + Pre-Publication Static Web)",
            "overall_status": "ALL_PASS" if len(self.failures) == 0 else "HAS_FAILURES",
            "summary": {
                "total_checks": total,
                "passed": passed,
                "failed": len(self.failures),
            },
            "failures": self.failures,
            "checks": self.checks,
        }
        AUDIT_DIR.mkdir(parents=True, exist_ok=True)
        out_path = AUDIT_DIR / "self_check_results.yaml"
        out_path.write_text(yaml.safe_dump(report, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return report


def main() -> None:
    checker = SelfChecker()
    report = checker.run_all()
    print(f"SELF-CHECK OVERALL: {report['overall_status']} ({report['summary']['passed']}/{report['summary']['total_checks']} passed)")
    for c in report["checks"]:
        print(f"  [{c['status']}] {c['check_id']}: {c['summary']}")
    if report["summary"]["failed"] > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
