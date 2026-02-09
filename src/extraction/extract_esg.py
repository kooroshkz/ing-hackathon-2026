"""ESG data extraction from PDF reports using OpenAI GPT-4o.

Extracts the following fields from annual/sustainability reports:
1. Reporting Year
2. Scope 1 Emissions (value + unit)
3. Scope 2 Emissions Market-Based (value + unit)
4. Assurance (boolean)
5. Targets (GHG reduction target value + year)
6. Action Plans (bonus - free text summary)

Each extracted field includes source information (page number, section,
exact quote) for downstream validation.
"""

import base64
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from openai import OpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# GPT-4o handles PDFs natively (renders pages as images internally)
EXTRACTION_MODEL = "gpt-4o"

EXTRACTION_PROMPT = """You are an expert ESG data analyst. You are given a company's annual or sustainability report as a PDF.

Your task is to extract the following 6 fields. For EACH field, you must also provide the SOURCE information so it can be independently verified.

## Fields to Extract

1. **reporting_year**: The year covered by the report (e.g. 2023).

2. **scope_1_emissions**: Direct greenhouse gas emissions from sources owned or controlled by the organization (facilities, company vehicles). Extract BOTH the numeric value AND the unit.
   - Example: {"value": 482123, "unit": "tCO2e"}

3. **scope_2_emissions_market_based**: Indirect GHG emissions from purchased energy (electricity, steam, heat, cooling). Extract ONLY the market-based value (not location-based), along with its unit.
   - Example: {"value": 923832, "unit": "tCO2e"}

4. **assurance**: Whether an external party has provided independent verification of the sustainability data.
   - true = Limited or reasonable external assurance is present
   - false = No external assurance

5. **targets**: Measurable goals set by the organization to reduce GHG emissions within a defined timeframe. Extract the exact GHG reduction target value AND the year for which the target applies. If there are multiple targets, list all of them.
   - Example: [{"target": "30% reduction", "target_year": 2030, "base_year": 2019}]

6. **action_plans** (bonus): A free-text summary of the company's planned actions, strategies, or pathways to achieve its ESG objectives.
   - Example: "Investing in renewable energy, improving operational efficiency, and deploying carbon capture technologies."

## Source Requirements

For EACH extracted field, provide:
- **page_number**: The page number in the PDF where you found this data (1-indexed)
- **section_title**: The section/heading where the data appears
- **source_type**: One of "table", "chart", "text", "infographic", "footnote"
- **exact_quote**: The exact text from the PDF that contains this data (copy verbatim, max 200 chars)
- **confidence_score**: Your confidence in the extraction (0.0 to 1.0)

## Rules
- If a field is NOT found in the document, set its value to null and explain why in the notes field.
- Do NOT guess or hallucinate values. Only extract what is explicitly stated.
- For Scope 2, ONLY extract the market-based figure. If only location-based is available, note that.
- For assurance, look for mentions of external auditors like PwC, Deloitte, EY, KPMG, or statements about "limited assurance" or "reasonable assurance".
- For targets, capture ALL GHG reduction targets mentioned, including interim and long-term.
- Be precise with units: tCO2e, MtCO2e, ktCO2e, etc.

## Historical / Prior-Year Values

ESG reports often include comparison tables showing values from previous years alongside the current year. You MUST also extract any prior-year values for Scope 1 and Scope 2 emissions that appear in the same report. These are used for cross-report verification.

For each prior-year value found, include it in the "historical_values" array with the year it refers to and where you found it.

## Output Format
Respond with valid JSON only, no markdown formatting. Use this exact structure:
{
  "reporting_year": <int or null>,
  "scope_1_emissions": {
    "value": <number or null>,
    "unit": "<string or null>",
    "source": {
      "page_number": <int>,
      "section_title": "<string>",
      "source_type": "<string>",
      "exact_quote": "<string>",
      "confidence_score": <float>
    },
    "notes": "<string or null>"
  },
  "scope_2_emissions_market_based": {
    "value": <number or null>,
    "unit": "<string or null>",
    "source": {
      "page_number": <int>,
      "section_title": "<string>",
      "source_type": "<string>",
      "exact_quote": "<string>",
      "confidence_score": <float>
    },
    "notes": "<string or null>"
  },
  "assurance": {
    "value": <boolean or null>,
    "source": {
      "page_number": <int>,
      "section_title": "<string>",
      "source_type": "<string>",
      "exact_quote": "<string>",
      "confidence_score": <float>
    },
    "notes": "<string or null>"
  },
  "targets": {
    "value": [
      {
        "target": "<string>",
        "target_year": <int>,
        "base_year": <int or null>
      }
    ],
    "source": {
      "page_number": <int>,
      "section_title": "<string>",
      "source_type": "<string>",
      "exact_quote": "<string>",
      "confidence_score": <float>
    },
    "notes": "<string or null>"
  },
  "action_plans": {
    "value": "<string or null>",
    "source": {
      "page_number": <int>,
      "section_title": "<string>",
      "source_type": "<string>",
      "exact_quote": "<string>",
      "confidence_score": <float>
    },
    "notes": "<string or null>"
  },
  "historical_values": [
    {
      "field": "<scope_1_emissions or scope_2_emissions_market_based>",
      "for_year": <int>,
      "value": <number>,
      "unit": "<string>",
      "source": {
        "page_number": <int>,
        "section_title": "<string>",
        "source_type": "<string>",
        "exact_quote": "<string>",
        "confidence_score": <float>
      }
    }
  ]
}"""


def encode_pdf_to_base64(pdf_path: str) -> str:
    """Read a PDF file and return its base64-encoded content.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        Base64-encoded string of the PDF content.
    """
    with open(pdf_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def extract_single_report(
    client: OpenAI, company: str, year: int, pdf_path: str
) -> dict:
    """Extract ESG data from a single PDF report.

    Sends the full PDF to GPT-4o and requests structured ESG field extraction
    with source citations for each data point.

    Args:
        client: OpenAI client instance.
        company: Company name (e.g. "Shell").
        year: Report year (e.g. 2023).
        pdf_path: Absolute path to the PDF file.

    Returns:
        Dictionary with extraction metadata and extracted fields.
    """
    pdf_path = str(Path(pdf_path).resolve())
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    file_size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
    logger.info(
        "Extracting ESG data: company=%s, year=%d, file=%s (%.1f MB)",
        company, year, pdf_path, file_size_mb,
    )

    pdf_base64 = encode_pdf_to_base64(pdf_path)

    start_time = time.time()
    response = client.chat.completions.create(
        model=EXTRACTION_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an ESG data extraction specialist. "
                    "Extract data precisely from the provided PDF. "
                    "Always respond with valid JSON only."
                ),
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": EXTRACTION_PROMPT},
                    {
                        "type": "file",
                        "file": {
                            "filename": f"{company}_{year}_report.pdf",
                            "file_data": f"data:application/pdf;base64,{pdf_base64}",
                        },
                    },
                ],
            },
        ],
        temperature=0.1,
        max_tokens=4096,
    )
    elapsed = time.time() - start_time
    logger.info("Extraction completed in %.1f seconds", elapsed)

    raw_content = response.choices[0].message.content
    # Strip markdown code fences if the model wraps its output
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
    if cleaned.endswith("```"):
        cleaned = cleaned.rsplit("```", 1)[0]
    cleaned = cleaned.strip()

    extracted_data = json.loads(cleaned)

    return {
        "extraction_metadata": {
            "company": company,
            "report_year": year,
            "pdf_path": pdf_path,
            "pdf_size_mb": round(file_size_mb, 2),
            "extraction_model": EXTRACTION_MODEL,
            "extraction_timestamp": datetime.now(timezone.utc).isoformat(),
            "extraction_duration_seconds": round(elapsed, 1),
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
        },
        "extracted_data": extracted_data,
    }


def extract_esg_data(
    api_key: str,
    extraction_requests: list[dict],
    output_dir: str | None = None,
) -> list[dict]:
    """Extract ESG data from multiple company reports.

    Args:
        api_key: OpenAI API key.
        extraction_requests: List of dicts with "company" and "reports" keys.
        output_dir: Optional directory to save extraction results as JSON.

    Returns:
        List of extraction result dictionaries.
    """
    client = OpenAI(api_key=api_key)
    all_results = []

    total_reports = sum(len(req["reports"]) for req in extraction_requests)
    logger.info(
        "Starting ESG extraction: %d companies, %d total reports",
        len(extraction_requests), total_reports,
    )

    for request in extraction_requests:
        company = request["company"]
        reports = request["reports"]
        logger.info("Processing company: %s (%d reports)", company, len(reports))

        for report in reports:
            try:
                result = extract_single_report(
                    client=client,
                    company=company,
                    year=report["year"],
                    pdf_path=report["pdf_path"],
                )
                all_results.append(result)

                if output_dir:
                    company_dir = os.path.join(output_dir, company.lower().replace(" ", "_"))
                    os.makedirs(company_dir, exist_ok=True)
                    filename = f"extraction_{company.lower().replace(' ', '_')}_{report['year']}.json"
                    output_path = os.path.join(company_dir, filename)
                    with open(output_path, "w") as f:
                        json.dump(result, f, indent=2)
                    logger.info("Saved extraction to %s", output_path)

            except (FileNotFoundError, json.JSONDecodeError, Exception) as e:
                logger.error("Extraction failed for %s %d: %s", company, report["year"], e)
                all_results.append({
                    "extraction_metadata": {
                        "company": company,
                        "report_year": report["year"],
                        "pdf_path": report["pdf_path"],
                        "error": str(e),
                    },
                    "extracted_data": None,
                })

    logger.info(
        "Extraction complete: %d/%d successful",
        sum(1 for r in all_results if r["extracted_data"] is not None),
        total_reports,
    )
    return all_results


def build_requests(reports_dir: str, company: str | None = None) -> list[dict]:
    """Build extraction requests from the reports directory structure.

    Auto-discovers PDFs at: reports/{Company}/{year}/annual_report.pdf
    Optionally filters to a single company.

    Args:
        reports_dir: Path to the reports root directory.
        company: Optional company name filter (case-insensitive).

    Returns:
        List of extraction request dicts ready for extract_esg_data().
    """
    reports_path = Path(reports_dir)
    requests = []

    for company_dir in sorted(reports_path.iterdir()):
        if not company_dir.is_dir():
            continue

        # Apply company filter if specified
        if company and company_dir.name.lower() != company.lower():
            continue

        company_name = company_dir.name
        reports = []
        for year_dir in sorted(company_dir.iterdir()):
            if not year_dir.is_dir():
                continue
            pdf_path = year_dir / "annual_report.pdf"
            if pdf_path.exists():
                reports.append({
                    "year": int(year_dir.name),
                    "pdf_path": str(pdf_path.resolve()),
                })
        if reports:
            requests.append({"company": company_name, "reports": reports})

    total = sum(len(r["reports"]) for r in requests)
    logger.info("Found %d companies with %d total reports in %s", len(requests), total, reports_dir)
    return requests
