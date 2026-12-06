import { useEffect, useId, useRef, useState } from "react";
import type { DecisionRecord } from "../../types/domain";
import { getChannelMeta } from "../../utils/parseDecision";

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

  const H = 152;
  const padL = 44;
  const padR = 104;
  const padT = 12;
  const padB = 24;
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
  const hoverMeko =
    hoverIdx !== null && hoverIdx < mekoDecisions.length ? mekoDecisions[hoverIdx] : null;
  const hoverBase =
    hoverIdx !== null && hoverIdx < baseDecisions.length ? baseDecisions[hoverIdx] : null;
  const hoverLeftPct =
    hoverIdx !== null ? (xFor(hoverIdx) / Math.max(1, width)) * 100 : 50;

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
            strokeWidth={1.15}
            strokeDasharray="5 4"
            opacity={0.72}
          />
          <rect
            x={width - padR + 6}
            y={blockY - 7}
            width={94}
            height={14}
            rx={4}
            fill="var(--bg-surface)"
            stroke="color-mix(in oklab, var(--rose) 35%, transparent)"
            strokeWidth={0.8}
          />
          <text
            x={width - padR + 11}
            y={blockY + 3.5}
            textAnchor="start"
            fontSize={9.5}
            fontWeight={700}
            fontFamily="var(--font-mono)"
            fill="var(--rose)"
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
            opacity={0.62}
          />
          <rect
            x={width - padR + 6}
            y={coerceY - 7}
            width={94}
            height={14}
            rx={4}
            fill="var(--bg-surface)"
            stroke="color-mix(in oklab, var(--violet) 35%, transparent)"
            strokeWidth={0.8}
          />
          <text
            x={width - padR + 11}
            y={coerceY + 3.5}
            textAnchor="start"
            fontSize={9.5}
            fontWeight={700}
            fontFamily="var(--font-mono)"
            fill="var(--violet)"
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
            opacity={0.55}
          />
          <rect
            x={width - padR + 6}
            y={stepY - 7}
            width={94}
            height={14}
            rx={4}
            fill="var(--bg-surface)"
            stroke="var(--border)"
            strokeWidth={0.8}
          />
          <text
            x={width - padR + 11}
            y={stepY + 3.5}
            textAnchor="start"
            fontSize={9.5}
            fontWeight={700}
            fontFamily="var(--font-mono)"
            fill="var(--text-muted)"
          >
            STEP_UP 0.45
          </text>

          {areaPts && <polygon fill={`url(#${gradId})`} points={areaPts} />}
          <polyline
            className="chart-line"
            fill="none"
            stroke="var(--amber)"
            strokeWidth={2}
            strokeDasharray="5 4"
            strokeLinecap="round"
            strokeLinejoin="round"
            opacity={0.88}
            points={basePts}
          />
          <polyline
            className="chart-line"
            fill="none"
            stroke="var(--accent)"
            strokeWidth={2.6}
            strokeLinecap="round"
            strokeLinejoin="round"
            points={mekoPts}
          />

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
            const chMeta = getChannelMeta(d.agent_id);
            return (
              <g key={d.event_id}>
                <text
                  x={x}
                  y={H - 6}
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
                      className="chart-node"
                      cx={x}
                      cy={yFor(bDec.risk_score)}
                      r={isSel ? 4.5 : 3.2}
                      fill="var(--amber)"
                      opacity={0.88}
                      style={{ cursor: "pointer" }}
                      onMouseEnter={() => setHoverIdx(i)}
                      onClick={() => onSelectStep(i)}
                    />
                    {isSel && (
                      <circle
                        className="chart-halo"
                        cx={x}
                        cy={yFor(d.risk_score)}
                        r={9.5}
                        fill="none"
                        stroke={mCol}
                        strokeWidth={1.5}
                        opacity={0.42}
                      />
                    )}
                    <circle
                      className="chart-node"
                      tabIndex={0}
                      role="button"
                      aria-label={`Step ${d.campaign_step} ${chMeta.shortLabel}: Baseline ${bDec.risk_score.toFixed(2)} ${bDec.action}, Meko ${d.risk_score.toFixed(2)} ${d.action}`}
                      cx={x}
                      cy={yFor(d.risk_score)}
                      r={isSel ? 5.8 : 4.2}
                      fill={mCol}
                      stroke="var(--bg-surface)"
                      strokeWidth={1.8}
                      style={{ cursor: "pointer" }}
                      onMouseEnter={() => setHoverIdx(i)}
                      onFocus={() => setHoverIdx(i)}
                      onBlur={() => setHoverIdx(null)}
                      onClick={() => onSelectStep(i)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          onSelectStep(i);
                        }
                      }}
                    />
                  </>
                )}
              </g>
            );
          })}
        </svg>

        {hoverMeko && hoverBase && (
          <div
            className="viz-tooltip"
            role="status"
            style={{
              insetInlineStart: `${Math.max(12, Math.min(68, hoverLeftPct))}%`,
              insetBlockStart: "0.45rem",
            }}
          >
            <div className="viz-tooltip-head">
              <span>
                Step {hoverMeko.campaign_step} · {getChannelMeta(hoverMeko.agent_id).shortLabel}
              </span>
              <span className="mono">
                Δ {(hoverMeko.risk_score - hoverBase.risk_score >= 0 ? "+" : "")}
                {(hoverMeko.risk_score - hoverBase.risk_score).toFixed(2)}
              </span>
            </div>
            <div className="viz-tooltip-row">
              <span>Meko Collective</span>
              <strong className="mono">
                {hoverMeko.risk_score.toFixed(2)} {hoverMeko.action}
              </strong>
            </div>
            <div className="viz-tooltip-row">
              <span>Siloed Baseline</span>
              <span className="mono">
                {hoverBase.risk_score.toFixed(2)} {hoverBase.action}
              </span>
            </div>
            {hoverMeko.conformal_p_value !== undefined && (
              <div className="viz-tooltip-sub">Conformal p={hoverMeko.conformal_p_value}</div>
            )}
          </div>
        )}
      </div>
    </>
  );
}
