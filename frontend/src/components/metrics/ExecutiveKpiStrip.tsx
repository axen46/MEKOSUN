import { Clock, Cpu, DollarSign, Lock, Plane, ShieldCheck } from "lucide-react";
import type { EvalReport } from "../../types/domain";

interface ExecutiveKpiStripProps {
  report: EvalReport | null;
  isLoading?: boolean;
}

export function ExecutiveKpiStrip({ report, isLoading = false }: ExecutiveKpiStripProps) {
  if (!report || isLoading) {
    return (
      <section
        className="kpi-strip-grid"
        id="kpiGrid"
        aria-label="Benchmark performance telemetry"
      >
        {Array.from({ length: 6 }).map((_, idx) => (
          <div key={idx} className="kpi-card">
            <div className="skeleton-pulse" style={{ blockSize: 44, inlineSize: "100%" }} />
          </div>
        ))}
      </section>
    );
  }

  const b = report.baseline_siloed;
  const m = report.meko_collective;
  const op = m.operational_metrics;
  const bop = b.operational_metrics;
  const tokPct = b.token_totals.total_tokens
    ? ((1 - m.token_totals.total_tokens / b.token_totals.total_tokens) * 100).toFixed(1)
    : "0.0";
  const catchLiftPp = ((m.pre_takeover_catch_rate - b.pre_takeover_catch_rate) * 100).toFixed(1);
  const cloudSaved = Number(op.meko_cloud_reported_savings?.max_reported_tokens_saved || 0);
  const cloudSavedLabel =
    cloudSaved >= 1000 ? `${Math.round(cloudSaved / 1000).toLocaleString()}k cloud` : null;

  const cards = [
    {
      cls: "emerald",
      icon: ShieldCheck,
      label: "Autonomous Catch",
      value: `${(m.pre_takeover_catch_rate * 100).toFixed(1)}%`,
      delta: `+${catchLiftPp} pp`,
      sub: `${m.caught_before_payout}/${m.attack_targets_total} vs ${b.caught_before_payout}/${b.attack_targets_total} siloed`,
      sparkPts: "1,10 8,9 15,7 22,5 29,2 35,2",
      sparkCol: "var(--emerald)",
    },
    {
      cls: "emerald",
      icon: DollarSign,
      label: "Fraud Prevented",
      value: `$${Number(op.fraud_loss_prevented_usd || 0).toLocaleString()}`,
      delta: "$0 missed",
      sub: `vs $${Number(bop.fraud_loss_missed_usd || 0).toLocaleString()} missed auto`,
      sparkPts: "1,10 8,8 15,7 22,4 29,3 35,1",
      sparkCol: "var(--emerald)",
    },
    {
      cls: "emerald",
      icon: Plane,
      label: "Travel/KYA FP",
      value: `${(m.false_positive_rate * 100).toFixed(1)}%`,
      delta: `$${Number(op.legitimate_gmv_protected_usd || 0).toLocaleString()} GMV`,
      sub: `${m.fp_traps_incorrectly_blocked}/${m.fp_traps_total} vs ${b.fp_traps_incorrectly_blocked}/${b.fp_traps_total} baseline`,
      sparkPts: "1,9 8,9 15,10 22,10 29,10 35,10",
      sparkCol: "var(--emerald)",
    },
    {
      cls: "",
      icon: Lock,
      label: "Poisoning & KB",
      value: `${op.poisoning_attacks_caught || 0}/${op.poisoning_attacks_total || 0}`,
      delta: op.kb_citations_total ? `${op.kb_citations_total} KB` : "TMA-NM",
      sub: "HMAC provenance + Meko KB",
      sparkPts: "1,8 8,5 15,6 22,3 29,3 35,2",
      sparkCol: "var(--accent-bright)",
    },
    {
      cls: "violet",
      icon: Clock,
      label: "Lead Time Saved",
      value: `${m.avg_steps_early} steps`,
      delta: "8.0 W2 early",
      sub: `vs ${b.avg_steps_early} steps early baseline`,
      sparkPts: "1,10 8,7 15,5 22,4 29,2 35,1",
      sparkCol: "var(--violet)",
    },
    {
      cls: "",
      icon: Cpu,
      label: "Token Savings",
      value: `-${tokPct}%`,
      delta: cloudSavedLabel || `$${Number(op.estimated_cost_usd || 0).toFixed(4)}`,
      sub: `${m.token_totals.total_tokens.toLocaleString()} vs ${b.token_totals.total_tokens.toLocaleString()}`,
      sparkPts: "1,2 8,4 15,5 22,7 29,9 35,10",
      sparkCol: "var(--accent-bright)",
    },
  ] as const;

  return (
    <section
      className="kpi-strip-grid"
      id="kpiGrid"
      aria-label="Benchmark performance telemetry"
    >
      {cards.map((c) => {
        const Icon = c.icon;
        return (
          <div key={c.label} className={`kpi-card ${c.cls}`}>
            <div className="kpi-top">
              <span className="kpi-label">
                <Icon size={12} aria-hidden="true" />
                {c.label}
              </span>
              <svg
                className="kpi-sparkline"
                viewBox="0 0 36 12"
                width={26}
                height={11}
                aria-hidden="true"
              >
                <polyline
                  fill="none"
                  stroke={c.sparkCol}
                  strokeWidth={1.6}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={c.sparkPts}
                />
              </svg>
            </div>
            <div className="kpi-value">{c.value}</div>
            <div className="kpi-foot-row">
              <span className="kpi-delta">{c.delta}</span>
              <span className="kpi-sub">{c.sub}</span>
            </div>
          </div>
        );
      })}
    </section>
  );
}
