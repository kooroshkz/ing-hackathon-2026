import { useState, useMemo } from "react";
import { useCompanies } from "@/hooks/useCompanies";
import { formatEmissions } from "@/data/mockData";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { Check, ChevronDown, Search, Settings2 } from "lucide-react";

type ScopeMode = "scope1" | "scope2";

export default function EmissionsOverlayChart() {
  const { data: companies } = useCompanies();
  const [selectedIds, setSelectedIds] = useState<string[]>(["shell_plc", "bp_plc"]);
  const [showTargets, setShowTargets] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [scopeMode, setScopeMode] = useState<ScopeMode>("scope1");

  const filteredCompanies = (companies || []).filter((c) =>
    c.name.toLowerCase().includes(search.toLowerCase())
  );

  const toggleCompany = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const chartData = useMemo(() => {
    if (!companies) return [];
    const years = [2021, 2022, 2023];
    return years.map((year) => {
      const point: Record<string, number | string> = { year };
      companies.forEach((c) => {
        if (selectedIds.includes(c.id)) {
          const yearData = c.years.find((y) => y.year === year);
          if (yearData) {
            point[c.id] = scopeMode === "scope1" ? yearData.scope1.value : yearData.scope2.value;
          }
          if (showTargets) {
            const target = c.years[0]?.target;
            if (target) {
              const targetVal = target.baseEmissions * (1 - target.reductionPercent / 100);
              // Approximate scope split for target line
              point[`${c.id}_target`] = scopeMode === "scope1" ? targetVal * 0.85 : targetVal * 0.15;
            }
          }
        }
      });
      return point;
    });
  }, [selectedIds, showTargets, scopeMode, companies]);

  const selectedCompanies = (companies || []).filter((c) => selectedIds.includes(c.id));
  const scopeLabel = scopeMode === "scope1" ? "Scope 1" : "Scope 2";

  return (
    <div className="rounded-2xl border border-border bg-card p-6 shadow-sm">
      {/* Header */}
      <div className="mb-1 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-xl font-bold text-foreground">Emissions Comparison</h3>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Compare {scopeLabel} emissions across companies
          </p>
        </div>
        <div className="flex items-center gap-2">
          {/* Scope Toggle */}
          <div className="flex rounded-lg border border-border bg-secondary/50 p-0.5">
            <button
              onClick={() => setScopeMode("scope1")}
              className={`rounded-md px-3.5 py-1.5 text-sm font-medium transition-all ${
                scopeMode === "scope1"
                  ? "bg-card text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              Scope 1
            </button>
            <button
              onClick={() => setScopeMode("scope2")}
              className={`rounded-md px-3.5 py-1.5 text-sm font-medium transition-all ${
                scopeMode === "scope2"
                  ? "bg-card text-foreground shadow-sm"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              Scope 2
            </button>
          </div>

          {/* Target Toggle */}
          <button
            onClick={() => setShowTargets(!showTargets)}
            className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-sm font-medium transition-all ${
              showTargets
                ? "border-primary/30 bg-accent text-accent-foreground"
                : "border-border text-muted-foreground hover:bg-secondary"
            }`}
          >
            <Settings2 className="h-3.5 w-3.5" />
            Targets
          </button>

          {/* Company Dropdown */}
          <div className="relative">
            <button
              onClick={() => setDropdownOpen(!dropdownOpen)}
              className="flex items-center gap-2 rounded-lg border border-border bg-card px-3 py-1.5 text-sm font-medium text-foreground shadow-sm transition-colors hover:bg-secondary"
            >
              {selectedIds.length} companies
              <ChevronDown className={`h-4 w-4 text-muted-foreground transition-transform ${dropdownOpen ? "rotate-180" : ""}`} />
            </button>
            {dropdownOpen && (
              <>
                <div className="fixed inset-0 z-40" onClick={() => setDropdownOpen(false)} />
                <div className="absolute right-0 top-full z-50 mt-1.5 w-64 rounded-xl border border-border bg-card p-2 shadow-xl">
                  <div className="relative mb-2">
                    <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                    <input
                      type="text"
                      placeholder="Search companies..."
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      className="w-full rounded-lg border border-border bg-background py-2 pl-8 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                    />
                  </div>
                  <div className="max-h-48 overflow-y-auto space-y-0.5">
                    {filteredCompanies.map((c) => {
                      const isSelected = selectedIds.includes(c.id);
                      return (
                        <button
                          key={c.id}
                          onClick={() => toggleCompany(c.id)}
                          className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors ${
                            isSelected ? "bg-secondary/70 text-foreground" : "text-muted-foreground hover:bg-secondary/40 hover:text-foreground"
                          }`}
                        >
                          <div
                            className="flex h-4 w-4 items-center justify-center rounded border-2 transition-colors"
                            style={{
                              backgroundColor: isSelected ? c.color : "transparent",
                              borderColor: c.color,
                            }}
                          >
                            {isSelected && <Check className="h-3 w-3 text-primary-foreground" />}
                          </div>
                          <span className="font-medium">{c.name}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Chart */}
      <div className="mt-4 h-80">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData} margin={{ top: 10, right: 20, bottom: 5, left: 10 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(220, 15%, 92%)" vertical={true} />
            <XAxis
              dataKey="year"
              tick={{ fontSize: 13, fill: "hsl(220, 10%, 46%)", fontWeight: 500 }}
              axisLine={{ stroke: "hsl(220, 15%, 88%)" }}
              tickLine={false}
            />
            <YAxis
              tickFormatter={(v: number) => formatEmissions(v)}
              tick={{ fontSize: 12, fill: "hsl(220, 10%, 46%)" }}
              axisLine={false}
              tickLine={false}
              width={65}
              label={{ value: "Mt CO₂e", angle: -90, position: "insideLeft", offset: -2, style: { fontSize: 12, fill: "hsl(220, 10%, 46%)" } }}
            />
            <Tooltip
              formatter={(value: number, name: string) => {
                const company = companies.find((c) => c.id === name || `${c.id}_target` === name);
                const isTarget = String(name).endsWith("_target");
                return [
                  formatEmissions(value) + " tCO₂e",
                  (company?.name || name) + (isTarget ? " (Target)" : ""),
                ];
              }}
              contentStyle={{
                backgroundColor: "hsl(0, 0%, 100%)",
                border: "1px solid hsl(220, 15%, 90%)",
                borderRadius: "10px",
                fontSize: "13px",
                boxShadow: "0 4px 12px rgba(0,0,0,0.08)",
              }}
            />
            {selectedCompanies.map((c) => (
              <Line
                key={c.id}
                type="monotone"
                dataKey={c.id}
                stroke={c.color}
                strokeWidth={2.5}
                dot={{ r: 5, strokeWidth: 2, fill: c.color }}
                activeDot={{ r: 7, strokeWidth: 0 }}
              />
            ))}
            {showTargets &&
              selectedCompanies.map((c) => (
                <Line
                  key={`${c.id}_target`}
                  type="monotone"
                  dataKey={`${c.id}_target`}
                  stroke={c.color}
                  strokeWidth={1.5}
                  strokeDasharray="6 4"
                  dot={false}
                  connectNulls
                />
              ))}
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Legend */}
      <div className="mt-4 flex flex-wrap items-center gap-5 border-t border-border pt-4">
        {selectedCompanies.map((c) => (
          <div key={c.id} className="flex items-center gap-2">
            <div className="h-3 w-3 rounded-full" style={{ backgroundColor: c.color }} />
            <span className="text-sm font-medium text-muted-foreground">{c.name}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
