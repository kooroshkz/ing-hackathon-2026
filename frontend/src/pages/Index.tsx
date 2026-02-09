import Layout from "@/components/Layout";
import EmissionsOverlayChart from "@/components/EmissionsOverlayChart";
import ConclusionPanel from "@/components/ConclusionPanel";
import { useCompanies } from "@/hooks/useCompanies";
import { Building2, Leaf, ShieldCheck, Target } from "lucide-react";

const Dashboard = () => {
  const { data: companies, isLoading } = useCompanies();

  // Calculate stats from API data
  const stats = companies ? [
    { icon: Building2, label: "Companies Tracked", value: companies.length.toString(), color: "text-primary" },
    { 
      icon: Leaf, 
      label: "Avg. Emission Reduction", 
      value: `${(() => {
        const totalReduction = companies.reduce((sum, c) => {
          const first = c.years[0];
          const last = c.years[c.years.length - 1];
          const firstTotal = first.scope1.value + first.scope2.value;
          const lastTotal = last.scope1.value + last.scope2.value;
          return sum + ((firstTotal - lastTotal) / firstTotal) * 100;
        }, 0);
        return (totalReduction / companies.length).toFixed(1);
      })()}%`, 
      color: "text-score-excellent" 
    },
    { 
      icon: ShieldCheck, 
      label: "Externally Assured", 
      value: `${companies.filter((c) => c.years[c.years.length - 1].assurance).length}/${companies.length}`, 
      color: "text-primary" 
    },
    { 
      icon: Target, 
      label: "Avg. ESG Score", 
      value: `${Math.round(companies.reduce((sum, c) => sum + c.scores.overall, 0) / companies.length)}%`, 
      color: "text-score-good" 
    },
  ] : [];

  return (
    <Layout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-foreground">ESG Performance Dashboard</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Energy sector sustainability analysis for ING financing decisions • 2021–2023
          </p>
        </div>

        {isLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="text-center">
              <div className="inline-block h-8 w-8 animate-spin rounded-full border-4 border-solid border-current border-r-transparent align-[-0.125em] motion-reduce:animate-[spin_1.5s_linear_infinite]" />
              <p className="mt-2 text-sm text-muted-foreground">Loading dashboard...</p>
            </div>
          </div>
        ) : (
          <>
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

            <EmissionsOverlayChart />
            <ConclusionPanel />
          </>
        )}
      </div>
    </Layout>
  );
};

export default Dashboard;
