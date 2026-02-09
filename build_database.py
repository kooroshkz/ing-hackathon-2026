#!/usr/bin/env python3
"""
build_database.py — Combine extracted data + scores + targets into the
frontend-expected database.json format.

Reads:
  - data/output/json/*.json          (extracted records)
  - data/output/scores.csv           (scope_1_tco2e, scope_2_tco2e)
  - data/output/targets_structured.json (per-scope targets)

Writes:
  - data/output/database.json
"""

import csv
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
JSON_DIR = BASE_DIR / "data" / "output" / "json"
SCORES_CSV = BASE_DIR / "data" / "output" / "scores.csv"
TARGETS_JSON = BASE_DIR / "data" / "output" / "targets_structured.json"
OUTPUT = BASE_DIR / "data" / "output" / "database.json"

COMPANY_NAME_MAP = {
    "The Coca-Cola Company": "Coca Cola",
    "Coca-Cola": "Coca Cola",
    "Nestlé": "Nestle",
}

# Map canonical names to display names for the frontend
DISPLAY_NAMES = {
    "Amazon": "Amazon",
    "BP": "BP",
    "Coca Cola": "The Coca-Cola Company",
    "ENGIE": "ENGIE",
    "Intel": "Intel",
    "Nestle": "Nestlé",
    "Shell": "Shell PLC",
    "SSE": "SSE PLC",
}

CURRENCY_TO_USD = {"USD": 1.0, "EUR": 1.10, "CHF": 1.12, "GBP": 1.27}


def _normalize_name(name):
    return COMPANY_NAME_MAP.get(name, name)


def _revenue_to_raw_usd(rev):
    """Convert revenue dict to raw USD number (e.g. 261500000000)."""
    if rev is None:
        return None
    val = rev.get("value")
    unit = rev.get("unit") or ""
    currency = rev.get("currency") or "USD"
    if val is None:
        return None
    fx = CURRENCY_TO_USD.get(currency, 1.0)
    unit_l = unit.lower()
    if "billion" in unit_l:
        raw = val * 1e9
    elif "million" in unit_l:
        raw = val * 1e6
    elif "thousand" in unit_l:
        raw = val * 1e3
    else:
        raw = val
    return round(raw * fx)


def main():
    # Load extracted JSON records
    records = {}
    for p in sorted(JSON_DIR.glob("*.json")):
        with open(p) as f:
            rec = json.load(f)
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        records[(name, year)] = rec

    # Load scores.csv for tCO2e values
    tco2e = {}
    with open(SCORES_CSV, newline="") as f:
        for row in csv.DictReader(f):
            key = (row["company"], int(row["year"]))
            tco2e[key] = {
                "scope_1_tco2e": float(row["scope_1_tco2e"]) if row["scope_1_tco2e"] else None,
                "scope_2_tco2e": float(row["scope_2_tco2e"]) if row["scope_2_tco2e"] else None,
            }

    # Load structured targets
    with open(TARGETS_JSON) as f:
        all_targets = json.load(f)

    # Group by company
    companies = {}
    for (name, year), rec in sorted(records.items()):
        companies.setdefault(name, []).append((year, rec))

    # Build output
    database = []
    for name in sorted(companies.keys()):
        company_years = sorted(companies[name], key=lambda x: x[0])
        years_list = []

        for year, rec in company_years:
            key = (name, year)
            target_key = f"{name}_{year}"

            # Scope 1 & 2 in tCO2e
            scores = tco2e.get(key, {})
            s1 = scores.get("scope_1_tco2e")
            s2 = scores.get("scope_2_tco2e")

            scope1 = {"value": round(s1) if s1 is not None else None, "unit": "tCO2e"}
            scope2 = {"value": round(s2) if s2 is not None else None, "unit": "tCO2e"}

            # Assurance
            assurance = (rec.get("external_assurance") or {}).get("value")

            # Targets — strip the description field to match frontend schema
            raw_targets = all_targets.get(target_key, [])
            targets = []
            for t in raw_targets:
                targets.append({
                    "type": t.get("type"),
                    "reductionPercent": t.get("reductionPercent"),
                    "targetYear": t.get("targetYear"),
                    "baseYear": t.get("baseYear"),
                    "baseEmissions": t.get("baseEmissions"),
                })

            # Revenue as raw USD
            revenue = _revenue_to_raw_usd(rec.get("revenue"))

            # Employees
            employees = (rec.get("employees") or {}).get("value")

            # Action plan
            action_plan = (rec.get("esg_action_plan_summary") or {}).get("text")

            year_obj = {
                "year": year,
                "scope1": scope1,
                "scope2": scope2,
                "assurance": assurance,
                "targets": targets,
                "revenue": revenue,
                "employees": employees,
                "actionPlan": action_plan,
            }
            years_list.append(year_obj)

        company_obj = {
            "name": DISPLAY_NAMES.get(name, name),
            "years": years_list,
        }
        database.append(company_obj)

    with open(OUTPUT, "w") as f:
        json.dump(database, f, indent=2)

    print(f"Generated {OUTPUT}")
    print(f"  {len(database)} companies, {sum(len(c['years']) for c in database)} company-year entries")


if __name__ == "__main__":
    main()
