import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchAllCompanies } from "@/services/api";
import ScoreBadge from "@/components/ScoreBadge";
import { ArrowRight, TrendingUp, TrendingDown, Minus } from "lucide-react";

export default function TopCompanies() {
  const { data: companies, isLoading } = useQuery({
    queryKey: ["companies-all"],
    queryFn: fetchAllCompanies,
  });

  if (isLoading || !companies) {
    return (
      <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
        <p className="text-muted-foreground">Loading...</p>
      </div>
    );
  }

  const top5 = [...companies].sort((a, b) => b.scores.overall - a.scores.overall).slice(0, 5);

  return (
    <div className="rounded-xl border border-border bg-card p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold text-foreground">Top Companies</h3>
        <Link
          to="/rankings"
          className="flex items-center gap-1 text-sm font-medium text-primary transition-colors hover:text-primary/80"
        >
          View All
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
      <div className="space-y-3">
        {top5.map((company, idx) => {
          const latestYear = company.years[company.years.length - 1];
          const prevYear = company.years[company.years.length - 2];
          const latestTotal = latestYear.scope1.value + latestYear.scope2.value;
          const prevTotal = prevYear.scope1.value + prevYear.scope2.value;
          const trend = latestTotal < prevTotal ? "down" : latestTotal > prevTotal ? "up" : "flat";

          return (
            <Link
              key={company.id}
              to={`/company/${company.id}`}
              className="flex items-center gap-4 rounded-lg border border-transparent p-3 transition-all hover:border-border hover:bg-secondary/50"
            >
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-secondary text-xs font-bold text-secondary-foreground">
                {idx + 1}
              </span>
              <div
                className="h-3 w-3 rounded-full flex-shrink-0"
                style={{ backgroundColor: company.color }}
              />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold text-foreground truncate">{company.name}</p>
                <p className="text-xs text-muted-foreground">{company.sector}</p>
              </div>
              <div className="flex items-center gap-1">
                {trend === "down" ? (
                  <TrendingDown className="h-3.5 w-3.5 text-score-excellent" />
                ) : trend === "up" ? (
                  <TrendingUp className="h-3.5 w-3.5 text-score-poor" />
                ) : (
                  <Minus className="h-3.5 w-3.5 text-muted-foreground" />
                )}
              </div>
              <ScoreBadge score={company.scores.overall} size="sm" />
            </Link>
          );
        })}
      </div>
    </div>
  );
}
