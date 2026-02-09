import { useQuery } from "@tanstack/react-query";
import Layout from "@/components/Layout";
import EmissionsOverlayChart from "@/components/EmissionsOverlayChart";
import ConclusionPanel from "@/components/ConclusionPanel";
import { fetchAllCompanies } from "@/services/api";
import { Building2, Leaf, ShieldCheck, Target } from "lucide-react";

const Dashboard = () => {
  const { data: companies, isLoading, error } = useQuery({
    queryKey: ["companies-all"],
    queryFn: fetchAllCompanies,
  });

  if (isLoading) return <Layout><div className="flex items-center justify-center py-20"><p className="text-muted-foreground">Loading dashboard...</p></div></Layout>;
  if (error || !companies) return <Layout><div className="flex items-center justify-center py-20"><p className="text-destructive">Failed to load data.</p></div></Layout>;

  const assuredCount = companies.filter((c) => c.years[c.years.length - 1].assurance).length;
  const avgScore = Math.round(companies.reduce((sum, c) => sum + c.scores.overall, 0) / companies.length);
  const totalReduction = companies.reduce((sum, c) => {
    const first = c.years[0];
    const last = c.years[c.years.length - 1];
    const firstTotal = first.scope1.value + first.scope2.value;
    const lastTotal = last.scope1.value + last.scope2.value;
    return sum + ((firstTotal - lastTotal) / firstTotal) * 100;
  }, 0);
  const avgReduction = (totalReduction / companies.length).toFixed(1);

  const stats = [
    { icon: Building2, label: "Companies Tracked", value: companies.length.toString(), color: "text-primary" },
    { icon: Leaf, label: "Avg. Emission Reduction", value: `${avgReduction}%`, color: "text-score-excellent" },
    { icon: ShieldCheck, label: "Externally Assured", value: `${assuredCount}/${companies.length}`, color: "text-primary" },
    { icon: Target, label: "Avg. ESG Score", value: `${avgScore}%`, color: "text-score-good" },
  ];

  return (
    <Layout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-foreground">ESG Performance Dashboard</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Energy sector sustainability analysis for ING financing decisions • 2021–2023
          </p>
        </div>

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {stats.map((stat) => (
            <div key={stat.label} className="rounded-xl border border-border bg-card p-4 shadow-sm">
              <div className="flex items-center gap-2.5">
                <stat.icon className={`h-5 w-5 ${stat.color}`} />
                <span className="text-xs font-medium text-muted-foreground">{stat.label}</span>
              </div>
              <p className="mt-2 text-2xl font-bold text-foreground">{stat.value}</p>
            </div>
          ))}
        </div>

        <EmissionsOverlayChart companies={companies} />
        <ConclusionPanel companies={companies} />
      </div>
    </Layout>
  );
};

export default Dashboard;
