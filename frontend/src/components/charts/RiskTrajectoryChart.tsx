import { useEffect, useId, useRef, useState } from "react";
import type { DecisionRecord } from "../../types/domain";

interface RiskTrajectoryChartProps {
  baseDecisions: DecisionRecord[];
  mekoDecisions: DecisionRecord[];
  stepCursor: number;
  selectedIdx: number;
  onSelectStep: (idx: number) => void;
}

export function RiskTrajectoryChart({
  baseDecisions,
  mekoDecisions,
  stepCursor,
  selectedIdx,
  onSelectStep,
}: RiskTrajectoryChartProps) {
  const boxRef = useRef<HTMLDivElement>(null);
  const gradId = useId();
  const [width, setWidth] = useState(960);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  useEffect(() => {
    const el = boxRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    let raf = 0;
    const obs = new ResizeObserver((entries) => {
      const next = entries[0]?.contentRect.width;
      if (next && next > 200) {
        cancelAnimationFrame(raf);
        raf = requestAnimationFrame(() => setWidth(Math.max(540, Math.round(next))));
      }
    });
    obs.observe(el);
    return () => {
      cancelAnimationFrame(raf);
      obs.disconnect();
    };
  }, []);

  const H = 176;
  const padL = 44;
  const padR = 24;
  const padT = 16;
  const padB = 28;
  const plotW = width - padL - padR;
  const plotH = H - padT - padB;
  const n = mekoDecisions.length || 1;

  const xFor = (i: number) => padL + (n === 1 ? plotW / 2 : (i / (n - 1)) * plotW);
  const yFor = (v: number) => padT + (1 - Math.max(0, Math.min(1, v))) * plotH;

  const blockY = yFor(0.72);
  const coerceY = yFor(0.58);
  const stepY = yFor(0.45);

  const visBase = baseDecisions.slice(0, stepCursor);
  const visMeko = mekoDecisions.slice(0, stepCursor);

  const basePts = visBase
    .map((d, i) => `${xFor(i).toFixed(1)},${yFor(d.risk_score).toFixed(1)}`)
    .join(" ");
  const mekoPts = visMeko
    .map((d, i) => `${xFor(i).toFixed(1)},${yFor(d.risk_score).toFixed(1)}`)
    .join(" ");
  const areaPts =
    visMeko.length > 0
      ? `${xFor(0).toFixed(1)},${yFor(0).toFixed(1)} ${mekoPts} ${xFor(visMeko.length - 1).toFixed(1)},${yFor(0).toFixed(1)}`
      : "";

  const activeFocusIdx = hoverIdx !== null && hoverIdx < mekoDecisions.length ? hoverIdx : selectedIdx;
  const focusMeko = mekoDecisions[activeFocusIdx];
  const focusBase = baseDecisions[activeFocusIdx];
  const selX = xFor(Math.min(activeFocusIdx, n - 1));

  return (
    <>
      <div className="chart-legend">
        <div className="legend-items">
          <span className="legend-item">
            <span className="swatch" style={{ background: "var(--accent)" }} />
            Meko Collective Risk
          </span>
          <span className="legend-item">
            <span className="swatch" style={{ background: "var(--amber)" }} />
            Siloed Baseline Risk
          </span>
          <span className="legend-item">
            <span className="swatch" style={{ background: "var(--rose)" }} />
            BLOCK (0.72)
          </span>
          <span className="legend-item">
            <span className="swatch" style={{ background: "var(--violet)" }} />
            COERCION (0.58)
          </span>
          <span className="legend-item">
            <span className="swatch" style={{ background: "var(--text-muted)" }} />
            STEP_UP (0.45)
          </span>
        </div>
        {focusMeko && focusBase && (
          <div className="chart-readout">
            S{focusMeko.campaign_step} · Baseline {focusBase.risk_score.toFixed(2)} ({focusBase.action}) → Meko{" "}
            {focusMeko.risk_score.toFixed(2)} ({focusMeko.action}) · p=
            {focusMeko.conformal_p_value ?? "—"}
          </div>
        )}
      </div>

      <div className="chart-box" id="chartBox" ref={boxRef}>
        <svg
          className="risk-chart"
          id="riskChart"
          role="img"
          aria-label="Dual-line risk score trajectory comparing Siloed Baseline versus Meko Collective Memory"
          viewBox={`0 0 ${width} ${H}`}
          onMouseLeave={() => setHoverIdx(null)}
        >
          <defs>
            <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.22" />
              <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.01" />
            </linearGradient>
          </defs>

          {[0, 0.25, 0.5, 0.75, 1.0].map((v) => {
            const y = yFor(v);
            return (
              <g key={v}>
                <line
                  x1={padL}
                  y1={y}
                  x2={width - padR}
                  y2={y}
                  stroke="rgba(148,163,184,0.14)"
                  strokeWidth={1}
                />
                <text
                  x={padL - 8}
                  y={y + 4}
                  textAnchor="end"
                  fontSize={10.5}
                  fontFamily="var(--font-mono)"
                  fill="var(--text-muted)"
                >
                  {v.toFixed(2)}
                </text>
              </g>
            );
          })}

          <line
            x1={selX}
            y1={padT}
            x2={selX}
            y2={H - padB}
            stroke="var(--accent)"
            strokeWidth={1}
            strokeDasharray="2 3"
            opacity={0.48}
          />

          <line
            x1={padL}
            y1={blockY}
            x2={width - padR}
            y2={blockY}
            stroke="var(--rose)"
            strokeWidth={1.2}
            strokeDasharray="5 4"
            opacity={0.78}
          />
          <text
            x={width - padR - 4}
            y={blockY - 5}
            textAnchor="end"
            fontSize={10}
            fontWeight={700}
            fontFamily="var(--font-mono)"
            fill="var(--rose)"
            paintOrder="stroke"
            stroke="var(--bg-surface)"
            strokeWidth={4}
            strokeLinejoin="round"
          >
            BLOCK 0.72
          </text>

          <line
            x1={padL}
            y1={coerceY}
            x2={width - padR}
            y2={coerceY}
            stroke="var(--violet)"
            strokeWidth={1}
            strokeDasharray="4 4"
            opacity={0.65}
          />
          <text
            x={padL + 6}
            y={coerceY - 5}
            textAnchor="start"
            fontSize={10}
            fontWeight={700}
            fontFamily="var(--font-mono)"
            fill="var(--violet)"
            paintOrder="stroke"
            stroke="var(--bg-surface)"
            strokeWidth={4}
            strokeLinejoin="round"
          >
            COERCION 0.58
          </text>

          <line
            x1={padL}
            y1={stepY}
            x2={width - padR}
            y2={stepY}
            stroke="var(--text-muted)"
            strokeWidth={1}
            strokeDasharray="3 4"
            opacity={0.6}
          />
          <text
            x={width - padR - 4}
            y={stepY - 5}
            textAnchor="end"
            fontSize={10}
            fontWeight={700}
            fontFamily="var(--font-mono)"
            fill="var(--text-muted)"
            paintOrder="stroke"
            stroke="var(--bg-surface)"
            strokeWidth={4}
            strokeLinejoin="round"
          >
            STEP_UP 0.45
          </text>

          {areaPts && <polygon fill={`url(#${gradId})`} points={areaPts} />}
          <polyline
            fill="none"
            stroke="var(--amber)"
            strokeWidth={2}
            strokeDasharray="5 4"
            opacity={0.88}
            points={basePts}
          />
          <polyline fill="none" stroke="var(--accent)" strokeWidth={2.6} points={mekoPts} />

          {mekoDecisions.map((d, i) => {
            const x = xFor(i);
            const isSel = i === activeFocusIdx;
            const bDec = baseDecisions[i];
            const mCol =
              d.action === "BLOCK"
                ? "var(--rose)"
                : d.action === "INTERVENE_COERCION"
                  ? "var(--violet)"
                  : d.action === "STEP_UP"
                    ? "var(--amber)"
                    : "var(--accent)";
            return (
              <g key={d.event_id}>
                <text
                  x={x}
                  y={H - 8}
                  textAnchor="middle"
                  fontSize={10.5}
                  fontWeight={isSel ? 700 : 500}
                  fontFamily="var(--font-mono)"
                  fill={isSel ? "var(--accent-bright)" : "var(--text-muted)"}
                >
                  S{d.campaign_step}
                </text>
                {i < stepCursor && bDec && (
                  <>
                    <circle
                      cx={x}
                      cy={yFor(bDec.risk_score)}
                      r={isSel ? 4.5 : 3.2}
                      fill="var(--amber)"
                      opacity={0.88}
                      style={{ cursor: "pointer" }}
                      onMouseEnter={() => setHoverIdx(i)}
                      onClick={() => onSelectStep(i)}
                    />
                    <circle
                      cx={x}
                      cy={yFor(d.risk_score)}
                      r={isSel ? 6 : 4.2}
                      fill={mCol}
                      stroke="var(--bg-surface)"
                      strokeWidth={1.8}
                      style={{ cursor: "pointer" }}
                      onMouseEnter={() => setHoverIdx(i)}
                      onClick={() => onSelectStep(i)}
                    />
                  </>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </>
  );
}
