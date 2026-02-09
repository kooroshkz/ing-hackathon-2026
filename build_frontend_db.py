#!/usr/bin/env python3
"""
Build the integrated backend/database.json for the frontend by merging:
  1. data/output/database.json       -- company emissions, targets, action plans
  2. data/output/scoring_details.json -- strategic direction & credibility explanations
  3. data/output/scores.csv           -- numeric scores per company/year
"""

import json
import csv
import os
import math

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
DATABASE_PATH = os.path.join(BASE_DIR, "data", "output", "database.json")
SCORING_DETAILS_PATH = os.path.join(BASE_DIR, "data", "output", "scoring_details.json")
SCORES_CSV_PATH = os.path.join(BASE_DIR, "data", "output", "scores.csv")
OUTPUT_PATH = os.path.join(BASE_DIR, "backend", "database.json")

# ---------------------------------------------------------------------------
# Name mapping  (source name -> (id, display name))
# Keys are every variant that appears across the three files.
# ---------------------------------------------------------------------------
NAME_MAP = {
    # database.json names
    "Amazon":                ("amazon",    "Amazon"),
    "BP":                    ("bp",        "BP"),
    "The Coca-Cola Company": ("coca-cola", "Coca-Cola"),
    "ENGIE":                 ("engie",     "ENGIE"),
    "Intel":                 ("intel",     "Intel"),
    "Nestl\u00e9":           ("nestle",    "Nestl\u00e9"),
    "SSE PLC":               ("sse",       "SSE"),
    "Shell PLC":             ("shell",     "Shell"),
    # scores.csv / scoring_details names
    "Coca Cola":             ("coca-cola", "Coca-Cola"),
    "Nestle":                ("nestle",    "Nestl\u00e9"),
    "SSE":                   ("sse",       "SSE"),
    "Shell":                 ("shell",     "Shell"),
}

# ---------------------------------------------------------------------------
# Color mapping
# ---------------------------------------------------------------------------
COLOR_MAP = {
    "amazon":   "#FF9900",
    "bp":       "#007A33",
    "coca-cola": "#C8102E",
    "engie":    "#009FE3",
    "intel":    "#0071C5",
    "nestle":   "#7B6F63",
    "sse":      "#003366",
    "shell":    "#DD1D21",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def safe_float(val, default=0.0):
    """Convert a value to float; return *default* on None / empty / error."""
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def safe_int(val, default=0):
    if val is None or val == "":
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


def resolve_id(name):
    """Return (id, display) for any known company name variant."""
    entry = NAME_MAP.get(name)
    if entry:
        return entry
    raise KeyError(f"Unknown company name: {name!r}")


def pick_best_target(targets):
    """
    From a list of target dicts, select the single most relevant one.

    Priority:
      1. Prefer type containing 'scope1+2' or 'net_zero'
      2. Prefer non-null reductionPercent
      3. Prefer farthest targetYear
    """
    if not targets:
        return None

    def sort_key(t):
        ttype = (t.get("type") or "").lower()
        # Priority bucket: scope1+2 gets highest (3), absolute (2),
        # net_zero as fallback (1), others (0).
        type_priority = 0
        if "scope1+2" in ttype:
            type_priority = 3
        elif ttype == "absolute":
            type_priority = 2
        elif "net_zero" in ttype:
            type_priority = 1

        has_reduction = 1 if t.get("reductionPercent") is not None else 0
        has_base_year = 1 if t.get("baseYear") is not None else 0
        has_base_emissions = 1 if t.get("baseEmissions") is not None else 0
        target_year = t.get("targetYear") or 0

        return (type_priority, has_base_emissions, has_base_year, has_reduction, target_year)

    best = max(targets, key=sort_key)
    return best


def build_target_output(target):
    """Convert a source target dict into the frontend schema."""
    if target is None:
        return {
            "reductionPercent": 0,
            "targetYear": 0,
            "baseYear": 0,
            "baseEmissions": 0,
            "description": "No target specified",
        }

    reduction = safe_float(target.get("reductionPercent"), 0)
    target_year = safe_int(target.get("targetYear"), 0)
    base_year = safe_int(target.get("baseYear"), 0)
    base_emissions = safe_float(target.get("baseEmissions"), 0)

    ttype = (target.get("type") or "").lower()
    if "net_zero" in ttype:
        description = f"Net zero by {target_year}" if target_year else "Net zero target"
    elif reduction and target_year:
        description = f"{reduction}% reduction by {target_year}"
    elif target_year:
        description = f"Reduction target by {target_year}"
    else:
        description = "Emission reduction target"

    return {
        "reductionPercent": reduction,
        "targetYear": target_year,
        "baseYear": base_year,
        "baseEmissions": base_emissions,
        "description": description,
    }


def build_strategic_explanation(details):
    """
    Combine sub-score explanations for strategic_direction.
    """
    sd = details.get("strategic_direction", {})
    parts = []
    for key, label in [
        ("specificity", "Specificity"),
        ("measurability", "Measurability"),
        ("market_alignment", "Market alignment"),
        ("yoy_progress", "Year-over-year progress"),
    ]:
        sub = sd.get(key, {})
        expl = sub.get("explanation", "")
        if expl:
            parts.append(f"{label}: {expl}")
    return " ".join(parts)


def build_credibility_explanation(details):
    """
    Combine sub-score explanations for action_plan_credibility.
    """
    ap = details.get("action_plan_credibility", {})
    parts = []
    for key, label in [
        ("concreteness", "Concreteness"),
        ("feasibility", "Feasibility"),
        ("target_support", "Target support"),
    ]:
        sub = ap.get(key, {})
        expl = sub.get("explanation", "")
        if expl:
            parts.append(f"{label}: {expl}")
    return " ".join(parts)


def generate_conclusion(overall, sector):
    if overall >= 70:
        sector_note = {
            "Technology": "robust technology-driven sustainability initiatives",
            "Energy": "significant energy transition investments and commitments",
            "Food & Beverage": "comprehensive supply chain sustainability programs",
        }.get(sector, "strong sustainability commitments")
        return (
            f"Strong ESG performer with {sector_note}. "
            "Recommended for green/sustainability-linked financing with favorable terms."
        )
    elif overall >= 50:
        return (
            "Moderate ESG performance. Suitable for sustainability-linked financing "
            "with KPIs tied to emission reduction targets."
        )
    else:
        return (
            "Weak ESG performance with significant transition risk. "
            "Standard financing terms recommended with enhanced monitoring."
        )


# ---------------------------------------------------------------------------
# Load sources
# ---------------------------------------------------------------------------

with open(DATABASE_PATH, "r", encoding="utf-8") as f:
    raw_companies = json.load(f)

with open(SCORING_DETAILS_PATH, "r", encoding="utf-8") as f:
    scoring_details = json.load(f)

with open(SCORES_CSV_PATH, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    scores_rows = list(reader)

# ---------------------------------------------------------------------------
# Index scores.csv by (company_id, year)
# ---------------------------------------------------------------------------

scores_by_id_year = {}
for row in scores_rows:
    cid, _ = resolve_id(row["company"])
    year = int(row["year"])
    scores_by_id_year[(cid, year)] = row

# ---------------------------------------------------------------------------
# Index scoring_details by company_id
# ---------------------------------------------------------------------------

details_by_id = {}
for name, detail in scoring_details.items():
    cid, _ = resolve_id(name)
    details_by_id[cid] = detail

# ---------------------------------------------------------------------------
# Build output
# ---------------------------------------------------------------------------

output = []

for company in raw_companies:
    src_name = company["name"]
    cid, display_name = resolve_id(src_name)
    color = COLOR_MAP[cid]

    # Determine sector from scores.csv (any row for this company)
    sector = "Unknown"
    for row in scores_rows:
        rid, _ = resolve_id(row["company"])
        if rid == cid:
            sector = row["peer_group"]
            break

    # --- Build years array ------------------------------------------------
    years_out = []
    for yr_data in company["years"]:
        year = yr_data["year"]

        scope1_val = safe_float((yr_data.get("scope1") or {}).get("value"), 0)
        scope2_val = safe_float((yr_data.get("scope2") or {}).get("value"), 0)
        assurance = yr_data.get("assurance") if yr_data.get("assurance") is not None else False
        revenue_raw = safe_float(yr_data.get("revenue"), 0)
        revenue_millions = revenue_raw / 1_000_000 if revenue_raw else 0
        employees = safe_int(yr_data.get("employees"), 0)
        action_plan = yr_data.get("actionPlan") or ""

        # Target selection
        targets_src = yr_data.get("targets") or []
        best_target = pick_best_target(targets_src)
        target_out = build_target_output(best_target)

        years_out.append({
            "year": year,
            "scope1": {"value": scope1_val, "unit": "tCO\u2082e"},
            "scope2": {"value": scope2_val, "unit": "tCO\u2082e"},
            "assurance": assurance,
            "target": target_out,
            "revenue": revenue_millions,
            "employees": employees,
            "actionPlan": action_plan,
        })

    # --- Build scores (from 2023 row) ------------------------------------
    latest_row = scores_by_id_year.get((cid, 2023), {})
    details = details_by_id.get(cid, {})

    emission_score = safe_float(latest_row.get("emissions_score"), 0) * 10
    scope1_score = safe_float(latest_row.get("scope1_score"), 0) * 10
    scope2_score = safe_float(latest_row.get("scope2_score"), 0) * 10
    assurance_score_raw = safe_float(latest_row.get("assurance_score"), 0)
    data_reliability = assurance_score_raw == 1

    sd_score = safe_float(latest_row.get("strategic_direction_score"), 0) * 10
    sd_explanation = build_strategic_explanation(details)

    cred_score = safe_float(latest_row.get("action_plan_credibility_score"), 0) * 10
    cred_explanation = build_credibility_explanation(details)

    overall = round(
        emission_score * 0.25
        + sd_score * 0.35
        + cred_score * 0.30
        + (100 if data_reliability else 0) * 0.10
    )

    scores_out = {
        "emission": emission_score,
        "scope1Emission": scope1_score,
        "scope2Emission": scope2_score,
        "dataReliability": data_reliability,
        "strategicDirection": {
            "score": sd_score,
            "explanation": sd_explanation,
        },
        "credibility": {
            "score": cred_score,
            "explanation": cred_explanation,
        },
        "overall": overall,
    }

    conclusion = generate_conclusion(overall, sector)

    output.append({
        "id": cid,
        "name": display_name,
        "sector": sector,
        "color": color,
        "years": years_out,
        "scores": scores_out,
        "conclusion": conclusion,
    })

# ---------------------------------------------------------------------------
# Write output
# ---------------------------------------------------------------------------

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"Wrote {len(output)} companies to {OUTPUT_PATH}")
