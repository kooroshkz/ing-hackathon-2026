export interface CompanyTarget {
  reductionPercent: number;
  targetYear: number;
  baseYear: number;
  baseEmissions: number;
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
  dataReliability: boolean;
  strategicDirection: { score: number; explanation: string };
  credibility: { score: number; explanation: string };
  overall: number;
}

export interface Company {
  id: string;
  name: string;
  years: CompanyYear[];
  scores: CompanyScores;
  conclusion: string;
}
