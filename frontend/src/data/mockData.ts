export interface CompanyTarget {
  reductionPercent: number;
  targetYear: number;
  baseYear: number;
  baseEmissions: number;
  description: string;
  type: "Scope 1" | "Scope 2" | "Scope 1+2" | "Scope 1+2+3";
}

export interface CompanyYear {
  year: number;
  scope1: { value: number; unit: string };
  scope2: { value: number; unit: string };
  assurance: boolean;
  target?: CompanyTarget;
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
  sector: string;
  color: string;
  years: CompanyYear[];
  scores: CompanyScores;
  conclusion: string;
}

export const companies: Company[] = [
  {
    id: "shell",
    name: "Shell",
    sector: "Oil & Gas",
    color: "#C8102E",
    years: [
      {
        year: 2021,
        scope1: { value: 68000000, unit: "tCO₂e" },
        scope2: { value: 7200000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 30, targetYear: 2030, baseYear: 2016, baseEmissions: 83000000, description: "30% reduction in net carbon intensity by 2030 vs 2016 baseline", type: "Scope 1+2+3" },
        revenue: 261500,
        employees: 82000,
        actionPlan: "Investing in renewable energy, improving operational efficiency, expanding EV charging network, and scaling hydrogen production.",
      },
      {
        year: 2022,
        scope1: { value: 62000000, unit: "tCO₂e" },
        scope2: { value: 6800000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 30, targetYear: 2030, baseYear: 2016, baseEmissions: 83000000, description: "30% reduction in net carbon intensity by 2030 vs 2016 baseline", type: "Scope 1+2+3" },
        revenue: 381300,
        employees: 86000,
        actionPlan: "Accelerating wind and solar investments, deploying CCS technology, transitioning LNG portfolio to lower-emission sources.",
      },
      {
        year: 2023,
        scope1: { value: 58000000, unit: "tCO₂e" },
        scope2: { value: 6200000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 30, targetYear: 2030, baseYear: 2016, baseEmissions: 83000000, description: "30% reduction in net carbon intensity by 2030 vs 2016 baseline", type: "Scope 1+2+3" },
        revenue: 316600,
        employees: 87000,
        actionPlan: "Focusing on integrated energy solutions, expanding nature-based offsets, investing in biofuels and sustainable aviation fuel.",
      },
    ],
    scores: {
      emission: 72,
      dataReliability: true,
      strategicDirection: { score: 68, explanation: "Shell has set measurable intensity-based targets aligned with its Powering Progress strategy. However, recent pullback on some renewable commitments raises concerns about long-term ambition. Targets are specific and time-bound but rely heavily on carbon offsets and CCS which carry execution risk." },
      credibility: { score: 60, explanation: "Shell's action plans are comprehensive but recent strategic pivots toward fossil fuel profitability undermine credibility. The reliance on emerging technologies like CCS and hydrogen at scale remains unproven. Measurability is moderate—some actions lack quantified milestones." },
      overall: 68,
    },
    conclusion: "Shell demonstrates improving emission trends with consistent assurance coverage. However, strategic ambiguity around the pace of energy transition presents moderate transition risk. Suitable for transition-linked financing with sustainability KPIs tied to absolute emission reductions.",
  },
  {
    id: "bp",
    name: "BP",
    sector: "Oil & Gas",
    color: "#007A33",
    years: [
      {
        year: 2021,
        scope1: { value: 34200000, unit: "tCO₂e" },
        scope2: { value: 4800000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 35, targetYear: 2030, baseYear: 2019, baseEmissions: 44000000, description: "35-40% reduction in operational emissions by 2030 vs 2019", type: "Scope 1+2" },
        revenue: 157700,
        employees: 65900,
        actionPlan: "Building out renewable generation capacity, investing in convenience and mobility, scaling EV charging infrastructure.",
      },
      {
        year: 2022,
        scope1: { value: 31500000, unit: "tCO₂e" },
        scope2: { value: 4200000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 35, targetYear: 2030, baseYear: 2019, baseEmissions: 44000000, description: "35-40% reduction in operational emissions by 2030 vs 2019", type: "Scope 1+2" },
        revenue: 241400,
        employees: 62000,
        actionPlan: "Expanding offshore wind portfolio, scaling bioenergy and hydrogen production, implementing flaring reduction programs.",
      },
      {
        year: 2023,
        scope1: { value: 29800000, unit: "tCO₂e" },
        scope2: { value: 3900000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 35, targetYear: 2030, baseYear: 2019, baseEmissions: 44000000, description: "35-40% reduction in operational emissions by 2030 vs 2019", type: "Scope 1+2" },
        revenue: 197300,
        employees: 59300,
        actionPlan: "Diversifying into power trading, investing in green hydrogen, reducing methane intensity across operations.",
      },
    ],
    scores: {
      emission: 78,
      dataReliability: true,
      strategicDirection: { score: 65, explanation: "BP initially set ambitious net-zero goals but recently scaled back some 2030 renewable targets to prioritize oil and gas profitability. Targets remain time-bound but reduced ambition raises questions about strategic commitment to transition." },
      credibility: { score: 58, explanation: "Action plans initially showed strong diversification but recent strategy shifts toward hydrocarbon resilience weaken credibility. Measureable progress on flaring reduction is positive but overall direction is inconsistent." },
      overall: 66,
    },
    conclusion: "BP shows solid emission reduction trajectory and strong data reliability. However, recent strategic retreats from renewable ambitions increase transition risk perception. Consider sustainability-linked loans with strict KPI monitoring on absolute emission and renewable capacity targets.",
  },
  {
    id: "totalenergies",
    name: "TotalEnergies",
    sector: "Oil & Gas",
    color: "#E63946",
    years: [
      {
        year: 2021,
        scope1: { value: 37500000, unit: "tCO₂e" },
        scope2: { value: 5100000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 40, targetYear: 2030, baseYear: 2015, baseEmissions: 51000000, description: "40% reduction in Scope 1+2 emissions by 2030 vs 2015 baseline", type: "Scope 1+2" },
        revenue: 184700,
        employees: 101300,
        actionPlan: "Scaling solar and wind capacity to 35 GW by 2025, investing in battery storage, expanding LNG as bridge fuel.",
      },
      {
        year: 2022,
        scope1: { value: 35200000, unit: "tCO₂e" },
        scope2: { value: 4600000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 40, targetYear: 2030, baseYear: 2015, baseEmissions: 51000000, description: "40% reduction in Scope 1+2 emissions by 2030 vs 2015 baseline", type: "Scope 1+2" },
        revenue: 263300,
        employees: 101600,
        actionPlan: "Accelerating renewable buildout, piloting green hydrogen projects, enhancing energy efficiency in refining operations.",
      },
      {
        year: 2023,
        scope1: { value: 33100000, unit: "tCO₂e" },
        scope2: { value: 4100000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 40, targetYear: 2030, baseYear: 2015, baseEmissions: 51000000, description: "40% reduction in Scope 1+2 emissions by 2030 vs 2015 baseline", type: "Scope 1+2" },
        revenue: 218900,
        employees: 102600,
        actionPlan: "Targeting 100 GW renewable capacity by 2030, investing in CCUS, expanding integrated power business.",
      },
    ],
    scores: {
      emission: 82,
      dataReliability: true,
      strategicDirection: { score: 78, explanation: "TotalEnergies maintains the most aggressive renewable buildout among European majors with clear, quantified capacity targets. Strategy is well-articulated with dual focus on LNG as transition fuel and massive renewable expansion. Targets are specific and measurable." },
      credibility: { score: 75, explanation: "Action plans are highly credible with demonstrated renewable capacity additions year-over-year. Capital allocation increasingly favors low-carbon energy. However, continued LNG expansion may face regulatory and reputational headwinds." },
      overall: 80,
    },
    conclusion: "TotalEnergies is the strongest performer among European majors on ESG dimensions. Consistent emission reductions, ambitious and credible targets, and full assurance coverage make it a strong candidate for green and sustainability-linked financing instruments.",
  },
  {
    id: "equinor",
    name: "Equinor",
    sector: "Oil & Gas",
    color: "#1D3557",
    years: [
      {
        year: 2021,
        scope1: { value: 12100000, unit: "tCO₂e" },
        scope2: { value: 420000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 50, targetYear: 2030, baseYear: 2015, baseEmissions: 15200000, description: "50% reduction in operated Scope 1+2 by 2030 vs 2015", type: "Scope 1+2" },
        revenue: 90900,
        employees: 21100,
        actionPlan: "Electrifying offshore platforms, expanding offshore wind portfolio, developing CCS hubs in the North Sea.",
      },
      {
        year: 2022,
        scope1: { value: 11300000, unit: "tCO₂e" },
        scope2: { value: 380000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 50, targetYear: 2030, baseYear: 2015, baseEmissions: 15200000, description: "50% reduction in operated Scope 1+2 by 2030 vs 2015", type: "Scope 1+2" },
        revenue: 149700,
        employees: 22000,
        actionPlan: "Progressing Dogger Bank wind farm, scaling hydrogen projects, implementing operational emission reduction measures.",
      },
      {
        year: 2023,
        scope1: { value: 10500000, unit: "tCO₂e" },
        scope2: { value: 340000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 50, targetYear: 2030, baseYear: 2015, baseEmissions: 15200000, description: "50% reduction in operated Scope 1+2 by 2030 vs 2015", type: "Scope 1+2" },
        revenue: 107800,
        employees: 23000,
        actionPlan: "Advancing world-class offshore wind projects, deploying Northern Lights CCS, investing in low-carbon technology ventures.",
      },
    ],
    scores: {
      emission: 85,
      dataReliability: true,
      strategicDirection: { score: 82, explanation: "Equinor has the most ambitious reduction target among peers (50% by 2030). Strategy is highly specific with platform electrification and offshore wind as core levers. Government backing and Norwegian regulatory alignment strengthen target credibility." },
      credibility: { score: 80, explanation: "Action plans are highly credible with tangible project milestones (Dogger Bank, Northern Lights CCS). Strong government support and regulatory framework. Capital expenditure trends support stated ambitions with increasing low-carbon allocation." },
      overall: 84,
    },
    conclusion: "Equinor is the top ESG performer in this peer group with the most ambitious targets backed by credible action plans and strong government support. Highly suitable for green bonds, sustainability-linked facilities, and transition financing at preferential terms.",
  },
  {
    id: "eni",
    name: "Eni",
    sector: "Oil & Gas",
    color: "#D4A017",
    years: [
      {
        year: 2021,
        scope1: { value: 19800000, unit: "tCO₂e" },
        scope2: { value: 2100000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 35, targetYear: 2030, baseYear: 2018, baseEmissions: 25500000, description: "35% reduction in net GHG emissions by 2030 vs 2018", type: "Scope 1+2+3" },
        revenue: 76600,
        employees: 31500,
        actionPlan: "Expanding renewable capacity via Plenitude, investing in biofuels and circular economy, developing CCS and CCUS projects.",
      },
      {
        year: 2022,
        scope1: { value: 18200000, unit: "tCO₂e" },
        scope2: { value: 1900000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 35, targetYear: 2030, baseYear: 2018, baseEmissions: 25500000, description: "35% reduction in net GHG emissions by 2030 vs 2018", type: "Scope 1+2+3" },
        revenue: 132500,
        employees: 32200,
        actionPlan: "Scaling Plenitude renewable platform, advancing HVO biofuel production, piloting magnetic confinement fusion research.",
      },
      {
        year: 2023,
        scope1: { value: 16800000, unit: "tCO₂e" },
        scope2: { value: 1700000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 35, targetYear: 2030, baseYear: 2018, baseEmissions: 25500000, description: "35% reduction in net GHG emissions by 2030 vs 2018", type: "Scope 1+2+3" },
        revenue: 93700,
        employees: 32800,
        actionPlan: "Growing biorefining capacity, investing in agri-feedstock for biofuels, expanding CCS in North Africa and UK, advancing fusion energy research.",
      },
    ],
    scores: {
      emission: 74,
      dataReliability: true,
      strategicDirection: { score: 72, explanation: "Eni's strategy uniquely combines traditional pathways (renewables, CCS) with innovative bets (fusion energy). Targets are specific and time-bound. The dual track of Plenitude for renewables and core business decarbonization shows thoughtful portfolio approach." },
      credibility: { score: 68, explanation: "Action plans are credible for near-term measures (biorefining, CCS) but fusion energy investments, while innovative, add uncertainty. Plenitude spinoff provides clear measurability for renewable growth. Overall actions are relatable but carry some execution risk." },
      overall: 72,
    },
    conclusion: "Eni demonstrates consistent emission improvements with innovative strategy elements. Strong assurance coverage and measurable targets via Plenitude. Moderate transition risk—suitable for sustainability-linked lending with KPIs focused on renewable capacity and absolute emission reduction.",
  },
  {
    id: "repsol",
    name: "Repsol",
    sector: "Oil & Gas",
    color: "#6A0DAD",
    years: [
      {
        year: 2021,
        scope1: { value: 14500000, unit: "tCO₂e" },
        scope2: { value: 1800000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 25, targetYear: 2030, baseYear: 2016, baseEmissions: 20000000, description: "25% reduction in CO₂e emissions by 2030 vs 2016, net zero by 2050", type: "Scope 1+2+3" },
        revenue: 49200,
        employees: 24000,
        actionPlan: "Investing in low-carbon hydrogen, expanding renewable generation capacity, improving energy efficiency in industrial complexes.",
      },
      {
        year: 2022,
        scope1: { value: 13800000, unit: "tCO₂e" },
        scope2: { value: 1600000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 25, targetYear: 2030, baseYear: 2016, baseEmissions: 20000000, description: "25% reduction in CO₂e emissions by 2030 vs 2016, net zero by 2050", type: "Scope 1+2+3" },
        revenue: 72700,
        employees: 24500,
        actionPlan: "Advancing green hydrogen projects in Spain, scaling biofuel production, integrating renewable assets into refining operations.",
      },
      {
        year: 2023,
        scope1: { value: 13200000, unit: "tCO₂e" },
        scope2: { value: 1500000, unit: "tCO₂e" },
        assurance: false,
        target: { reductionPercent: 25, targetYear: 2030, baseYear: 2016, baseEmissions: 20000000, description: "25% reduction in CO₂e emissions by 2030 vs 2016, net zero by 2050", type: "Scope 1+2+3" },
        revenue: 59300,
        employees: 25200,
        actionPlan: "Commissioning renewable hydrogen plants, expanding synthetic fuels R&D, converting industrial sites to multi-energy hubs.",
      },
    ],
    scores: {
      emission: 65,
      dataReliability: false,
      strategicDirection: { score: 55, explanation: "Repsol's 25% reduction target is the least ambitious in the peer group. While net-zero by 2050 is stated, intermediate milestones lack specificity. Strategy focuses on hydrogen and biofuels which are promising but at early commercial stage." },
      credibility: { score: 52, explanation: "Action plans show some measurable initiatives but overall lack the scale seen in larger peers. Loss of assurance in 2023 is concerning. Hydrogen and synthetic fuel investments are innovative but unproven at commercial scale." },
      overall: 56,
    },
    conclusion: "Repsol shows moderate emission improvements but weaker strategic ambition and recent loss of assurance coverage are concerning. Higher transition risk relative to peers. Financing should be conditional on restoration of third-party assurance and strengthened intermediate targets.",
  },
  {
    id: "omv",
    name: "OMV",
    sector: "Oil & Gas",
    color: "#2A9D8F",
    years: [
      {
        year: 2021,
        scope1: { value: 9800000, unit: "tCO₂e" },
        scope2: { value: 1400000, unit: "tCO₂e" },
        assurance: false,
        target: { reductionPercent: 30, targetYear: 2030, baseYear: 2019, baseEmissions: 13500000, description: "30% reduction in Scope 1+2 emissions by 2030 vs 2019", type: "Scope 1+2" },
        revenue: 35800,
        employees: 22400,
        actionPlan: "Transitioning refining portfolio to chemicals and sustainable fuels, investing in geothermal energy, improving operational efficiency.",
      },
      {
        year: 2022,
        scope1: { value: 9500000, unit: "tCO₂e" },
        scope2: { value: 1350000, unit: "tCO₂e" },
        assurance: false,
        target: { reductionPercent: 30, targetYear: 2030, baseYear: 2019, baseEmissions: 13500000, description: "30% reduction in Scope 1+2 emissions by 2030 vs 2019", type: "Scope 1+2" },
        revenue: 62300,
        employees: 22600,
        actionPlan: "Progressing petrochemicals pivot via Borealis, scaling advanced recycling, piloting carbon capture at refinery sites.",
      },
      {
        year: 2023,
        scope1: { value: 9100000, unit: "tCO₂e" },
        scope2: { value: 1250000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 30, targetYear: 2030, baseYear: 2019, baseEmissions: 13500000, description: "30% reduction in Scope 1+2 emissions by 2030 vs 2019", type: "Scope 1+2" },
        revenue: 46100,
        employees: 22800,
        actionPlan: "Expanding sustainable aviation fuel production, advancing chemical recycling via ReOil, integrating renewable energy into refinery operations.",
      },
    ],
    scores: {
      emission: 62,
      dataReliability: false,
      strategicDirection: { score: 60, explanation: "OMV's strategy centers on a chemicals pivot via Borealis rather than traditional renewables. This is a differentiated approach with clear business logic. However, the 30% target is moderate and the strategy relies heavily on the success of the chemicals transformation." },
      credibility: { score: 58, explanation: "Action plans are reasonably credible with tangible projects (ReOil, SAF) but scale remains limited. The recent adoption of assurance (2023) is positive but inconsistent historical coverage undermines overall data reliability." },
      overall: 60,
    },
    conclusion: "OMV shows steady but unspectacular emission improvements. The chemicals pivot is strategically interesting but unproven at scale. Inconsistent assurance coverage increases data risk. Consider standard financing terms with sustainability KPIs rather than preferential green instruments.",
  },
  {
    id: "galp",
    name: "Galp",
    sector: "Oil & Gas",
    color: "#E76F51",
    years: [
      {
        year: 2021,
        scope1: { value: 3200000, unit: "tCO₂e" },
        scope2: { value: 480000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 40, targetYear: 2030, baseYear: 2017, baseEmissions: 4800000, description: "40% reduction in Scope 1+2 emissions by 2030 vs 2017", type: "Scope 1+2" },
        revenue: 14800,
        employees: 6100,
        actionPlan: "Expanding solar energy portfolio, investing in green hydrogen and biofuels, enhancing refinery energy efficiency.",
      },
      {
        year: 2022,
        scope1: { value: 2900000, unit: "tCO₂e" },
        scope2: { value: 420000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 40, targetYear: 2030, baseYear: 2017, baseEmissions: 4800000, description: "40% reduction in Scope 1+2 emissions by 2030 vs 2017", type: "Scope 1+2" },
        revenue: 24700,
        employees: 6200,
        actionPlan: "Commissioning large-scale solar projects in Iberia, piloting green hydrogen at Sines, converting refinery operations to biofuels.",
      },
      {
        year: 2023,
        scope1: { value: 2700000, unit: "tCO₂e" },
        scope2: { value: 380000, unit: "tCO₂e" },
        assurance: true,
        target: { reductionPercent: 40, targetYear: 2030, baseYear: 2017, baseEmissions: 4800000, description: "40% reduction in Scope 1+2 emissions by 2030 vs 2017", type: "Scope 1+2" },
        revenue: 18900,
        employees: 6400,
        actionPlan: "Scaling solar pipeline to 4 GW, advancing lithium extraction from geothermal resources, transitioning refinery to sustainable fuels hub.",
      },
    ],
    scores: {
      emission: 80,
      dataReliability: true,
      strategicDirection: { score: 76, explanation: "Galp has set ambitious 40% reduction targets and is executing a clear renewable strategy centered on solar in Iberia. The lithium-from-geothermal initiative is innovative and aligned with energy transition megatrends. Targets are specific and time-bound." },
      credibility: { score: 73, explanation: "Action plans are credible and measurable with tangible project pipeline. Solar capacity additions are on track. The lithium strategy adds differentiation but carries execution risk. Overall strong alignment between stated targets and investment decisions." },
      overall: 78,
    },
    conclusion: "Galp is a strong mid-cap ESG performer with ambitious targets, consistent assurance, and innovative strategy elements. Excellent candidate for green bonds and sustainability-linked facilities. Favorable transition risk profile relative to size-adjusted peer comparison.",
  },
];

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

export function getTopCompanies(n: number = 5): Company[] {
  return [...companies].sort((a, b) => b.scores.overall - a.scores.overall).slice(0, n);
}
