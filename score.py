#!/usr/bin/env python3
"""
score.py — Sustainability Scoring Pipeline for ING Hackathon

Evaluates 8 companies × 3 years across 5 scoring dimensions:
  1. Emissions Performance (intensity-based, peer-ranked)
  2. Assurance (boolean)
  3. Strategic Direction (LLM scorecard)
  4. Action Plan Credibility (LLM scorecard)
  5. Relative Positioning (composite peer comparison)
"""

import json
import os
import sys
import csv
import math
from pathlib import Path
from textwrap import dedent

import anthropic

# ── Configuration ────────────────────────────────────────────────────────────

MODEL = "claude-sonnet-4-5-20250929"
JSON_DIR = Path("data/output/json")
OUT_DIR = Path("data/output")

PEER_GROUPS = {
    "Energy": ["BP", "Shell", "ENGIE", "SSE"],
    "Food & Beverage": ["Coca Cola", "Nestle"],
    "Technology": ["Intel", "Amazon"],
}

COMPANY_TO_PEER = {}
for group, companies in PEER_GROUPS.items():
    for c in companies:
        COMPANY_TO_PEER[c] = group

# Normalize variant company names from extraction to canonical names
COMPANY_NAME_MAP = {
    "The Coca-Cola Company": "Coca Cola",
    "Coca-Cola": "Coca Cola",
    "Nestlé": "Nestle",
}

# Currency → USD conversion factors
CURRENCY_TO_USD = {
    "USD": 1.0,
    "EUR": 1.10,
    "CHF": 1.12,
    "GBP": 1.27,
}

# Emissions unit → tCO2e multipliers
UNIT_TO_TCO2E = {
    "MtCO2e": 1e6,
    "ktCO2e": 1e3,
    "tCO2e": 1.0,
}

# Composite weights for Score 5
WEIGHT_EMISSIONS = 0.50
WEIGHT_ASSURANCE = 0.10
WEIGHT_STRATEGIC = 0.20
WEIGHT_ACTION = 0.20

# ── Data Loading ─────────────────────────────────────────────────────────────


def _normalize_company_name(name: str) -> str:
    """Map variant company names to canonical form."""
    return COMPANY_NAME_MAP.get(name, name)


def load_all_records() -> list[dict]:
    """Load all JSON extraction records from the output directory."""
    records = []
    for path in sorted(JSON_DIR.glob("*.json")):
        with open(path) as f:
            rec = json.load(f)
        rec["_file"] = path.name
        rec["company_name"] = _normalize_company_name(rec["company_name"])
        records.append(rec)
    print(f"Loaded {len(records)} records from {JSON_DIR}")
    return records


# ── Score 1: Emissions Performance ───────────────────────────────────────────


def _normalize_revenue_usd_millions(rev: dict | None) -> float | None:
    """Convert revenue to USD millions."""
    if rev is None or rev.get("value") is None:
        return None
    value = rev["value"]
    unit = (rev.get("unit") or "").lower()
    currency = rev.get("currency") or "USD"

    fx = CURRENCY_TO_USD.get(currency, 1.0)

    # Normalize to millions
    if "billion" in unit:
        value_m = value * 1000
    elif "million" in unit:
        value_m = value
    elif "thousand" in unit:
        value_m = value / 1000
    else:
        # Assume raw number — could be billions if large
        if value > 1e6:
            value_m = value / 1e6
        else:
            value_m = value

    return value_m * fx


def _normalize_emissions_tco2e(emissions: dict | None) -> float | None:
    """Convert emissions to tCO2e."""
    if emissions is None or emissions.get("value") is None:
        return None
    value = emissions["value"]
    unit = emissions.get("unit") or ""

    # Try exact match first
    mult = UNIT_TO_TCO2E.get(unit)
    if mult is None:
        # Try case-insensitive matching
        unit_lower = unit.lower()
        for key, m in UNIT_TO_TCO2E.items():
            if key.lower() == unit_lower:
                mult = m
                break
    if mult is None:
        # Fallback: if unit contains "mt" assume megatonnes
        if "mt" in unit.lower() or "million" in unit.lower():
            mult = 1e6
        elif "kt" in unit.lower() or "thousand" in unit.lower():
            mult = 1e3
        else:
            mult = 1.0

    return value * mult


def compute_size_weight(rec: dict) -> float | None:
    """Compute company size weight from revenue and employees."""
    rev_m = _normalize_revenue_usd_millions(rec.get("revenue"))
    emp = None
    if rec.get("employees") and rec["employees"].get("value"):
        emp = rec["employees"]["value"]

    if rev_m is not None and emp is not None:
        return math.sqrt(rev_m * emp)
    elif rev_m is not None:
        return rev_m
    elif emp is not None:
        return float(emp)
    return None


def compute_emissions_intensity(rec: dict) -> dict:
    """Compute scope 1 and scope 2 intensity for a record."""
    size = compute_size_weight(rec)
    s1 = _normalize_emissions_tco2e(rec.get("scope_1_emissions"))
    s2 = _normalize_emissions_tco2e(rec.get("scope_2_emissions_market_based"))

    result = {
        "size_weight": size,
        "scope_1_tco2e": s1,
        "scope_2_tco2e": s2,
        "scope_1_intensity": None,
        "scope_2_intensity": None,
        "combined_intensity": None,
    }

    if size and size > 0:
        if s1 is not None:
            result["scope_1_intensity"] = s1 / size
        if s2 is not None:
            result["scope_2_intensity"] = s2 / size
        if s1 is not None and s2 is not None:
            result["combined_intensity"] = (s1 + s2) / size

    return result


def _rank_by_intensity(
    records: list[dict], intensities: dict[str, dict], intensity_key: str
) -> dict[str, float | None]:
    """
    Rank companies within peer group by a given intensity key.
    Best (lowest) = 10, worst (highest) = 0, linear interpolation.
    Returns {company_year_key: score}.
    """
    groups: dict[str, list[tuple[str, float]]] = {}
    for rec in records:
        company = rec["company_name"]
        year = rec["reporting_year"]
        key = f"{company}_{year}"
        peer = COMPANY_TO_PEER.get(company)
        if peer is None:
            continue
        intensity = intensities[key].get(intensity_key)
        if intensity is None:
            continue
        group_key = f"{peer}_{year}"
        groups.setdefault(group_key, []).append((key, intensity))

    scores = {}
    for group_key, items in groups.items():
        if len(items) <= 1:
            for k, _ in items:
                scores[k] = 5.0
            continue

        vals = [v for _, v in items]
        min_v = min(vals)
        max_v = max(vals)
        rng = max_v - min_v

        for k, v in items:
            if rng == 0:
                scores[k] = 5.0
            else:
                scores[k] = 10.0 * (1.0 - (v - min_v) / rng)

    return scores


def rank_within_peer_group(
    records: list[dict], intensities: dict[str, dict]
) -> dict[str, float | None]:
    """Score 1: Rank by combined intensity."""
    return _rank_by_intensity(records, intensities, "combined_intensity")


def rank_scope1_within_peer_group(
    records: list[dict], intensities: dict[str, dict]
) -> dict[str, float | None]:
    """Rank by scope 1 intensity only."""
    return _rank_by_intensity(records, intensities, "scope_1_intensity")


def rank_scope2_within_peer_group(
    records: list[dict], intensities: dict[str, dict]
) -> dict[str, float | None]:
    """Rank by scope 2 intensity only."""
    return _rank_by_intensity(records, intensities, "scope_2_intensity")


# ── Score 2: Assurance ───────────────────────────────────────────────────────


def extract_assurance(rec: dict) -> int | None:
    """Return 1 if assured, 0 if not, None if missing."""
    assurance = rec.get("external_assurance")
    if assurance is None or assurance.get("value") is None:
        return None
    return 1 if assurance["value"] else 0


# ── Scores 3 & 4: LLM Scorecards ────────────────────────────────────────────

LLM_PROMPT = dedent("""\
You are an ESG analyst scoring a company's sustainability strategy and action plan.

Company: {company}
Peer Group: {peer_group}

Below are the company's GHG reduction targets and ESG action plan summaries for 3 reporting years.

{year_data}

─── TASK ───
Score the company on TWO dimensions. For each sub-score, provide:
  1. "reasoning" (3–6 sentences): Your chain-of-thought analysis BEFORE scoring. You MUST:
     - Cite specific data from the input (e.g., "Scope 1 went from 38.6 to 29.8 MtCO2e").
     - Compare against relevant benchmarks (Paris Agreement 1.5°C pathway, SBTi targets, sector norms).
     - Analyse year-over-year trends across all 3 reporting years.
     - Identify any gaps, inconsistencies, or missing information.
     - Weigh positive evidence against negative evidence to justify the score.
  2. "score" (integer 0–10): The final score, informed by your reasoning.
  3. "explanation" (one sentence): A concise summary of why this score was given.

DIMENSION A — Strategic Direction:
  A1. Specificity (0-10): Are the targets specific and clearly defined?
  A2. Measurability (0-10): Are targets quantified with base years and target years?
  A3. Market Alignment (0-10): Consistent with Paris Agreement / SBTi / net-zero 2050?
  A4. Year-over-Year Progress (0-10): Do actual emissions or reported actions show progress toward targets?

DIMENSION B — Action Plan Credibility:
  B1. Concreteness (0-10): Are specific measures and initiatives described?
  B2. Feasibility (0-10): Are the actions realistic for this sector and scale?
  B3. Target Support (0-10): Do the actions logically support the stated targets?

Respond in EXACTLY this JSON format (no markdown fences, no extra text):
{{
  "strategic_direction": {{
    "specificity": {{"reasoning": "<str>", "score": <int>, "explanation": "<str>"}},
    "measurability": {{"reasoning": "<str>", "score": <int>, "explanation": "<str>"}},
    "market_alignment": {{"reasoning": "<str>", "score": <int>, "explanation": "<str>"}},
    "yoy_progress": {{"reasoning": "<str>", "score": <int>, "explanation": "<str>"}},
    "overall": <float>
  }},
  "action_plan_credibility": {{
    "concreteness": {{"reasoning": "<str>", "score": <int>, "explanation": "<str>"}},
    "feasibility": {{"reasoning": "<str>", "score": <int>, "explanation": "<str>"}},
    "target_support": {{"reasoning": "<str>", "score": <int>, "explanation": "<str>"}},
    "overall": <float>
  }}
}}

The "overall" for strategic direction = average of the 4 sub-scores.
The "overall" for action plan credibility = average of the 3 sub-scores.
""")


def _build_year_block(rec: dict) -> str:
    """Build text block for one year's data."""
    year = rec["reporting_year"]
    target = rec.get("ghg_reduction_target") or {}
    action = rec.get("esg_action_plan_summary") or {}

    target_str = target.get("target_value") or "Not available"
    target_year = target.get("target_year")
    base_year = target.get("base_year")
    action_str = action.get("text") or "Not available"

    s1 = rec.get("scope_1_emissions") or {}
    s2 = rec.get("scope_2_emissions_market_based") or {}
    s1_str = f"{s1.get('value')} {s1.get('unit', '')}" if s1.get("value") else "N/A"
    s2_str = f"{s2.get('value')} {s2.get('unit', '')}" if s2.get("value") else "N/A"

    lines = [
        f"── Year {year} ──",
        f"GHG Target: {target_str}",
    ]
    if target_year:
        lines.append(f"  Target Year: {target_year}")
    if base_year:
        lines.append(f"  Base Year: {base_year}")
    lines.extend([
        f"Scope 1 Emissions: {s1_str}",
        f"Scope 2 Emissions (market-based): {s2_str}",
        f"Action Plan: {action_str}",
        "",
    ])
    return "\n".join(lines)


def call_llm_scorecards(
    client: anthropic.Anthropic,
    company: str,
    company_records: list[dict],
) -> dict:
    """Call Claude API to get strategic direction + action plan credibility scores."""
    peer = COMPANY_TO_PEER.get(company, "Unknown")
    year_data = "\n".join(_build_year_block(r) for r in sorted(company_records, key=lambda r: r["reporting_year"]))

    prompt = LLM_PROMPT.format(
        company=company,
        peer_group=peer,
        year_data=year_data,
    )

    msg = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = msg.content[0].text.strip()
    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
        if raw.endswith("```"):
            raw = raw[: raw.rfind("```")]
        raw = raw.strip()

    return json.loads(raw)


def get_all_llm_scores(
    client: anthropic.Anthropic,
    records: list[dict],
) -> dict[str, dict]:
    """Get LLM scores for all companies (one call per company)."""
    # Group records by company
    by_company: dict[str, list[dict]] = {}
    for rec in records:
        by_company.setdefault(rec["company_name"], []).append(rec)

    results = {}
    for company, recs in sorted(by_company.items()):
        print(f"  Scoring {company}...", end=" ", flush=True)
        try:
            scores = call_llm_scorecards(client, company, recs)
            results[company] = scores
            sd = scores["strategic_direction"]["overall"]
            ap = scores["action_plan_credibility"]["overall"]
            print(f"Strategic={sd:.1f}, ActionPlan={ap:.1f}")
        except Exception as e:
            print(f"ERROR: {e}")
            results[company] = None
    return results


# ── Score 5: Relative Positioning ────────────────────────────────────────────


def compute_percentile_within_group(values: list[tuple[str, float]]) -> dict[str, float]:
    """Compute percentile rank (0-100) within a list. Higher = better."""
    if not values:
        return {}
    sorted_vals = sorted(values, key=lambda x: x[1])
    n = len(sorted_vals)
    result = {}
    for rank_idx, (key, _) in enumerate(sorted_vals):
        # Percentile: proportion of values below this one
        result[key] = (rank_idx / max(n - 1, 1)) * 100.0
    return result


def compute_peer_rankings(
    records: list[dict],
    emissions_scores: dict[str, float | None],
    assurance_scores: dict[str, int | None],
    llm_scores: dict[str, dict | None],
) -> list[dict]:
    """Compute peer-group rankings and composite scores."""
    # Group records by peer group (across all years for each company)
    # Use the latest year's data for ranking
    latest: dict[str, dict] = {}
    for rec in records:
        company = rec["company_name"]
        year = rec["reporting_year"]
        key = f"{company}_{year}"
        if company not in latest or year > latest[company]["reporting_year"]:
            latest[company] = rec
            latest[company]["_key"] = key

    rankings = []
    for group_name, companies in PEER_GROUPS.items():
        # Gather scores for each company
        emission_vals = []
        strategic_vals = []
        action_vals = []

        company_data = {}
        for company in companies:
            if company not in latest:
                continue
            key = latest[company]["_key"]

            em_score = emissions_scores.get(key)
            ass_score = assurance_scores.get(key)

            llm = llm_scores.get(company)
            strat_score = None
            action_score = None
            if llm:
                strat_score = llm.get("strategic_direction", {}).get("overall")
                action_score = llm.get("action_plan_credibility", {}).get("overall")

            company_data[company] = {
                "emissions_score": em_score,
                "assurance_score": ass_score,
                "strategic_score": strat_score,
                "action_score": action_score,
            }

            if em_score is not None:
                emission_vals.append((company, em_score))
            if strat_score is not None:
                strategic_vals.append((company, strat_score))
            if action_score is not None:
                action_vals.append((company, action_score))

        # Compute percentiles
        em_pct = compute_percentile_within_group(emission_vals)
        st_pct = compute_percentile_within_group(strategic_vals)
        ac_pct = compute_percentile_within_group(action_vals)

        for company in companies:
            if company not in company_data:
                continue
            d = company_data[company]
            ep = em_pct.get(company)
            sp = st_pct.get(company)
            ap = ac_pct.get(company)

            # Composite score
            parts = []
            weights_used = 0.0
            if ep is not None:
                parts.append(WEIGHT_EMISSIONS * ep)
                weights_used += WEIGHT_EMISSIONS
            if d["assurance_score"] is not None:
                parts.append(WEIGHT_ASSURANCE * d["assurance_score"] * 100)
                weights_used += WEIGHT_ASSURANCE
            if sp is not None:
                parts.append(WEIGHT_STRATEGIC * sp)
                weights_used += WEIGHT_STRATEGIC
            if ap is not None:
                parts.append(WEIGHT_ACTION * ap)
                weights_used += WEIGHT_ACTION

            composite = sum(parts) / weights_used if weights_used > 0 else None

            rankings.append({
                "peer_group": group_name,
                "company": company,
                "latest_year": latest[company]["reporting_year"],
                "emissions_percentile": round(ep, 1) if ep is not None else None,
                "assurance_score": d["assurance_score"],
                "strategic_percentile": round(sp, 1) if sp is not None else None,
                "action_plan_percentile": round(ap, 1) if ap is not None else None,
                "composite_score": round(composite, 1) if composite is not None else None,
            })

    # Sort by peer group, then composite descending
    rankings.sort(key=lambda r: (r["peer_group"], -(r["composite_score"] or 0)))
    return rankings


# ── Output Writers ───────────────────────────────────────────────────────────


def write_scores_csv(
    records: list[dict],
    intensities: dict[str, dict],
    emissions_scores: dict[str, float | None],
    scope1_scores: dict[str, float | None],
    scope2_scores: dict[str, float | None],
    assurance_scores: dict[str, int | None],
    llm_scores: dict[str, dict | None],
    path: Path,
):
    """Write scores.csv with all scores per company-year."""
    fieldnames = [
        "company",
        "year",
        "peer_group",
        "scope_1_tco2e",
        "scope_2_tco2e",
        "size_weight",
        "combined_intensity",
        "emissions_score",
        "scope1_score",
        "scope2_score",
        "assurance_score",
        "strategic_direction_score",
        "action_plan_credibility_score",
    ]

    rows = []
    for rec in sorted(records, key=lambda r: (r["company_name"], r["reporting_year"])):
        company = rec["company_name"]
        year = rec["reporting_year"]
        key = f"{company}_{year}"
        inten = intensities.get(key, {})
        llm = llm_scores.get(company) or {}

        rows.append({
            "company": company,
            "year": year,
            "peer_group": COMPANY_TO_PEER.get(company, ""),
            "scope_1_tco2e": _fmt(inten.get("scope_1_tco2e")),
            "scope_2_tco2e": _fmt(inten.get("scope_2_tco2e")),
            "size_weight": _fmt(inten.get("size_weight")),
            "combined_intensity": _fmt(inten.get("combined_intensity")),
            "emissions_score": _fmt(emissions_scores.get(key)),
            "scope1_score": _fmt(scope1_scores.get(key)),
            "scope2_score": _fmt(scope2_scores.get(key)),
            "assurance_score": assurance_scores.get(key, ""),
            "strategic_direction_score": _fmt(llm.get("strategic_direction", {}).get("overall")),
            "action_plan_credibility_score": _fmt(llm.get("action_plan_credibility", {}).get("overall")),
        })

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {path} ({len(rows)} rows)")


def write_peer_comparison_csv(rankings: list[dict], path: Path):
    """Write peer_comparison.csv."""
    fieldnames = [
        "peer_group",
        "company",
        "latest_year",
        "emissions_percentile",
        "assurance_score",
        "strategic_percentile",
        "action_plan_percentile",
        "composite_score",
    ]
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rankings)
    print(f"Wrote {path} ({len(rankings)} rows)")


def write_scoring_details_json(llm_scores: dict[str, dict | None], path: Path):
    """Write full LLM explanations to JSON."""
    with open(path, "w") as f:
        json.dump(llm_scores, f, indent=2, ensure_ascii=False)
    print(f"Wrote {path}")


def _fmt(val) -> str:
    """Format a numeric value for CSV output."""
    if val is None:
        return ""
    if isinstance(val, float):
        return f"{val:.4f}" if abs(val) < 100 else f"{val:.1f}"
    return str(val)


# ── Summary Printer ──────────────────────────────────────────────────────────


def print_summary(
    records: list[dict],
    emissions_scores: dict[str, float | None],
    assurance_scores: dict[str, int | None],
    llm_scores: dict[str, dict | None],
    rankings: list[dict],
):
    """Print a summary table to stdout."""
    print("\n" + "=" * 90)
    print("SUSTAINABILITY SCORING SUMMARY")
    print("=" * 90)

    # Per-company-year table
    header = f"{'Company':<15} {'Year':<6} {'Emiss.':<8} {'Assur.':<7} {'Strat.':<8} {'Action':<8} {'Peer':<20}"
    print(header)
    print("-" * 90)

    for rec in sorted(records, key=lambda r: (r["company_name"], r["reporting_year"])):
        company = rec["company_name"]
        year = rec["reporting_year"]
        key = f"{company}_{year}"

        em = emissions_scores.get(key)
        ass = assurance_scores.get(key)
        llm = llm_scores.get(company) or {}
        strat = llm.get("strategic_direction", {}).get("overall")
        action = llm.get("action_plan_credibility", {}).get("overall")

        em_s = f"{em:.1f}" if em is not None else "N/A"
        ass_s = str(ass) if ass is not None else "N/A"
        strat_s = f"{strat:.1f}" if strat is not None else "N/A"
        action_s = f"{action:.1f}" if action is not None else "N/A"

        print(f"{company:<15} {year:<6} {em_s:<8} {ass_s:<7} {strat_s:<8} {action_s:<8} {COMPANY_TO_PEER.get(company, ''):<20}")

    # Peer comparison summary
    print("\n" + "=" * 90)
    print("PEER GROUP RANKINGS (latest year, composite score)")
    print("=" * 90)
    header2 = f"{'Peer Group':<20} {'Company':<15} {'Composite':<10} {'Em%':<8} {'Str%':<8} {'Act%':<8}"
    print(header2)
    print("-" * 90)

    for r in rankings:
        comp = r["composite_score"]
        comp_s = f"{comp:.1f}" if comp is not None else "N/A"
        ep = r["emissions_percentile"]
        sp = r["strategic_percentile"]
        ap = r["action_plan_percentile"]
        ep_s = f"{ep:.0f}" if ep is not None else "N/A"
        sp_s = f"{sp:.0f}" if sp is not None else "N/A"
        ap_s = f"{ap:.0f}" if ap is not None else "N/A"
        print(f"{r['peer_group']:<20} {r['company']:<15} {comp_s:<10} {ep_s:<8} {sp_s:<8} {ap_s:<8}")

    print("=" * 90)


# ── Main ─────────────────────────────────────────────────────────────────────


def main():
    # API key
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("ERROR: Set ANTHROPIC_API_KEY environment variable.", file=sys.stderr)
        sys.exit(1)
    client = anthropic.Anthropic(api_key=api_key)

    # Step 1: Load all records
    print("Step 1: Loading extraction records...")
    records = load_all_records()

    # Step 2: Compute emissions intensities + peer-ranked scores (Score 1)
    print("Step 2: Computing emissions intensities...")
    intensities = {}
    for rec in records:
        key = f"{rec['company_name']}_{rec['reporting_year']}"
        intensities[key] = compute_emissions_intensity(rec)

    emissions_scores = rank_within_peer_group(records, intensities)
    scope1_scores = rank_scope1_within_peer_group(records, intensities)
    scope2_scores = rank_scope2_within_peer_group(records, intensities)

    # Step 3: Extract assurance booleans (Score 2)
    print("Step 3: Extracting assurance scores...")
    assurance_map = {}
    for rec in records:
        key = f"{rec['company_name']}_{rec['reporting_year']}"
        assurance_map[key] = extract_assurance(rec)

    # Step 4: LLM scorecards for strategic direction + action plan (Scores 3 & 4)
    print("Step 4: Calling Claude for LLM scorecards (8 companies)...")
    llm_scores = get_all_llm_scores(client, records)

    # Step 5: Compute peer rankings (Score 5)
    print("Step 5: Computing peer rankings...")
    rankings = compute_peer_rankings(records, emissions_scores, assurance_map, llm_scores)

    # Step 6: Write outputs
    print("Step 6: Writing output files...")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_scores_csv(records, intensities, emissions_scores, scope1_scores, scope2_scores, assurance_map, llm_scores, OUT_DIR / "scores.csv")
    write_peer_comparison_csv(rankings, OUT_DIR / "peer_comparison.csv")
    write_scoring_details_json(llm_scores, OUT_DIR / "scoring_details.json")

    # Step 7: Print summary
    print_summary(records, emissions_scores, assurance_map, llm_scores, rankings)


if __name__ == "__main__":
    main()
