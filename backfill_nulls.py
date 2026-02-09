#!/usr/bin/env python3
"""
backfill_nulls.py — Targeted re-extraction to fill null fields in database.json.

For each company-year, identifies null fields (main data + targets) and sends
a focused prompt to Claude to extract just those missing values from the PDF.

Reads:  data/output/database.json, data/raw/reports/
Writes: data/output/database.json (in-place update)
"""

import json
import os
import sys
import time
from pathlib import Path

import anthropic
import pdfplumber

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw" / "reports"
DB_PATH = BASE_DIR / "data" / "output" / "database.json"

MODEL = "claude-sonnet-4-5-20250929"
MAX_TEXT_CHARS = 140_000

# Map display names back to folder names
DISPLAY_TO_FOLDER = {
    "Amazon": "Amazon",
    "BP": "BP",
    "The Coca-Cola Company": "Coca Cola",
    "ENGIE": "ENGIE",
    "Intel": "Intel",
    "Nestlé": "Nestle",
    "Shell PLC": "Shell",
    "SSE PLC": "SSE",
}

KEYWORDS = [
    "scope 1", "scope 2", "co2", "co2e", "tco2", "ghg", "greenhouse",
    "emissions", "carbon", "revenue", "net sales", "total sales", "turnover",
    "employees", "headcount", "workforce", "assurance", "verified", "verification",
    "target", "reduction", "baseline", "base year", "base line",
    "net zero", "net-zero", "sbti", "science based",
    "2030", "2040", "2045", "2050", "percent", "%",
    "billion", "million", "annual report",
]


def _score_page(text):
    lower = text.lower()
    return sum(1 for kw in KEYWORDS if kw in lower)


def extract_pdf_text(pdf_path):
    all_pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            all_pages.append((i, text))

    scored = [(i, text, _score_page(text)) for i, text in all_pages]
    selected = []
    char_budget = 0
    # Include first 15 pages + all pages with score >= 2
    for i, text, score in scored:
        if score >= 2 or i <= 15:
            chunk = f"\n--- Page {i} ---\n{text}"
            if char_budget + len(chunk) <= MAX_TEXT_CHARS:
                selected.append((i, chunk))
                char_budget += len(chunk)
    selected.sort(key=lambda x: x[0])
    return "\n".join(chunk for _, chunk in selected), len(selected), len(all_pages)


def find_pdf(company_display_name, year):
    folder = DISPLAY_TO_FOLDER.get(company_display_name, company_display_name)
    year_dir = RAW_DIR / folder / str(year)
    if not year_dir.exists():
        return None
    pdfs = list(year_dir.glob("*.pdf"))
    return pdfs[0] if pdfs else None


def identify_nulls(year_data):
    """Return lists of missing main fields and target indices with missing fields."""
    missing_main = []
    if year_data["revenue"] is None:
        missing_main.append("revenue")
    if year_data["employees"] is None:
        missing_main.append("employees")
    if year_data["assurance"] is None:
        missing_main.append("assurance")
    if year_data["scope1"]["value"] is None:
        missing_main.append("scope1")
    if year_data["scope2"]["value"] is None:
        missing_main.append("scope2")

    missing_targets = []
    for i, t in enumerate(year_data["targets"]):
        missing_t = []
        if t["reductionPercent"] is None:
            missing_t.append("reductionPercent")
        if t["baseYear"] is None:
            missing_t.append("baseYear")
        if t["baseEmissions"] is None:
            missing_t.append("baseEmissions")
        if missing_t:
            missing_targets.append((i, t, missing_t))

    return missing_main, missing_targets


def build_prompt(company_name, year, missing_main, missing_targets, text):
    parts = [
        f"You are analyzing the {year} sustainability/annual report of {company_name}.",
        "",
        "I need you to find SPECIFIC missing data points from this report.",
        "Return a JSON object with the found values. Use null ONLY if the value truly cannot be found in the report.",
        "",
    ]

    if missing_main:
        parts.append("## Missing main fields")
        field_descriptions = {
            "revenue": "Total annual revenue/net sales. Return as: {\"value\": <number>, \"currency\": \"USD\"|\"EUR\"|\"GBP\"|\"CHF\", \"unit\": \"billion\"|\"million\"}. Convert to the company's reporting currency.",
            "employees": "Total number of employees/headcount/workforce. Return as a plain integer.",
            "assurance": "Was the sustainability/ESG data externally assured/verified? Return true or false.",
            "scope1": "Scope 1 GHG emissions. Return as: {\"value\": <number>, \"unit\": \"tCO2e\"|\"MtCO2e\"|\"ktCO2e\"}.",
            "scope2": "Scope 2 market-based GHG emissions. Return as: {\"value\": <number>, \"unit\": \"tCO2e\"|\"MtCO2e\"|\"ktCO2e\"}.",
        }
        for f in missing_main:
            parts.append(f"- **{f}**: {field_descriptions[f]}")
        parts.append("")

    if missing_targets:
        parts.append("## Missing target fields")
        parts.append("For each target below, find the missing fields:")
        for i, t, missing_fields in missing_targets:
            desc = f"Target #{i+1}: type={t['type']}"
            if t['targetYear']:
                desc += f", targetYear={t['targetYear']}"
            if t['reductionPercent']:
                desc += f", reductionPercent={t['reductionPercent']}%"
            parts.append(f"- {desc}")
            for mf in missing_fields:
                if mf == "reductionPercent":
                    parts.append(f"  - **reductionPercent**: The percentage reduction target (number, e.g. 25 for 25%)")
                elif mf == "baseYear":
                    parts.append(f"  - **baseYear**: The baseline/reference year for this target (integer, e.g. 2019)")
                elif mf == "baseEmissions":
                    parts.append(f"  - **baseEmissions**: The absolute emissions in the base year in tCO2e (convert from MtCO2e/ktCO2e if needed: 1 MtCO2e = 1000000 tCO2e, 1 ktCO2e = 1000 tCO2e)")
        parts.append("")

    parts.append("## Response format")
    parts.append("Return ONLY a JSON object like this:")
    parts.append("```json")
    parts.append("{")
    if missing_main:
        parts.append('  "main": { "<field>": <value>, ... },')
    if missing_targets:
        parts.append('  "targets": { "<index>": { "<field>": <value>, ... }, ... }')
    parts.append("}")
    parts.append("```")
    parts.append("Use the target index numbers (0-based) as keys. Use null only if truly not in the report.")
    parts.append("")
    parts.append("--- REPORT TEXT ---")
    parts.append(text)

    return "\n".join(parts)


CURRENCY_TO_USD = {"USD": 1.0, "EUR": 1.10, "CHF": 1.12, "GBP": 1.27}
UNIT_TO_TCO2E = {"MtCO2e": 1e6, "ktCO2e": 1e3, "tCO2e": 1.0}


def apply_results(year_data, result, missing_main, missing_targets):
    """Apply the LLM results back into the year_data dict."""
    main_results = result.get("main", {})
    target_results = result.get("targets", {})
    filled = 0

    for field in missing_main:
        val = main_results.get(field)
        if val is None:
            continue

        if field == "revenue":
            if isinstance(val, dict):
                raw_val = val.get("value")
                unit = val.get("unit", "")
                currency = val.get("currency", "USD")
                if raw_val is not None:
                    fx = CURRENCY_TO_USD.get(currency, 1.0)
                    if "billion" in unit.lower():
                        year_data["revenue"] = round(raw_val * 1e9 * fx)
                    elif "million" in unit.lower():
                        year_data["revenue"] = round(raw_val * 1e6 * fx)
                    else:
                        year_data["revenue"] = round(raw_val * fx)
                    filled += 1
            elif isinstance(val, (int, float)):
                year_data["revenue"] = round(val)
                filled += 1

        elif field == "employees":
            if isinstance(val, (int, float)):
                year_data["employees"] = int(val)
                filled += 1

        elif field == "assurance":
            if isinstance(val, bool):
                year_data["assurance"] = val
                filled += 1

        elif field in ("scope1", "scope2"):
            if isinstance(val, dict):
                raw_val = val.get("value")
                unit = val.get("unit", "tCO2e")
                if raw_val is not None:
                    mult = UNIT_TO_TCO2E.get(unit, 1.0)
                    # Also try case-insensitive
                    if mult == 1.0 and unit:
                        for k, v in UNIT_TO_TCO2E.items():
                            if k.lower() == unit.lower():
                                mult = v
                                break
                        if mult == 1.0:
                            if "mt" in unit.lower() or "million" in unit.lower():
                                mult = 1e6
                            elif "kt" in unit.lower() or "thousand" in unit.lower():
                                mult = 1e3
                    year_data[field]["value"] = round(raw_val * mult)
                    filled += 1
            elif isinstance(val, (int, float)):
                year_data[field]["value"] = round(val)
                filled += 1

    for i, t, missing_fields in missing_targets:
        t_results = target_results.get(str(i), {})
        for mf in missing_fields:
            val = t_results.get(mf)
            if val is not None:
                if mf == "baseEmissions" and isinstance(val, (int, float)):
                    year_data["targets"][i][mf] = round(val)
                    filled += 1
                elif mf == "baseYear" and isinstance(val, (int, float)):
                    year_data["targets"][i][mf] = int(val)
                    filled += 1
                elif mf == "reductionPercent" and isinstance(val, (int, float)):
                    year_data["targets"][i][mf] = val
                    filled += 1

    return filled


def main():
    client = anthropic.Anthropic()

    with open(DB_PATH) as f:
        db = json.load(f)

    total_filled = 0
    total_attempted = 0

    print("=" * 60)
    print("  BACKFILL NULL FIELDS")
    print("=" * 60)

    for company in db:
        name = company["name"]
        for year_data in company["years"]:
            year = year_data["year"]
            missing_main, missing_targets = identify_nulls(year_data)

            if not missing_main and not missing_targets:
                continue

            n_missing = len(missing_main) + sum(len(mf) for _, _, mf in missing_targets)
            total_attempted += n_missing

            pdf_path = find_pdf(name, year)
            if pdf_path is None:
                print(f"\n[{name} {year}] No PDF found, skipping {n_missing} nulls")
                continue

            print(f"\n[{name} {year}] {n_missing} null fields to fill")
            if missing_main:
                print(f"  Main: {missing_main}")
            if missing_targets:
                print(f"  Targets: {len(missing_targets)} targets with missing fields")

            try:
                text, n_sel, n_total = extract_pdf_text(pdf_path)
                print(f"  Extracted {n_sel}/{n_total} pages")

                prompt = build_prompt(name, year, missing_main, missing_targets, text)
                response = client.messages.create(
                    model=MODEL,
                    max_tokens=4096,
                    messages=[{"role": "user", "content": prompt}],
                )
                raw = response.content[0].text.strip()

                # Parse JSON
                if "```" in raw:
                    start = raw.index("```")
                    start = raw.index("\n", start) + 1
                    end = raw.rindex("```")
                    raw = raw[start:end].strip()
                elif not raw.startswith("{"):
                    brace_start = raw.find("{")
                    brace_end = raw.rfind("}")
                    if brace_start != -1 and brace_end != -1:
                        raw = raw[brace_start:brace_end + 1]

                result = json.loads(raw)
                filled = apply_results(year_data, result, missing_main, missing_targets)
                total_filled += filled
                print(f"  Filled {filled}/{n_missing} fields")

            except Exception as e:
                print(f"  ERROR: {e}")

            time.sleep(0.5)

    # Save updated database
    with open(DB_PATH, "w") as f:
        json.dump(db, f, indent=2)

    print(f"\n{'=' * 60}")
    print(f"  DONE: Filled {total_filled}/{total_attempted} null fields")
    print(f"  Updated {DB_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    main()
