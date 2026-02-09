export interface CompanyTarget {
  reductionPercent: number;
  targetYear: number;
  baseYear: number;
  baseEmissions: number;
  description: string;
}

export interface CompanyYear {
  year: number;
  scope1: { value: number; unit: string };
  scope2: { value: number; unit: string };
  assurance: boolean;
  target: CompanyTarget;
  revenue: number;
  employees: number;
  actionPlan: string;
}

export interface CompanyScores {
  emission: number;
  scope1Emission: number;
  scope2Emission: number;
  dataReliability: boolean;
  strategicDirection: { score: number; explanation: string };
  credibility: { score: number; explanation: string };
  overall: number;
}

export interface Company {
  id: string;
  name: string;
  sector: string;
  color: string;
  years: CompanyYear[];
  scores: CompanyScores;
  conclusion: string;
}

export function getScoreColor(score: number): string {
  if (score >= 80) return "score-excellent";
  if (score >= 60) return "score-good";
  if (score >= 40) return "score-moderate";
  return "score-poor";
}

export function getScoreColorHex(score: number): string {
  if (score >= 80) return "#22c55e";
  if (score >= 60) return "#eab308";
  if (score >= 40) return "#f97316";
  return "#ef4444";
}

export function formatEmissions(value: number): string {
  if (value >= 1000000) return `${(value / 1000000).toFixed(1)}M`;
  if (value >= 1000) return `${(value / 1000).toFixed(0)}K`;
  return value.toString();
}

