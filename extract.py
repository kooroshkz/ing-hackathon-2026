#!/usr/bin/env python3
"""
ING Hackathon — Sustainability Data Extraction Pipeline

Extracts ESG data from company annual report PDFs using pdfplumber + Claude API,
with source page provenance for every data point.
"""

import json
import os
import sys
import time
import traceback
from pathlib import Path

import anthropic
import pandas as pd
import pdfplumber

from schemas import build_extraction_prompt

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw" / "reports"
OUTPUT_DIR = BASE_DIR / "data" / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MODEL = "claude-sonnet-4-5-20250929"
MAX_TEXT_CHARS = 180_000  # stay well within token limits


# Keywords that indicate ESG/sustainability data pages
ESG_KEYWORDS = [
    "scope 1", "scope 2", "scope 3", "co2", "co2e", "tco2",
    "ghg", "greenhouse", "emissions", "carbon",
    "assurance", "verified", "verification",
    "renewable", "energy consumption",
    "revenue", "net sales", "total sales",
    "employees", "headcount", "workforce",
    "target", "reduction", "baseline", "base year",
    "esg", "sustainability", "climate",
]


# ---------------------------------------------------------------------------
# PDF text extraction
# ---------------------------------------------------------------------------
def _score_page(text: str) -> int:
    """Score a page by how many ESG keywords it contains."""
    lower = text.lower()
    return sum(1 for kw in ESG_KEYWORDS if kw in lower)


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract text from a PDF, prioritizing ESG-relevant pages if truncation is needed."""
    all_pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            all_pages.append((i, text))

    full_text = "\n".join(f"\n--- Page {i} ---\n{t}" for i, t in all_pages)

    if len(full_text) <= MAX_TEXT_CHARS:
        return full_text

    print(f"  [info] Full text is {len(full_text):,} chars, selecting most relevant pages...")
    total_pages = len(all_pages)

    # Score every page by ESG keyword density
    scored = [(i, text, _score_page(text)) for i, text in all_pages]

    # Priority tiers (higher = included first):
    #   3: first 15 pages (overview) + last 30 pages (appendix/data tables)
    #   2: pages with ESG score >= 3
    #   1: pages with ESG score >= 1
    #   0: everything else
    def priority(page_num, score):
        if page_num <= 15 or page_num > total_pages - 30:
            return 3
        if score >= 3:
            return 2
        if score >= 1:
            return 1
        return 0

    # Sort by priority (desc), then page number (asc) for stable ordering
    ordered = sorted(scored, key=lambda x: (-priority(x[0], x[2]), x[0]))

    # Greedily select pages within budget
    selected = set()
    char_budget = 0
    page_chunks = {}
    for page_num, text, score in ordered:
        chunk = f"\n--- Page {page_num} ---\n{text}"
        if char_budget + len(chunk) <= MAX_TEXT_CHARS:
            selected.add(page_num)
            page_chunks[page_num] = chunk
            char_budget += len(chunk)

    # Output pages in original page order
    result = "\n".join(page_chunks[p] for p in sorted(selected))
    print(f"  [info] Selected {len(selected)}/{total_pages} pages ({char_budget:,} chars)")
    return result


# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------
def extract_with_llm(
    client: anthropic.Anthropic,
    text: str,
    company_name: str,
    year: int,
) -> dict:
    """Send extracted text to Claude and parse the JSON response."""
    prompt = build_extraction_prompt(text, company_name, year)

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    # Extract JSON from response — handle markdown fences and preamble text
    if "```" in raw:
        # Find content between first ``` and last ```
        start = raw.index("```")
        # Skip the ```json or ``` line
        start = raw.index("\n", start) + 1
        end = raw.rindex("```")
        raw = raw[start:end].strip()
    elif raw.startswith("{"):
        pass  # Already clean JSON
    else:
        # Try to find the JSON object in the text
        brace_start = raw.find("{")
        brace_end = raw.rfind("}")
        if brace_start != -1 and brace_end != -1:
            raw = raw[brace_start:brace_end + 1]

    return json.loads(raw)


# ---------------------------------------------------------------------------
# CSV generation
# ---------------------------------------------------------------------------
def flatten_record(rec: dict) -> dict:
    """Flatten a nested extraction record into a single-level dict for CSV."""
    flat = {
        "company_name": rec.get("company_name"),
        "sector": rec.get("sector"),
        "reporting_year": rec.get("reporting_year"),
        # Revenue
        "revenue_value": _nested(rec, "revenue", "value"),
        "revenue_unit": _nested(rec, "revenue", "unit"),
        "revenue_currency": _nested(rec, "revenue", "currency"),
        "revenue_source_page": _nested(rec, "revenue", "source_page"),
        # Employees
        "employees": _nested(rec, "employees", "value"),
        "employees_source_page": _nested(rec, "employees", "source_page"),
        # Emissions
        "scope_1_value": _nested(rec, "scope_1_emissions", "value"),
        "scope_1_unit": _nested(rec, "scope_1_emissions", "unit"),
        "scope_1_source_page": _nested(rec, "scope_1_emissions", "source_page"),
        "scope_2_market_value": _nested(rec, "scope_2_emissions_market_based", "value"),
        "scope_2_market_unit": _nested(rec, "scope_2_emissions_market_based", "unit"),
        "scope_2_market_source_page": _nested(rec, "scope_2_emissions_market_based", "source_page"),
        # Assurance
        "external_assurance": _nested(rec, "external_assurance", "value"),
        "assurance_detail": _nested(rec, "external_assurance", "detail"),
        "assurance_source_page": _nested(rec, "external_assurance", "source_page"),
        # Targets
        "ghg_target_value": _nested(rec, "ghg_reduction_target", "target_value"),
        "ghg_target_year": _nested(rec, "ghg_reduction_target", "target_year"),
        "ghg_base_year": _nested(rec, "ghg_reduction_target", "base_year"),
        "ghg_target_source_page": _nested(rec, "ghg_reduction_target", "source_page"),
        # Action plan
        "esg_action_plan_summary": _nested(rec, "esg_action_plan_summary", "text"),
        "esg_action_plan_source_pages": _format_pages(_nested(rec, "esg_action_plan_summary", "source_pages")),
        # Notes
        "data_notes": rec.get("data_notes"),
    }
    return flat


def _nested(d: dict, *keys):
    """Safely traverse nested dicts."""
    for k in keys:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def _format_pages(pages) -> str | None:
    """Format a list of page numbers as a comma-separated string."""
    if not pages:
        return None
    if isinstance(pages, list):
        return ", ".join(str(p) for p in pages)
    return str(pages)


def generate_csvs(records: list[dict]):
    """Generate all output CSVs from the list of flat records."""
    df = pd.DataFrame(records)

    # Master data — everything
    df.to_csv(OUTPUT_DIR / "master_data.csv", index=False)
    print(f"  Wrote master_data.csv ({len(df)} rows)")

    # Emissions
    emi_cols = [
        "company_name", "sector", "reporting_year",
        "scope_1_value", "scope_1_unit", "scope_1_source_page",
        "scope_2_market_value", "scope_2_market_unit", "scope_2_market_source_page",
        "revenue_value", "revenue_unit", "revenue_currency",
        "employees",
    ]
    df[[c for c in emi_cols if c in df.columns]].to_csv(OUTPUT_DIR / "emissions.csv", index=False)
    print(f"  Wrote emissions.csv")

    # Assurance
    asr_cols = [
        "company_name", "reporting_year",
        "external_assurance", "assurance_detail", "assurance_source_page",
        "data_notes",
    ]
    df[[c for c in asr_cols if c in df.columns]].to_csv(OUTPUT_DIR / "assurance.csv", index=False)
    print(f"  Wrote assurance.csv")

    # Targets
    tgt_cols = [
        "company_name", "reporting_year",
        "ghg_target_value", "ghg_target_year", "ghg_base_year", "ghg_target_source_page",
    ]
    df[[c for c in tgt_cols if c in df.columns]].to_csv(OUTPUT_DIR / "targets.csv", index=False)
    print(f"  Wrote targets.csv")

    # Action plans
    act_cols = [
        "company_name", "sector", "reporting_year",
        "esg_action_plan_summary", "esg_action_plan_source_pages",
    ]
    df[[c for c in act_cols if c in df.columns]].to_csv(OUTPUT_DIR / "action_plans.csv", index=False)
    print(f"  Wrote action_plans.csv")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def discover_pdfs(raw_dir: Path) -> list[dict]:
    """Find all PDFs and parse company/year from directory structure."""
    pdfs = []
    for company_dir in sorted(raw_dir.iterdir()):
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
            for pdf_file in year_dir.glob("*.pdf"):
                pdfs.append({
                    "company": company_name,
                    "year": year,
                    "path": str(pdf_file),
                })
    return pdfs


def main():
    # Allow running on a single company for testing: python extract.py --test
    test_mode = "--test" in sys.argv

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: Set the ANTHROPIC_API_KEY environment variable.")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    pdfs = discover_pdfs(RAW_DIR)
    if test_mode:
        pdfs = pdfs[:1]
        print(f"TEST MODE: processing only {pdfs[0]['company']} {pdfs[0]['year']}")

    print(f"Found {len(pdfs)} PDFs to process\n")

    all_records = []
    log_entries = []

    for i, entry in enumerate(pdfs, start=1):
        company = entry["company"]
        year = entry["year"]
        path = entry["path"]
        label = f"[{i}/{len(pdfs)}] {company} {year}"

        # Skip if already extracted
        json_dir = OUTPUT_DIR / "json"
        json_dir.mkdir(exist_ok=True)
        json_path = json_dir / f"{company}_{year}.json"
        if json_path.exists():
            print(f"{label}: already extracted, loading cached JSON")
            with open(json_path) as f:
                raw_record = json.load(f)
            flat = flatten_record(raw_record)
            all_records.append(flat)
            critical = [
                "scope_1_value", "scope_2_market_value",
                "revenue_value", "employees",
                "external_assurance", "ghg_target_value",
            ]
            missing_fields = [f for f in critical if flat.get(f) is None]
            status = "partial" if missing_fields else "success"
            log_entries.append({
                "company": company, "year": year, "pdf_path": path,
                "status": status, "missing_fields": "; ".join(missing_fields),
            })
            print()
            continue

        print(f"{label}: extracting text...")

        status = "success"
        missing_fields = []

        try:
            text = extract_text_from_pdf(path)
            char_count = len(text)
            print(f"  {char_count:,} chars extracted from PDF")

            print(f"  Sending to Claude ({MODEL})...")
            t0 = time.time()
            raw_record = extract_with_llm(client, text, company, year)
            elapsed = time.time() - t0
            print(f"  LLM response received in {elapsed:.1f}s")

            # Save raw JSON
            with open(json_path, "w") as f:
                json.dump(raw_record, f, indent=2)

            flat = flatten_record(raw_record)
            all_records.append(flat)

            # Check for missing critical fields
            critical = [
                "scope_1_value", "scope_2_market_value",
                "revenue_value", "employees",
                "external_assurance", "ghg_target_value",
            ]
            missing_fields = [f for f in critical if flat.get(f) is None]
            if missing_fields:
                status = "partial"
                print(f"  [warn] Missing fields: {', '.join(missing_fields)}")

        except Exception as e:
            status = "failed"
            print(f"  [ERROR] {e}")
            traceback.print_exc()

        log_entries.append({
            "company": company,
            "year": year,
            "pdf_path": path,
            "status": status,
            "missing_fields": "; ".join(missing_fields) if missing_fields else "",
        })
        print()

    # Generate CSVs
    if all_records:
        print("=" * 60)
        print("Generating CSVs...")
        generate_csvs(all_records)

    # Extraction log
    log_df = pd.DataFrame(log_entries)
    log_df.to_csv(OUTPUT_DIR / "extraction_log.csv", index=False)
    print(f"  Wrote extraction_log.csv")

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    total = len(log_entries)
    success = sum(1 for e in log_entries if e["status"] == "success")
    partial = sum(1 for e in log_entries if e["status"] == "partial")
    failed = sum(1 for e in log_entries if e["status"] == "failed")
    print(f"  Total PDFs:  {total}")
    print(f"  Success:     {success}")
    print(f"  Partial:     {partial}")
    print(f"  Failed:      {failed}")

    if all_records:
        df = pd.DataFrame(all_records)
        print(f"\n  Field coverage:")
        for col in df.columns:
            non_null = df[col].notna().sum()
            print(f"    {col}: {non_null}/{len(df)}")


if __name__ == "__main__":
    main()
