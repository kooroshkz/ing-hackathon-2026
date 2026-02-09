import type { Company } from "@/data/mockData";

const API_BASE = "/api";

export interface CompanySummary {
  id: string;
  name: string;
  sector: string;
  color: string;
  overall: number;
}

export interface AnalysisResponse {
  company_id: string;
  financing_recommendation: "FINANCE" | "CONDITIONAL" | "REJECT";
  risk_profile: "LOW" | "MEDIUM" | "HIGH";
  scorecard: {
    emission_trend: { status: string; value: string };
    data_reliability: { status: string; verified: boolean };
    strategic_direction: { score: number; status: string };
    credibility: { score: number; status: string };
    overall_score: number;
  };
  bank_memo: string;
}

export async function fetchCompanies(): Promise<CompanySummary[]> {
  const res = await fetch(`${API_BASE}/companies`);
  if (!res.ok) throw new Error("Failed to fetch companies");
  return res.json();
}

export async function fetchCompany(id: string): Promise<Company> {
  const res = await fetch(`${API_BASE}/companies/${id}`);
  if (!res.ok) throw new Error("Failed to fetch company");
  return res.json();
}

export async function fetchAllCompanies(): Promise<Company[]> {
  const summaries = await fetchCompanies();
  const companies = await Promise.all(
    summaries.map((s) => fetchCompany(s.id))
  );
  return companies;
}

export async function fetchAnalysis(id: string): Promise<AnalysisResponse> {
  const res = await fetch(`${API_BASE}/companies/${id}/analysis`);
  if (!res.ok) throw new Error("Failed to fetch analysis");
  return res.json();
}
