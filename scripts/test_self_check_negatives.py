#!/usr/bin/env python3
"""
Negative / Mutation Tests for AUD-01 (CHK-REORG-01), AUD-02 (CHK-SRC-REF-02),
and AUD-03 (CHK-DERIVED-02) validators in scripts/self_check.py.

Proves that:
1. Each check actually FAILS when target defects are injected (no silent PASS).
2. CHK-REORG-01 does NOT false-positive when two schools merely co-exist in the same file.

Writes structured test log to audit/negative_test_results.yaml without mutating any data files.
"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import self_check as sc  # noqa: E402

JST = timezone(timedelta(hours=9))


def main() -> int:
    reg = sc.load_yaml(ROOT / "sources" / "source_registry.yaml")
    valid_sids = {s["source_id"] for s in reg["sources"]}
    schools_doc = sc.load_yaml(ROOT / "data" / "master" / "schools.yaml")
    pc_der = sc.load_json(ROOT / "data" / "derived" / "json" / "pseudo_cohorts_r04_r07.json")
    bundle_obj = sc.load_json(ROOT / "site" / "data" / "bundle.json")

    cases: list[dict[str, Any]] = []

    def run_case(case_id: str, target_check: str, description: str, expect_fail: bool, issues: list[Any]) -> None:
        detected = len(issues) > 0
        ok = (detected == expect_fail)
        cases.append({
            "case_id": case_id,
            "target_check": target_check,
            "description": description,
            "expected": "DETECT_FAILURE" if expect_fail else "PASS_NO_FALSE_POSITIVE",
            "actual": "DETECTED_FAILURE" if detected else "PASSED",
            "test_status": "PASS" if ok else "FAIL",
            "issue_count": len(issues),
            "sample_issues": [str(x) for x in issues[:3]],
        })

    # --- Baseline sanity (all 3 validators must pass on clean real data) ---
    run_case(
        "NEG-BASE-01", "CHK-DERIVED-02",
        "Clean derived pseudo_cohorts_r04_r07.json passes without issues",
        False, sc.validate_derived_pseudo_cohorts(pc_der),
    )
    run_case(
        "NEG-BASE-02", "CHK-REORG-01",
        "Clean schools.yaml / derived / bundle (where 明野 and 下館第二 co-exist as separate schools in the same files) passes with ZERO false positives",
        False, sc.validate_reorganization_consistency(schools_doc, pc_der, bundle_obj, valid_sids),
    )
    base_src_issues, _ = sc.validate_downstream_source_ids(ROOT, valid_sids)
    run_case(
        "NEG-BASE-03", "CHK-SRC-REF-02",
        "Clean data/ and site/ pass exhaustive source_id reference check",
        False, base_src_issues,
    )

    # --- AUD-03 Negative Tests (CHK-DERIVED-02) ---
    m1 = copy.deepcopy(pc_der)
    del m1["prefecture_part_time_cohorts"][0]["net_change_g3_to_g4"]
    run_case(
        "NEG-AUD03-01", "CHK-DERIVED-02",
        "Missing required key 'net_change_g3_to_g4' must FAIL (no silent .get() pass)",
        True, sc.validate_derived_pseudo_cohorts(m1),
    )

    m2 = copy.deepcopy(pc_der)
    del m2["prefecture_part_time_cohorts"][0]["level_g4_vs_g1_pct"]
    run_case(
        "NEG-AUD03-02", "CHK-DERIVED-02",
        "Missing required key 'level_g4_vs_g1_pct' must FAIL",
        True, sc.validate_derived_pseudo_cohorts(m2),
    )

    m3 = copy.deepcopy(pc_der)
    m3["prefecture_part_time_cohorts"][0]["net_change_g3_to_g4"] = -273
    run_case(
        "NEG-AUD03-03", "CHK-DERIVED-02",
        "Non-null G3->G4 change ('net_change_g3_to_g4': -273) must FAIL",
        True, sc.validate_derived_pseudo_cohorts(m3),
    )

    m4 = copy.deepcopy(pc_der)
    m4["prefecture_part_time_cohorts"][0]["level_g4_vs_g1_pct"] = 18.38
    run_case(
        "NEG-AUD03-04", "CHK-DERIVED-02",
        "Non-null G4/G1 ratio ('level_g4_vs_g1_pct': 18.38) must FAIL (verified independently from G3->G4)",
        True, sc.validate_derived_pseudo_cohorts(m4),
    )

    m5 = copy.deepcopy(pc_der)
    m5["prefecture_part_time_cohorts"][0]["g3_to_g4_status"] = "comparable"
    run_case(
        "NEG-AUD03-05", "CHK-DERIVED-02",
        "Unexpected 'g3_to_g4_status' ('comparable') must FAIL",
        True, sc.validate_derived_pseudo_cohorts(m5),
    )

    m6 = copy.deepcopy(pc_der)
    m6["prefecture_part_time_cohorts"][0]["level_g4_vs_g3_pct"] = 23.53
    run_case(
        "NEG-AUD03-06", "CHK-DERIVED-02",
        "Accidental addition of forbidden metric 'level_g4_vs_g3_pct' must FAIL",
        True, sc.validate_derived_pseudo_cohorts(m6),
    )

    m7 = copy.deepcopy(pc_der)
    m7["prefecture_part_time_cohorts"][0]["net_change_rate_g3_to_g4_pct"] = None
    run_case(
        "NEG-AUD03-07", "CHK-DERIVED-02",
        "Accidental addition of forbidden metric key 'net_change_rate_g3_to_g4_pct' (even if None) must FAIL",
        True, sc.validate_derived_pseudo_cohorts(m7),
    )

    # --- AUD-01 Negative Tests (CHK-REORG-01) ---
    r1 = copy.deepcopy(pc_der)
    for row in r1["municipal_full_time_cohorts_public_private_combined"]:
        if row["jis_code"] == "08227":
            row["reorganization_note"] = "筑西市：明野高校の令和7年度募集停止および下館第二高校への統合予定を含む。"
    run_case(
        "NEG-AUD01-01", "CHK-REORG-01",
        "Injecting historical misstatement ('明野...下館第二高校への統合予定') into Chikusei note must FAIL",
        True, sc.validate_reorganization_consistency(schools_doc, r1, bundle_obj, valid_sids),
    )

    r2 = copy.deepcopy(pc_der)
    for row in r2["municipal_full_time_cohorts_public_private_combined"]:
        if row["jis_code"] == "08227":
            row["reorganization_note"] = "筑西市：明野高校は真壁高校へ令和7年度統合予定。"
    run_case(
        "NEG-AUD01-02", "CHK-REORG-01",
        "Conflating '機能統合' into plain '統合' in Chikusei note must FAIL",
        True, sc.validate_reorganization_consistency(schools_doc, r2, bundle_obj, valid_sids),
    )

    # --- AUD-02 Negative Test (CHK-SRC-REF-02) ---
    with tempfile.TemporaryDirectory(prefix="aud02_neg_") as tmp:
        troot = Path(tmp)
        (troot / "data" / "derived" / "json").mkdir(parents=True)
        bad_ov = {"headline_kpis": [{"id": "kpi-r7-dropout", "source_id": "SRC-MEXT-ESTAT-DROPOUT-R07"}]}
        (troot / "data" / "derived" / "json" / "overview_summary.json").write_text(
            json.dumps(bad_ov, ensure_ascii=False), encoding="utf-8"
        )
        neg_src_issues, _ = sc.validate_downstream_source_ids(troot, valid_sids)
        run_case(
            "NEG-AUD02-01", "CHK-SRC-REF-02",
            "Injecting unregistered 'SRC-MEXT-ESTAT-DROPOUT-R07' into derived overview_summary.json must FAIL",
            True, neg_src_issues,
        )

    all_pass = all(c["test_status"] == "PASS" for c in cases)
    report = {
        "executed_at": datetime.now(JST).isoformat(timespec="seconds"),
        "overall_status": "ALL_PASS" if all_pass else "HAS_FAILURES",
        "summary": {
            "total_cases": len(cases),
            "passed": sum(1 for c in cases if c["test_status"] == "PASS"),
            "failed": sum(1 for c in cases if c["test_status"] != "PASS"),
        },
        "cases": cases,
    }
    out = ROOT / "audit" / "negative_test_results.yaml"
    out.write_text(yaml.safe_dump(report, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"NEGATIVE TESTS OVERALL: {report['overall_status']} ({report['summary']['passed']}/{report['summary']['total_cases']})")
    for c in cases:
        print(f"  [{c['test_status']}] {c['case_id']} ({c['target_check']}): {c['actual']} ({c['issue_count']} issue(s)) - {c['description']}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
