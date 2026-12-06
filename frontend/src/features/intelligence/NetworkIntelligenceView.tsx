import { useId, useState } from "react";
import { Download, Network } from "lucide-react";
import type { EvalReport } from "../../types/domain";
import { FraudRingGraph } from "../../components/charts/FraudRingGraph";
import { PolicySimulatorCard } from "./PolicySimulatorCard";
import { VerdictBadge } from "../../components/ui/VerdictBadge";

interface NetworkIntelligenceViewProps {
  report: EvalReport | null;
  onInspectScenario?: (cid: string) => void;
}

const ARCHETYPE_DEFINITIONS: ReadonlyArray<
  readonly [string, string, string, string]
> = [
  [
    "slow_burn_ato",
    "Slow-Burn ATO",
    "Cross-agent entity recall in fraud-live-signals",
    "ATO-A-01",
  ],
  [
    "repeat_attacker",
    "Repeat Attacker (Week 2)",
    "ReasoningBank promoted TTPs (Step 1 block)",
    "ATO-B-01",
  ],
  [
    "memory_poisoning",
    "Memory Poisoning (TMA-NM)",
    "Write-time HMAC provenance + semantic escalation guard",
    "POISON-E-03",
  ],
  [
    "fraud_ring",
    "Temporal Fraud Rings",
    "48h burner device & mule motif linking",
    "ATO-A-01",
  ],
  [
    "app_coerced_scam",
    "APP Coerced Scam",
    "Cognitive Speed-Bump + Zero-PII Bank Consortium HMAC",
    "APP-G-04",
  ],
  [
    "hijacked_agent_kya",
    "KYA Hijacked Shopping Agent",
    "AP2 signed spend mandate (MCC / allowlist / amount cap)",
    "KYA-H-01",
  ],
  [
    "voice_deepfake_vishing",
    "Deepfake Voice Vishing",
    "Synthetic caller score + Out-of-Band AAL3 push gate",
    "VISH-I-01",
  ],
  [
    "novel_zero_day_ato",
    "Novel Zero-Day SIM-Swap",
    "Vector similarity + dynamic TTP promotion",
    "ZERO-F-01",
  ],
];

export function NetworkIntelligenceView({
  report,
  onInspectScenario,
}: NetworkIntelligenceViewProps) {
  const captionId = useId();
  const ringSelectId = useId();
  const ringKeys = Object.keys(report?.ring_graph ?? {});
  const [selectedRingId, setSelectedRingId] = useState<string>("");

  const activeRingId =
    selectedRingId && report?.ring_graph[selectedRingId]
      ? selectedRingId
      : ringKeys[0] ?? "";
  const activeRing = activeRingId ? report?.ring_graph[activeRingId] : undefined;

  const m = report?.meko_collective;
  const b = report?.baseline_siloed;
  const op = m?.operational_metrics;
  const bop = b?.operational_metrics;

  const handleExportBenchmarkCsv = () => {
    if (!m || !b) return;
    const csvEscape = (val: string) => `"${val.replace(/"/g, '""')}"`;
    const rows: string[][] = [
      [
        "Archetype / Cohort",
        "Siloed Baseline",
        "Meko Collective",
        "Avg Lead Time",
        "Primary Meko Mechanism",
      ],
    ];
    ARCHETYPE_DEFINITIONS.filter(([key]) => Boolean(m.per_archetype[key])).forEach(
      ([key, label, mech]) => {
        const ms = m.per_archetype[key]!;
        const bs = b.per_archetype[key] ?? {
          caught: 0,
          total: ms.total,
          avg_steps_early: 0,
        };
        const bPct = bs.total ? ((bs.caught / bs.total) * 100).toFixed(1) : "0.0";
        const mPct = ms.total ? ((ms.caught / ms.total) * 100).toFixed(1) : "0.0";
        const leadLabel =
          ms.avg_steps_early > 0
            ? `${ms.avg_steps_early} steps early`
            : key === "app_coerced_scam" || key === "hijacked_agent_kya"
              ? "Pre-settlement"
              : "Same step";
        rows.push([
          label,
          `${bs.caught}/${bs.total} (${bPct}%)`,
          `${ms.caught}/${ms.total} (${mPct}%)`,
          leadLabel,
          mech,
        ]);
      }
    );
    rows.push(
      [
        "Travel & KYA FP Traps",
        `${b.fp_traps_incorrectly_blocked}/${b.fp_traps_total} false blocks`,
        `${m.fp_traps_incorrectly_blocked}/${m.fp_traps_total} blocked`,
        `$${Number(op?.legitimate_gmv_protected_usd || 0).toLocaleString()} GMV saved`,
        "Verified AAL2 bitemporal notice & KYA mandate allowlist",
      ],
      [
        `Noisy-Benign Traffic (${op?.bg_benign_total ?? 2330})`,
        `${bop?.bg_benign_false_block ?? 0} false blocks`,
        `${op?.bg_benign_step_up_rate_pct ?? 0}% STEP_UP · ${op?.bg_benign_false_block ?? 0} BLOCK`,
        `${op?.bg_benign_step_up_recovery_pct ?? 100}% passkey pass`,
        "Conformal calibration + passkey step-up recovery",
      ]
    );
    const csv = rows.map((r) => r.map(csvEscape).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "mekosun_v2_benchmark_matrix.csv";
    a.click();
  };

  return (
    <div className="panel-inner">
      <section className="panel">
        <div className="panel-head">
          <div className="panel-title">
            <h2>V2 Benchmark Matrix — Siloed Baseline vs. Meko Collective Memory</h2>
            <p>
              Fair A/B evaluation across 2,600 events, 120 accounts, 8 attack archetypes,
              travel/KYA false-positive traps, and noisy-benign traffic.
            </p>
          </div>
          {m && b && (
            <button
              type="button"
              className="btn sm"
              id="exportBenchmarkCsvBtn"
              onClick={handleExportBenchmarkCsv}
            >
              <Download size={13} aria-hidden="true" />
              Export CSV
            </button>
          )}
        </div>

        <div
          tabIndex={0}
          role="region"
          aria-labelledby={captionId}
          className="table-wrapper"
          id="archMatrixWrap"
        >
          <table className="data-table">
            <caption id={captionId}>
              Pre-Takeover Detection &amp; False-Positive Comparison Across All Challenge
              Cohort Archetypes
            </caption>
            <thead>
              <tr>
                <th scope="col">Archetype / Control Cohort</th>
                <th scope="col">Siloed Baseline</th>
                <th scope="col">Meko Collective</th>
                <th scope="col">Avg Lead Time</th>
                <th scope="col">Primary Meko Mechanism</th>
                {onInspectScenario && <th scope="col" style={{ textAlign: "end" }}>Replay</th>}
              </tr>
            </thead>
            <tbody>
              {m &&
                b &&
                ARCHETYPE_DEFINITIONS.filter(([key]) => Boolean(m.per_archetype[key])).map(
                  ([key, label, mech, cid]) => {
                    const ms = m.per_archetype[key]!;
                    const bs = b.per_archetype[key] ?? {
                      caught: 0,
                      total: ms.total,
                      avg_steps_early: 0,
                    };
                    const mNumPct = ms.total ? (ms.caught / ms.total) * 100 : 0;
                    const bNumPct = bs.total ? (bs.caught / bs.total) * 100 : 0;
                    const leadLabel =
                      ms.avg_steps_early > 0
                        ? `${ms.avg_steps_early} steps early`
                        : key === "app_coerced_scam" || key === "hijacked_agent_kya"
                          ? "Pre-settlement"
                          : "Same step";
                    return (
                      <tr key={key}>
                        <th scope="row" style={{ whiteSpace: "nowrap" }}>
                          {label}
                        </th>
                        <td data-col="Baseline">
                          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                            <span>
                              {bs.caught}/{bs.total} ({bNumPct.toFixed(1)}%)
                            </span>
                            {bs.challenge_assisted_caught !== undefined &&
                              bs.challenge_assisted_caught !== bs.caught && (
                                <span
                                  style={{
                                    fontSize: "0.6875rem",
                                    color: "var(--text-muted)",
                                  }}
                                >
                                  {bs.challenge_assisted_caught}/{bs.total} w/ STEP_UP
                                </span>
                              )}
                            <div className="risk-bar-track" style={{ maxInlineSize: 110 }}>
                              <div
                                className="risk-bar-fill"
                                style={{
                                  inlineSize: `${bNumPct}%`,
                                  background:
                                    bNumPct < 100 ? "var(--amber)" : "var(--text-muted)",
                                }}
                              />
                            </div>
                          </div>
                        </td>
                        <td data-col="Meko Collective">
                          <VerdictBadge
                            action={ms.caught === ms.total ? "ALLOW" : "STEP_UP"}
                            customLabel={`${ms.caught}/${ms.total} (${mNumPct.toFixed(1)}%)`}
                          />
                        </td>
                        <td data-col="Avg Lead Time" className="mono">
                          {leadLabel}
                        </td>
                        <td data-col="Defense">{mech}</td>
                        {onInspectScenario && (
                          <td data-col="Replay" style={{ textAlign: "end", whiteSpace: "nowrap" }}>
                            <button
                              type="button"
                              className="btn sm"
                              style={{ fontSize: "0.6875rem", padding: "0.18rem 0.5rem" }}
                              onClick={() => onInspectScenario(cid)}
                            >
                              Inspect →
                            </button>
                          </td>
                        )}
                      </tr>
                    );
                  }
                )}
              {m && b && (
                <>
                  <tr>
                    <th scope="row" style={{ whiteSpace: "nowrap" }}>
                      Travel &amp; KYA FP Traps
                    </th>
                    <td data-col="Baseline">
                      {b.fp_traps_incorrectly_blocked}/{b.fp_traps_total} false blocks
                    </td>
                    <td data-col="Meko Collective">
                      <VerdictBadge
                        action={m.fp_traps_incorrectly_blocked === 0 ? "ALLOW" : "BLOCK"}
                        customLabel={`${m.fp_traps_incorrectly_blocked}/${m.fp_traps_total} blocked`}
                      />
                    </td>
                    <td data-col="Avg Lead Time" className="mono">
                      ${Number(op?.legitimate_gmv_protected_usd || 0).toLocaleString()} GMV saved
                    </td>
                    <td data-col="Defense">
                      Verified AAL2 bitemporal notice &amp; KYA mandate allowlist
                    </td>
                    {onInspectScenario && (
                      <td data-col="Replay" style={{ textAlign: "end", whiteSpace: "nowrap" }}>
                        <button
                          type="button"
                          className="btn sm"
                          style={{ fontSize: "0.6875rem", padding: "0.18rem 0.5rem" }}
                          onClick={() => onInspectScenario("FP-TRAVEL-01")}
                        >
                          Inspect →
                        </button>
                      </td>
                    )}
                  </tr>
                  <tr>
                    <th scope="row" style={{ whiteSpace: "nowrap" }}>
                      Noisy-Benign Traffic ({op?.bg_benign_total ?? 2330})
                    </th>
                    <td data-col="Baseline">
                      {bop?.bg_benign_false_block ?? 0} false blocks
                    </td>
                    <td data-col="Meko Collective">
                      <VerdictBadge
                        action="ALLOW"
                        customLabel={`${op?.bg_benign_step_up_rate_pct ?? 0}% STEP_UP · ${op?.bg_benign_false_block ?? 0} BLOCK`}
                      />
                    </td>
                    <td data-col="Avg Lead Time" className="mono">
                      {op?.bg_benign_step_up_recovery_pct ?? 100}% passkey pass
                    </td>
                    <td data-col="Defense">
                      Conformal calibration + passkey step-up recovery
                    </td>
                    {onInspectScenario && <td data-col="Replay" />}
                  </tr>
                </>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <PolicySimulatorCard report={report} />

      <section className="panel">
        <div className="panel-head">
          <div className="panel-title">
            <h2>
              <Network size={16} aria-hidden="true" />
              Temporal Fraud-Ring 48h Motif Graph
            </h2>
            <p>
              Play chronological assembly or click any account, burner device, or mule node
              to isolate coordinated ring links.
            </p>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <label
              htmlFor={ringSelectId}
              style={{ fontSize: 12, fontWeight: 600, color: "var(--text-secondary)" }}
            >
              Fraud Ring:
            </label>
            <select
              className="speed-select"
              id={ringSelectId}
              name="fraud_ring"
              value={activeRingId}
              onChange={(e) => setSelectedRingId(e.target.value)}
            >
              {ringKeys.map((k) => (
                <option key={k} value={k}>
                  {k}
                </option>
              ))}
            </select>
            {activeRing && (
              <span className="step-counter" id="ringMeta">
                {activeRing.accounts.length} accounts · {activeRing.devices.length} burner
                device(s) · {activeRing.beneficiaries.length} mule(s)
              </span>
            )}
          </div>
        </div>

        <FraudRingGraph ring={activeRing} />
      </section>
    </div>
  );
}
