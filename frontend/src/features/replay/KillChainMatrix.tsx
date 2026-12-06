import { useEffect, useMemo, useRef, useState } from "react";
import type { AdjudicationRecord, DecisionRecord } from "../../types/domain";
import { computeMemoryAdvantage, parseDecision } from "../../utils/parseDecision";
import { VerdictBadge, riskBarColor } from "../../components/ui/VerdictBadge";

type StepFilter = "all" | "advantage" | "escalations";

interface KillChainMatrixProps {
  scenarioCid?: string;
  baseDecisions: DecisionRecord[];
  mekoDecisions: DecisionRecord[];
  adjudications?: Record<string, AdjudicationRecord>;
  viewMode?: "forensic" | "executive";
  stepCursor: number;
  selectedIdx: number;
  onSelectStep: (idx: number) => void;
}

export function KillChainMatrix({
  scenarioCid,
  baseDecisions,
  mekoDecisions,
  adjudications = {},
  viewMode = "forensic",
  stepCursor,
  selectedIdx,
  onSelectStep,
}: KillChainMatrixProps) {
  const selectedRowRef = useRef<HTMLButtonElement>(null);
  const [stepFilter, setStepFilter] = useState<StepFilter>("all");

  useEffect(() => {
    setStepFilter("all");
  }, [scenarioCid]);

  useEffect(() => {
    selectedRowRef.current?.scrollIntoView?.({
      block: "nearest",
      behavior: "smooth",
    });
  }, [selectedIdx]);

  const enrichedSteps = useMemo(
    () =>
      mekoDecisions.map((mekoDec, origIdx) => {
        const baseDec = baseDecisions[origIdx];
        const parsed = parseDecision(mekoDec);
        const advantage = computeMemoryAdvantage(baseDec, mekoDec);
        return { mekoDec, baseDec, parsed, advantage, origIdx };
      }),
    [mekoDecisions, baseDecisions]
  );

  const advCount = useMemo(
    () => enrichedSteps.filter((s) => Boolean(s.advantage.label)).length,
    [enrichedSteps]
  );
  const escCount = useMemo(
    () => enrichedSteps.filter((s) => s.mekoDec.action !== "ALLOW").length,
    [enrichedSteps]
  );

  const filteredSteps = useMemo(() => {
    if (stepFilter === "advantage") {
      return enrichedSteps.filter((s) => Boolean(s.advantage.label));
    }
    if (stepFilter === "escalations") {
      return enrichedSteps.filter((s) => s.mekoDec.action !== "ALLOW");
    }
    return enrichedSteps;
  }, [enrichedSteps, stepFilter]);

  return (
    <section className="panel" aria-label="Synchronized Kill-Chain Timeline">
      <div className="panel-head">
        <div className="panel-title">
          <h3>Unified Attack Kill-Chain Matrix (Siloed vs. Meko Collective)</h3>
          <p>
            Select any chronological step to inspect explainability, memory recall, and
            live SAR evidence on the right.
          </p>
        </div>

        <div className="cat-pills" role="group" aria-label="Filter kill-chain steps">
          <button
            type="button"
            className="cat-pill"
            aria-pressed={stepFilter === "all"}
            onClick={() => setStepFilter("all")}
          >
            All ({enrichedSteps.length})
          </button>
          <button
            type="button"
            className="cat-pill"
            aria-pressed={stepFilter === "advantage"}
            onClick={() => setStepFilter("advantage")}
          >
            Meko Wins ({advCount})
          </button>
          <button
            type="button"
            className="cat-pill"
            aria-pressed={stepFilter === "escalations"}
            onClick={() => setStepFilter("escalations")}
          >
            Escalations ({escCount})
          </button>
        </div>
      </div>

      <div className="kill-matrix scroller-y" id="killChainMatrix">
        {filteredSteps.length === 0 ? (
          <div className="sim-placeholder" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
            <span>No steps match this filter in {scenarioCid || "this scenario"}.</span>
            <button
              type="button"
              className="btn sm"
              onClick={() => setStepFilter("all")}
            >
              Show all steps
            </button>
          </div>
        ) : (
          filteredSteps.map(({ mekoDec, baseDec, parsed, advantage, origIdx }) => {
            const isSelected = origIdx === selectedIdx;
            const isFuture = origIdx >= stepCursor;
            const pct = Math.min(100, Math.round(mekoDec.risk_score * 100));
            const adj = adjudications[`${mekoDec.account_id}-${mekoDec.event_id}`];

            return (
              <button
                key={mekoDec.event_id}
                ref={isSelected ? selectedRowRef : undefined}
                type="button"
                className={`kill-row${isSelected ? " selected" : ""}${
                  advantage.label ? " advantage" : ""
                }${isFuture ? " future" : ""}`}
                data-idx={origIdx}
                onClick={() => onSelectStep(origIdx)}
              >
                <div className="kill-main">
                  <div className="kill-meta">
                    <span
                      className={`ch-dot ${parsed.channel.dotClass}`}
                      aria-hidden="true"
                    />
                    <span>
                      S{mekoDec.campaign_step} · {parsed.channel.shortLabel} · #
                      {mekoDec.event_id}
                    </span>
                    {advantage.label && (
                      <span
                        className={`chip ${
                          advantage.kind === "fp_saved"
                            ? "green"
                            : advantage.kind === "coercion_saved"
                              ? "violet"
                              : "red"
                        }`}
                      >
                        {advantage.label}
                      </span>
                    )}
                    {adj?.disposition === "sealed" && (
                      <span className="chip green">✓ Sealed</span>
                    )}
                    {adj?.disposition === "cleared" && (
                      <span className="chip blue">○ Cleared</span>
                    )}
                    {mekoDec.is_payout && <span className="chip red">PAYOUT</span>}
                  </div>

                  <div className="kill-headline">{parsed.headline}</div>
                  <div className="kill-factor-line">
                    {parsed.factors.slice(0, 2).join(" · ")}
                  </div>

                  <div className="ev-chips">
                    {viewMode === "forensic" && parsed.telemetry.recalledLive > 0 && (
                      <span className="chip blue">
                        Live Mem: {parsed.telemetry.recalledLive}
                      </span>
                    )}
                    {viewMode === "forensic" && parsed.telemetry.recalledPatterns > 0 && (
                      <span className="chip violet">
                        Promoted TTPs: {parsed.telemetry.recalledPatterns}
                      </span>
                    )}
                    {viewMode === "forensic" && parsed.telemetry.travelExemption && (
                      <span className="chip green">AAL2 Travel Guard</span>
                    )}
                    {viewMode === "forensic" && parsed.telemetry.poisoning && (
                      <span className="chip red">Poison Flag</span>
                    )}
                    {mekoDec.challenge_outcome && (
                      <span
                        className={`chip ${
                          mekoDec.challenge_outcome === "VICTIM_ABORTED_SCAM"
                            ? "violet"
                            : "green"
                        }`}
                      >
                        {mekoDec.challenge_outcome}
                      </span>
                    )}
                  </div>
                </div>

                <div className="kill-lane-cell">
                  <span className="kill-lane-title">Siloed Baseline</span>
                  {baseDec ? (
                    <>
                      <VerdictBadge action={baseDec.action} score={baseDec.risk_score} />
                      <div className="risk-bar-track">
                        <div
                          className="risk-bar-fill"
                          style={{
                            inlineSize: `${Math.min(100, Math.round(baseDec.risk_score * 100))}%`,
                            background: riskBarColor(baseDec.action),
                          }}
                        />
                      </div>
                    </>
                  ) : (
                    <span className="step-counter">—</span>
                  )}
                </div>

                <div className="kill-lane-cell">
                  <span className="kill-lane-title">Meko Collective</span>
                  <VerdictBadge action={mekoDec.action} score={mekoDec.risk_score} />
                  <div className="risk-bar-track">
                    <div
                      className="risk-bar-fill"
                      style={{
                        inlineSize: `${pct}%`,
                        background: riskBarColor(mekoDec.action),
                      }}
                    />
                  </div>
                </div>
              </button>
            );
          })
        )}
      </div>
    </section>
  );
}
