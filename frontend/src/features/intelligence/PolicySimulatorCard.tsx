import { useMemo, useState } from "react";
import { AlertTriangle, SlidersHorizontal } from "lucide-react";
import type { EvalReport, VerdictAction } from "../../types/domain";

interface PolicySimulatorCardProps {
  report: EvalReport | null;
}

const THRESHOLD_PRESETS = [
  { label: "Balanced Default", block: 0.72, stepUp: 0.45, coercion: 0.58 },
  { label: "Holiday Low-Friction", block: 0.80, stepUp: 0.52, coercion: 0.64 },
  { label: "High-Security Defense", block: 0.62, stepUp: 0.36, coercion: 0.50 },
] as const;

function classifyWithThresholds(
  score: number,
  origAction: VerdictAction,
  blockT: number,
  stepT: number,
  coercionT: number
): VerdictAction {
  if (score >= blockT) return "BLOCK";
  if (origAction === "INTERVENE_COERCION" && score >= coercionT) {
    return "INTERVENE_COERCION";
  }
  if (score >= stepT) return "STEP_UP";
  return "ALLOW";
}

export function PolicySimulatorCard({ report }: PolicySimulatorCardProps) {
  const [blockT, setBlockT] = useState(0.72);
  const [stepT, setStepT] = useState(0.45);
  const [coercionT, setCoercionT] = useState(0.58);

  const simulation = useMemo(() => {
    if (!report) return null;
    const baseWalks = report.baseline_siloed.trace_walkthroughs;
    const mekoWalks = report.meko_collective.trace_walkthroughs;
    const cids = Object.keys(mekoWalks);

    const evaluateSet = (bThr: number, sThr: number, cThr: number) => {
      let attackTotal = 0;
      let mekoCaught = 0;
      let baseCaught = 0;
      let fpTotal = 0;
      let mekoFp = 0;
      let baseFp = 0;
      let mekoStepUps = 0;
      let totalEvents = 0;

      for (const cid of cids) {
        const isBenignTrap = cid.startsWith("FP-");
        const mDecs = mekoWalks[cid]?.decisions ?? [];
        const bDecs = baseWalks[cid]?.decisions ?? [];
        totalEvents += mDecs.length;

        let mStopped = false;
        let bStopped = false;

        mDecs.forEach((md, idx) => {
          const mClass = classifyWithThresholds(md.risk_score, md.action, bThr, sThr, cThr);
          if (mClass === "STEP_UP") mekoStepUps += 1;
          if (mClass === "BLOCK" || mClass === "INTERVENE_COERCION") mStopped = true;

          const bd = bDecs[idx];
          if (bd) {
            const bClass = classifyWithThresholds(bd.risk_score, bd.action, bThr, sThr, cThr);
            if (bClass === "BLOCK" || bClass === "INTERVENE_COERCION") bStopped = true;
          }
        });

        if (isBenignTrap) {
          fpTotal += 1;
          if (mStopped) mekoFp += 1;
          if (bStopped) baseFp += 1;
        } else {
          attackTotal += 1;
          if (mStopped) mekoCaught += 1;
          if (bStopped) baseCaught += 1;
        }
      }

      const mekoCatchPct = attackTotal ? (mekoCaught / attackTotal) * 100 : 100;
      const baseCatchPct = attackTotal ? (baseCaught / attackTotal) * 100 : 0;
      const mekoFpPct = fpTotal ? (mekoFp / fpTotal) * 100 : 0;
      const baseFpPct = fpTotal ? (baseFp / fpTotal) * 100 : 0;
      const stepUpRatePct = totalEvents ? (mekoStepUps / totalEvents) * 100 : 0;
      return {
        attackTotal,
        mekoCaught,
        baseCaught,
        mekoCatchPct,
        baseCatchPct,
        fpTotal,
        mekoFp,
        baseFp,
        mekoFpPct,
        baseFpPct,
        stepUpRatePct,
      };
    };

    const current = evaluateSet(blockT, stepT, coercionT);
    const sweepPoints: Array<{
      t: number;
      mekoCatch: number;
      baseCatch: number;
    }> = [];
    for (let t = 0.5; t <= 0.92 + 1e-6; t += 0.04) {
      const res = evaluateSet(Number(t.toFixed(2)), stepT, coercionT);
      sweepPoints.push({
        t: Number(t.toFixed(2)),
        mekoCatch: res.mekoCatchPct,
        baseCatch: res.baseCatchPct,
      });
    }
    return { current, sweepPoints };
  }, [report, blockT, stepT, coercionT]);

  if (!report || !simulation) {
    return null;
  }

  const { current, sweepPoints } = simulation;
  const W = 420;
  const H = 132;
  const padL = 32;
  const padR = 14;
  const padT = 14;
  const padB = 22;
  const toX = (t: number) =>
    padL + ((t - 0.5) / (0.92 - 0.5)) * (W - padL - padR);
  const toY = (pct: number) => padT + (1 - pct / 100) * (H - padT - padB);

  const mekoPath = sweepPoints
    .map((p, i) => `${i === 0 ? "M" : "L"} ${toX(p.t).toFixed(1)} ${toY(p.mekoCatch).toFixed(1)}`)
    .join(" ");
  const basePath = sweepPoints
    .map((p, i) => `${i === 0 ? "M" : "L"} ${toX(p.t).toFixed(1)} ${toY(p.baseCatch).toFixed(1)}`)
    .join(" ");
  const curX = toX(Math.max(0.5, Math.min(0.92, blockT)));
  const curY = toY(current.mekoCatchPct);
  const backpressure = current.stepUpRatePct > 35;

  return (
    <section className="panel" aria-label="Policy Threshold & Cost-Tradeoff Simulator">
      <div className="panel-head">
        <div className="panel-title">
          <h2>
            <SlidersHorizontal size={16} aria-hidden="true" />
            Policy Threshold &amp; Cost-Tradeoff Simulator
          </h2>
          <p>
            Sweep BLOCK / STEP_UP / COERCION sensitivity across scored walkthroughs to test
            Tier-2 analyst capacity and Meko&apos;s Pareto catch advantage.
          </p>
        </div>
        <div className="preset-bar" style={{ marginBlockEnd: 0 }}>
          {THRESHOLD_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              className="btn sm"
              onClick={() => {
                setBlockT(p.block);
                setStepT(p.stepUp);
                setCoercionT(p.coercion);
              }}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="policy-sim-grid">
        <div className="policy-sliders">
          <div className="policy-slider-row">
            <div className="policy-slider-head">
              <label htmlFor="blockThreshSlider">BLOCK Threshold</label>
              <span className="mono">{blockT.toFixed(2)}</span>
            </div>
            <input
              id="blockThreshSlider"
              type="range"
              className="policy-slider"
              min={0.5}
              max={0.95}
              step={0.01}
              value={blockT}
              aria-valuetext={`BLOCK threshold ${blockT.toFixed(2)}`}
              style={
                {
                  "--attr-min": "0.5",
                  "--attr-max": "0.95",
                  "--control-value": String(blockT),
                  "--slider-fill-color": "var(--rose)",
                } as React.CSSProperties
              }
              onChange={(e) => {
                const next = Number(e.target.value);
                setBlockT(next);
                if (stepT >= next) setStepT(Number(Math.max(0.25, next - 0.1).toFixed(2)));
              }}
            />
          </div>

          <div className="policy-slider-row">
            <div className="policy-slider-head">
              <label htmlFor="stepUpThreshSlider">STEP_UP Queue Threshold</label>
              <span className="mono">{stepT.toFixed(2)}</span>
            </div>
            <input
              id="stepUpThreshSlider"
              type="range"
              className="policy-slider"
              min={0.25}
              max={0.7}
              step={0.01}
              value={stepT}
              aria-valuetext={`STEP_UP threshold ${stepT.toFixed(2)}`}
              style={
                {
                  "--attr-min": "0.25",
                  "--attr-max": "0.7",
                  "--control-value": String(stepT),
                  "--slider-fill-color": "var(--amber)",
                } as React.CSSProperties
              }
              onChange={(e) => setStepT(Number(e.target.value))}
            />
          </div>

          <div className="policy-slider-row">
            <div className="policy-slider-head">
              <label htmlFor="coercionThreshSlider">COERCION Speed-Bump Threshold</label>
              <span className="mono">{coercionT.toFixed(2)}</span>
            </div>
            <input
              id="coercionThreshSlider"
              type="range"
              className="policy-slider"
              min={0.4}
              max={0.85}
              step={0.01}
              value={coercionT}
              aria-valuetext={`COERCION threshold ${coercionT.toFixed(2)}`}
              style={
                {
                  "--attr-min": "0.4",
                  "--attr-max": "0.85",
                  "--control-value": String(coercionT),
                  "--slider-fill-color": "var(--violet)",
                } as React.CSSProperties
              }
              onChange={(e) => setCoercionT(Number(e.target.value))}
            />
          </div>
        </div>

        <div className="policy-metrics-wrap">
          <div className="summary-grid" style={{ marginBlockEnd: "0.55rem" }}>
            <div className="kv-box">
              <div className="k">Meko vs Baseline Catch</div>
              <div className="v" style={{ color: "var(--emerald)" }}>
                {current.mekoCatchPct.toFixed(0)}% ({current.mekoCaught}/{current.attackTotal}) vs{" "}
                {current.baseCatchPct.toFixed(0)}%
              </div>
            </div>
            <div className="kv-box">
              <div className="k">Trap False Blocks</div>
              <div className="v">
                Meko {current.mekoFp}/{current.fpTotal} ({current.mekoFpPct.toFixed(0)}%) · Base{" "}
                {current.baseFp}/{current.fpTotal}
              </div>
            </div>
            <div className="kv-box">
              <div className="k">STEP_UP Challenge Load</div>
              <div className="v">
                {current.stepUpRatePct.toFixed(1)}%{" "}
                {backpressure && (
                  <span className="chip amber" style={{ marginInlineStart: 4 }}>
                    <AlertTriangle size={11} aria-hidden="true" /> Queue Surge
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="policy-curve-box">
            <div className="chart-legend" style={{ marginBlockEnd: "0.25rem" }}>
              <span style={{ fontWeight: 700, fontSize: "0.6875rem", color: "var(--text-muted)" }}>
                OPERATING CURVE (CATCH RATE VS. BLOCK THRESHOLD 0.50 → 0.92)
              </span>
              <span className="legend-items">
                <span className="legend-item">
                  <span className="swatch" style={{ background: "var(--emerald)" }} />
                  Meko Collective
                </span>
                <span className="legend-item">
                  <span className="swatch" style={{ background: "var(--amber)" }} />
                  Siloed Baseline
                </span>
              </span>
            </div>
            <svg
              viewBox={`0 0 ${W} ${H}`}
              role="img"
              aria-label="Simulated catch rate operating curve across BLOCK thresholds"
              style={{ inlineSize: "100%", blockSize: "126px", display: "block" }}
            >
              {[0, 50, 100].map((tick) => {
                const y = toY(tick);
                return (
                  <g key={tick}>
                    <line
                      x1={padL}
                      y1={y}
                      x2={W - padR}
                      y2={y}
                      stroke="var(--border)"
                      strokeDasharray="3 3"
                    />
                    <text
                      x={padL - 5}
                      y={y + 3}
                      textAnchor="end"
                      fontSize={9}
                      fontFamily="var(--font-mono)"
                      fill="var(--text-muted)"
                    >
                      {tick}%
                    </text>
                  </g>
                );
              })}
              {[0.5, 0.72, 0.92].map((t) => (
                <text
                  key={t}
                  x={toX(t)}
                  y={H - 5}
                  textAnchor="middle"
                  fontSize={9}
                  fontFamily="var(--font-mono)"
                  fill="var(--text-muted)"
                >
                  {t.toFixed(2)}
                </text>
              ))}
              <path
                d={basePath}
                fill="none"
                stroke="var(--amber)"
                strokeWidth={2}
                strokeDasharray="5 3"
              />
              <path d={mekoPath} fill="none" stroke="var(--emerald)" strokeWidth={2.5} />
              <line
                x1={curX}
                y1={padT}
                x2={curX}
                y2={H - padB}
                stroke="var(--rose)"
                strokeDasharray="3 3"
              />
              <circle
                cx={curX}
                cy={curY}
                r={5}
                fill="var(--emerald)"
                stroke="var(--bg-surface)"
                strokeWidth={2}
              />
            </svg>
          </div>
        </div>
      </div>
    </section>
  );
}
