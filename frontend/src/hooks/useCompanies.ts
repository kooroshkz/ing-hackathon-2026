import { useQuery } from '@tanstack/react-query';
import {
  fetchCompanies,
  fetchCompanyESGData,
  fetchCompanyAnalysis,
  fetchCompanyMetric,
  type BackendCompany,
  type BackendAnalysis,
} from '@/services/api';
import type { Company, CompanyYear, CompanyScores } from '@/data/mockData';

// Color mapping for companies
const companyColors: Record<string, string> = {
  shell_plc: '#C8102E',
  bp_plc: '#007A33',
  engie: '#00B4D8',
  sse_plc: '#0077C8',
  nestle: '#C8102E',
  coca_cola: '#F40009',
  amazon: '#FF9900',
  intel: '#0071C5',
};

// Sector mapping
const companySectors: Record<string, string> = {
  shell_plc: 'Oil & Gas',
  bp_plc: 'Oil & Gas',
  engie: 'Energy',
  sse_plc: 'Energy',
  nestle: 'Food & Beverage',
  coca_cola: 'Food & Beverage',
  amazon: 'Technology',
  intel: 'Technology',
};

// Transform backend data to frontend format
function transformCompanyData(
  backendCompany: BackendCompany,
  analysis?: BackendAnalysis
): Company {
  const years: CompanyYear[] = backendCompany.reports.map((report) => ({
    year: report.year,
    scope1: { value: report.scope_1, unit: 'tCO₂e' },
    scope2: { value: report.scope_2, unit: 'tCO₂e' },
    assurance: report.assurance,
    revenue: 0, // Not available in backend data
    employees: 0, // Not available in backend data
    actionPlan: '', // Not available in backend data
  }));

  // Calculate scores based on analysis if available
  const scores: CompanyScores = analysis
    ? {
        emission: calculateEmissionScore(analysis.scorecard.emission_trend.status),
        dataReliability: analysis.scorecard.data_reliability.verified,
        strategicDirection: {
          score: calculateStrategicScore(analysis.scorecard.target_ambition.status),
          explanation: `Target: ${analysis.scorecard.target_ambition.current_target}`,
        },
        credibility: {
          score: calculateCredibilityScore(analysis.risk_profile),
          explanation: analysis.bank_memo,
        },
        overall: calculateOverallScore(analysis),
      }
    : {
        emission: 50,
        dataReliability: false,
        strategicDirection: { score: 50, explanation: '' },
        credibility: { score: 50, explanation: '' },
        overall: 50,
      };

  return {
    id: backendCompany.id,
    name: backendCompany.name,
    sector: companySectors[backendCompany.id] || 'Unknown',
    color: companyColors[backendCompany.id] || '#666666',
    years,
    scores,
    conclusion: analysis?.bank_memo || '',
  };
}

// Helper functions to calculate scores
function calculateEmissionScore(trendStatus: string): number {
  switch (trendStatus) {
    case 'IMPROVING':
      return 75;
    case 'STAGNANT':
      return 50;
    case 'DETERIORATING':
      return 25;
    default:
      return 50;
  }
}

function calculateStrategicScore(targetStatus: string): number {
  return targetStatus === 'AMBITIOUS' ? 70 : 40;
}

function calculateCredibilityScore(riskProfile: string): number {
  switch (riskProfile) {
    case 'LOW':
      return 80;
    case 'MEDIUM':
      return 60;
    case 'HIGH':
      return 30;
    default:
      return 50;
  }
}

function calculateOverallScore(analysis: BackendAnalysis): number {
  const emissionScore = calculateEmissionScore(analysis.scorecard.emission_trend.status);
  const strategicScore = calculateStrategicScore(analysis.scorecard.target_ambition.status);
  const credibilityScore = calculateCredibilityScore(analysis.risk_profile);
  
  return Math.round((emissionScore * 0.4 + strategicScore * 0.3 + credibilityScore * 0.3));
}

// Hook to fetch all companies with their data
export function useCompanies() {
  return useQuery({
    queryKey: ['companies'],
    queryFn: async () => {
      const companiesList = await fetchCompanies();
      
      // Fetch detailed data for each company
      const companiesData = await Promise.all(
        companiesList.map(async (company) => {
          const [esgData, analysis] = await Promise.all([
            fetchCompanyESGData(company.id),
            fetchCompanyAnalysis(company.id).catch(() => undefined), // Don't fail if analysis is missing
          ]);
          
          return transformCompanyData(esgData, analysis);
        })
      );
      
      return companiesData;
    },
  });
}

// Hook to fetch a single company's data
export function useCompany(companyId: string) {
  return useQuery({
    queryKey: ['company', companyId],
    queryFn: async () => {
      const [esgData, analysis] = await Promise.all([
        fetchCompanyESGData(companyId),
        fetchCompanyAnalysis(companyId).catch(() => undefined),
      ]);
      
      return transformCompanyData(esgData, analysis);
    },
    enabled: !!companyId,
  });
}

// Hook to fetch company analysis
export function useCompanyAnalysis(companyId: string) {
  return useQuery({
    queryKey: ['company-analysis', companyId],
    queryFn: () => fetchCompanyAnalysis(companyId),
    enabled: !!companyId,
  });
}

// Hook to fetch specific metric for charts
export function useCompanyMetric(companyId: string, metric: string) {
  return useQuery({
    queryKey: ['company-metric', companyId, metric],
    queryFn: () => fetchCompanyMetric(companyId, metric),
    enabled: !!companyId && !!metric,
  });
}
