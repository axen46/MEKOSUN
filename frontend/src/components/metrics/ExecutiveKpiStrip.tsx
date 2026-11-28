import { ChevronDown, Clock, Cpu, DollarSign, Lock, Plane, ShieldCheck } from "lucide-react";
import type { EvalReport } from "../../types/domain";

interface ExecutiveKpiStripProps {
  report: EvalReport | null;
}

export function ExecutiveKpiStrip({ report }: ExecutiveKpiStripProps) {
  if (!report) {
    return (
      <div
        className="telemetry-ribbon"
        id="kpiGrid"
        aria-label="Benchmark performance telemetry"
        style={{ minBlockSize: "2.65rem" }}
      >
        <div className="skeleton-pulse" style={{ blockSize: 20, inlineSize: "100%" }} />
      </div>
    );
  }

  const b = report.baseline_siloed;
  const m = report.meko_collective;
  const op = m.operational_metrics;
  const bop = b.operational_metrics;
  const tokPct = b.token_totals.total_tokens
    ? ((1 - m.token_totals.total_tokens / b.token_totals.total_tokens) * 100).toFixed(1)
    : "0.0";

  const cards = [
    {
      cls: "emerald",
      icon: ShieldCheck,
      label: "Pre-Takeover Catch",
      value: `${(m.pre_takeover_catch_rate * 100).toFixed(1)}%`,
      delta: `${m.caught_before_payout}/${m.attack_targets_total}`,
      sub: `vs ${b.caught_before_payout}/${b.attack_targets_total} siloed baseline`,
    },
    {
      cls: "emerald",
      icon: DollarSign,
      label: "Fraud Prevented",
      value: `$${Number(op.fraud_loss_prevented_usd || 0).toLocaleString()}`,
      delta: "$0 missed",
      sub: `vs $${Number(bop.fraud_loss_missed_usd || 0).toLocaleString()} lost in baseline`,
    },
    {
      cls: "emerald",
      icon: Plane,
      label: "Travel/KYA False Positives",
      value: `${(m.false_positive_rate * 100).toFixed(1)}%`,
      delta: `$${Number(op.legitimate_gmv_protected_usd || 0).toLocaleString()} GMV`,
      sub: `${m.fp_traps_incorrectly_blocked}/${m.fp_traps_total} vs ${b.fp_traps_incorrectly_blocked}/${b.fp_traps_total} baseline`,
    },
    {
      cls: "",
      icon: Lock,
      label: "Poisoning Blocked",
      value: `${op.poisoning_attacks_caught || 0}/${op.poisoning_attacks_total || 0}`,
      delta: "TMA-NM",
      sub: "HMAC provenance + semantic guard",
    },
    {
      cls: "violet",
      icon: Clock,
      label: "Lead Time Saved",
      value: `${m.avg_steps_early} steps`,
      delta: "8.0 early W2",
      sub: "Avg steps prior to payout",
    },
    {
      cls: "",
      icon: Cpu,
      label: "Token Savings",
      value: `-${tokPct}%`,
      delta: `$${Number(op.estimated_cost_usd || 0).toFixed(4)}`,
      sub: `${m.token_totals.total_tokens.toLocaleString()} vs ${b.token_totals.total_tokens.toLocaleString()}`,
    },
  ] as const;

  return (
    <details className="telemetry-ribbon" id="kpiGrid">
      <summary>
        <div className="ribbon-metrics">
          <span className="ribbon-stat">
            <span className="rk">Catch</span>
            <span className="rv emerald">
              {(m.pre_takeover_catch_rate * 100).toFixed(1)}% ({m.caught_before_payout}/
              {m.attack_targets_total})
            </span>
          </span>
          <span className="ribbon-stat">
            <span className="rk">Prevented</span>
            <span className="rv emerald">
              ${Number(op.fraud_loss_prevented_usd || 0).toLocaleString()}
            </span>
          </span>
          <span className="ribbon-stat">
            <span className="rk">FP Traps</span>
            <span className="rv emerald">
              {(m.false_positive_rate * 100).toFixed(1)}% ($
              {Number(op.legitimate_gmv_protected_usd || 0).toLocaleString()} GMV)
            </span>
          </span>
          <span className="ribbon-stat">
            <span className="rk">Poisoning</span>
            <span className="rv">
              {op.poisoning_attacks_caught || 0}/{op.poisoning_attacks_total || 0} Blocked
            </span>
          </span>
          <span className="ribbon-stat">
            <span className="rk">Lead Time</span>
            <span className="rv">{m.avg_steps_early} steps early</span>
          </span>
          <span className="ribbon-stat">
            <span className="rk">Tokens</span>
            <span className="rv">-{tokPct}%</span>
          </span>
        </div>

        <span className="ribbon-toggle-hint">
          6-Card Breakdown <ChevronDown size={13} className="chevron" aria-hidden="true" />
        </span>
      </summary>

      <div className="kpi-grid" style={{ marginBlockStart: "0.75rem" }}>
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className={`kpi-card ${c.cls}`}>
              <div className="kpi-top">
                <span className="kpi-label">
                  <Icon size={12} aria-hidden="true" />
                  {c.label}
                </span>
                <span className="kpi-delta">{c.delta}</span>
              </div>
              <div className="kpi-value">{c.value}</div>
              <div className="kpi-sub">{c.sub}</div>
            </div>
          );
        })}
      </div>
    </details>
  );
}
