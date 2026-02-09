"""Convert extraction + verification JSONs into the frontend database format.

Reads per-company extraction and verification files from data/raw/{company}/
and produces a single frontend-ready JSON file per company (and a combined
database.json) that the backend server can serve directly.

Target format per company:
{
    "name": "Shell PLC",
    "years": [
        {
            "year": 2021,
            "scope1": {
                "value": 680000, "unit": "tCO2e",
                "sourceName": "Shell_2021_p42",
                "evidence": "data/raw/shell/evidence/shell_2021/evidence_shell_2021_scope_1_emissions_p42.png"
            },
            "scope2": { ... same structure ... },
            "assurance": { "value": true, "sourceName": "Shell_2021_p58", "evidence": "..." },
            "targets": [
                {
                    "type": "scope1", "description": "30% reduction ...",
                    "reductionPercent": 30, "targetYear": 2030,
                    "baseYear": 2019, "baseEmissions": null,
                    "sourceName": "Shell_2021_p14", "evidence": "..."
                }
            ],
            "actionPlan": { "value": "...", "sourceName": "Shell_2021_p22", "evidence": "..." },
            "verification": { ... summary of verification status ... }
        }
    ]
}

Usage:
    # Convert all companies
    python src/extraction/convert_to_frontend.py

    # Convert a single company
    python src/extraction/convert_to_frontend.py --company Amazon
"""

import json
import logging
import os
import re
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def parse_target_string(target_text: str) -> dict:
    """Parse a free-text target description into structured fields.

    Handles common patterns like:
    - "30% reduction in Scope 1 emissions by 2030"
    - "Net zero emissions by 2050"
    - "Carbon neutral by 2040"
    - "50% reduction by 2030 from 2019 baseline"
    - "Reduce absolute Scope 1 and 2 GHG emissions 25% by 2025"

    Args:
        target_text: The raw target description string.

    Returns:
        Dict with parsed fields: type, reductionPercent, description.
    """
    text_lower = target_text.lower()
    result = {
        "description": target_text,
        "reductionPercent": None,
        "type": "other",
    }

    # Detect net-zero / carbon-neutral targets
    if any(phrase in text_lower for phrase in ["net zero", "net-zero", "carbon neutral"]):
        result["reductionPercent"] = 100
        result["type"] = "net_zero"
        return result

    # Try to extract percentage from the target string
    # Matches patterns like "30%", "30 percent", "30 per cent"
    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per\s*cent)", text_lower)
    if pct_match:
        result["reductionPercent"] = float(pct_match.group(1))
        result["type"] = "percentage_reduction"

    # Detect scope type from the text
    if "scope 1" in text_lower and "scope 2" in text_lower:
        result["type"] = "scope1_and_scope2"
    elif "scope 1" in text_lower:
        result["type"] = "scope1"
    elif "scope 2" in text_lower:
        result["type"] = "scope2"

    return result


def convert_targets(targets_data: dict | None) -> list[dict]:
    """Convert extraction targets into the frontend format.

    The extraction format stores targets as:
        {"value": [{"target": "30% reduction", "target_year": 2030, "base_year": 2019}], ...}

    The frontend expects:
        [{"type": "scope1", "reductionPercent": 30, "targetYear": 2030,
          "baseYear": 2019, "baseEmissions": null, "description": "..."}]

    Args:
        targets_data: The targets field from the extraction JSON.

    Returns:
        List of frontend-formatted target dicts.
    """
    if not targets_data or targets_data.get("value") is None:
        return []

    raw_targets = targets_data["value"]
    if not isinstance(raw_targets, list):
        raw_targets = [raw_targets]

    frontend_targets = []
    for raw in raw_targets:
        target_text = raw.get("target", "")
        parsed = parse_target_string(target_text)

        frontend_target = {
            "type": parsed["type"],
            "description": parsed["description"],
            "reductionPercent": parsed["reductionPercent"],
            "targetYear": raw.get("target_year"),
            "baseYear": raw.get("base_year"),
            # baseEmissions is not available from extraction;
            # set to null so the frontend knows it's missing
            "baseEmissions": None,
        }
        frontend_targets.append(frontend_target)

    return frontend_targets


def get_field_evidence(field_key: str, verification_data: dict | None) -> str | None:
    """Get the verification evidence PNG path for a specific field.

    The verification step creates a highlighted PNG for each field it checks.
    This function looks up that PNG path from the reactive validation results.

    Args:
        field_key: The extraction field name (e.g. "scope_1_emissions").
        verification_data: The full verification JSON (may be None).

    Returns:
        Path to the evidence PNG, or None if not available.
    """
    if not verification_data:
        return None

    reactive = verification_data.get("reactive_validation", {}).get("results", {})
    result = reactive.get(field_key, {})
    png_path = result.get("evidence_png")

    if png_path and os.path.exists(png_path):
        return png_path
    return None


def build_verification_summary(verification_data: dict | None) -> dict | None:
    """Build a compact verification summary for the frontend.

    Extracts the key quality indicators from the full verification report
    so the frontend can show trust/confidence indicators.

    Args:
        verification_data: The full verification JSON (may be None).

    Returns:
        Compact summary dict, or None if no verification data.
    """
    if not verification_data:
        return None

    verdict = verification_data.get("overall_verdict", {})
    reactive = verification_data.get("reactive_validation", {}).get("summary", {})

    return {
        "qualityScore": verdict.get("quality_score"),
        "recommendation": verdict.get("recommendation"),
        "reactiveAccuracy": reactive.get("accuracy_rate"),
        "fieldsConfirmed": reactive.get("confirmed", 0),
        "fieldsChecked": reactive.get("total_fields_checked", 0),
        "criticalIssues": verdict.get("critical_issues_count", 0),
    }


def build_source_name(company: str, year: int, page_number: int | None) -> str | None:
    """Build a human-readable source reference like 'Amazon_2021_p14'.

    Args:
        company: Company name (e.g. "Amazon").
        year: Report year (e.g. 2021).
        page_number: Page number in the PDF (1-indexed), or None.

    Returns:
        Source name string, or None if page_number is missing.
    """
    if page_number is None:
        return None
    clean_company = company.replace(" ", "_")
    return f"{clean_company}_{year}_p{page_number}"


def get_field_source_name(field_data: dict | None, company: str, year: int) -> str | None:
    """Extract the source page from a field's data and build a source_name.

    Args:
        field_data: The extraction field dict (e.g. scope_1_emissions).
        company: Company name.
        year: Report year.

    Returns:
        Source name string like 'Amazon_2021_p14', or None.
    """
    if not field_data or not field_data.get("source"):
        return None
    page = field_data["source"].get("page_number")
    return build_source_name(company, year, page)


def convert_single_year(
    extraction_result: dict,
    verification_data: dict | None,
) -> dict:
    """Convert a single year's extraction + verification into frontend format.

    Each field gets its own evidence PNG path directly from the verification
    results, so scope1 has scope1's evidence, scope2 has scope2's evidence, etc.

    Args:
        extraction_result: Full extraction result (with metadata and extracted_data).
        verification_data: Verification JSON for this year (may be None).

    Returns:
        Frontend-formatted year dict.
    """
    data = extraction_result.get("extracted_data")
    if data is None:
        return None

    meta = extraction_result["extraction_metadata"]
    company = meta["company"]
    year = meta["report_year"]

    # Scope 1 - value, unit, source reference, and verification evidence PNG
    scope1_raw = data.get("scope_1_emissions", {})
    scope1 = {
        "value": scope1_raw.get("value"),
        "unit": scope1_raw.get("unit", "tCO2e"),
        "sourceName": get_field_source_name(scope1_raw, company, year),
        "evidence": get_field_evidence("scope_1_emissions", verification_data),
    }

    # Scope 2 (market-based)
    scope2_raw = data.get("scope_2_emissions_market_based", {})
    scope2 = {
        "value": scope2_raw.get("value"),
        "unit": scope2_raw.get("unit", "tCO2e"),
        "sourceName": get_field_source_name(scope2_raw, company, year),
        "evidence": get_field_evidence("scope_2_emissions_market_based", verification_data),
    }

    # Assurance
    assurance_raw = data.get("assurance", {})
    assurance = {
        "value": assurance_raw.get("value", False),
        "sourceName": get_field_source_name(assurance_raw, company, year),
        "evidence": get_field_evidence("assurance", verification_data),
    }

    # Targets (each target gets the shared source + evidence from the targets block)
    targets_raw = data.get("targets", {})
    targets = convert_targets(targets_raw)
    targets_source = get_field_source_name(targets_raw, company, year)
    targets_evidence = get_field_evidence("targets", verification_data)
    for target in targets:
        target["sourceName"] = targets_source
        target["evidence"] = targets_evidence

    # Action plan
    action_plan_raw = data.get("action_plans", {})
    action_plan = {
        "value": action_plan_raw.get("value"),
        "sourceName": get_field_source_name(action_plan_raw, company, year),
        "evidence": get_field_evidence("action_plans", verification_data),
    }

    verification_summary = build_verification_summary(verification_data)

    year_entry = {
        "year": data.get("reporting_year"),
        "scope1": scope1,
        "scope2": scope2,
        "assurance": assurance,
        "targets": targets,
        "actionPlan": action_plan,
        "verification": verification_summary,
    }

    return year_entry


def convert_company(
    company_name: str,
    raw_dir: str,
) -> dict | None:
    """Convert all extraction + verification files for one company.

    Discovers extraction_*.json and verification_*.json files in the
    company's raw output directory and assembles them into the frontend format.

    Args:
        company_name: Display name of the company (e.g. "Amazon").
        raw_dir: Path to data/raw/{company}/ directory.

    Returns:
        Frontend-formatted company dict, or None if no data found.
    """
    raw_path = Path(raw_dir)
    if not raw_path.exists():
        logger.warning("No raw data directory found for %s at %s", company_name, raw_dir)
        return None

    # Find all extraction files
    extraction_files = sorted(raw_path.glob("extraction_*.json"))
    if not extraction_files:
        logger.warning("No extraction files found in %s", raw_dir)
        return None

    years = []
    for ext_file in extraction_files:
        with open(ext_file, "r") as f:
            extraction_result = json.load(f)

        if extraction_result.get("extracted_data") is None:
            continue

        # Find matching verification file
        meta = extraction_result["extraction_metadata"]
        year = meta["report_year"]
        company_slug = company_name.lower().replace(" ", "_")
        verification_filename = f"verification_{company_slug}_{year}.json"
        verification_path = raw_path / verification_filename

        verification_data = None
        if verification_path.exists():
            with open(verification_path, "r") as f:
                verification_data = json.load(f)

        year_entry = convert_single_year(extraction_result, verification_data)
        if year_entry:
            years.append(year_entry)

    if not years:
        logger.warning("No valid year data for %s", company_name)
        return None

    # Sort years chronologically
    years.sort(key=lambda y: y["year"] if y["year"] else 0)

    return {
        "name": company_name,
        "years": years,
    }


def convert_all(
    raw_base_dir: str,
    output_path: str,
    company: str | None = None,
) -> list[dict]:
    """Convert all companies' data into the frontend database format.

    Scans data/raw/ for company directories, converts each, and writes
    the combined result to the output path (typically backend/database.json).

    Args:
        raw_base_dir: Path to data/raw/ directory.
        output_path: Path to write the combined frontend JSON.
        company: Optional single company to convert (converts all if None).

    Returns:
        List of frontend-formatted company dicts.
    """
    raw_base = Path(raw_base_dir)
    if not raw_base.exists():
        logger.error("Raw data directory does not exist: %s", raw_base_dir)
        return []

    all_companies = []
    for company_dir in sorted(raw_base.iterdir()):
        if not company_dir.is_dir():
            continue

        # Derive display name from directory name (e.g. "amazon" -> "Amazon")
        display_name = company_dir.name.replace("_", " ").title()

        # Apply company filter
        if company and display_name.lower() != company.lower():
            continue

        logger.info("Converting %s...", display_name)
        result = convert_company(display_name, str(company_dir))
        if result:
            all_companies.append(result)
            logger.info(
                "Converted %s: %d years of data", display_name, len(result["years"])
            )

    if all_companies:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w") as f:
            json.dump(all_companies, f, indent=2)
        logger.info("Frontend database written to %s (%d companies)", output_path, len(all_companies))

    return all_companies


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Convert extraction + verification JSONs to frontend format"
    )
    parser.add_argument(
        "--company",
        type=str,
        default=None,
        help="Convert a single company (e.g. 'Amazon'). Converts all if omitted.",
    )
    args = parser.parse_args()

    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
    RAW_DIR = str(PROJECT_ROOT / "data" / "raw")
    OUTPUT_PATH = str(PROJECT_ROOT / "backend" / "database.json")

    convert_all(raw_base_dir=RAW_DIR, output_path=OUTPUT_PATH, company=args.company)
