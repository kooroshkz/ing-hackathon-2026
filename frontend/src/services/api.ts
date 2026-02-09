// API base URL - uses Vite proxy in development, adjust for production
const API_BASE_URL = '/api';

export interface BackendReport {
  year: number;
  scope_1: number;
  scope_2: number;
  target_reduction_percent: number;
  assurance: boolean;
}

export interface BackendCompany {
  id: string;
  name: string;
  reports: BackendReport[];
}

export interface BackendAnalysis {
  company_id: string;
  financing_recommendation: string;
  risk_profile: string;
  scorecard: {
    emission_trend: {
      status: string;
      value: string;
    };
    data_reliability: {
      status: string;
      verified: boolean;
    };
    target_ambition: {
      current_target: string;
      status: string;
    };
  };
  bank_memo: string;
}

// Fetch all companies (list)
export async function fetchCompanies(): Promise<Array<{ id: string; name: string }>> {
  const response = await fetch(`${API_BASE_URL}/companies`);
  if (!response.ok) {
    throw new Error('Failed to fetch companies');
  }
  return response.json();
}

// Fetch detailed ESG data for a specific company
export async function fetchCompanyESGData(companyId: string): Promise<BackendCompany> {
  const response = await fetch(`${API_BASE_URL}/companies/${companyId}/esg-data`);
  if (!response.ok) {
    throw new Error(`Failed to fetch ESG data for ${companyId}`);
  }
  return response.json();
}

// Fetch analysis/insights for a specific company
export async function fetchCompanyAnalysis(companyId: string): Promise<BackendAnalysis> {
  const response = await fetch(`${API_BASE_URL}/companies/${companyId}/analysis`);
  if (!response.ok) {
    throw new Error(`Failed to fetch analysis for ${companyId}`);
  }
  return response.json();
}

// Fetch specific metric data (for charts)
export async function fetchCompanyMetric(companyId: string, metric: string) {
  const response = await fetch(`${API_BASE_URL}/companies/${companyId}/esg-data?metric=${metric}`);
  if (!response.ok) {
    throw new Error(`Failed to fetch ${metric} for ${companyId}`);
  }
  return response.json();
}
