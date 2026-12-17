#!/usr/bin/env python3
"""
Deterministically build the static Web site data bundle (`site/data/bundle.json`)
strictly from YAML masters (`sources/source_registry.yaml`, `data/master/*.yaml`)
and derived statistics (`data/derived/json/*.json`).

NEVER accesses `sources/raw/` and NEVER publishes externally.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
SOURCES_DIR = ROOT / "sources"
MASTER_DIR = ROOT / "data" / "master"
DERIVED_JSON = ROOT / "data" / "derived" / "json"
SITE_DIR = ROOT / "site"
SITE_DATA_DIR = SITE_DIR / "data"


def load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.loads(f.read())


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_site_data() -> dict[str, Any]:
    SITE_DATA_DIR.mkdir(parents=True, exist_ok=True)

    reg = load_yaml(SOURCES_DIR / "source_registry.yaml")
    regions = load_yaml(MASTER_DIR / "regions.yaml")
    classifications = load_yaml(MASTER_DIR / "classifications.yaml")

    overview = load_json(DERIVED_JSON / "overview_summary.json")
    admissions = load_json(DERIVED_JSON / "admissions_trends_r04_r08.json")
    schools = load_json(DERIVED_JSON / "school_profiles_r04_r08.json")
    enrollment = load_json(DERIVED_JSON / "enrollment_trends_r04_r07.json")
    pseudo_cohorts = load_json(DERIVED_JSON / "pseudo_cohorts_r04_r07.json")
    destinations = load_json(DERIVED_JSON / "graduate_destinations_r04_r08.json")
    dropout = load_json(DERIVED_JSON / "dropout_trends_r03_r07.json")

    # Sanitize source registry for Web display (omit internal local_raw_path)
    web_sources = []
    for s in reg["sources"]:
        rr = s.get("rights_and_redistribution") or {}
        web_sources.append({
            "source_id": s["source_id"],
            "title": s["title"],
            "issuer": s["issuer"],
            "category": s["category"],
            "target_years": s.get("target_years") or [],
            "reference_date": s["reference_date"],
            "url": s["url"],
            "pages_or_tables": s["pages_or_tables"],
            "retrieved_at": s["retrieved_at"],
            "availability": s["availability"],
            "rights_status": rr.get("status"),
            "rights_summary": rr.get("summary"),
            "raw_file_redistribution": rr.get("raw_file_redistribution"),
            "notes": s.get("notes"),
        })

    bundle = {
        "schema_version": "0.2.0",
        "generated_from": "data/master/*.yaml + data/derived/json/*.json",
        "overview": overview,
        "regions": {
            "schemes": regions.get("schemes"),
            "municipalities": regions["municipalities"],
        },
        "classifications": {
            "department_unified_mapping": classifications["department_unified_mapping"],
            "anti_conflation_rules": classifications.get("anti_conflation_rules"),
        },
        "admissions": admissions,
        "schools": schools,
        "enrollment": enrollment,
        "pseudo_cohorts": pseudo_cohorts,
        "destinations": destinations,
        "dropout": dropout,
        "sources": {
            "total_sources": len(web_sources),
            "sources": web_sources,
        },
    }

    bundle_path = SITE_DATA_DIR / "bundle.json"
    write_json(bundle_path, bundle)

    site_manifest = {
        "schema_version": "0.2.0",
        "generator": "scripts/build_site.py",
        "files": {
            str(p.relative_to(ROOT)): {"sha256": sha256_file(p), "bytes": p.stat().st_size}
            for p in sorted(SITE_DIR.rglob("*"))
            if p.is_file() and p.name != "site_manifest.json"
        },
    }
    write_json(SITE_DATA_DIR / "site_manifest.json", site_manifest)
    print(f"Built site data bundle: {bundle_path} ({bundle_path.stat().st_size:,} bytes)")
    return site_manifest


if __name__ == "__main__":
    build_site_data()
