#!/usr/bin/env python3
"""
extract_targets.py — Extract structured per-scope GHG reduction targets from PDFs.

Reads the same PDFs as extract.py but focuses only on targets, producing an array
of {type, reductionPercent, targetYear, baseYear, baseEmissions} per company-year.

Output: data/output/targets_structured.json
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
JSON_DIR = BASE_DIR / "data" / "output" / "json"
OUTPUT_FILE = BASE_DIR / "data" / "output" / "targets_structured.json"

MODEL = "claude-sonnet-4-5-20250929"
MAX_TEXT_CHARS = 120_000

# Keywords for target-relevant pages
TARGET_KEYWORDS = [
    "target", "reduction", "baseline", "base year", "base line",
    "scope 1", "scope 2", "scope 3", "net zero", "net-zero",
    "ghg", "greenhouse", "emissions", "carbon", "co2",
    "sbti", "science based", "science-based",
    "2030", "2040", "2045", "2050",
    "percent", "%", "ambition", "commitment", "pledge",
]

COMPANY_NAME_MAP = {
    "The Coca-Cola Company": "Coca Cola",
    "Coca-Cola": "Coca Cola",
    "Nestlé": "Nestle",
}

TARGET_SCHEMA = """\
Return a JSON object with a single key "targets" containing an array.
Each element represents one distinct GHG reduction target found in the report.

Schema for each target:
{
  "type": "scope1" | "scope2" | "scope1+2" | "scope3" | "absolute" | "intensity" | "net_zero",
  "reductionPercent": <number or null>,     // e.g. 25 for a 25% reduction target
  "targetYear": <integer or null>,          // e.g. 2030
  "baseYear": <integer or null>,            // e.g. 2019
  "baseEmissions": <number or null>,        // base year emissions in tCO2e (convert if needed)
  "description": "<short summary of target>"
}

Rules:
- Extract ALL distinct targets mentioned (there may be multiple per report)
- "type" should reflect what scope(s) the target covers
- If the target says "net zero by 2040" with no %, set reductionPercent to 100 and type to "net_zero"
- Convert baseEmissions to tCO2e (1 MtCO2e = 1,000,000 tCO2e, 1 ktCO2e = 1,000 tCO2e)
- If a value is not stated in the report, use null — do NOT guess
- Return {"targets": []} if no targets found

Return ONLY the JSON object, no other text.
"""


def _score_page(text):
    lower = text.lower()
    return sum(1 for kw in TARGET_KEYWORDS if kw in lower)


def extract_target_pages(pdf_path):
    """Extract text from target-relevant pages of a PDF."""
    all_pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            all_pages.append((i, text))

    # Score and select pages with target-related content
    scored = [(i, text, _score_page(text)) for i, text in all_pages]
    # Include pages with score >= 2 (multiple target keywords), plus first 10 pages for context
    selected = []
    char_budget = 0
    for i, text, score in scored:
        if score >= 2 or i <= 10:
            chunk = f"\n--- Page {i} ---\n{text}"
            if char_budget + len(chunk) <= MAX_TEXT_CHARS:
                selected.append((i, chunk))
                char_budget += len(chunk)

    selected.sort(key=lambda x: x[0])
    result = "\n".join(chunk for _, chunk in selected)
    return result, len(selected), len(all_pages)


def extract_targets_with_llm(client, text, company_name, year):
    prompt = f"""You are analyzing the {year} sustainability/annual report of {company_name}.

Extract ALL GHG emission reduction targets from the following report text.

{TARGET_SCHEMA}

--- REPORT TEXT ---
{text}
"""
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.content[0].text.strip()

    if "```" in raw:
        start = raw.index("```")
        start = raw.index("\n", start) + 1
        end = raw.rindex("```")
        raw = raw[start:end].strip()
    elif raw.startswith("{"):
        pass
    else:
        brace_start = raw.find("{")
        brace_end = raw.rfind("}")
        if brace_start != -1 and brace_end != -1:
            raw = raw[brace_start:brace_end + 1]

    return json.loads(raw)


def find_pdfs():
    """Find all company-year PDFs, matching the structure used by extract.py."""
    entries = []
    for company_dir in sorted(RAW_DIR.iterdir()):
        if not company_dir.is_dir():
            continue
        company_name = company_dir.name
        for year_dir in sorted(company_dir.iterdir()):
            if not year_dir.is_dir():
                continue
            try:
                year = int(year_dir.name)
            except ValueError:
                continue
            pdfs = list(year_dir.glob("*.pdf"))
            if pdfs:
                entries.append((company_name, year, pdfs[0]))
    return entries


def main():
    client = anthropic.Anthropic()
    entries = find_pdfs()

    if not entries:
        print("No PDFs found in", RAW_DIR)
        sys.exit(1)

    print(f"Found {len(entries)} company-year PDFs")
    print("=" * 60)

    all_targets = {}

    for company_name, year, pdf_path in entries:
        canonical = COMPANY_NAME_MAP.get(company_name, company_name)
        key = f"{canonical}_{year}"
        print(f"\n[{key}] Extracting targets from {pdf_path.name}...")

        try:
            text, n_selected, n_total = extract_target_pages(pdf_path)
            print(f"  Selected {n_selected}/{n_total} target-relevant pages")

            result = extract_targets_with_llm(client, text, company_name, year)
            targets = result.get("targets", [])
            print(f"  Found {len(targets)} targets")
            for t in targets:
                desc = t.get("description", "")[:60]
                print(f"    - {t.get('type')}: {t.get('reductionPercent')}% by {t.get('targetYear')} | {desc}")

            all_targets[key] = targets

        except Exception as e:
            print(f"  ERROR: {e}")
            all_targets[key] = []

        time.sleep(0.5)  # rate limit courtesy

    # Save output
    with open(OUTPUT_FILE, "w") as f:
        json.dump(all_targets, f, indent=2)
    print(f"\n{'=' * 60}")
    print(f"Saved structured targets to {OUTPUT_FILE}")
    print(f"Total: {sum(len(v) for v in all_targets.values())} targets across {len(all_targets)} records")


if __name__ == "__main__":
    main()
