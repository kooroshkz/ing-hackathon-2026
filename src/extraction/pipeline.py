"""ESG extraction + verification pipeline.

End-to-end pipeline that:
1. Discovers PDF reports from the reports/ directory
2. Extracts ESG data using GPT-4o (including prior-year values)
3. Verifies each extraction (reactive + proactive)
4. Cross-verifies values across years of the same company
5. Saves evidence PNGs with highlighted source quotes
6. Converts results into the frontend database format (backend/database.json)
7. Produces a final report with verdict

Usage:
    # Extract + verify ALL companies (8 companies x 3 years = 24 reports)
    python src/extraction/pipeline.py

    # Extract + verify a single company (3 reports)
    python src/extraction/pipeline.py --company Amazon

Output structure in data/raw/{company}/:
    extraction_{company}_{year}.json          - Raw extraction results
    verification_{company}_{year}.json        - Per-report verification
    cross_verification_{company}.json         - Cross-year comparison
    evidence/{company}_{year}/                - PNG screenshots of cited pages
        evidence_{company}_{year}_{field}_p{page}.png  - Highlighted evidence
        evidence_missed_{field}_p{page}.png            - Missed data evidence

Frontend output:
    backend/database.json                     - Combined frontend database
"""

import json
import logging
import os
from pathlib import Path

from extract_esg import build_requests, extract_esg_data
from verify_esg import verify_extraction
from cross_verify import cross_verify_all, print_cross_verification_summary
from convert_to_frontend import convert_all

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def run_pipeline(api_key: str, reports_dir: str, output_dir: str, company: str | None = None):
    """Run the full extraction + verification pipeline.

    Args:
        api_key: OpenAI API key.
        reports_dir: Path to the reports root directory.
        output_dir: Path to save all outputs (extractions, verifications, evidence).
        company: Optional company name to filter (runs all if None).
    """
    # Step 1: Discover reports
    requests = build_requests(reports_dir, company=company)
    if not requests:
        logger.error("No reports found. Check the reports/ directory.")
        return

    total = sum(len(r["reports"]) for r in requests)
    companies = [r["company"] for r in requests]
    logger.info("Pipeline starting: %d reports from %s", total, ", ".join(companies))

    # Step 2: Extract ESG data
    logger.info("=" * 60)
    logger.info("PHASE 1: EXTRACTION")
    logger.info("=" * 60)
    extraction_results = extract_esg_data(
        api_key=api_key,
        extraction_requests=requests,
        output_dir=output_dir,
    )

    # Step 3: Verify each extraction
    logger.info("=" * 60)
    logger.info("PHASE 2: VERIFICATION")
    logger.info("=" * 60)
    verification_results = []
    for extraction in extraction_results:
        meta = extraction["extraction_metadata"]
        if extraction["extracted_data"] is None:
            logger.warning(
                "Skipping verification for %s %d (extraction failed)",
                meta["company"], meta["report_year"],
            )
            continue

        verification = verify_extraction(
            api_key=api_key,
            extraction_result=extraction,
            output_dir=output_dir,
        )
        verification_results.append(verification)

    # Step 4: Cross-report verification (compare values across years)
    logger.info("=" * 60)
    logger.info("PHASE 3: CROSS-REPORT VERIFICATION")
    logger.info("=" * 60)
    cross_reports = cross_verify_all(extraction_results, output_dir)

    # Step 5: Convert to frontend format
    logger.info("=" * 60)
    logger.info("PHASE 4: CONVERT TO FRONTEND FORMAT")
    logger.info("=" * 60)
    project_root = Path(output_dir).parent.parent
    frontend_db_path = str(project_root / "backend" / "database.json")
    convert_all(raw_base_dir=output_dir, output_path=frontend_db_path, company=company)
    logger.info("Frontend database written to %s", frontend_db_path)

    # Step 6: Print summary
    logger.info("=" * 60)
    logger.info("PIPELINE COMPLETE")
    logger.info("=" * 60)
    print_pipeline_summary(extraction_results, verification_results, output_dir)
    print_cross_verification_summary(cross_reports)


def print_pipeline_summary(
    extractions: list[dict],
    verifications: list[dict],
    output_dir: str,
):
    """Print a human-readable summary of the pipeline results.

    Args:
        extractions: List of extraction results.
        verifications: List of verification results.
        output_dir: Path where outputs were saved.
    """
    print(f"\n{'='*70}")
    print("ESG EXTRACTION + VERIFICATION SUMMARY")
    print(f"{'='*70}")

    successful = sum(1 for e in extractions if e["extracted_data"] is not None)
    print(f"\nExtractions: {successful}/{len(extractions)} successful")

    for verification in verifications:
        v_meta = verification["verification_metadata"]
        verdict = verification["overall_verdict"]
        reactive = verification["reactive_validation"]["summary"]

        print(f"\n{'~'*50}")
        print(f"{v_meta['company']} - {v_meta['report_year']}")
        print(f"{'~'*50}")

        # Reactive summary
        print(f"  Reactive: {reactive['confirmed']}/{reactive['total_fields_checked']} "
              f"fields confirmed (accuracy: {reactive['accuracy_rate']:.0%})")

        # Show per-field status
        for field, result in verification["reactive_validation"]["results"].items():
            status = result.get("verification_status", "?")
            evidence = result.get("evidence_png", "")
            status_icon = {
                "confirmed": "[OK]",
                "partial_match": "[~~]",
                "value_mismatch": "[!!]",
                "wrong_page": "[??]",
                "hallucination": "[XX]",
                "skipped": "[--]",
                "error": "[ER]",
            }.get(status, "[??]")
            evidence_note = f"  -> {evidence}" if evidence else ""
            print(f"    {status_icon} {field}: {status}{evidence_note}")

        # Proactive summary
        proactive = verification.get("proactive_validation", {})
        missed = proactive.get("missed_data", [])
        completeness = proactive.get("overall_completeness_score", "?")
        if missed:
            print(f"\n  Proactive: {len(missed)} missed items found "
                  f"(completeness: {completeness})")
            for item in missed:
                importance = item.get("importance", "?")
                imp_icon = {"critical": "!!!", "high": "!!", "medium": "!", "low": "."}.get(
                    importance, "?"
                )
                evidence = item.get("evidence_png", "")
                evidence_note = f"\n             -> {evidence}" if evidence else ""
                print(f"    [{imp_icon}] {item.get('field')}: "
                      f"{item.get('missed_value', '?')[:60]} "
                      f"(p.{item.get('page_number')}){evidence_note}")
        else:
            print(f"\n  Proactive: No missed data found (completeness: {completeness})")

        # Verdict
        rec = verdict["recommendation"]
        rec_icon = {"APPROVED": "[OK]", "APPROVED_WITH_NOTES": "[OK*]", "NEEDS_REVISION": "[!!]"}.get(
            rec, "[??]"
        )
        print(f"\n  VERDICT: {rec_icon} {rec} "
              f"(quality: {verdict['quality_score']:.0%}, "
              f"critical issues: {verdict['critical_issues_count']})")

    print(f"\n{'='*70}")
    print(f"All outputs saved to: {output_dir}/<company>/")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="ESG extraction + verification pipeline")
    parser.add_argument(
        "--company", type=str, default=None,
        help="Extract + verify a single company (e.g. 'Amazon'). Runs all if omitted.",
    )
    args = parser.parse_args()

    API_KEY = os.environ.get(
        "OPENAI_API_KEY",
        "sk-proj-eB8x0-Zyv1yJWnql9Zibvb-vsiUr4TOdpARU5ZYtUk5gtCZqRqnWoRQr4-"
        "aERHDJkC7Pl1dv6ZT3BlbkFJgFkznQphxqH_eQfExypltq7o-ikd_F7r2H3WszJApIl"
        "LFAi0dFY7mPmq1z4YOThI8Qx2fDCtAA",
    )
    PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
    REPORTS_DIR = str(PROJECT_ROOT / "reports")
    OUTPUT_DIR = str(PROJECT_ROOT / "data" / "raw")

    run_pipeline(
        api_key=API_KEY,
        reports_dir=REPORTS_DIR,
        output_dir=OUTPUT_DIR,
        company=args.company,
    )
