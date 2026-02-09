import { Link } from "react-router-dom";
import { useCompanies } from "@/hooks/useCompanies";
import { getScoreColorHex } from "@/data/mockData";
import { Landmark, CheckCircle2, AlertTriangle, XCircle, ArrowRight } from "lucide-react";

function getRecommendation(score: number): { label: string; color: string; bgColor: string; borderColor: string; icon: typeof CheckCircle2 } {
  if (score >= 75) return { label: "Recommended", color: "text-score-excellent", bgColor: "bg-score-excellent/10", borderColor: "border-score-excellent/30", icon: CheckCircle2 };
  if (score >= 60) return { label: "Conditional", color: "text-score-moderate", bgColor: "bg-score-moderate/10", borderColor: "border-score-moderate/30", icon: AlertTriangle };
  return { label: "Not Recommended", color: "text-score-poor", bgColor: "bg-score-poor/10", borderColor: "border-score-poor/30", icon: XCircle };
}

export default function ConclusionPanel() {
  const { data: companies } = useCompanies();
  
  if (!companies) return null;
  
  const sorted = [...companies].sort((a, b) => b.scores.overall - a.scores.overall);
  // Show top recommendations
  const displayed = sorted.slice(0, 4);

  return (
    <div className="rounded-2xl border border-border bg-card p-6 shadow-sm">
      <div className="mb-1 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <Landmark className="h-5 w-5 text-primary" />
          <h3 className="text-xl font-bold text-foreground">Financing Recommendations</h3>
        </div>
        <Link
          to="/rankings"
          className="flex items-center gap-1 text-sm font-medium text-primary transition-colors hover:text-primary/80"
        >
          View All
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
      <p className="mb-5 text-sm text-muted-foreground">
        ING transition-risk assessment & sustainable finance alignment
      </p>

      <div className="space-y-3">
        {displayed.map((company) => {
          const rec = getRecommendation(company.scores.overall);
          const RecIcon = rec.icon;
          return (
            <Link
              key={company.id}
              to={`/company/${company.id}`}
              className="block rounded-xl border border-border bg-card p-5 transition-all hover:shadow-md hover:border-border/80"
            >
              <div className="flex items-start gap-4">
                {/* Badge */}
                <div className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${rec.color} ${rec.bgColor} ${rec.borderColor} whitespace-nowrap`}>
                  <RecIcon className="h-3.5 w-3.5" />
                  {rec.label}
                </div>

                {/* Content */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between mb-1.5">
                    <div className="flex items-center gap-2">
                      <div className="h-3 w-3 rounded-full flex-shrink-0" style={{ backgroundColor: company.color }} />
                      <h4 className="text-base font-semibold text-foreground">{company.name}</h4>
                    </div>
                    <span
                      className="text-lg font-bold tabular-nums"
                      style={{ color: getScoreColorHex(company.scores.overall) }}
                    >
                      {company.scores.overall}
                    </span>
                  </div>
                  <p className="text-sm leading-relaxed text-muted-foreground">{company.conclusion}</p>
                </div>
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
