import { useQuery } from '@tanstack/react-query';
import {
  fetchCompanies,
  fetchCompanyById,
  fetchCompanyYears,
  type BackendCompany,
} from '@/services/api';
import type { Company, CompanyYear, CompanyScores } from '@/data/mockData';

// Color mapping for companies
const companyColors: Record<string, string> = {
  'Shell PLC': '#C8102E',
  'BP': '#007A33',
  'ENGIE': '#00B4D8',
  'SSE': '#0077C8',
  'Nestle': '#C8102E',
  'Coca Cola': '#F40009',
  'Amazon': '#FF9900',
  'Intel': '#0071C5',
};

// Sector mapping
const companySectors: Record<string, string> = {
  'Shell PLC': 'Oil & Gas',
  'BP': 'Oil & Gas',
  'ENGIE': 'Energy',
  'SSE': 'Energy',
  'Nestle': 'Food & Beverage',
  'Coca Cola': 'Food & Beverage',
  'Amazon': 'Technology',
  'Intel': 'Technology',
};

// Transform backend data to frontend format
function transformCompanyData(backendCompany: BackendCompany): Company {
  const years: CompanyYear[] = backendCompany.years.map((yearData) => ({
    year: yearData.year,
    scope1: yearData.scope1,
    scope2: yearData.scope2,
    assurance: yearData.assurance,
    revenue: yearData.revenue,
    employees: yearData.employees,
    actionPlan: yearData.actionPlan,
    // Transform the first target if available
    target: yearData.targets && yearData.targets.length > 0 ? {
      reductionPercent: yearData.targets[0].reductionPercent,
      targetYear: yearData.targets[0].targetYear,
      baseYear: yearData.targets[0].baseYear,
      baseEmissions: yearData.targets[0].baseEmissions,
      description: `${yearData.targets[0].reductionPercent}% reduction by ${yearData.targets[0].targetYear}`,
      type: yearData.targets[0].type === 'scope1' ? 'Scope 1' : 'Scope 2' as 'Scope 1' | 'Scope 2' | 'Scope 1+2' | 'Scope 1+2+3',
    } : undefined,
  }));

  return {
    id: backendCompany.id,
    name: backendCompany.name,
    sector: companySectors[backendCompany.name] || 'Unknown',
    color: companyColors[backendCompany.name] || '#666666',
    years,
    scores: backendCompany.scores,
    conclusion: backendCompany.conclusion,
  };
}

// Hook to fetch all companies with their data
export function useCompanies() {
  return useQuery({
    queryKey: ['companies'],
    queryFn: async () => {
      const companiesData = await fetchCompanies();
      return companiesData.map(transformCompanyData);
    },
  });
}

// Hook to fetch a single company's data
export function useCompany(companyId: string) {
  return useQuery({
    queryKey: ['company', companyId],
    queryFn: async () => {
      const companyData = await fetchCompanyById(companyId);
      return transformCompanyData(companyData);
    },
    enabled: !!companyId,
  });
}

// Hook to fetch company yearly data
export function useCompanyYears(companyId: string, year?: number) {
  return useQuery({
    queryKey: ['company-years', companyId, year],
    queryFn: () => fetchCompanyYears(companyId, year),
    enabled: !!companyId,
  });
}
