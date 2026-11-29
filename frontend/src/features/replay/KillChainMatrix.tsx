import { useEffect, useRef } from "react";
import type { DecisionRecord } from "../../types/domain";
import { computeMemoryAdvantage, parseDecision } from "../../utils/parseDecision";
import { VerdictBadge, riskBarColor } from "../../components/ui/VerdictBadge";

interface KillChainMatrixProps {
  baseDecisions: DecisionRecord[];
  mekoDecisions: DecisionRecord[];
  stepCursor: number;
  selectedIdx: number;
  onSelectStep: (idx: number) => void;
}

export function KillChainMatrix({
  baseDecisions,
  mekoDecisions,
  stepCursor,
  selectedIdx,
  onSelectStep,
}: KillChainMatrixProps) {
  const selectedRowRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    selectedRowRef.current?.scrollIntoView?.({
      block: "nearest",
      behavior: "smooth",
    });
  }, [selectedIdx]);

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
      </div>

      <div className="kill-matrix scroller-y" id="killChainMatrix">
        {mekoDecisions.map((mekoDec, idx) => {
          const baseDec = baseDecisions[idx];
          const parsed = parseDecision(mekoDec);
          const advantage = computeMemoryAdvantage(baseDec, mekoDec);
          const isSelected = idx === selectedIdx;
          const isFuture = idx >= stepCursor;
          const pct = Math.min(100, Math.round(mekoDec.risk_score * 100));

          return (
            <button
              key={mekoDec.event_id}
              ref={isSelected ? selectedRowRef : undefined}
              type="button"
              className={`kill-row${isSelected ? " selected" : ""}${
                advantage.label ? " advantage" : ""
              }${isFuture ? " future" : ""}`}
              data-idx={idx}
              onClick={() => onSelectStep(idx)}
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
                  {mekoDec.is_payout && <span className="chip red">PAYOUT</span>}
                </div>

                <div className="kill-headline">{parsed.headline}</div>
                <div className="kill-factor-line">
                  {parsed.factors.slice(0, 2).join(" · ")}
                </div>

                <div className="ev-chips">
                  {parsed.telemetry.recalledLive > 0 && (
                    <span className="chip blue">
                      Live Mem: {parsed.telemetry.recalledLive}
                    </span>
                  )}
                  {parsed.telemetry.recalledPatterns > 0 && (
                    <span className="chip violet">
                      Promoted TTPs: {parsed.telemetry.recalledPatterns}
                    </span>
                  )}
                  {parsed.telemetry.travelExemption && (
                    <span className="chip green">AAL2 Travel Guard</span>
                  )}
                  {parsed.telemetry.poisoning && (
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
        })}
      </div>
    </section>
  );
}
