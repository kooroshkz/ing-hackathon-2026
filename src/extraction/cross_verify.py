"""Cross-report verification for ESG extractions.

Compares values across multiple years of the SAME company's reports.
ESG reports typically include prior-year comparison data (e.g., a 2023
report shows 2021, 2022, and 2023 values in the same table). This module
cross-references those historical values against the primary extractions
from each year's own report.

Verification logic:
- For each company, build a matrix of (field, year) -> value from:
  (a) Primary extractions (the main value from each year's own report)
  (b) Historical references (prior-year values mentioned in later reports)
- Compare all references to the same (field, year) pair
- Flag mismatches, confirm agreements, note missing data

Missing data handling:
- Missing data is FINE as long as there is no contradiction
- A value present in one report but absent in another = "unverified" (not an error)
- A value present in two reports with DIFFERENT numbers = "mismatch" (flagged)
- A value present in two reports with SAME number = "cross_verified" (strong confidence)
"""

import json
import logging
import os
from collections import defaultdict
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Fields that have numeric values suitable for cross-report comparison
CROSS_VERIFIABLE_FIELDS = ["scope_1_emissions", "scope_2_emissions_market_based"]

# Tolerance for numeric comparison (e.g., 0.01 = 1% difference is acceptable
# due to rounding or restated figures)
NUMERIC_TOLERANCE = 0.02


def _normalize_value(value: float | int | None, unit: str | None) -> float | None:
    """Normalize a numeric value to a common unit for comparison.

    Handles cases where one report says "68 MtCO2e" and another says
    "68000000 tCO2e" - they should match.

    Args:
        value: The numeric value.
        unit: The unit string.

    Returns:
        Normalized value in tCO2e, or None if not parseable.
    """
    if value is None:
        return None

    val = float(value)
    if unit is None:
        return val

    unit_lower = unit.lower().strip()

    # Normalize to base unit (tCO2e)
    if "mt" in unit_lower or "million t" in unit_lower:
        val *= 1_000_000
    elif "kt" in unit_lower or "thousand t" in unit_lower:
        val *= 1_000
    elif "gt" in unit_lower or "billion t" in unit_lower:
        val *= 1_000_000_000

    return val


def _values_match(val_a: float, val_b: float, tolerance: float = NUMERIC_TOLERANCE) -> bool:
    """Check if two numeric values match within tolerance.

    Args:
        val_a: First value.
        val_b: Second value.
        tolerance: Acceptable relative difference (0.02 = 2%).

    Returns:
        True if values match within tolerance.
    """
    if val_a == 0 and val_b == 0:
        return True
    if val_a == 0 or val_b == 0:
        return False
    relative_diff = abs(val_a - val_b) / max(abs(val_a), abs(val_b))
    return relative_diff <= tolerance


def build_value_matrix(extraction_results: list[dict]) -> dict:
    """Build a matrix of all known values per (field, year) from extractions.

    For each extraction, collects:
    - The primary value for the report's own year
    - Any historical_values referencing prior years

    Each entry tracks which report(s) provided the value, enabling
    cross-referencing.

    Args:
        extraction_results: List of extraction results for ONE company.

    Returns:
        Dict structured as:
        {
            "scope_1_emissions": {
                2021: [
                    {"value": 70000000, "unit": "tCO2e", "normalized": 70000000,
                     "source_report_year": 2021, "source_type": "primary",
                     "page": 42, "quote": "..."},
                    {"value": 70000000, "unit": "tCO2e", "normalized": 70000000,
                     "source_report_year": 2023, "source_type": "historical",
                     "page": 42, "quote": "..."},
                ],
                2022: [...],
                2023: [...],
            },
            "scope_2_emissions_market_based": {...}
        }
    """
    matrix = {field: defaultdict(list) for field in CROSS_VERIFIABLE_FIELDS}

    for extraction in extraction_results:
        meta = extraction["extraction_metadata"]
        data = extraction.get("extracted_data")
        if data is None:
            continue

        report_year = meta["report_year"]

        # Add primary values
        for field in CROSS_VERIFIABLE_FIELDS:
            field_data = data.get(field)
            if not field_data or field_data.get("value") is None:
                continue

            source = field_data.get("source", {})
            normalized = _normalize_value(field_data["value"], field_data.get("unit"))

            matrix[field][report_year].append({
                "value": field_data["value"],
                "unit": field_data.get("unit"),
                "normalized": normalized,
                "source_report_year": report_year,
                "source_type": "primary",
                "page_number": source.get("page_number"),
                "exact_quote": source.get("exact_quote"),
                "pdf_path": meta.get("pdf_path"),
            })

        # Add historical values (prior-year references from this report)
        for hist in data.get("historical_values", []):
            field = hist.get("field")
            if field not in CROSS_VERIFIABLE_FIELDS:
                continue

            for_year = hist.get("for_year")
            if for_year is None:
                continue

            source = hist.get("source", {})
            normalized = _normalize_value(hist.get("value"), hist.get("unit"))

            matrix[field][for_year].append({
                "value": hist["value"],
                "unit": hist.get("unit"),
                "normalized": normalized,
                "source_report_year": report_year,
                "source_type": "historical",
                "page_number": source.get("page_number"),
                "exact_quote": source.get("exact_quote"),
                "pdf_path": meta.get("pdf_path"),
            })

    return matrix


def cross_verify_company(extraction_results: list[dict]) -> dict:
    """Run cross-report verification for a single company.

    Compares all values for the same (field, year) across reports.
    Produces a detailed report showing matches, mismatches, and
    unverified values.

    Args:
        extraction_results: List of extraction results for ONE company,
            sorted by year.

    Returns:
        Cross-verification report dict.
    """
    if not extraction_results:
        return {"error": "No extractions to cross-verify"}

    company = extraction_results[0]["extraction_metadata"]["company"]
    years = sorted(set(
        e["extraction_metadata"]["report_year"]
        for e in extraction_results
        if e.get("extracted_data") is not None
    ))

    logger.info("Cross-verifying %s across years: %s", company, years)

    matrix = build_value_matrix(extraction_results)
    field_results = {}

    for field in CROSS_VERIFIABLE_FIELDS:
        field_years = matrix[field]
        year_results = {}

        for year in sorted(field_years.keys()):
            entries = field_years[year]

            if len(entries) == 0:
                year_results[year] = {
                    "status": "no_data",
                    "description": f"No value found for {year}",
                    "entries": [],
                }
                continue

            if len(entries) == 1:
                entry = entries[0]
                year_results[year] = {
                    "status": "unverified",
                    "description": (
                        f"Only one source: {entry['source_type']} from "
                        f"{entry['source_report_year']} report. "
                        f"Cannot cross-verify (this is OK, no contradiction)."
                    ),
                    "value": entry["value"],
                    "unit": entry["unit"],
                    "entries": entries,
                }
                continue

            # Multiple entries - compare them
            normalized_values = [e["normalized"] for e in entries if e["normalized"] is not None]
            if not normalized_values:
                year_results[year] = {
                    "status": "error",
                    "description": "Could not normalize values for comparison",
                    "entries": entries,
                }
                continue

            # Check if all values match
            reference = normalized_values[0]
            all_match = all(_values_match(v, reference) for v in normalized_values)

            if all_match:
                sources = [
                    f"{e['source_type']} from {e['source_report_year']} report (p.{e.get('page_number', '?')})"
                    for e in entries
                ]
                year_results[year] = {
                    "status": "cross_verified",
                    "description": (
                        f"Value confirmed across {len(entries)} sources: "
                        f"{', '.join(sources)}"
                    ),
                    "value": entries[0]["value"],
                    "unit": entries[0]["unit"],
                    "entries": entries,
                    "sources_count": len(entries),
                }
            else:
                # Build mismatch details
                mismatches = []
                for i, entry_a in enumerate(entries):
                    for entry_b in entries[i + 1:]:
                        if not _values_match(entry_a["normalized"], entry_b["normalized"]):
                            diff_pct = abs(entry_a["normalized"] - entry_b["normalized"]) / max(
                                abs(entry_a["normalized"]), abs(entry_b["normalized"])
                            ) * 100
                            mismatches.append({
                                "report_a": {
                                    "source_report_year": entry_a["source_report_year"],
                                    "source_type": entry_a["source_type"],
                                    "value": entry_a["value"],
                                    "unit": entry_a["unit"],
                                    "page": entry_a.get("page_number"),
                                    "pdf_path": entry_a.get("pdf_path"),
                                },
                                "report_b": {
                                    "source_report_year": entry_b["source_report_year"],
                                    "source_type": entry_b["source_type"],
                                    "value": entry_b["value"],
                                    "unit": entry_b["unit"],
                                    "page": entry_b.get("page_number"),
                                    "pdf_path": entry_b.get("pdf_path"),
                                },
                                "difference_percent": round(diff_pct, 2),
                            })

                year_results[year] = {
                    "status": "mismatch",
                    "description": (
                        f"MISMATCH: {len(mismatches)} conflicting value(s) found "
                        f"for {field} in {year}. This needs investigation."
                    ),
                    "entries": entries,
                    "mismatches": mismatches,
                }

        field_results[field] = year_results

    # Build summary
    all_statuses = []
    for field_data in field_results.values():
        for year_data in field_data.values():
            all_statuses.append(year_data["status"])

    cross_verified_count = all_statuses.count("cross_verified")
    mismatch_count = all_statuses.count("mismatch")
    unverified_count = all_statuses.count("unverified")
    no_data_count = all_statuses.count("no_data")
    total = len(all_statuses)

    return {
        "cross_verification_metadata": {
            "company": company,
            "years_compared": years,
            "verification_timestamp": datetime.now(timezone.utc).isoformat(),
        },
        "field_results": field_results,
        "summary": {
            "total_data_points": total,
            "cross_verified": cross_verified_count,
            "mismatches": mismatch_count,
            "unverified": unverified_count,
            "no_data": no_data_count,
            "cross_verification_rate": (
                round(cross_verified_count / max(total - no_data_count, 1), 3)
            ),
            "has_contradictions": mismatch_count > 0,
        },
    }


def cross_verify_all(
    extraction_results: list[dict],
    output_dir: str,
) -> list[dict]:
    """Run cross-report verification for all companies.

    Groups extractions by company, then runs cross-verification
    for each company independently.

    Args:
        extraction_results: All extraction results across all companies.
        output_dir: Directory to save cross-verification reports.

    Returns:
        List of cross-verification reports, one per company.
    """
    # Group by company
    by_company = defaultdict(list)
    for result in extraction_results:
        company = result["extraction_metadata"]["company"]
        by_company[company].append(result)

    reports = []
    for company, company_results in sorted(by_company.items()):
        # Sort by year for consistent ordering
        company_results.sort(key=lambda r: r["extraction_metadata"]["report_year"])

        report = cross_verify_company(company_results)
        reports.append(report)

        # Save report
        company_dir = os.path.join(output_dir, company.lower().replace(" ", "_"))
        os.makedirs(company_dir, exist_ok=True)
        filename = f"cross_verification_{company.lower().replace(' ', '_')}.json"
        output_path = os.path.join(company_dir, filename)
        with open(output_path, "w") as f:
            json.dump(report, f, indent=2)
        logger.info("Saved cross-verification report to %s", output_path)

    return reports


def print_cross_verification_summary(reports: list[dict]):
    """Print a human-readable summary of cross-report verification.

    Args:
        reports: List of cross-verification reports from cross_verify_all().
    """
    print(f"\n{'='*70}")
    print("CROSS-REPORT VERIFICATION SUMMARY")
    print(f"{'='*70}")

    for report in reports:
        meta = report["cross_verification_metadata"]
        summary = report["summary"]

        print(f"\n{'~'*50}")
        print(f"{meta['company']} (years: {', '.join(str(y) for y in meta['years_compared'])})")
        print(f"{'~'*50}")

        print(f"  Data points: {summary['total_data_points']}")
        print(f"  Cross-verified: {summary['cross_verified']} "
              f"(confirmed by multiple reports)")
        print(f"  Unverified: {summary['unverified']} "
              f"(single source, no contradiction)")
        print(f"  Mismatches: {summary['mismatches']} "
              f"(CONFLICTING values found)")
        print(f"  No data: {summary['no_data']}")

        # Show details per field
        for field, year_data in report["field_results"].items():
            print(f"\n  {field}:")
            for year in sorted(year_data.keys()):
                result = year_data[year]
                status = result["status"]

                icon = {
                    "cross_verified": "[OK]",
                    "unverified": "[--]",
                    "mismatch": "[!!]",
                    "no_data": "[  ]",
                    "error": "[ER]",
                }.get(status, "[??]")

                if status == "cross_verified":
                    print(f"    {icon} {year}: {result['value']} {result.get('unit', '')} "
                          f"(confirmed by {result['sources_count']} sources)")
                elif status == "unverified":
                    print(f"    {icon} {year}: {result['value']} {result.get('unit', '')} "
                          f"(single source, OK)")
                elif status == "mismatch":
                    print(f"    {icon} {year}: MISMATCH DETECTED")
                    for mm in result.get("mismatches", []):
                        a = mm["report_a"]
                        b = mm["report_b"]
                        print(f"         {a['source_report_year']} report says: "
                              f"{a['value']} {a.get('unit', '')} (p.{a.get('page', '?')})")
                        print(f"         {b['source_report_year']} report says: "
                              f"{b['value']} {b.get('unit', '')} (p.{b.get('page', '?')})")
                        print(f"         Difference: {mm['difference_percent']:.1f}%")
                elif status == "no_data":
                    print(f"    {icon} {year}: no data")

        # Overall
        if summary["has_contradictions"]:
            print(f"\n  RESULT: [!!] CONTRADICTIONS FOUND - "
                  f"{summary['mismatches']} mismatch(es) need investigation")
        else:
            print(f"\n  RESULT: [OK] No contradictions "
                  f"({summary['cross_verified']} cross-verified, "
                  f"{summary['unverified']} unverified)")

    print(f"\n{'='*70}\n")
