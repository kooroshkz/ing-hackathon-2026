import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import Layout from "@/components/Layout";
import ScoreBadge, { ReliabilityDot } from "@/components/ScoreBadge";
import { fetchAllCompanies } from "@/services/api";
import { Search, ArrowUpDown, ChevronRight } from "lucide-react";

type SortKey = "name" | "overall" | "scope1Emission" | "scope2Emission" | "strategicDirection" | "credibility";

export default function CompanyRankings() {
  const { data: companies, isLoading, error } = useQuery({
    queryKey: ["companies-all"],
    queryFn: fetchAllCompanies,
  });

  const [search, setSearch] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("overall");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  if (isLoading) return <Layout><div className="flex items-center justify-center py-20"><p className="text-muted-foreground">Loading rankings...</p></div></Layout>;
  if (error || !companies) return <Layout><div className="flex items-center justify-center py-20"><p className="text-destructive">Failed to load data.</p></div></Layout>;

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("desc");
    }
  };

  const filtered = companies
    .filter((c) => c.name.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => {
      let av: number | string, bv: number | string;
      switch (sortKey) {
        case "name": av = a.name; bv = b.name; break;
        case "scope1Emission": av = a.scores.scope1Emission; bv = b.scores.scope1Emission; break;
        case "scope2Emission": av = a.scores.scope2Emission; bv = b.scores.scope2Emission; break;
        case "strategicDirection": av = a.scores.strategicDirection.score; bv = b.scores.strategicDirection.score; break;
        case "credibility": av = a.scores.credibility.score; bv = b.scores.credibility.score; break;
        default: av = a.scores.overall; bv = b.scores.overall;
      }
      if (typeof av === "string") return sortDir === "asc" ? av.localeCompare(bv as string) : (bv as string).localeCompare(av);
      return sortDir === "asc" ? (av as number) - (bv as number) : (bv as number) - (av as number);
    });

  const SortHeader = ({ label, sortKeyName }: { label: string; sortKeyName: SortKey }) => (
    <button
      onClick={() => toggleSort(sortKeyName)}
      className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wider text-muted-foreground hover:text-foreground transition-colors"
    >
      {label}
      <ArrowUpDown className="h-3 w-3" />
    </button>
  );

  return (
    <Layout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Company Rankings</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Complete ESG assessment of all tracked energy companies
          </p>
        </div>

        {/* Search */}
        <div className="relative max-w-md">
          <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search companies..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-border bg-card py-2.5 pl-10 pr-4 text-sm text-foreground shadow-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          />
        </div>

        {/* Table */}
        <div className="overflow-x-auto rounded-xl border border-border bg-card shadow-sm">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border">
                <th className="px-4 py-3 text-left"><SortHeader label="Company" sortKeyName="name" /></th>
                <th className="px-4 py-3 text-center"><SortHeader label="Scope 1" sortKeyName="scope1Emission" /></th>
                <th className="px-4 py-3 text-center"><SortHeader label="Scope 2" sortKeyName="scope2Emission" /></th>
                <th className="px-4 py-3 text-center">
                  <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Reliability</span>
                </th>
                <th className="px-4 py-3 text-center"><SortHeader label="Strategy" sortKeyName="strategicDirection" /></th>
                <th className="px-4 py-3 text-center"><SortHeader label="Credibility" sortKeyName="credibility" /></th>
                <th className="px-4 py-3 text-center"><SortHeader label="Overall" sortKeyName="overall" /></th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {filtered.map((company) => (
                <tr key={company.id} className="border-b border-border last:border-0 transition-colors hover:bg-secondary/30">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <div className="h-3 w-3 rounded-full flex-shrink-0" style={{ backgroundColor: company.color }} />
                      <div>
                        <p className="text-sm font-semibold text-foreground">{company.name}</p>
                        <p className="text-xs text-muted-foreground">{company.sector}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-center"><ScoreBadge score={company.scores.scope1Emission} size="sm" /></td>
                  <td className="px-4 py-3 text-center"><ScoreBadge score={company.scores.scope2Emission} size="sm" /></td>
                  <td className="px-4 py-3"><div className="flex justify-center"><ReliabilityDot reliable={company.scores.dataReliability} /></div></td>
                  <td className="px-4 py-3 text-center"><ScoreBadge score={company.scores.strategicDirection.score} size="sm" /></td>
                  <td className="px-4 py-3 text-center"><ScoreBadge score={company.scores.credibility.score} size="sm" /></td>
                  <td className="px-4 py-3 text-center"><ScoreBadge score={company.scores.overall} size="sm" /></td>
                  <td className="px-4 py-3">
                    <Link
                      to={`/company/${company.id}`}
                      className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-primary transition-colors hover:bg-accent"
                    >
                      Details
                      <ChevronRight className="h-3 w-3" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </Layout>
  );
}
