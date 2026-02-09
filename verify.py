#!/usr/bin/env python3
"""
verify.py — Offline verification of the extraction + scoring pipeline.

Runs 25 checks across 5 tiers and prints a PASS / WARN / FAIL report.
Exit code 0 if no FAILs, 1 otherwise.
"""

import csv
import json
import math
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants (duplicated from score.py to avoid import coupling)
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
JSON_DIR = BASE_DIR / "data" / "output" / "json"
SCORES_CSV = BASE_DIR / "data" / "output" / "scores.csv"
PEER_CSV = BASE_DIR / "data" / "output" / "peer_comparison.csv"
DETAILS_JSON = BASE_DIR / "data" / "output" / "scoring_details.json"

EXPECTED_COMPANIES = {"Amazon", "BP", "Coca Cola", "ENGIE", "Intel", "Nestle", "Shell", "SSE"}
EXPECTED_YEARS = {2021, 2022, 2023}

COMPANY_NAME_MAP = {
    "The Coca-Cola Company": "Coca Cola",
    "Coca-Cola": "Coca Cola",
    "Nestlé": "Nestle",
}

PEER_GROUPS = {
    "Energy": ["BP", "Shell", "ENGIE", "SSE"],
    "Food & Beverage": ["Coca Cola", "Nestle"],
    "Technology": ["Intel", "Amazon"],
}

COMPANY_TO_PEER = {}
for _grp, _members in PEER_GROUPS.items():
    for _c in _members:
        COMPANY_TO_PEER[_c] = _grp

CURRENCY_TO_USD = {"USD": 1.0, "EUR": 1.10, "CHF": 1.12, "GBP": 1.27}

UNIT_TO_TCO2E = {"MtCO2e": 1e6, "ktCO2e": 1e3, "tCO2e": 1.0}

VALID_CURRENCIES = set(CURRENCY_TO_USD.keys())
VALID_EMISSION_UNITS = set(UNIT_TO_TCO2E.keys())

REQUIRED_TOP_KEYS = {
    "company_name", "sector", "reporting_year",
    "revenue", "employees",
    "scope_1_emissions", "scope_2_emissions_market_based",
    "external_assurance", "ghg_reduction_target", "esg_action_plan_summary",
}
REQUIRED_REVENUE_KEYS = {"value", "unit", "currency"}
REQUIRED_EMPLOYEES_KEYS = {"value"}
REQUIRED_EMISSIONS_KEYS = {"value", "unit"}
REQUIRED_ASSURANCE_KEYS = {"value"}
REQUIRED_TARGET_KEYS = {"target_value", "target_year", "base_year"}
REQUIRED_ACTION_KEYS = {"text"}

STRATEGIC_SUB = ["specificity", "measurability", "market_alignment", "yoy_progress"]
ACTION_SUB = ["concreteness", "feasibility", "target_support"]

# Known data notes for contextualising WARNs
KNOWN_NOTES = {
    "ENGIE_employees": "EQUANS disposal documented in data_notes",
    "Intel_unit": "2023 uses ktCO2e while 2021-2022 use MtCO2e (different report conventions)",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"


def _normalize_name(name):
    return COMPANY_NAME_MAP.get(name, name)


def _load_json_records():
    """Load all JSON records and return list of (path, dict) tuples."""
    records = []
    for p in sorted(JSON_DIR.glob("*.json")):
        with open(p) as f:
            records.append((p, json.load(f)))
    return records


def _load_scores_csv():
    rows = []
    with open(SCORES_CSV, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def _load_peer_csv():
    rows = []
    with open(PEER_CSV, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def _load_details_json():
    with open(DETAILS_JSON) as f:
        return json.load(f)


def _safe_float(val):
    if val is None or val == "":
        return None
    return float(val)


def _normalize_revenue_usd_millions(rev):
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
        val_m = val * 1000
    elif "million" in unit_l:
        val_m = val
    elif "thousand" in unit_l:
        val_m = val / 1000
    else:
        val_m = val / 1e6 if val > 1e6 else val
    return val_m * fx


def _normalize_emissions_tco2e(em):
    if em is None:
        return None
    val = em.get("value")
    unit = em.get("unit") or ""
    if val is None:
        return None
    mult = UNIT_TO_TCO2E.get(unit)
    if mult is None:
        unit_l = unit.lower()
        for k, v in UNIT_TO_TCO2E.items():
            if k.lower() == unit_l:
                mult = v
                break
        if mult is None:
            if "mt" in unit.lower() or "million" in unit.lower():
                mult = 1e6
            elif "kt" in unit.lower() or "thousand" in unit.lower():
                mult = 1e3
            else:
                mult = 1.0
    return val * mult


def _compute_size_weight(rec):
    rev_m = _normalize_revenue_usd_millions(rec.get("revenue"))
    emp_dict = rec.get("employees") or {}
    emp = emp_dict.get("value")
    if rev_m is not None and emp is not None:
        return math.sqrt(rev_m * emp)
    elif rev_m is not None:
        return rev_m
    elif emp is not None:
        return float(emp)
    return None


# ---------------------------------------------------------------------------
# Tier 1: Schema & Completeness
# ---------------------------------------------------------------------------

def check_1_file_count(records):
    """Exactly 24 JSON files exist for 8 companies × 3 years."""
    n = len(records)
    if n == 24:
        return [(PASS, f"Found {n} JSON files (8 companies × 3 years)")]
    return [(FAIL, f"Expected 24 JSON files, found {n}")]


def check_2_json_schema(records):
    """Every record has required keys with correct types."""
    results = []
    ok = True
    for path, rec in records:
        missing = REQUIRED_TOP_KEYS - set(rec.keys())
        if missing:
            results.append((FAIL, f"{path.name}: missing top-level keys {missing}"))
            ok = False
            continue
        # Check nested dicts
        for field, req_keys in [
            ("revenue", REQUIRED_REVENUE_KEYS),
            ("employees", REQUIRED_EMPLOYEES_KEYS),
            ("scope_1_emissions", REQUIRED_EMISSIONS_KEYS),
            ("scope_2_emissions_market_based", REQUIRED_EMISSIONS_KEYS),
            ("external_assurance", REQUIRED_ASSURANCE_KEYS),
            ("ghg_reduction_target", REQUIRED_TARGET_KEYS),
            ("esg_action_plan_summary", REQUIRED_ACTION_KEYS),
        ]:
            sub = rec.get(field)
            if not isinstance(sub, dict):
                results.append((FAIL, f"{path.name}: '{field}' is not a dict"))
                ok = False
            else:
                sub_missing = req_keys - set(sub.keys())
                if sub_missing:
                    results.append((FAIL, f"{path.name}: '{field}' missing keys {sub_missing}"))
                    ok = False
    if ok:
        results.append((PASS, "All 24 records have correct schema"))
    return results


def check_3_company_names(records):
    """After normalization, all names ∈ expected set."""
    results = []
    normalized = set()
    for path, rec in records:
        name = _normalize_name(rec.get("company_name", ""))
        normalized.add(name)
    unexpected = normalized - EXPECTED_COMPANIES
    missing = EXPECTED_COMPANIES - normalized
    if unexpected:
        results.append((FAIL, f"Unexpected company names after normalization: {unexpected}"))
    if missing:
        results.append((FAIL, f"Missing expected companies: {missing}"))
    if not unexpected and not missing:
        results.append((PASS, f"All 8 company names normalize correctly"))
    return results


def check_4_peer_group_coverage(records):
    """Every company maps to a peer group; no orphans."""
    results = []
    orphans = []
    for path, rec in records:
        name = _normalize_name(rec.get("company_name", ""))
        if name not in COMPANY_TO_PEER:
            orphans.append(name)
    if orphans:
        results.append((FAIL, f"Companies without peer group: {set(orphans)}"))
    else:
        results.append((PASS, "All companies map to a peer group"))
    return results


def check_5_null_inventory(records):
    """Print matrix of null vs populated fields per record (informational WARN)."""
    results = []
    fields = [
        ("revenue.value", lambda r: (r.get("revenue") or {}).get("value")),
        ("employees.value", lambda r: (r.get("employees") or {}).get("value")),
        ("scope_1.value", lambda r: (r.get("scope_1_emissions") or {}).get("value")),
        ("scope_2.value", lambda r: (r.get("scope_2_emissions_market_based") or {}).get("value")),
        ("assurance.value", lambda r: (r.get("external_assurance") or {}).get("value")),
        ("target_year", lambda r: (r.get("ghg_reduction_target") or {}).get("target_year")),
    ]
    nulls = []
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        for fname, getter in fields:
            if getter(rec) is None:
                nulls.append(f"{name} {year}: {fname}")
    if nulls:
        results.append((WARN, f"{len(nulls)} null fields across records: " + "; ".join(nulls[:10]) +
                        (f" ... and {len(nulls)-10} more" if len(nulls) > 10 else "")))
    else:
        results.append((PASS, "No null fields in any record"))
    return results


# ---------------------------------------------------------------------------
# Tier 2: Value Sanity
# ---------------------------------------------------------------------------

def check_6_revenue_bounds(records):
    """If populated: value > 0, unit contains 'billion' or 'million', currency valid."""
    results = []
    ok = True
    for path, rec in records:
        rev = rec.get("revenue") or {}
        val = rev.get("value")
        if val is None:
            continue
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        if val <= 0:
            results.append((FAIL, f"{name} {year}: revenue value {val} <= 0"))
            ok = False
        unit = (rev.get("unit") or "").lower()
        if "billion" not in unit and "million" not in unit:
            results.append((FAIL, f"{name} {year}: revenue unit '{rev.get('unit')}' unexpected"))
            ok = False
        currency = rev.get("currency")
        if currency and currency not in VALID_CURRENCIES:
            results.append((FAIL, f"{name} {year}: currency '{currency}' not in {VALID_CURRENCIES}"))
            ok = False
    if ok:
        results.append((PASS, "All populated revenue values are within bounds"))
    return results


def check_7_employee_bounds(records):
    """If populated: 1,000 ≤ value ≤ 5,000,000."""
    results = []
    ok = True
    for path, rec in records:
        emp = (rec.get("employees") or {}).get("value")
        if emp is None:
            continue
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        if emp < 1000 or emp > 5_000_000:
            results.append((FAIL, f"{name} {year}: employees {emp} out of [1000, 5000000]"))
            ok = False
    if ok:
        results.append((PASS, "All populated employee counts are within bounds"))
    return results


def check_8_emissions_bounds(records):
    """If populated: value > 0, unit valid."""
    results = []
    ok = True
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        for field in ["scope_1_emissions", "scope_2_emissions_market_based"]:
            em = rec.get(field) or {}
            val = em.get("value")
            if val is None:
                continue
            if val <= 0:
                results.append((FAIL, f"{name} {year}: {field} value {val} <= 0"))
                ok = False
            unit = em.get("unit")
            if unit and unit not in VALID_EMISSION_UNITS:
                results.append((FAIL, f"{name} {year}: {field} unit '{unit}' not in {VALID_EMISSION_UNITS}"))
                ok = False
    if ok:
        results.append((PASS, "All populated emissions values are within bounds"))
    return results


def check_9_emissions_unit_consistency(records):
    """Flag if same company uses different units across years."""
    results = []
    # Group by company
    company_units = {}
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        for field in ["scope_1_emissions", "scope_2_emissions_market_based"]:
            unit = (rec.get(field) or {}).get("unit")
            if unit:
                company_units.setdefault(name, set()).add((year, field, unit))

    flagged = False
    for company, entries in sorted(company_units.items()):
        units_only = {u for _, _, u in entries}
        if len(units_only) > 1:
            detail = "; ".join(f"{y} {f}={u}" for y, f, u in sorted(entries))
            ctx = KNOWN_NOTES.get(f"{company}_unit", "")
            msg = f"{company} uses mixed units: {units_only} ({detail})"
            if ctx:
                msg += f" — {ctx}"
            results.append((WARN, msg))
            flagged = True
    if not flagged:
        results.append((PASS, "All companies use consistent emission units across years"))
    return results


def check_10_yoy_changes(records):
    """Flag revenue/employees/scope1/scope2 changes > ±30% between consecutive years."""
    results = []
    # Organize by company
    by_company = {}
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        by_company.setdefault(name, {})[year] = rec

    metrics = [
        ("revenue", lambda r: _normalize_revenue_usd_millions(r.get("revenue"))),
        ("employees", lambda r: (r.get("employees") or {}).get("value")),
        ("scope_1", lambda r: _normalize_emissions_tco2e(r.get("scope_1_emissions"))),
        ("scope_2", lambda r: _normalize_emissions_tco2e(r.get("scope_2_emissions_market_based"))),
    ]
    flagged = False
    for company in sorted(by_company.keys()):
        years_data = by_company[company]
        sorted_years = sorted(years_data.keys())
        for i in range(len(sorted_years) - 1):
            y1, y2 = sorted_years[i], sorted_years[i + 1]
            r1, r2 = years_data[y1], years_data[y2]
            for mname, getter in metrics:
                v1 = getter(r1)
                v2 = getter(r2)
                if v1 is not None and v2 is not None and v1 != 0:
                    pct = (v2 - v1) / abs(v1) * 100
                    if abs(pct) > 30:
                        notes = r2.get("data_notes") or ""
                        ctx = f" (data_notes: {notes[:80]}...)" if notes else ""
                        known = KNOWN_NOTES.get(f"{company}_employees", "")
                        if known:
                            ctx = f" — {known}"
                        results.append((WARN, f"{company} {mname} {y1}→{y2}: {pct:+.0f}%{ctx}"))
                        flagged = True
    if not flagged:
        results.append((PASS, "No YoY changes exceed ±30%"))
    return results


def check_11_target_year_logic(records):
    """target_year >= reporting_year and base_year < target_year when populated."""
    results = []
    ok = True
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        target = rec.get("ghg_reduction_target") or {}
        ty = target.get("target_year")
        by = target.get("base_year")
        if ty is not None and ty < year:
            results.append((FAIL, f"{name} {year}: target_year {ty} < reporting_year {year}"))
            ok = False
        if ty is not None and by is not None and by >= ty:
            results.append((FAIL, f"{name} {year}: base_year {by} >= target_year {ty}"))
            ok = False
    if ok:
        results.append((PASS, "All target/base year relationships are valid"))
    return results


def check_12_assurance_type(records):
    """Assurance value is boolean or null, not a string."""
    results = []
    ok = True
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        assurance = (rec.get("external_assurance") or {}).get("value")
        if assurance is not None and not isinstance(assurance, bool):
            results.append((FAIL, f"{name} {year}: assurance value is {type(assurance).__name__} '{assurance}', expected bool or null"))
            ok = False
    if ok:
        results.append((PASS, "All assurance values are boolean or null"))
    return results


# ---------------------------------------------------------------------------
# Tier 3: Score Output Validation
# ---------------------------------------------------------------------------

def check_13_scores_completeness(score_rows):
    """Exactly 24 rows, all companies × years present."""
    results = []
    n = len(score_rows)
    if n != 24:
        results.append((FAIL, f"scores.csv has {n} rows, expected 24"))
        return results
    keys = {(r["company"], int(r["year"])) for r in score_rows}
    expected = {(c, y) for c in EXPECTED_COMPANIES for y in EXPECTED_YEARS}
    missing = expected - keys
    extra = keys - expected
    if missing:
        results.append((FAIL, f"Missing from scores.csv: {missing}"))
    if extra:
        results.append((FAIL, f"Unexpected in scores.csv: {extra}"))
    if not missing and not extra:
        results.append((PASS, "scores.csv has all 24 company-year combinations"))
    return results


def check_14_score_ranges(score_rows):
    """emissions ∈ [0,10], assurance ∈ {0,1,""}, strategic/action ∈ [0,10]."""
    results = []
    ok = True
    for row in score_rows:
        key = f"{row['company']} {row['year']}"
        # Emissions score
        es = row.get("emissions_score", "")
        if es != "":
            v = float(es)
            if v < 0 or v > 10:
                results.append((FAIL, f"{key}: emissions_score {v} out of [0,10]"))
                ok = False
        # Assurance score
        a = row.get("assurance_score", "")
        if a not in ("", "0", "1"):
            results.append((FAIL, f"{key}: assurance_score '{a}' not in {{0, 1, empty}}"))
            ok = False
        # Strategic direction
        sd = row.get("strategic_direction_score", "")
        if sd != "":
            v = float(sd)
            if v < 0 or v > 10:
                results.append((FAIL, f"{key}: strategic_direction_score {v} out of [0,10]"))
                ok = False
        # Action plan
        ap = row.get("action_plan_credibility_score", "")
        if ap != "":
            v = float(ap)
            if v < 0 or v > 10:
                results.append((FAIL, f"{key}: action_plan_credibility_score {v} out of [0,10]"))
                ok = False
    if ok:
        results.append((PASS, "All score values are within valid ranges"))
    return results


def check_15_intensity_recalculation(records, score_rows):
    """Recompute combined_intensity; match within 0.1 tolerance."""
    results = []
    # Build lookup from JSON records
    rec_lookup = {}
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        rec_lookup[(name, year)] = rec

    ok = True
    checked = 0
    for row in score_rows:
        company = row["company"]
        year = int(row["year"])
        csv_ci = _safe_float(row.get("combined_intensity", ""))
        csv_sw = _safe_float(row.get("size_weight", ""))
        csv_s1 = _safe_float(row.get("scope_1_tco2e", ""))
        csv_s2 = _safe_float(row.get("scope_2_tco2e", ""))

        # Recompute from JSON
        rec = rec_lookup.get((company, year))
        if rec is None:
            continue
        s1 = _normalize_emissions_tco2e(rec.get("scope_1_emissions"))
        s2 = _normalize_emissions_tco2e(rec.get("scope_2_emissions_market_based"))
        sw = _compute_size_weight(rec)

        if s1 is not None and s2 is not None and sw is not None and sw > 0:
            recomputed_ci = (s1 + s2) / sw
            if csv_ci is not None:
                diff = abs(recomputed_ci - csv_ci)
                if diff > 0.1:
                    results.append((FAIL, f"{company} {year}: combined_intensity recomputed={recomputed_ci:.4f} vs csv={csv_ci:.4f} (diff={diff:.4f})"))
                    ok = False
                else:
                    checked += 1
            # Also verify scope tco2e values
            if csv_s1 is not None:
                diff_s1 = abs(s1 - csv_s1)
                if diff_s1 > 1.0:
                    results.append((FAIL, f"{company} {year}: scope_1_tco2e recomputed={s1:.1f} vs csv={csv_s1:.1f}"))
                    ok = False
            if csv_s2 is not None:
                diff_s2 = abs(s2 - csv_s2)
                if diff_s2 > 1.0:
                    results.append((FAIL, f"{company} {year}: scope_2_tco2e recomputed={s2:.1f} vs csv={csv_s2:.1f}"))
                    ok = False
    if ok:
        results.append((PASS, f"Intensity recalculation matches for {checked} records"))
    return results


def check_16_peer_ranking_order(peer_rows):
    """In peer_comparison.csv, rows within each group are sorted by composite descending."""
    results = []
    ok = True
    groups = {}
    for row in peer_rows:
        grp = row["peer_group"]
        comp = _safe_float(row.get("composite_score", ""))
        groups.setdefault(grp, []).append((row["company"], comp))

    for grp, entries in sorted(groups.items()):
        scores = [s for _, s in entries if s is not None]
        for i in range(len(scores) - 1):
            if scores[i] < scores[i + 1]:
                results.append((FAIL, f"Peer group '{grp}': not sorted by composite descending ({entries})"))
                ok = False
                break
    if ok:
        results.append((PASS, "Peer comparison rows are sorted by composite descending within each group"))
    return results


def check_17_details_structure(details):
    """8 companies, each with strategic_direction and action_plan_credibility sub-scores."""
    results = []
    ok = True
    companies = set(details.keys())
    if companies != EXPECTED_COMPANIES:
        missing = EXPECTED_COMPANIES - companies
        extra = companies - EXPECTED_COMPANIES
        if missing:
            results.append((FAIL, f"scoring_details.json missing companies: {missing}"))
        if extra:
            results.append((FAIL, f"scoring_details.json unexpected companies: {extra}"))
        ok = False

    for company, data in details.items():
        # strategic_direction
        sd = data.get("strategic_direction")
        if not isinstance(sd, dict):
            results.append((FAIL, f"{company}: strategic_direction is not a dict"))
            ok = False
            continue
        for sub in STRATEGIC_SUB:
            s = sd.get(sub)
            if not isinstance(s, dict) or "score" not in s or "explanation" not in s:
                results.append((FAIL, f"{company}: strategic_direction.{sub} malformed"))
                ok = False
            elif not isinstance(s["score"], (int, float)):
                results.append((FAIL, f"{company}: strategic_direction.{sub}.score is not numeric"))
                ok = False
            elif not isinstance(s["explanation"], str):
                results.append((FAIL, f"{company}: strategic_direction.{sub}.explanation is not a string"))
                ok = False
        if "overall" not in sd:
            results.append((FAIL, f"{company}: strategic_direction missing 'overall'"))
            ok = False

        # action_plan_credibility
        ap = data.get("action_plan_credibility")
        if not isinstance(ap, dict):
            results.append((FAIL, f"{company}: action_plan_credibility is not a dict"))
            ok = False
            continue
        for sub in ACTION_SUB:
            s = ap.get(sub)
            if not isinstance(s, dict) or "score" not in s or "explanation" not in s:
                results.append((FAIL, f"{company}: action_plan_credibility.{sub} malformed"))
                ok = False
            elif not isinstance(s["score"], (int, float)):
                results.append((FAIL, f"{company}: action_plan_credibility.{sub}.score is not numeric"))
                ok = False
            elif not isinstance(s["explanation"], str):
                results.append((FAIL, f"{company}: action_plan_credibility.{sub}.explanation is not a string"))
                ok = False
        if "overall" not in ap:
            results.append((FAIL, f"{company}: action_plan_credibility missing 'overall'"))
            ok = False
    if ok:
        results.append((PASS, "scoring_details.json has correct structure for all 8 companies"))
    return results


def check_18_llm_overall_mean(details):
    """Verify overall = mean of sub-scores within ±0.1 tolerance."""
    results = []
    ok = True
    for company, data in sorted(details.items()):
        # Strategic direction
        sd = data.get("strategic_direction", {})
        sub_scores = [sd.get(s, {}).get("score") for s in STRATEGIC_SUB]
        overall = sd.get("overall")
        if all(s is not None for s in sub_scores) and overall is not None:
            expected = sum(sub_scores) / len(sub_scores)
            if abs(expected - overall) > 0.1:
                results.append((FAIL, f"{company}: strategic_direction overall {overall} != mean {expected:.2f}"))
                ok = False

        # Action plan
        ap = data.get("action_plan_credibility", {})
        sub_scores = [ap.get(s, {}).get("score") for s in ACTION_SUB]
        overall = ap.get("overall")
        if all(s is not None for s in sub_scores) and overall is not None:
            expected = sum(sub_scores) / len(sub_scores)
            if abs(expected - overall) > 0.1:
                results.append((FAIL, f"{company}: action_plan overall {overall} != mean {expected:.2f}"))
                ok = False
    if ok:
        results.append((PASS, "All LLM overall scores match mean of sub-scores (±0.1)"))
    return results


# ---------------------------------------------------------------------------
# Tier 4: Cross-file Consistency
# ---------------------------------------------------------------------------

def check_19_key_alignment(records, score_rows):
    """Every company_year in JSONs appears in scores.csv and vice versa."""
    results = []
    json_keys = set()
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        json_keys.add((name, year))
    csv_keys = {(r["company"], int(r["year"])) for r in score_rows}
    only_json = json_keys - csv_keys
    only_csv = csv_keys - json_keys
    if only_json:
        results.append((FAIL, f"In JSON but not in scores.csv: {only_json}"))
    if only_csv:
        results.append((FAIL, f"In scores.csv but not in JSON: {only_csv}"))
    if not only_json and not only_csv:
        results.append((PASS, "JSON records and scores.csv keys are perfectly aligned"))
    return results


def check_20_assurance_match(records, score_rows):
    """JSON external_assurance.value agrees with scores.csv assurance_score."""
    results = []
    ok = True
    rec_lookup = {}
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        year = rec["reporting_year"]
        rec_lookup[(name, year)] = rec

    for row in score_rows:
        company = row["company"]
        year = int(row["year"])
        csv_a = row.get("assurance_score", "")
        rec = rec_lookup.get((company, year))
        if rec is None:
            continue
        json_a = (rec.get("external_assurance") or {}).get("value")
        # Convert JSON bool to expected CSV value
        if json_a is True:
            expected = "1"
        elif json_a is False:
            expected = "0"
        else:
            expected = ""
        if csv_a != expected:
            results.append((FAIL, f"{company} {year}: JSON assurance={json_a} → expected csv='{expected}', got csv='{csv_a}'"))
            ok = False
    if ok:
        results.append((PASS, "Assurance values match between JSON and scores.csv"))
    return results


def check_21_llm_score_match(details, score_rows):
    """scoring_details.json overall values match scores.csv strategic/action columns."""
    results = []
    ok = True
    for row in score_rows:
        company = row["company"]
        csv_sd = _safe_float(row.get("strategic_direction_score", ""))
        csv_ap = _safe_float(row.get("action_plan_credibility_score", ""))
        detail = details.get(company)
        if detail is None:
            continue
        json_sd = detail.get("strategic_direction", {}).get("overall")
        json_ap = detail.get("action_plan_credibility", {}).get("overall")
        if csv_sd is not None and json_sd is not None:
            if abs(csv_sd - json_sd) > 0.01:
                results.append((FAIL, f"{company}: strategic csv={csv_sd} vs json={json_sd}"))
                ok = False
        if csv_ap is not None and json_ap is not None:
            if abs(csv_ap - json_ap) > 0.01:
                results.append((FAIL, f"{company}: action csv={csv_ap} vs json={json_ap}"))
                ok = False
    if ok:
        results.append((PASS, "LLM scores in scoring_details.json match scores.csv"))
    return results


# ---------------------------------------------------------------------------
# Tier 5: Domain Heuristics
# ---------------------------------------------------------------------------

def check_22_energy_highest_emissions(records):
    """Energy companies' average scope 1 > other sectors' average."""
    results = []
    energy_vals = []
    other_vals = []
    for path, rec in records:
        name = _normalize_name(rec["company_name"])
        s1 = _normalize_emissions_tco2e(rec.get("scope_1_emissions"))
        if s1 is None:
            continue
        if COMPANY_TO_PEER.get(name) == "Energy":
            energy_vals.append(s1)
        else:
            other_vals.append(s1)
    if energy_vals and other_vals:
        avg_energy = sum(energy_vals) / len(energy_vals)
        avg_other = sum(other_vals) / len(other_vals)
        if avg_energy > avg_other:
            results.append((PASS, f"Energy avg scope 1 ({avg_energy/1e6:.1f} MtCO2e) > others ({avg_other/1e6:.1f} MtCO2e)"))
        else:
            results.append((FAIL, f"Energy avg scope 1 ({avg_energy/1e6:.1f} MtCO2e) <= others ({avg_other/1e6:.1f} MtCO2e)"))
    else:
        results.append((WARN, "Insufficient data to compare energy vs other sectors"))
    return results


def check_23_shell_worst_energy(peer_rows):
    """Shell at or near bottom of Energy peer group for emissions score."""
    results = []
    energy = []
    for row in peer_rows:
        if row["peer_group"] == "Energy":
            ep = _safe_float(row.get("emissions_percentile", ""))
            energy.append((row["company"], ep))
    shell_entry = [(c, p) for c, p in energy if c == "Shell"]
    if not shell_entry:
        results.append((WARN, "Shell not found in Energy peer group"))
        return results
    shell_pct = shell_entry[0][1]
    if shell_pct is not None and shell_pct <= 10:
        results.append((PASS, f"Shell emissions percentile = {shell_pct} (lowest in Energy group)"))
    elif shell_pct is not None and shell_pct <= 33.4:
        results.append((PASS, f"Shell emissions percentile = {shell_pct} (near bottom of Energy group)"))
    else:
        results.append((WARN, f"Shell emissions percentile = {shell_pct} (not at bottom of Energy group)"))
    return results


def check_24_assurance_near_universal(records):
    """≥75% of records have assurance=true."""
    results = []
    total = 0
    assured = 0
    for path, rec in records:
        total += 1
        val = (rec.get("external_assurance") or {}).get("value")
        if val is True:
            assured += 1
    pct = assured / total * 100 if total > 0 else 0
    if pct >= 75:
        results.append((PASS, f"{assured}/{total} records ({pct:.0f}%) have external assurance"))
    else:
        results.append((WARN, f"Only {assured}/{total} records ({pct:.0f}%) have external assurance (expected ≥75%)"))
    return results


def check_25_score_spread(details):
    """Each LLM dimension has range ≥ 2.0 across companies."""
    results = []
    ok = True
    dimensions = [
        ("strategic_direction", "overall"),
        ("action_plan_credibility", "overall"),
    ]
    for dim, key in dimensions:
        vals = []
        for company, data in details.items():
            v = data.get(dim, {}).get(key)
            if v is not None:
                vals.append(v)
        if vals:
            spread = max(vals) - min(vals)
            if spread < 2.0:
                results.append((FAIL, f"{dim}.{key} spread = {spread:.1f} (< 2.0), values look identical"))
                ok = False
    # Also check sub-scores
    for sub in STRATEGIC_SUB:
        vals = [d.get("strategic_direction", {}).get(sub, {}).get("score")
                for d in details.values() if d.get("strategic_direction", {}).get(sub, {}).get("score") is not None]
        if vals:
            spread = max(vals) - min(vals)
            if spread < 2.0:
                results.append((WARN, f"strategic_direction.{sub} spread = {spread:.1f} (< 2.0)"))
                ok = False
    for sub in ACTION_SUB:
        vals = [d.get("action_plan_credibility", {}).get(sub, {}).get("score")
                for d in details.values() if d.get("action_plan_credibility", {}).get(sub, {}).get("score") is not None]
        if vals:
            spread = max(vals) - min(vals)
            if spread < 2.0:
                results.append((WARN, f"action_plan_credibility.{sub} spread = {spread:.1f} (< 2.0)"))
                ok = False
    if ok:
        results.append((PASS, "All LLM score dimensions have sufficient spread (≥ 2.0)"))
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 70)
    print("  VERIFICATION REPORT — ESG Extraction & Scoring Pipeline")
    print("=" * 70)
    print()

    # Load data
    records = _load_json_records()
    score_rows = _load_scores_csv()
    peer_rows = _load_peer_csv()
    details = _load_details_json()

    all_results = []

    checks = [
        # Tier 1: Schema & Completeness
        ("Tier 1: Schema & Completeness", [
            ("1.  File count", lambda: check_1_file_count(records)),
            ("2.  JSON schema", lambda: check_2_json_schema(records)),
            ("3.  Company name normalization", lambda: check_3_company_names(records)),
            ("4.  Peer group coverage", lambda: check_4_peer_group_coverage(records)),
            ("5.  Null inventory", lambda: check_5_null_inventory(records)),
        ]),
        # Tier 2: Value Sanity
        ("Tier 2: Value Sanity", [
            ("6.  Revenue bounds", lambda: check_6_revenue_bounds(records)),
            ("7.  Employee bounds", lambda: check_7_employee_bounds(records)),
            ("8.  Emissions bounds", lambda: check_8_emissions_bounds(records)),
            ("9.  Emissions unit consistency", lambda: check_9_emissions_unit_consistency(records)),
            ("10. YoY change flags", lambda: check_10_yoy_changes(records)),
            ("11. Target year logic", lambda: check_11_target_year_logic(records)),
            ("12. Assurance type", lambda: check_12_assurance_type(records)),
        ]),
        # Tier 3: Score Output Validation
        ("Tier 3: Score Output Validation", [
            ("13. scores.csv completeness", lambda: check_13_scores_completeness(score_rows)),
            ("14. Score ranges", lambda: check_14_score_ranges(score_rows)),
            ("15. Intensity recalculation", lambda: check_15_intensity_recalculation(records, score_rows)),
            ("16. Peer ranking order", lambda: check_16_peer_ranking_order(peer_rows)),
            ("17. scoring_details.json structure", lambda: check_17_details_structure(details)),
            ("18. LLM overall = mean of sub-scores", lambda: check_18_llm_overall_mean(details)),
        ]),
        # Tier 4: Cross-file Consistency
        ("Tier 4: Cross-file Consistency", [
            ("19. Key alignment", lambda: check_19_key_alignment(records, score_rows)),
            ("20. Assurance match", lambda: check_20_assurance_match(records, score_rows)),
            ("21. LLM score match", lambda: check_21_llm_score_match(details, score_rows)),
        ]),
        # Tier 5: Domain Heuristics
        ("Tier 5: Domain Heuristics", [
            ("22. Energy sector highest emissions", lambda: check_22_energy_highest_emissions(records)),
            ("23. Shell worst in energy group", lambda: check_23_shell_worst_energy(peer_rows)),
            ("24. Assurance near-universal", lambda: check_24_assurance_near_universal(records)),
            ("25. Score spread", lambda: check_25_score_spread(details)),
        ]),
    ]

    for tier_name, tier_checks in checks:
        print(f"--- {tier_name} ---")
        for check_name, check_fn in tier_checks:
            results = check_fn()
            for status, msg in results:
                tag = f"[{status}]"
                print(f"  {tag:6s} {check_name}: {msg}")
                all_results.append((status, check_name, msg))
        print()

    # Summary
    n_pass = sum(1 for s, _, _ in all_results if s == PASS)
    n_warn = sum(1 for s, _, _ in all_results if s == WARN)
    n_fail = sum(1 for s, _, _ in all_results if s == FAIL)

    print("=" * 70)
    print(f"  SUMMARY: {n_pass} passed, {n_warn} warnings, {n_fail} failures")
    print("=" * 70)

    if n_fail > 0:
        print("\nFailed checks:")
        for status, name, msg in all_results:
            if status == FAIL:
                print(f"  [FAIL] {name}: {msg}")
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
