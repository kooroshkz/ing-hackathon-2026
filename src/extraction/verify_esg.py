"""ESG extraction verification using a second model pass.

Two-phase verification:
1. REACTIVE: For each extracted field, send the cited PDF page as an image
   to the model and ask it to confirm the value exists at that location.
2. PROACTIVE: Send the full PDF and ask the model to find any ESG data
   matching the 6 required fields that was missed by the initial extraction.

Uses GPT-4o with page images so the model sees exactly what a human would see.
"""

import base64
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import fitz  # PyMuPDF
from openai import OpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

VERIFICATION_MODEL = "gpt-4o"

# Fields that carry source citations (reporting_year has no source block)
FIELDS_WITH_SOURCE = [
    "scope_1_emissions",
    "scope_2_emissions_market_based",
    "assurance",
    "targets",
    "action_plans",
]

REACTIVE_PROMPT_TEMPLATE = """You are an ESG data verification specialist. You are given a single page from a PDF report rendered as an image.

An extraction system claimed the following data was found on THIS page:

**Field**: {field_name}
**Extracted value**: {extracted_value}
**Claimed section**: {section_title}
**Claimed source type**: {source_type}
**Claimed exact quote**: "{exact_quote}"

Your task is to verify this claim by examining the page image carefully.

Respond with valid JSON only:
{{
  "field": "{field_name}",
  "verification_status": "<one of: confirmed, value_mismatch, wrong_page, hallucination, partial_match>",
  "found_on_page": <boolean>,
  "value_correct": <boolean>,
  "quote_found": <boolean>,
  "actual_value_on_page": "<what you actually see on this page for this metric, or null if not found>",
  "actual_quote": "<the actual text you see on this page that relates to this metric, or null>",
  "issues": [
    {{
      "issue_type": "<numeric_mismatch|wrong_page|hallucination|quote_mismatch|unit_mismatch>",
      "severity": "<critical|high|medium|low>",
      "description": "<explanation>"
    }}
  ],
  "confidence": <float 0.0-1.0>,
  "notes": "<any additional observations>"
}}"""

PROACTIVE_PROMPT = """You are an ESG data completeness auditor. You are given a company's annual/sustainability report as a PDF.

A previous extraction system already found these values:
{already_extracted}

Your task is to scan the ENTIRE document and identify any ADDITIONAL data for these 6 ESG fields that was MISSED:

1. **reporting_year** - The year the report covers
2. **scope_1_emissions** - Direct GHG emissions (value + unit)
3. **scope_2_emissions_market_based** - Indirect GHG from purchased energy, MARKET-BASED only (value + unit)
4. **assurance** - External verification (boolean + who provided it)
5. **targets** - GHG reduction targets (target value + target year + base year)
6. **action_plans** - Planned ESG actions/strategies (free text)

For each piece of missed data, report where you found it.

Respond with valid JSON only:
{{
  "missed_data": [
    {{
      "field": "<field_name>",
      "missed_value": "<the value that was not captured>",
      "page_number": <int>,
      "section_title": "<string>",
      "source_type": "<table|chart|text|infographic|footnote>",
      "exact_quote": "<verbatim text, max 200 chars>",
      "importance": "<critical|high|medium|low>",
      "reason_likely_missed": "<why the extraction probably missed this>"
    }}
  ],
  "completeness_assessment": {{
    "reporting_year": "<complete|incomplete|not_found>",
    "scope_1_emissions": "<complete|incomplete|not_found>",
    "scope_2_emissions_market_based": "<complete|incomplete|not_found>",
    "assurance": "<complete|incomplete|not_found>",
    "targets": "<complete|incomplete|not_found>",
    "action_plans": "<complete|incomplete|not_found>"
  }},
  "overall_completeness_score": <float 0.0-1.0>
}}"""


def render_pdf_page_to_png(pdf_path: str, page_number: int, dpi: int = 200) -> bytes:
    """Render a single PDF page as a PNG image.

    Args:
        pdf_path: Path to the PDF file.
        page_number: 1-indexed page number.
        dpi: Resolution for rendering (higher = sharper but larger).

    Returns:
        PNG image as bytes.
    """
    doc = fitz.open(pdf_path)
    # fitz uses 0-indexed pages
    page_idx = page_number - 1
    if page_idx < 0 or page_idx >= len(doc):
        doc.close()
        raise ValueError(f"Page {page_number} out of range (PDF has {len(doc)} pages)")

    page = doc[page_idx]
    zoom = dpi / 72  # 72 is default PDF DPI
    matrix = fitz.Matrix(zoom, zoom)
    pixmap = page.get_pixmap(matrix=matrix)
    png_bytes = pixmap.tobytes("png")
    doc.close()
    return png_bytes


def render_page_with_highlight(
    pdf_path: str, page_number: int, search_text: str, dpi: int = 200
) -> bytes:
    """Render a PDF page as PNG with the search text highlighted in yellow.

    Searches for the exact_quote on the page and draws a yellow highlight
    rectangle over each occurrence, then renders to PNG.

    Args:
        pdf_path: Path to the PDF file.
        page_number: 1-indexed page number.
        search_text: Text to search for and highlight.
        dpi: Resolution for rendering.

    Returns:
        PNG image as bytes with highlights.
    """
    doc = fitz.open(pdf_path)
    page_idx = page_number - 1
    if page_idx < 0 or page_idx >= len(doc):
        doc.close()
        raise ValueError(f"Page {page_number} out of range (PDF has {len(doc)} pages)")

    page = doc[page_idx]

    # Search for the text and highlight matches
    highlight_color = (1, 1, 0)  # Yellow RGB
    text_instances = page.search_for(search_text)

    if not text_instances:
        # Try shorter fragments if full quote not found
        words = search_text.split()
        if len(words) > 4:
            # Try first 5 words, then last 5 words
            for fragment in [" ".join(words[:5]), " ".join(words[-5:])]:
                text_instances = page.search_for(fragment)
                if text_instances:
                    break

    for rect in text_instances:
        highlight = page.add_highlight_annot(rect)
        highlight.set_colors(stroke=highlight_color)
        highlight.update()

    zoom = dpi / 72
    matrix = fitz.Matrix(zoom, zoom)
    pixmap = page.get_pixmap(matrix=matrix)
    png_bytes = pixmap.tobytes("png")
    doc.close()
    return png_bytes


def save_evidence_snapshot(
    pdf_path: str,
    page_number: int,
    search_text: str,
    output_path: str,
    dpi: int = 200,
) -> str:
    """Save a highlighted PDF page as a PNG evidence file.

    Args:
        pdf_path: Path to the source PDF.
        page_number: 1-indexed page to render.
        search_text: Text to highlight on the page.
        output_path: Where to save the PNG file.
        dpi: Render resolution.

    Returns:
        Path to the saved PNG file.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    png_bytes = render_page_with_highlight(pdf_path, page_number, search_text, dpi)
    with open(output_path, "wb") as f:
        f.write(png_bytes)
    logger.info("Saved evidence snapshot: %s (page %d)", output_path, page_number)
    return output_path


def _get_field_display_value(field_name: str, field_data: dict) -> str:
    """Format the extracted value for display in the verification prompt.

    Args:
        field_name: Name of the ESG field.
        field_data: The extraction data dict for this field.

    Returns:
        Human-readable string of the extracted value.
    """
    value = field_data.get("value")
    if value is None:
        return "null (not found)"

    if field_name in ("scope_1_emissions", "scope_2_emissions_market_based"):
        unit = field_data.get("unit", "")
        return f"{value} {unit}"
    if field_name == "targets" and isinstance(value, list):
        parts = []
        for t in value:
            base = f" (base year {t.get('base_year')})" if t.get("base_year") else ""
            parts.append(f"{t.get('target')} by {t.get('target_year')}{base}")
        return "; ".join(parts)

    return str(value)


def verify_reactive(
    client: OpenAI,
    extraction_result: dict,
    evidence_dir: str,
) -> dict:
    """Reactive verification: check each extracted field against its cited page.

    For each field with a source citation, renders the cited PDF page,
    highlights the claimed quote, saves as evidence PNG, then sends the
    page image to GPT-4o for independent verification.

    Args:
        client: OpenAI client instance.
        extraction_result: Single extraction result from extract_esg.
        evidence_dir: Directory to save evidence PNGs.

    Returns:
        Dict with per-field verification results and evidence paths.
    """
    meta = extraction_result["extraction_metadata"]
    data = extraction_result["extracted_data"]
    pdf_path = meta["pdf_path"]
    company = meta["company"]
    year = meta["report_year"]

    if data is None:
        return {"error": "No extraction data to verify", "results": {}}

    results = {}
    for field_name in FIELDS_WITH_SOURCE:
        field_data = data.get(field_name)
        if not field_data or not field_data.get("source"):
            results[field_name] = {
                "verification_status": "skipped",
                "reason": "No source citation provided",
            }
            continue

        source = field_data["source"]
        page_num = source.get("page_number")
        exact_quote = source.get("exact_quote", "")

        if not page_num:
            results[field_name] = {
                "verification_status": "skipped",
                "reason": "No page number in source",
            }
            continue

        # Save evidence PNG with highlighted quote
        evidence_filename = f"evidence_{company.lower().replace(' ', '_')}_{year}_{field_name}_p{page_num}.png"
        evidence_path = os.path.join(evidence_dir, evidence_filename)
        try:
            save_evidence_snapshot(pdf_path, page_num, exact_quote, evidence_path)
        except ValueError as e:
            logger.warning("Could not render page %d for %s: %s", page_num, field_name, e)
            results[field_name] = {
                "verification_status": "error",
                "reason": str(e),
            }
            continue

        # Send page image to GPT-4o for verification
        display_value = _get_field_display_value(field_name, field_data)
        prompt = REACTIVE_PROMPT_TEMPLATE.format(
            field_name=field_name,
            extracted_value=display_value,
            section_title=source.get("section_title", "Unknown"),
            source_type=source.get("source_type", "Unknown"),
            exact_quote=exact_quote,
        )

        page_png_b64 = base64.b64encode(
            open(evidence_path, "rb").read()
        ).decode("utf-8")

        try:
            start = time.time()
            response = client.chat.completions.create(
                model=VERIFICATION_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an ESG data verification specialist. "
                            "Examine the page image carefully and verify claims. "
                            "Respond with valid JSON only."
                        ),
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{page_png_b64}",
                                },
                            },
                        ],
                    },
                ],
                temperature=0.1,
                max_tokens=1024,
            )
            elapsed = time.time() - start

            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1]
            if raw.endswith("```"):
                raw = raw.rsplit("```", 1)[0]

            verification = json.loads(raw.strip())
            verification["evidence_png"] = evidence_path
            verification["verification_duration_seconds"] = round(elapsed, 1)
            results[field_name] = verification
            logger.info(
                "Verified %s: %s (%.1fs)",
                field_name, verification.get("verification_status"), elapsed,
            )

        except Exception as e:
            logger.error("Verification API call failed for %s: %s", field_name, e)
            results[field_name] = {
                "verification_status": "error",
                "reason": str(e),
                "evidence_png": evidence_path,
            }

    return results


def verify_proactive(
    client: OpenAI,
    extraction_result: dict,
) -> dict:
    """Proactive verification: scan PDF for missed ESG data.

    Sends the full PDF to GPT-4o along with a summary of what was already
    extracted, and asks it to find anything that was missed.

    Args:
        client: OpenAI client instance.
        extraction_result: Single extraction result from extract_esg.

    Returns:
        Dict with missed data and completeness assessment.
    """
    meta = extraction_result["extraction_metadata"]
    data = extraction_result["extracted_data"]
    pdf_path = meta["pdf_path"]

    if data is None:
        return {"error": "No extraction data to compare against"}

    # Build summary of what was already extracted
    already_extracted_lines = []
    for field_name in ["reporting_year"] + FIELDS_WITH_SOURCE:
        field_data = data.get(field_name)
        if field_name == "reporting_year":
            already_extracted_lines.append(f"- reporting_year: {field_data}")
        elif field_data and field_data.get("value") is not None:
            display = _get_field_display_value(field_name, field_data)
            page = field_data.get("source", {}).get("page_number", "?")
            already_extracted_lines.append(f"- {field_name}: {display} (found on page {page})")
        else:
            already_extracted_lines.append(f"- {field_name}: NOT FOUND")

    already_extracted = "\n".join(already_extracted_lines)
    prompt = PROACTIVE_PROMPT.format(already_extracted=already_extracted)

    pdf_b64 = base64.b64encode(open(pdf_path, "rb").read()).decode("utf-8")

    try:
        start = time.time()
        response = client.chat.completions.create(
            model=VERIFICATION_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an ESG data completeness auditor. "
                        "Scan the entire PDF for any missed ESG data. "
                        "Respond with valid JSON only."
                    ),
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "file",
                            "file": {
                                "filename": "report.pdf",
                                "file_data": f"data:application/pdf;base64,{pdf_b64}",
                            },
                        },
                    ],
                },
            ],
            temperature=0.1,
            max_tokens=2048,
        )
        elapsed = time.time() - start

        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]

        proactive_result = json.loads(raw.strip())
        proactive_result["verification_duration_seconds"] = round(elapsed, 1)
        logger.info("Proactive verification completed in %.1fs", elapsed)
        return proactive_result

    except Exception as e:
        logger.error("Proactive verification failed: %s", e)
        return {"error": str(e)}


def save_proactive_evidence(
    proactive_result: dict,
    pdf_path: str,
    evidence_dir: str,
) -> dict:
    """Save evidence PNGs for any missed data found by proactive verification.

    Args:
        proactive_result: Output from verify_proactive().
        pdf_path: Path to the source PDF.
        evidence_dir: Directory to save evidence PNGs.

    Returns:
        Updated proactive_result with evidence_png paths added.
    """
    missed = proactive_result.get("missed_data", [])
    for item in missed:
        page_num = item.get("page_number")
        quote = item.get("exact_quote", "")
        field = item.get("field", "unknown")
        if not page_num:
            continue
        evidence_filename = f"evidence_missed_{field}_p{page_num}.png"
        evidence_path = os.path.join(evidence_dir, evidence_filename)
        try:
            save_evidence_snapshot(pdf_path, page_num, quote, evidence_path)
            item["evidence_png"] = evidence_path
        except Exception as e:
            logger.warning("Could not save missed evidence for page %d: %s", page_num, e)
    return proactive_result


def build_verification_summary(
    extraction_result: dict,
    reactive_results: dict,
    proactive_result: dict,
) -> dict:
    """Build a combined summary of extraction + verification.

    Args:
        extraction_result: Original extraction output.
        reactive_results: Per-field reactive verification results.
        proactive_result: Proactive completeness check results.

    Returns:
        Combined verification report with overall verdict.
    """
    meta = extraction_result["extraction_metadata"]

    # Count reactive results
    statuses = [
        r.get("verification_status", "skipped")
        for r in reactive_results.values()
    ]
    confirmed = statuses.count("confirmed")
    total_checked = len([s for s in statuses if s not in ("skipped", "error")])

    reactive_accuracy = confirmed / total_checked if total_checked > 0 else 0.0

    # Proactive completeness
    completeness = proactive_result.get("completeness_assessment", {})
    missed_count = len(proactive_result.get("missed_data", []))
    completeness_score = proactive_result.get("overall_completeness_score", 0.0)

    # Critical issues
    critical_issues = []
    for field, result in reactive_results.items():
        for issue in result.get("issues", []):
            if issue.get("severity") in ("critical", "high"):
                critical_issues.append({
                    "field": field,
                    "issue": issue,
                })
    for missed in proactive_result.get("missed_data", []):
        if missed.get("importance") in ("critical", "high"):
            critical_issues.append({
                "field": missed.get("field"),
                "type": "missed_data",
                "missed": missed,
            })

    # Overall quality score
    quality_score = (reactive_accuracy * 0.6) + (completeness_score * 0.4)

    if quality_score >= 0.9 and not critical_issues:
        recommendation = "APPROVED"
    elif quality_score >= 0.7:
        recommendation = "APPROVED_WITH_NOTES"
    else:
        recommendation = "NEEDS_REVISION"

    return {
        "verification_metadata": {
            "company": meta["company"],
            "report_year": meta["report_year"],
            "verification_timestamp": datetime.now(timezone.utc).isoformat(),
            "verification_model": VERIFICATION_MODEL,
        },
        "reactive_validation": {
            "results": reactive_results,
            "summary": {
                "total_fields_checked": total_checked,
                "confirmed": confirmed,
                "issues_found": total_checked - confirmed,
                "accuracy_rate": round(reactive_accuracy, 3),
            },
        },
        "proactive_validation": proactive_result,
        "overall_verdict": {
            "quality_score": round(quality_score, 3),
            "reactive_accuracy": round(reactive_accuracy, 3),
            "proactive_completeness": completeness_score,
            "critical_issues_count": len(critical_issues),
            "critical_issues": critical_issues,
            "recommendation": recommendation,
        },
    }


def verify_extraction(
    api_key: str,
    extraction_result: dict,
    output_dir: str,
) -> dict:
    """Run full verification pipeline on a single extraction result.

    This is the main entry point for verification. It runs both reactive
    and proactive checks, saves evidence PNGs, and produces a combined report.

    Args:
        api_key: OpenAI API key.
        extraction_result: Output from extract_single_report().
        output_dir: Directory to save verification results and evidence PNGs.

    Returns:
        Combined verification report.
    """
    meta = extraction_result["extraction_metadata"]
    company = meta["company"]
    year = meta["report_year"]
    pdf_path = meta["pdf_path"]

    company_dir = os.path.join(output_dir, company.lower().replace(" ", "_"))
    evidence_dir = os.path.join(company_dir, "evidence", f"{company.lower().replace(' ', '_')}_{year}")
    os.makedirs(evidence_dir, exist_ok=True)

    client = OpenAI(api_key=api_key)

    # Phase 1: Reactive verification (per-field, per-page)
    logger.info("Starting REACTIVE verification for %s %d...", company, year)
    reactive_results = verify_reactive(client, extraction_result, evidence_dir)

    # Phase 2: Proactive verification (full PDF scan for missed data)
    logger.info("Starting PROACTIVE verification for %s %d...", company, year)
    proactive_result = verify_proactive(client, extraction_result)

    # Save evidence for any missed data
    proactive_result = save_proactive_evidence(proactive_result, pdf_path, evidence_dir)

    # Build combined report
    report = build_verification_summary(extraction_result, reactive_results, proactive_result)

    # Save verification report
    report_filename = f"verification_{company.lower().replace(' ', '_')}_{year}.json"
    report_path = os.path.join(company_dir, report_filename)
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    logger.info("Saved verification report to %s", report_path)

    return report
