import { Link } from "react-router-dom";
import { ArrowRight, BarChart3, Shield, Target, TrendingDown } from "lucide-react";
import ingLogo from "@/assets/ing-logo.png";

export default function Landing() {
  const features = [
    { icon: TrendingDown, title: "Emission Tracking", desc: "Monitor Scope 1 & 2 emissions across 3 years with interactive visualizations" },
    { icon: Shield, title: "Data Reliability", desc: "Verify external assurance coverage and reporting consistency" },
    { icon: Target, title: "Target Analysis", desc: "Evaluate reduction targets, strategic direction, and credibility scores" },
    { icon: BarChart3, title: "Peer Comparison", desc: "Rank and compare companies to inform financing decisions" },
  ];

  return (
    <div className="min-h-screen bg-primary overflow-hidden relative">
      {/* Animated background shapes */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-40 -right-40 h-[500px] w-[500px] rounded-full bg-primary-foreground/5 animate-[pulse_6s_ease-in-out_infinite]" />
        <div className="absolute top-1/2 -left-32 h-[400px] w-[400px] rounded-full bg-primary-foreground/5 animate-[pulse_8s_ease-in-out_infinite_1s]" />
        <div className="absolute -bottom-20 right-1/4 h-[300px] w-[300px] rounded-full bg-primary-foreground/5 animate-[pulse_7s_ease-in-out_infinite_2s]" />
      </div>

      {/* Nav */}
      <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-3">
          <img src={ingLogo} alt="ING" className="h-10 w-10 rounded-lg" />
          <span className="text-lg font-bold text-primary-foreground tracking-tight">ING ESG Analytics</span>
        </div>
      </header>

      {/* Hero */}
      <section className="relative z-10 mx-auto max-w-6xl px-6 pt-20 pb-16 sm:pt-28 sm:pb-24">
        <div className="max-w-3xl" style={{ animation: "fade-in 0.8s ease-out forwards" }}>
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-primary-foreground/10 px-4 py-1.5 text-sm font-medium text-primary-foreground/90 backdrop-blur-sm border border-primary-foreground/15">
            <div className="h-2 w-2 rounded-full bg-primary-foreground animate-[pulse_2s_ease-in-out_infinite]" />
            Energy Sector ESG Intelligence
          </div>
          <h1 className="text-4xl font-extrabold leading-tight tracking-tight text-primary-foreground sm:text-6xl sm:leading-[1.1]">
            Powering sustainable
            <br />
            financing decisions
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-primary-foreground/80">
            Extract, visualise, and analyse ESG data from energy companies to support
            ING's climate ambitions and future financing strategy.
          </p>
          <div className="mt-10 flex flex-wrap gap-4">
            <Link
              to="/dashboard"
              className="group inline-flex items-center gap-2 rounded-full bg-primary-foreground px-7 py-3.5 text-base font-bold text-primary shadow-lg transition-all hover:shadow-xl hover:scale-105"
            >
              Explore Dashboard
              <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
            </Link>
            <Link
              to="/rankings"
              className="inline-flex items-center gap-2 rounded-full border-2 border-primary-foreground/30 px-7 py-3.5 text-base font-semibold text-primary-foreground transition-all hover:bg-primary-foreground/10 hover:border-primary-foreground/50 hover:scale-105"
            >
              View Rankings
            </Link>
          </div>
        </div>
      </section>

      {/* Features Grid */}
      <section className="relative z-10 mx-auto max-w-6xl px-6 pb-24">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {features.map((f, i) => (
            <div
              key={f.title}
              className="group rounded-2xl bg-primary-foreground/8 backdrop-blur-sm border border-primary-foreground/10 p-6 transition-all hover:bg-primary-foreground/15 hover:scale-105 hover:border-primary-foreground/25"
              style={{ animation: `fade-in 0.6s ease-out ${0.2 + i * 0.1}s forwards`, opacity: 0 }}
            >
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-primary-foreground/15">
                <f.icon className="h-5 w-5 text-primary-foreground" />
              </div>
              <h3 className="text-base font-bold text-primary-foreground mb-1.5">{f.title}</h3>
              <p className="text-sm leading-relaxed text-primary-foreground/70">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Bottom accent line */}
      <div className="absolute bottom-0 left-0 right-0 h-1 bg-gradient-to-r from-primary-foreground/0 via-primary-foreground/30 to-primary-foreground/0" />
    </div>
  );
}
