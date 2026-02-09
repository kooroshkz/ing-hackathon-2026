"""JSON schemas and prompt templates for sustainability data extraction."""

EXTRACTION_SCHEMA = {
    "company_name": "string",
    "sector": "string (industry/sector classification)",
    "reporting_year": "number",
    "revenue": {
        "value": "number or null",
        "unit": "string (e.g., 'billion', 'million')",
        "currency": "string (e.g., 'USD', 'EUR', 'GBP')",
        "source_page": "number or null (page number in PDF where this was found)",
    },
    "employees": {
        "value": "number or null",
        "source_page": "number or null",
    },
    "scope_1_emissions": {
        "value": "number or null",
        "unit": "string (e.g., 'tCO2e', 'MtCO2e')",
        "source_page": "number or null",
    },
    "scope_2_emissions_market_based": {
        "value": "number or null",
        "unit": "string (e.g., 'tCO2e', 'MtCO2e')",
        "source_page": "number or null",
    },
    "external_assurance": {
        "value": "boolean or null",
        "detail": "string or null (e.g., 'limited assurance on Scope 1 & 2 by EY')",
        "source_page": "number or null",
    },
    "ghg_reduction_target": {
        "target_value": "string or null (e.g., '30% reduction by 2030 vs 2019')",
        "target_year": "number or null",
        "base_year": "number or null",
        "source_page": "number or null",
    },
    "esg_action_plan_summary": {
        "text": "string (2-5 sentence summary of key ESG actions/strategy)",
        "source_pages": "list of page numbers referenced",
    },
    "data_notes": "string or null (any caveats, missing data flags, or important context)",
}


def build_extraction_prompt(text: str, company_name: str, year: int) -> str:
    """Build the prompt sent to Claude for structured extraction."""
    return f"""You are an expert ESG data analyst. Extract sustainability data from this company report.

COMPANY: {company_name}
REPORTING YEAR: {year}

INSTRUCTIONS:
- Return ONLY valid JSON matching the schema below. No commentary, no markdown fences.
- Use null for any field you cannot find in the text. Do NOT guess or hallucinate values.
- For Scope 2 emissions, extract ONLY the market-based figure, not location-based.
- For external_assurance.detail, note who provided assurance and what scope it covered.
- For source_page fields: provide the page number (1-indexed) where you found each data point.
  The text below is formatted as "--- Page X ---" headers. Use those page numbers.
- For esg_action_plan_summary, reference the page numbers you drew information from.
- If assurance is partial (e.g., only certain metrics), note this in external_assurance.detail.
- Revenue should be the total annual revenue/sales figure.
- Employees should be total headcount (full-time equivalent if specified).

SCHEMA:
{{
  "company_name": "string",
  "sector": "string",
  "reporting_year": {year},
  "revenue": {{
    "value": number or null,
    "unit": "string (billion/million)",
    "currency": "string (USD/EUR/GBP/CHF)",
    "source_page": number or null
  }},
  "employees": {{
    "value": number or null,
    "source_page": number or null
  }},
  "scope_1_emissions": {{
    "value": number or null,
    "unit": "string (tCO2e/MtCO2e/ktCO2e)",
    "source_page": number or null
  }},
  "scope_2_emissions_market_based": {{
    "value": number or null,
    "unit": "string (tCO2e/MtCO2e/ktCO2e)",
    "source_page": number or null
  }},
  "external_assurance": {{
    "value": true/false/null,
    "detail": "string or null",
    "source_page": number or null
  }},
  "ghg_reduction_target": {{
    "target_value": "string or null",
    "target_year": number or null,
    "base_year": number or null,
    "source_page": number or null
  }},
  "esg_action_plan_summary": {{
    "text": "string (2-5 sentences)",
    "source_pages": [list of page numbers]
  }},
  "data_notes": "string or null"
}}

REPORT TEXT:
{text}"""
