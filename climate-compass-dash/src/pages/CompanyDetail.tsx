import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import Layout from "@/components/Layout";
import { formatEmissions, getScoreColorHex } from "@/data/mockData";
import { fetchCompany, fetchAllCompanies } from "@/services/api";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, LineChart, Line, CartesianGrid,
} from "recharts";
import {
  ArrowLeft, TrendingUp, TrendingDown, Target, Calendar, FileText, Shield, Compass, Award, Plus, X, ChevronUp, Check, XCircle,
} from "lucide-react";

function getTrend(values: number[]): "improving" | "stagnant" | "deteriorating" {
  if (values.length < 2) return "stagnant";
  const last = values[values.length - 1];
  const first = values[0];
  if (last < first * 0.97) return "improving";
  if (last > first * 1.03) return "deteriorating";
  return "stagnant";
}

function TrendLabel({ trend }: { trend: "improving" | "stagnant" | "deteriorating" }) {
  if (trend === "improving") return <span className="flex items-center gap-1 text-sm font-medium text-score-excellent"><TrendingDown className="h-3.5 w-3.5" /> improving</span>;
  if (trend === "deteriorating") return <span className="flex items-center gap-1 text-sm font-medium text-score-poor"><TrendingUp className="h-3.5 w-3.5" /> deteriorating</span>;
  return <span className="text-sm font-medium text-muted-foreground">stagnant</span>;
}

export default function CompanyDetail() {
  const { id } = useParams<{ id: string }>();
  const { data: company, isLoading, error } = useQuery({
    queryKey: ["company", id],
    queryFn: () => fetchCompany(id!),
    enabled: !!id,
  });
  const { data: allCompanies } = useQuery({
    queryKey: ["companies-all"],
    queryFn: fetchAllCompanies,
  });
  const [showStrategy, setShowStrategy] = useState(false);
  const [showCredibility, setShowCredibility] = useState(false);

  if (isLoading) {
    return (
      <Layout>
        <div className="flex items-center justify-center py-20"><p className="text-muted-foreground">Loading company...</p></div>
      </Layout>
    );
  }

  if (error || !company) {
    return (
      <Layout>
        <div className="flex flex-col items-center justify-center py-20">
          <p className="text-lg text-muted-foreground">Company not found.</p>
          <Link to="/rankings" className="mt-4 text-sm text-primary hover:underline">Back to rankings</Link>
        </div>
      </Layout>
    );
  }

  const target = company.years[0].target;
  const effectiveBaseEmissions = target.baseEmissions > 0
    ? target.baseEmissions
    : company.years[0].scope1.value + company.years[0].scope2.value;
  const effectiveBaseYear = target.baseYear > 0 ? target.baseYear : company.years[0].year;
  const targetEmission = effectiveBaseEmissions * (1 - target.reductionPercent / 100);
  const peerRank = allCompanies
    ? [...allCompanies].sort((a, b) => b.scores.overall - a.scores.overall).findIndex((c) => c.id === company.id) + 1
    : 0;

  const scope1Values = company.years.map((y) => y.scope1.value);
  const scope2Values = company.years.map((y) => y.scope2.value);
  const scope1Trend = getTrend(scope1Values);
  const scope2Trend = getTrend(scope2Values);

  const latestYear = company.years[company.years.length - 1];
  const intensity_revenue = latestYear.revenue > 0 ? latestYear.scope1.value / latestYear.revenue / 1000 : 0;
  const intensity_employee = latestYear.employees > 0 ? Math.round(latestYear.scope1.value / latestYear.employees) : 0;

  const emissionsData = company.years.map((y) => ({
    year: y.year,
    "Scope 1": y.scope1.value,
    "Scope 2": y.scope2.value,
  }));

  const hasTrajectory = target.targetYear > 0 && target.reductionPercent > 0;
  const trajectoryData = hasTrajectory ? [
    ...(effectiveBaseYear < company.years[0].year ? [{ year: effectiveBaseYear, target: effectiveBaseEmissions }] : []),
    ...company.years.map((y) => {
      const progress = (y.year - effectiveBaseYear) / (target.targetYear - effectiveBaseYear);
      return {
        year: y.year,
        actual: y.scope1.value + y.scope2.value,
        target: effectiveBaseEmissions - (effectiveBaseEmissions - targetEmission) * progress,
      };
    }),
    { year: target.targetYear, target: targetEmission },
  ] : company.years.map((y) => ({
    year: y.year,
    actual: y.scope1.value + y.scope2.value,
  }));

  const scoreItems = [
    { label: "Scope 1", value: company.scores.scope1Emission },
    { label: "Scope 2", value: company.scores.scope2Emission },
    { label: "Assured", value: company.scores.dataReliability ? "✓" : "✗", isBoolean: true, boolVal: company.scores.dataReliability },
    { label: "Strategy", value: company.scores.strategicDirection.score },
    { label: "Credibility", value: company.scores.credibility.score },
  ];

  return (
    <Layout>
      <div className="space-y-6">
        {/* Back */}
        <Link to="/rankings" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors">
          <ArrowLeft className="h-4 w-4" /> Back to Rankings
        </Link>

        {/* Header Card */}
        <div className="rounded-2xl border border-border bg-card shadow-sm overflow-hidden">
          <div className="p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div
                className="flex h-10 w-10 items-center justify-center rounded-full text-sm font-bold text-primary-foreground"
                style={{ backgroundColor: company.color }}
              >
                {peerRank}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <div className="h-3 w-3 rounded-full" style={{ backgroundColor: company.color }} />
                  <h1 className="text-xl font-bold text-foreground">{company.name}</h1>
                </div>
                <p className="text-sm text-muted-foreground">
                  {company.sector} · {latestYear.revenue ? `$${(latestYear.revenue / 1000).toFixed(1)}B revenue` : "N/A revenue"} · {latestYear.employees ? `${(latestYear.employees / 1000).toFixed(0)}K employees` : "N/A employees"}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-5">
              {scoreItems.map((item) => (
                <div key={item.label} className="text-center">
                  {item.isBoolean ? (
                    <div className="flex items-center justify-center">
                      <Shield className={`h-5 w-5 ${item.boolVal ? "text-score-excellent" : "text-score-poor"}`} />
                    </div>
                  ) : (
                    <span className="text-lg font-bold" style={{ color: getScoreColorHex(item.value as number) }}>
                      {item.value}
                    </span>
                  )}
                  <p className="text-[11px] text-muted-foreground mt-0.5">{item.label}</p>
                </div>
              ))}

              {/* Overall score ring */}
              <div className="relative flex h-14 w-14 items-center justify-center">
                <svg className="h-14 w-14 -rotate-90" viewBox="0 0 56 56">
                  <circle cx="28" cy="28" r="24" fill="none" stroke="hsl(220, 15%, 90%)" strokeWidth="4" />
                  <circle
                    cx="28" cy="28" r="24" fill="none"
                    stroke={getScoreColorHex(company.scores.overall)}
                    strokeWidth="4"
                    strokeLinecap="round"
                    strokeDasharray={`${(company.scores.overall / 100) * 150.8} 150.8`}
                  />
                </svg>
                <span className="absolute text-sm font-bold text-foreground">{company.scores.overall}</span>
              </div>
            </div>
          </div>
          <div className="h-1" style={{ backgroundColor: company.color }} />
        </div>

        {/* Score Cards - 2x2 grid like reference */}
        <div className="grid gap-4 sm:grid-cols-2">
          {/* Scope 1 Emission Score */}
          <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <div className="flex items-center gap-2 mb-4">
              <TrendingDown className="h-4 w-4 text-primary" />
              <h3 className="text-base font-semibold text-foreground">Scope 1 Score</h3>
            </div>
            <p className="text-3xl font-bold mb-4" style={{ color: getScoreColorHex(company.scores.scope1Emission) }}>
              {company.scores.scope1Emission}/100
            </p>
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">Trend</span>
                <TrendLabel trend={scope1Trend} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">Latest</span>
                <span className="text-sm font-medium text-foreground">{formatEmissions(latestYear.scope1.value)} tCO₂e</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">Intensity/Revenue</span>
                <span className="text-sm font-medium text-foreground">{intensity_revenue.toFixed(2)}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">Intensity/Employee</span>
                <span className="text-sm font-medium text-foreground">{intensity_employee.toLocaleString()}</span>
              </div>
            </div>
          </div>

          {/* Scope 2 Emission Score */}
          <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <div className="flex items-center gap-2 mb-4">
              <TrendingDown className="h-4 w-4 text-primary" />
              <h3 className="text-base font-semibold text-foreground">Scope 2 Score</h3>
            </div>
            <p className="text-3xl font-bold mb-4" style={{ color: getScoreColorHex(company.scores.scope2Emission) }}>
              {company.scores.scope2Emission}/100
            </p>
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">Trend</span>
                <TrendLabel trend={scope2Trend} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted-foreground">Latest</span>
                <span className="text-sm font-medium text-foreground">{formatEmissions(latestYear.scope2.value)} tCO₂e</span>
              </div>
            </div>
          </div>

          {/* Data Reliability */}
          <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <div className="flex items-center gap-2 mb-4">
              <Shield className="h-4 w-4 text-primary" />
              <h3 className="text-base font-semibold text-foreground">Data Reliability</h3>
            </div>
            <div className="flex items-center gap-2 mb-1">
              <Shield className={`h-5 w-5 ${company.scores.dataReliability ? "text-score-excellent" : "text-score-poor"}`} />
              <span className={`text-lg font-bold ${company.scores.dataReliability ? "text-score-excellent" : "text-score-poor"}`}>
                {company.scores.dataReliability ? "Assured" : "Not Assured"}
              </span>
            </div>
            <p className="text-sm text-muted-foreground mb-4">External verification</p>
            <div className="space-y-2">
              {company.years.map((y) => (
                <div key={y.year} className="flex items-center justify-between">
                  <span className="text-sm text-foreground">{y.year}</span>
                  <span className={`flex items-center gap-1 text-sm font-medium ${y.assurance ? "text-score-excellent" : "text-score-poor"}`}>
                    {y.assurance ? <Check className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
                    {y.assurance ? "Assured" : "Not Assured"}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Strategic Direction */}
          <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Compass className="h-4 w-4 text-primary" />
                <h3 className="text-base font-semibold text-foreground">Strategic Direction</h3>
              </div>
              <button
                onClick={() => setShowStrategy(!showStrategy)}
                className={`flex h-7 w-7 items-center justify-center rounded-full transition-colors ${showStrategy ? "bg-primary text-primary-foreground" : "bg-score-excellent/10 text-score-excellent hover:bg-score-excellent/20"}`}
              >
                {showStrategy ? <X className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
              </button>
            </div>
            <p className="text-3xl font-bold mb-1" style={{ color: getScoreColorHex(company.scores.strategicDirection.score) }}>
              {company.scores.strategicDirection.score}/100
            </p>
            <p className="text-sm text-muted-foreground">
              Target: {target.reductionPercent}% reduction by {target.targetYear}
            </p>
            {showStrategy && (
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground border-t border-border pt-3 animate-fade-in">
                {company.scores.strategicDirection.explanation}
              </p>
            )}
          </div>

          {/* Credibility */}
          <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Award className="h-4 w-4 text-primary" />
                <h3 className="text-base font-semibold text-foreground">Credibility</h3>
              </div>
              <button
                onClick={() => setShowCredibility(!showCredibility)}
                className={`flex h-7 w-7 items-center justify-center rounded-full transition-colors ${showCredibility ? "bg-primary text-primary-foreground" : "bg-score-excellent/10 text-score-excellent hover:bg-score-excellent/20"}`}
              >
                {showCredibility ? <X className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
              </button>
            </div>
            <p className="text-3xl font-bold mb-1" style={{ color: getScoreColorHex(company.scores.credibility.score) }}>
              {company.scores.credibility.score}/100
            </p>
            <p className="text-sm text-muted-foreground">
              {company.scores.credibility.score >= 70 ? "Strong credibility" : company.scores.credibility.score >= 50 ? "Moderate credibility" : "Weak credibility"}
            </p>
            {showCredibility && (
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground border-t border-border pt-3 animate-fade-in">
                {company.scores.credibility.explanation}
              </p>
            )}
          </div>
        </div>

        {/* Financing Conclusion */}
        <div className="rounded-2xl border border-border bg-secondary/30 p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <FileText className="h-5 w-5 text-primary" />
            <h3 className="text-lg font-semibold text-foreground">Financing Conclusion</h3>
          </div>
          <p className="text-sm leading-relaxed text-muted-foreground">{company.conclusion}</p>
        </div>

        {/* Emissions Data Table */}
        <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
          <h3 className="mb-4 text-lg font-semibold text-foreground">Emissions Data (3-Year)</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border">
                  <th className="py-2.5 text-left font-semibold text-muted-foreground">Year</th>
                  <th className="py-2.5 text-left font-semibold text-muted-foreground">Scope 1 (tCO₂e)</th>
                  <th className="py-2.5 text-left font-semibold text-muted-foreground">Scope 2 MB (tCO₂e)</th>
                  <th className="py-2.5 text-center font-semibold text-muted-foreground">Assured</th>
                  <th className="py-2.5 text-left font-semibold text-muted-foreground">Target</th>
                </tr>
              </thead>
              <tbody>
                {company.years.map((y) => (
                  <tr key={y.year} className="border-b border-border last:border-0">
                    <td className="py-3 font-semibold text-foreground">{y.year}</td>
                    <td className="py-3 text-foreground">{formatEmissions(y.scope1.value)}</td>
                    <td className="py-3 text-foreground">{formatEmissions(y.scope2.value)}</td>
                    <td className="py-3 text-center">
                      <div className={`mx-auto h-3 w-3 rounded-full ${y.assurance ? "bg-score-excellent" : "bg-score-poor"}`} />
                    </td>
                    <td className="py-3 text-muted-foreground">{y.target.reductionPercent}% reduction by {y.target.targetYear}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Target Trajectory Chart */}
        <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
            <h3 className="mb-1 text-lg font-semibold text-foreground">Target Trajectory</h3>
            <p className="mb-4 text-xs text-muted-foreground">{target.description}</p>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trajectoryData} margin={{ top: 5, right: 10, bottom: 5, left: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(220, 15%, 92%)" />
                  <XAxis dataKey="year" tick={{ fontSize: 12, fill: "hsl(220, 10%, 46%)" }} tickLine={false} />
                  <YAxis tickFormatter={(v: number) => formatEmissions(v)} tick={{ fontSize: 12, fill: "hsl(220, 10%, 46%)" }} width={60} axisLine={false} tickLine={false} />
                  <Tooltip
                    formatter={(value: number, name: string) => [formatEmissions(value) + " tCO₂e", name]}
                    contentStyle={{ backgroundColor: "hsl(0,0%,100%)", border: "1px solid hsl(220,15%,90%)", borderRadius: "10px", fontSize: "13px", boxShadow: "0 4px 12px rgba(0,0,0,0.08)" }}
                  />
                  <Legend />
                  <Line type="monotone" dataKey="actual" stroke={company.color} strokeWidth={2.5} dot={{ r: 5 }} name="Actual Emissions" />
                  <Line type="monotone" dataKey="target" stroke="hsl(142, 71%, 40%)" strokeWidth={2} strokeDasharray="6 4" dot={{ r: 3 }} name="Target Path" />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-4 grid grid-cols-3 gap-3">
              <div className="rounded-lg bg-secondary p-2.5 text-center">
                <div className="flex items-center justify-center gap-1 text-xs text-muted-foreground"><Calendar className="h-3 w-3" /> Base Year</div>
                <p className="mt-0.5 text-sm font-bold text-foreground">{effectiveBaseYear || "N/A"}</p>
              </div>
              <div className="rounded-lg bg-secondary p-2.5 text-center">
                <div className="flex items-center justify-center gap-1 text-xs text-muted-foreground"><Target className="h-3 w-3" /> Reduction</div>
                <p className="mt-0.5 text-sm font-bold text-foreground">{target.reductionPercent}%</p>
              </div>
              <div className="rounded-lg bg-secondary p-2.5 text-center">
                <div className="flex items-center justify-center gap-1 text-xs text-muted-foreground"><TrendingDown className="h-3 w-3" /> Target Year</div>
                <p className="mt-0.5 text-sm font-bold text-foreground">{target.targetYear}</p>
              </div>
            </div>
        </div>

        {/* Action Plans */}
        <div className="rounded-2xl border border-border bg-card p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-4">
            <FileText className="h-5 w-5 text-primary" />
            <h3 className="text-lg font-semibold text-foreground">Action Plans</h3>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            {company.years.map((y) => (
              <div key={y.year} className="rounded-xl bg-secondary/50 p-4">
                <p className="mb-2 text-sm font-bold text-foreground">{y.year}</p>
                <p className="text-sm leading-relaxed text-muted-foreground">{y.actionPlan}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </Layout>
  );
}
