// API base URL - uses Vite proxy in development, adjust for production
const API_BASE_URL = '/api';

export interface Target {
  type: string;
  reductionPercent: number;
  targetYear: number;
  baseYear: number;
  baseEmissions: number;
}

export interface YearData {
  year: number;
  scope1: { value: number; unit: string };
  scope2: { value: number; unit: string };
  assurance: boolean;
  targets: Target[];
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

export interface BackendCompany {
  id: string;
  name: string;
  years: YearData[];
  scores: CompanyScores;
  conclusion: string;
}

// Fetch all companies with full data and scores
export async function fetchCompanies(): Promise<BackendCompany[]> {
  const response = await fetch(`${API_BASE_URL}/companies`);
  if (!response.ok) {
    throw new Error('Failed to fetch companies');
  }
  return response.json();
}

// Fetch detailed data for a specific company
export async function fetchCompanyById(companyId: string): Promise<BackendCompany> {
  const response = await fetch(`${API_BASE_URL}/companies/${companyId}`);
  if (!response.ok) {
    throw new Error(`Failed to fetch data for ${companyId}`);
  }
  return response.json();
}

// Fetch yearly data for a company
export async function fetchCompanyYears(companyId: string, year?: number) {
  const url = year 
    ? `${API_BASE_URL}/companies/${companyId}/years?year=${year}`
    : `${API_BASE_URL}/companies/${companyId}/years`;
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch yearly data for ${companyId}`);
  }
  return response.json();
}

// Fetch only scores for a company
export async function fetchCompanyScores(companyId: string) {
  const response = await fetch(`${API_BASE_URL}/companies/${companyId}/scores`);
  if (!response.ok) {
    throw new Error(`Failed to fetch scores for ${companyId}`);
  }
  return response.json();
}
