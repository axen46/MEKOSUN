import { useMemo, useState } from "react";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  CloudDownload,
  Copy,
  Download,
  FileText,
  Link2,
  Maximize2,
  Minimize2,
  PhoneOff,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Sparkles,
  XCircle,
} from "lucide-react";
import type {
  AdjudicationRecord,
  AnalystDisposition,
  DecisionRecord,
  SarBundle,
  TraceSpan,
} from "../../types/domain";
import {
  buildFincenNarrative,
  deriveCounterfactuals,
  deriveScoreBreakdown,
  evaluateCounterfactualVerdict,
  formatFincenMarkdown,
  parseDecision,
  parseTraceSpan,
} from "../../utils/parseDecision";
import { CopyChip } from "../../components/ui/CopyChip";
import { InfoTip, type GlossaryTerm } from "../../components/ui/InfoTip";
import { VerdictBadge, riskBarColor } from "../../components/ui/VerdictBadge";

export type CopilotPaneTab = "explain" | "spans" | "sar";
export type CopilotViewMode = "forensic" | "executive";
type SpanFilter = "all" | "escalations" | "memory";

interface CaseCopilotPaneProps {
  scenarioCid: string;
  baseDecision: DecisionRecord | undefined;
  mekoDecision: DecisionRecord | undefined;
  stepIndex: number;
  totalSteps: number;
  allDecisions: DecisionRecord[];
  traceSpans: TraceSpan[];
  sarBundle: SarBundle | null;
  displayedSarJson: string;
  artifactStatus: string;
  paneTab: CopilotPaneTab;
  onChangePaneTab: (tab: CopilotPaneTab) => void;
  viewMode?: CopilotViewMode;
  onChangeViewMode?: (mode: CopilotViewMode) => void;
  isExpanded: boolean;
  isReplayingLive: boolean;
  isAdjudicating: boolean;
  adjudications: Record<string, AdjudicationRecord>;
  onAdjudicate: (decision: DecisionRecord, next: AnalystDisposition) => void;
  onSealAndNext?: () => void;
  hasNextUnreviewed?: boolean;
  onCopyPermalink?: () => void;
  onToggleExpand: () => void;
  onSelectStepIdx: (idx: number) => void;
  onReplayLive: () => void;
  onVerifyLiveArtifact: () => void;
  onCopySar: () => void;
  onDownloadSar: () => void;
  onOpenSarModal: () => void;
}

export function CaseCopilotPane({
  scenarioCid,
  baseDecision,
  mekoDecision,
  stepIndex,
  totalSteps,
  allDecisions,
  traceSpans,
  sarBundle,
  displayedSarJson,
  artifactStatus,
  paneTab,
  onChangePaneTab,
  viewMode = "forensic",
  onChangeViewMode,
  isExpanded,
  isReplayingLive,
  isAdjudicating,
  adjudications,
  onAdjudicate,
  onSealAndNext,
  hasNextUnreviewed = false,
  onCopyPermalink,
  onToggleExpand,
  onSelectStepIdx,
  onReplayLive,
  onVerifyLiveArtifact,
  onCopySar,
  onDownloadSar,
  onOpenSarModal,
}: CaseCopilotPaneProps) {
  const [spanFilter, setSpanFilter] = useState<SpanFilter>("all");
  const [customerChoice, setCustomerChoice] = useState<"pending" | "aborted" | "held">(
    "pending"
  );
  const [cfEnabled, setCfEnabled] = useState<Record<string, boolean>>({});

  const parsedSpans = useMemo(
    () => traceSpans.map((span, idx) => parseTraceSpan(span, idx)),
    [traceSpans]
  );

  const visibleSpans = useMemo(() => {
    if (spanFilter === "escalations") {
      return parsedSpans.filter((s) => s.action !== "ALLOW");
    }
    if (spanFilter === "memory") {
      return parsedSpans.filter(
        (s) =>
          s.recalledLive > 0 ||
          s.recalledPatterns > 0 ||
          s.vectorMatches > 0 ||
          s.travelExemption ||
          s.poisoning
      );
    }
    return parsedSpans;
  }, [parsedSpans, spanFilter]);

  if (!mekoDecision) {
    return (
      <section className="panel copilot-sticky" aria-label="Agent Copilot Inspector">
        <div className="sim-placeholder">Select an event step to inspect evidence.</div>
      </section>
    );
  }

  const parsed = parseDecision(mekoDecision);
  const dispositionKey = `${mekoDecision.account_id}-${mekoDecision.event_id}`;
  const persistedAdj = adjudications[dispositionKey];
  const disposition: AnalystDisposition = persistedAdj?.disposition ?? "open";

  const pVal =
    persistedAdj?.conformal_p_value ?? mekoDecision.conformal_p_value ?? 0.05;
  const certaintyPct = Math.round(Math.max(0, Math.min(1, 1 - pVal)) * 100);
  const ringCircumference = 2 * Math.PI * 21;
  const ringDashOffset = ringCircumference * (1 - certaintyPct / 100);

  const baseScore = baseDecision?.risk_score ?? 0;
  const delta = mekoDecision.risk_score - baseScore;
  const deltaLabel =
    baseDecision && baseDecision.action === "BLOCK" && mekoDecision.action === "ALLOW"
      ? "False Positive Prevented"
      : mekoDecision.action === "INTERVENE_COERCION"
        ? "Coercion Speed-Bump"
        : delta > 0.04
          ? `+${delta.toFixed(2)} Collective Lift`
          : delta < -0.04
            ? `${delta.toFixed(2)} Friction Reduced`
            : "Consensus Verdict";

  const guardrailLabel = parsed.telemetry.poisoning
    ? "TMA-NM Firewall"
    : parsed.telemetry.travelExemption
      ? "AAL2 Bitemporal Guard"
      : parsed.telemetry.consortium
        ? "Bank A↔B Consortium"
        : mekoDecision.action === "INTERVENE_COERCION"
          ? "Cognitive Speed-Bump"
          : mekoDecision.action === "BLOCK"
            ? "Hard Payout Freeze"
            : "Standard Calibration";

  const guardrailTerm: GlossaryTerm = parsed.telemetry.poisoning
    ? "TMA-NM"
    : parsed.telemetry.travelExemption
      ? "AAL2"
      : parsed.telemetry.consortium
        ? "HMAC Zero-PII"
        : mekoDecision.mandate_violation
          ? "KYA"
          : "Conformal";

  const scoreBreakdown = deriveScoreBreakdown(baseDecision, mekoDecision, parsed);

  const cfFactors = deriveCounterfactuals(mekoDecision, parsed);
  const activeCfDeltas = cfFactors
    .filter((f) => cfEnabled[`${dispositionKey}:${f.id}`])
    .map((f) => f.delta);
  const hasActiveCf = activeCfDeltas.length > 0;
  const coercionRemoved = Boolean(cfEnabled[`${dispositionKey}:cf-coercion`]);
  const cfResult = evaluateCounterfactualVerdict(
    mekoDecision.risk_score,
    activeCfDeltas,
    Boolean(mekoDecision.coercion_detected) && !coercionRemoved
  );

  const fincenItems = buildFincenNarrative(
    scenarioCid,
    allDecisions,
    mekoDecision,
    sarBundle
  );

  const handleDownloadFincen = () => {
    const md = formatFincenMarkdown(scenarioCid, fincenItems);
    const blob = new Blob([md], { type: "text/markdown" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `fincen_sar_${scenarioCid}_${mekoDecision.account_id}.md`;
    a.click();
  };

  const stepByEventId = new Map<number, number>();
  allDecisions.forEach((d, i) => stepByEventId.set(d.event_id, i));

  return (
    <aside className="panel copilot-sticky" aria-label="Agent Copilot & Forensic Dossier">
      <div className="panel-head copilot-header-bar">
        <div className="panel-title">
          <h3>
            Forensic Case Copilot · Step {mekoDecision.campaign_step}
          </h3>
          <div className="copilot-id-row">
            <CopyChip value={mekoDecision.account_id} title="Copy account ID" />
            <CopyChip
              value={String(mekoDecision.event_id)}
              label={`#${mekoDecision.event_id}`}
              title="Copy event ID"
            />
            {mekoDecision.conversation_id && (
              <CopyChip
                value={mekoDecision.conversation_id}
                label={`${mekoDecision.conversation_id.slice(0, 12)}…`}
                title="Copy conversation trace ID"
              />
            )}
            <span className="copilot-channel-text">{parsed.channel.label}</span>
          </div>
        </div>

        <div className="copilot-header-actions">
          {onCopyPermalink && (
            <button
              type="button"
              className="btn sm"
              aria-label="Copy deep link to this step"
              title="Copy shareable link (L)"
              onClick={onCopyPermalink}
            >
              <Link2 size={13} aria-hidden="true" />
            </button>
          )}
          <div className="copilot-stepper" role="group" aria-label="Copilot event step navigation">
            <button
              type="button"
              className="btn sm"
              aria-label="Previous event step"
              aria-disabled={stepIndex <= 0 ? "true" : undefined}
              onClick={() => {
                if (stepIndex > 0) onSelectStepIdx(stepIndex - 1);
              }}
            >
              <ChevronLeft size={13} aria-hidden="true" />
            </button>
            <span className="step-counter" style={{ paddingInline: 4 }}>
              {stepIndex + 1}/{Math.max(1, totalSteps)}
            </span>
            <button
              type="button"
              className="btn sm"
              aria-label="Next event step"
              aria-disabled={stepIndex >= totalSteps - 1 ? "true" : undefined}
              onClick={() => {
                if (stepIndex < totalSteps - 1) onSelectStepIdx(stepIndex + 1);
              }}
            >
              <ChevronRight size={13} aria-hidden="true" />
            </button>
          </div>

          <button
            type="button"
            className="btn sm copilot-expand-btn"
            aria-label={isExpanded ? "Split copilot view" : "Widen forensics panel"}
            aria-pressed={isExpanded}
            title={isExpanded ? "Restore split view" : "Widen forensics panel"}
            onClick={onToggleExpand}
          >
            {isExpanded ? (
              <Minimize2 size={13} aria-hidden="true" />
            ) : (
              <Maximize2 size={13} aria-hidden="true" />
            )}
            <span>{isExpanded ? "Split" : "Widen"}</span>
          </button>

          <VerdictBadge action={mekoDecision.action} score={mekoDecision.risk_score} />
        </div>
      </div>

      {onChangeViewMode && (
        <div className="copilot-mode-bar">
          <span className="k">Inspector Density</span>
          <div
            className="view-mode-switch"
            role="group"
            aria-label="Inspector view density"
          >
            <button
              type="button"
              className="view-mode-btn"
              aria-pressed={viewMode === "forensic"}
              onClick={() => onChangeViewMode("forensic")}
            >
              Forensic
            </button>
            <button
              type="button"
              className="view-mode-btn"
              aria-pressed={viewMode === "executive"}
              onClick={() => onChangeViewMode("executive")}
            >
              Executive
            </button>
          </div>
        </div>
      )}

      {viewMode === "forensic" && (
        <div className="copilot-tabs" role="tablist" aria-label="Case Inspector Mode">
          <button
            type="button"
            role="tab"
            className="copilot-tab"
            aria-selected={paneTab === "explain"}
            onClick={() => onChangePaneTab("explain")}
          >
            Explainability
          </button>
          <button
            type="button"
            role="tab"
            className="copilot-tab"
            aria-selected={paneTab === "spans"}
            onClick={() => onChangePaneTab("spans")}
          >
            Trace Spans ({traceSpans.length})
          </button>
          <button
            type="button"
            role="tab"
            className="copilot-tab"
            aria-selected={paneTab === "sar"}
            onClick={() => onChangePaneTab("sar")}
          >
            Cloud SAR
          </button>
        </div>
      )}

      {viewMode === "executive" && (
        <div className="copilot-body">
          <div className="exec-summary-card">
            <div className="exec-summary-head">
              <span className="k">Executive Verdict Summary</span>
              <span className="chip blue">{deltaLabel}</span>
            </div>
            <p className="exec-summary-headline">{parsed.headline}</p>
            <p className="exec-summary-takeaway">{scoreBreakdown.mekoRemembered}</p>

            <div className="memory-diff-mini">
              <div className="memory-diff-pane baseline">
                <span className="k">Baseline Saw</span>
                <p>{scoreBreakdown.baselineSaw}</p>
              </div>
              <div className="memory-diff-pane meko">
                <span className="k">Meko Remembered</span>
                <p>{scoreBreakdown.mekoRemembered}</p>
              </div>
            </div>
          </div>

          <div className="kv-box">
            <div className="k" style={{ marginBlockEnd: "0.35rem" }}>
              Top Decision Drivers
            </div>
            <ul className="factor-list">
              {parsed.factors.slice(0, 2).map((factor, idx) => (
                <li key={idx}>{factor}</li>
              ))}
            </ul>
          </div>

          {mekoDecision.cited_kb_policies && mekoDecision.cited_kb_policies.length > 0 && (
            <div className="kv-box">
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 6,
                  marginBlockEnd: "0.4rem",
                }}
              >
                <span className="k">Grounded Policy Citations (Meko KB)</span>
                <span className="chip blue">
                  {mekoDecision.cited_kb_policies.length} rules cited
                </span>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.42rem" }}>
                {mekoDecision.cited_kb_policies.slice(0, 2).map((cite) => (
                  <div
                    key={`${cite.policy_id}-${cite.section}`}
                    className="kb-citation-card"
                  >
                    <div className="kb-citation-head">
                      <span className="chip violet">{cite.policy_id}</span>
                      <span style={{ fontWeight: 600, fontSize: "0.75rem" }}>
                        {cite.section}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {mekoDecision.speedbump_prompt && (
            <div className="phone-preview" id="speedBumpBanner">
              <div className="phone-preview-head">
                <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                  <ShieldAlert size={14} aria-hidden="true" />
                  Customer Cognitive Speed-Bump Issued
                </span>
                <span className="chip violet">180s Cooling-Off</span>
              </div>
              <div className="phone-preview-body" id="speedBumpText">
                {mekoDecision.speedbump_prompt}
              </div>
            </div>
          )}

          <div className="disposition-card copilot-footer-box">
            <div className="disposition-head">
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <ShieldCheck size={14} aria-hidden="true" style={{ color: "var(--accent-bright)" }} />
                <span className="k">Analyst Case Disposition</span>
              </div>
              <span
                className={`chip ${
                  disposition === "sealed"
                    ? "green"
                    : disposition === "cleared"
                      ? "blue"
                      : "amber"
                }`}
              >
                {disposition === "sealed"
                  ? "SEALED · SAR READY"
                  : disposition === "cleared"
                    ? "ANALYST CLEARED"
                    : "TRIAGE OPEN"}
              </span>
            </div>

            <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginBlockStart: "0.55rem" }}>
              <button
                type="button"
                className="btn sm promote"
                aria-disabled={isAdjudicating ? "true" : undefined}
                onClick={() => {
                  if (!isAdjudicating) onAdjudicate(mekoDecision, "sealed");
                }}
              >
                <CheckCircle2 size={13} aria-hidden="true" />
                Seal &amp; Approve Verdict
              </button>
              {onSealAndNext && (
                <button
                  type="button"
                  className="btn sm"
                  aria-disabled={isAdjudicating ? "true" : undefined}
                  onClick={() => {
                    if (!isAdjudicating) onSealAndNext();
                  }}
                >
                  <ArrowRight size={12} aria-hidden="true" />
                  {hasNextUnreviewed ? "Seal & Next Case" : "Seal & Advance"}
                </button>
              )}
              <button
                type="button"
                className="btn sm"
                aria-disabled={isAdjudicating ? "true" : undefined}
                onClick={() => {
                  if (!isAdjudicating) onAdjudicate(mekoDecision, "cleared");
                }}
              >
                <XCircle size={13} aria-hidden="true" />
                Override Benign
              </button>
            </div>

            {onChangeViewMode && (
              <div className="disposition-meta-row">
                <button
                  type="button"
                  className="btn sm"
                  onClick={() => onChangeViewMode("forensic")}
                >
                  Switch to Forensic Mode for Trace Spans &amp; What-Ifs
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {viewMode === "forensic" && paneTab === "explain" && (
        <div className="copilot-body">
          <div className="copilot-hero-card">
            <div className="copilot-hero-bars">
              <div className="copilot-hero-top">
                <span className="k">A/B Decision Lift</span>
                <span className="chip blue">{deltaLabel}</span>
              </div>

              <div className="lift-row">
                <div className="lift-row-labels">
                  <span>Siloed Baseline</span>
                  <span className="mono">
                    {baseDecision
                      ? `${baseDecision.action} (${baseDecision.risk_score.toFixed(2)})`
                      : "—"}
                  </span>
                </div>
                <div className="risk-bar-track">
                  <div
                    className="risk-bar-fill"
                    style={{
                      inlineSize: `${Math.min(100, Math.round(baseScore * 100))}%`,
                      background: baseDecision
                        ? riskBarColor(baseDecision.action)
                        : "var(--text-muted)",
                    }}
                  />
                </div>
              </div>

              <div className="lift-row">
                <div className="lift-row-labels">
                  <span>Meko Collective</span>
                  <span className="mono">
                    {mekoDecision.action} ({mekoDecision.risk_score.toFixed(2)})
                  </span>
                </div>
                <div className="risk-bar-track">
                  <div
                    className="risk-bar-fill"
                    style={{
                      inlineSize: `${Math.min(100, Math.round(mekoDecision.risk_score * 100))}%`,
                      background: riskBarColor(mekoDecision.action),
                    }}
                  />
                </div>
              </div>

              <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap", alignItems: "center" }}>
                <span className="k" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                  Devil&apos;s Advocate
                  <InfoTip term="DevilsAdvocate" align="left" />
                </span>
                <span className="chip violet">
                  {mekoDecision.devils_advocate_verdict || "CONFIRMED"}
                </span>
              </div>
            </div>

            <div
              className="conformal-ring-wrap"
              aria-label={`Conformal certainty ${certaintyPct} percent, p equals ${pVal}`}
            >
              <svg viewBox="0 0 54 54" className="conformal-ring-svg" aria-hidden="true">
                <circle cx="27" cy="27" r="21" className="conformal-ring-track" />
                <circle
                  cx="27"
                  cy="27"
                  r="21"
                  className="conformal-ring-progress"
                  strokeDasharray={ringCircumference}
                  strokeDashoffset={ringDashOffset}
                  transform="rotate(-90 27 27)"
                />
                <text x="27" y="30.5" textAnchor="middle" className="conformal-ring-text">
                  {certaintyPct}%
                </text>
              </svg>
              <span className="k" style={{ display: "inline-flex", alignItems: "center", gap: 3 }}>
                Conformal
                <InfoTip term="Conformal" align="right" />
              </span>
              <span className="mono" style={{ fontSize: "0.6875rem", color: "var(--text-secondary)" }}>
                p={pVal}
              </span>
            </div>
          </div>

          <div className="attr-bar-card" aria-label="Visual score attribution breakdown">
            <div className="attr-bar-head">
              <span className="k">Score Attribution &amp; Memory Diff</span>
              <span className="mono" style={{ fontSize: "0.71875rem", fontWeight: 700 }}>
                {mekoDecision.risk_score.toFixed(2)} {mekoDecision.action}
              </span>
            </div>

            <div className="attr-bar-track" aria-hidden="true">
              <span className="attr-threshold-marker" style={{ insetInlineStart: "45%" }} title="STEP_UP 0.45" />
              <span className="attr-threshold-marker" style={{ insetInlineStart: "58%" }} title="COERCION 0.58" />
              <span className="attr-threshold-marker" style={{ insetInlineStart: "72%" }} title="BLOCK 0.72" />
              {scoreBreakdown.segments
                .filter((seg) => seg.delta > 0)
                .map((seg) => (
                  <div
                    key={seg.id}
                    className={`attr-bar-seg seg-${seg.kind}`}
                    style={{
                      inlineSize: `${Math.max(4, Math.round(seg.delta * 100))}%`,
                    }}
                    title={`${seg.label}: +${seg.delta.toFixed(2)}`}
                  />
                ))}
            </div>

            <div className="attr-legend">
              {scoreBreakdown.segments.map((seg) => (
                <span key={seg.id} className={`attr-pill kind-${seg.kind}`}>
                  <span>{seg.label}</span>
                  <span className="mono">
                    {seg.kind === "base"
                      ? seg.delta.toFixed(2)
                      : seg.delta >= 0
                        ? `+${seg.delta.toFixed(2)}`
                        : seg.delta.toFixed(2)}
                  </span>
                </span>
              ))}
            </div>

            <div className="memory-diff-mini">
              <div className="memory-diff-pane baseline">
                <span className="k">Baseline Saw</span>
                <p>{scoreBreakdown.baselineSaw}</p>
              </div>
              <div className="memory-diff-pane meko">
                <span className="k">Meko Remembered</span>
                <p>{scoreBreakdown.mekoRemembered}</p>
              </div>
            </div>
          </div>

          <div className="sensor-grid">
            <div className={`sensor-tile${parsed.telemetry.recalledLive > 0 ? " lit" : ""}`}>
              <div className="k">Live Recall</div>
              <div className="v">{parsed.telemetry.recalledLive} hits</div>
            </div>
            <div className={`sensor-tile${parsed.telemetry.recalledPatterns > 0 ? " lit" : ""}`}>
              <div className="k">Promoted TTPs</div>
              <div className="v">{parsed.telemetry.recalledPatterns} rules</div>
            </div>
            <div className={`sensor-tile${parsed.telemetry.vectorMatches > 0 ? " lit" : ""}`}>
              <div className="k">Vector Sim</div>
              <div className="v">{parsed.telemetry.vectorMatches} vec</div>
            </div>
            <div
              className={`sensor-tile${
                parsed.telemetry.poisoning ||
                parsed.telemetry.travelExemption ||
                parsed.telemetry.consortium ||
                mekoDecision.action !== "ALLOW"
                  ? " lit"
                  : ""
              }`}
            >
              <div className="k" style={{ display: "inline-flex", alignItems: "center", gap: 3 }}>
                Active Guardrail
                <InfoTip term={guardrailTerm} align="right" />
              </div>
              <div className="v">{guardrailLabel}</div>
            </div>
          </div>

          <div className="kv-box">
            <div className="k" style={{ marginBlockEnd: "0.35rem" }}>
              Why Meko Made This Decision
            </div>
            <ul className="factor-list">
              {parsed.factors.map((factor, idx) => (
                <li key={idx}>{factor}</li>
              ))}
            </ul>
          </div>

          {mekoDecision.cited_kb_policies && mekoDecision.cited_kb_policies.length > 0 && (
            <div className="kv-box">
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 6,
                  marginBlockEnd: "0.4rem",
                }}
              >
                <span className="k">Grounded Policy Citations (Meko KB)</span>
                <span className="chip blue">
                  {mekoDecision.cited_kb_policies.length} rules cited
                </span>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "0.42rem" }}>
                {mekoDecision.cited_kb_policies.map((cite) => (
                  <div
                    key={`${cite.policy_id}-${cite.section}`}
                    className="kb-citation-card"
                  >
                    <div className="kb-citation-head">
                      <div style={{ display: "flex", alignItems: "center", gap: 6, minInlineSize: 0 }}>
                        <span className="chip violet" style={{ flexShrink: 0 }}>
                          {cite.policy_id}
                        </span>
                        <span
                          style={{
                            fontWeight: 600,
                            fontSize: "0.75rem",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                            whiteSpace: "nowrap",
                          }}
                          title={cite.section}
                        >
                          {cite.section}
                        </span>
                      </div>
                      <span className="chip" style={{ flexShrink: 0 }}>
                        {cite.source === "meko_cloud_kb"
                          ? `Meko Cloud KB${
                              cite.rerank_score != null ? ` (${cite.rerank_score.toFixed(2)})` : ""
                            }`
                          : "Playbook Seed"}
                      </span>
                    </div>
                    <div className="kb-citation-excerpt" title={cite.excerpt}>
                      {cite.excerpt}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <details className="counterfactual-card">
            <summary>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <Sliders size={13} aria-hidden="true" />
                What-If Counterfactual Analysis ({cfFactors.length} levers)
              </span>
              {hasActiveCf ? (
                <VerdictBadge action={cfResult.action} score={cfResult.score} />
              ) : (
                <span className="chip">Test tipping points</span>
              )}
            </summary>

            <div style={{ marginBlockStart: "0.55rem", display: "flex", flexDirection: "column", gap: "0.45rem" }}>
              {cfFactors.map((factor) => {
                const k = `${dispositionKey}:${factor.id}`;
                const checked = Boolean(cfEnabled[k]);
                return (
                  <label key={factor.id} className="cf-option">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(e) =>
                        setCfEnabled((prev) => ({ ...prev, [k]: e.target.checked }))
                      }
                    />
                    <div style={{ flex: 1, minInlineSize: 0 }}>
                      <div style={{ display: "flex", justifyContent: "space-between", gap: 6 }}>
                        <span style={{ fontWeight: 600, fontSize: "0.75rem" }}>
                          {factor.label}
                        </span>
                        <span
                          className="mono"
                          style={{
                            fontSize: "0.6875rem",
                            color: factor.delta < 0 ? "var(--emerald)" : "var(--rose)",
                          }}
                        >
                          {factor.delta > 0 ? `+${factor.delta.toFixed(2)}` : factor.delta.toFixed(2)}
                        </span>
                      </div>
                      <div style={{ fontSize: "0.6875rem", color: "var(--text-muted)" }}>
                        {factor.rationale}
                      </div>
                    </div>
                  </label>
                );
              })}

              <div className="cf-outcome-bar">
                <span style={{ fontSize: "0.71875rem", fontWeight: 600 }}>
                  Simulated Counterfactual:
                </span>
                <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                  <VerdictBadge action={cfResult.action} score={cfResult.score} />
                  {cfResult.action !== mekoDecision.action && (
                    <span className="chip violet">Verdict Flipped</span>
                  )}
                  {hasActiveCf && (
                    <button
                      type="button"
                      className="btn sm"
                      onClick={() => setCfEnabled({})}
                    >
                      <RotateCcw size={11} aria-hidden="true" />
                      Reset
                    </button>
                  )}
                </div>
              </div>
            </div>
          </details>

          {mekoDecision.speedbump_prompt && (
            <div className="phone-preview" id="speedBumpBanner">
              <div className="phone-preview-head">
                <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                  <ShieldAlert size={14} aria-hidden="true" />
                  Customer Cognitive Speed-Bump Issued
                </span>
                <span className="chip violet">180s Cooling-Off</span>
              </div>
              <div className="phone-preview-body" id="speedBumpText">
                {mekoDecision.speedbump_prompt}
              </div>
              <div className="phone-preview-actions">
                <button
                  type="button"
                  className="btn sm promote"
                  onClick={() => setCustomerChoice("aborted")}
                >
                  <PhoneOff size={12} aria-hidden="true" />
                  Customer Confirmed Scam Call (Abort Wire)
                </button>
                <button
                  type="button"
                  className="btn sm"
                  onClick={() => setCustomerChoice("held")}
                >
                  Keep 180s Hold
                </button>
              </div>
              {customerChoice !== "pending" && (
                <div className="chip violet">
                  {customerChoice === "aborted"
                    ? "Simulated Outcome: VICTIM_ABORTED_SCAM · Mule HMAC synced to Bank B"
                    : "Simulated Outcome: 180s mandatory cooling-off timer active"}
                </div>
              )}
            </div>
          )}

          <div className="disposition-card copilot-footer-box">
            <div className="disposition-head">
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <ShieldCheck size={14} aria-hidden="true" style={{ color: "var(--accent-bright)" }} />
                <span className="k">Analyst Case Disposition</span>
              </div>
              <span
                className={`chip ${
                  disposition === "sealed"
                    ? "green"
                    : disposition === "cleared"
                      ? "blue"
                      : "amber"
                }`}
              >
                {disposition === "sealed"
                  ? "SEALED · SAR READY"
                  : disposition === "cleared"
                    ? "ANALYST CLEARED"
                    : "TRIAGE OPEN"}
              </span>
            </div>

            <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginBlockStart: "0.55rem" }}>
              <button
                type="button"
                className="btn sm promote"
                aria-disabled={isAdjudicating ? "true" : undefined}
                onClick={() => {
                  if (!isAdjudicating) onAdjudicate(mekoDecision, "sealed");
                }}
              >
                <CheckCircle2 size={13} aria-hidden="true" />
                Seal &amp; Approve Verdict
              </button>
              {onSealAndNext && (
                <button
                  type="button"
                  className="btn sm"
                  aria-disabled={isAdjudicating ? "true" : undefined}
                  onClick={() => {
                    if (!isAdjudicating) onSealAndNext();
                  }}
                >
                  <ArrowRight size={12} aria-hidden="true" />
                  {hasNextUnreviewed ? "Seal & Next Case" : "Seal & Advance"}
                </button>
              )}
              <button
                type="button"
                className="btn sm live-run"
                aria-disabled={isReplayingLive ? "true" : undefined}
                onClick={() => {
                  if (!isReplayingLive) onReplayLive();
                }}
              >
                <Sparkles size={13} aria-hidden="true" />
                {isReplayingLive ? "Scanning…" : "Run Live Scan"}
              </button>
              <button
                type="button"
                className="btn sm"
                aria-disabled={isAdjudicating ? "true" : undefined}
                onClick={() => {
                  if (!isAdjudicating) onAdjudicate(mekoDecision, "cleared");
                }}
              >
                <XCircle size={13} aria-hidden="true" />
                Override Benign
              </button>
              {disposition !== "open" && (
                <button
                  type="button"
                  className="btn sm"
                  aria-disabled={isAdjudicating ? "true" : undefined}
                  onClick={() => {
                    if (!isAdjudicating) onAdjudicate(mekoDecision, "open");
                  }}
                >
                  <RotateCcw size={12} aria-hidden="true" />
                  Reopen
                </button>
              )}
            </div>

            <div className="disposition-meta-row">
              <span className="mono" style={{ fontSize: "0.6875rem", color: "var(--text-muted)" }}>
                {persistedAdj
                  ? `${
                      persistedAdj.trace_resumed
                        ? persistedAdj.meko_live
                          ? "Trace & Resume synced to Meko Cloud"
                          : "Trace & Resume synced"
                        : "Saved to ledger"
                    } · IPCW p=${persistedAdj.conformal_p_value ?? pVal}`
                  : `Trace: ${mekoDecision.conversation_id || "Fast-path"}`}
                {mekoDecision.artifact_hash && !persistedAdj
                  ? ` · SAR ${mekoDecision.artifact_hash.slice(0, 14)}…`
                  : ""}
              </span>
              <div style={{ display: "flex", gap: "0.35rem" }}>
                <button
                  type="button"
                  className="btn sm"
                  onClick={() => onChangePaneTab("spans")}
                >
                  <Activity size={12} aria-hidden="true" />
                  Spans ({traceSpans.length})
                </button>
                <button
                  type="button"
                  className="btn sm primary"
                  onClick={() => onChangePaneTab("sar")}
                >
                  Cloud SAR
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {viewMode === "forensic" && paneTab === "spans" && (
        <div className="copilot-sar-pane">
          <div className="cat-pills" role="group" aria-label="Filter trace spans">
            <button
              type="button"
              className="cat-pill"
              aria-pressed={spanFilter === "all"}
              onClick={() => setSpanFilter("all")}
            >
              All ({parsedSpans.length})
            </button>
            <button
              type="button"
              className="cat-pill"
              aria-pressed={spanFilter === "escalations"}
              onClick={() => setSpanFilter("escalations")}
            >
              Escalations ({parsedSpans.filter((s) => s.action !== "ALLOW").length})
            </button>
            <button
              type="button"
              className="cat-pill"
              aria-pressed={spanFilter === "memory"}
              onClick={() => setSpanFilter("memory")}
            >
              Memory Hits (
              {
                parsedSpans.filter(
                  (s) =>
                    s.recalledLive > 0 ||
                    s.recalledPatterns > 0 ||
                    s.vectorMatches > 0 ||
                    s.travelExemption ||
                    s.poisoning
                ).length
              }
              )
            </button>
          </div>

          <div className="span-list copilot-span-list scroller-y" id="traceSpans">
            {visibleSpans.length === 0 ? (
              <div className="span-card">
                <div className="sp-body">No matching agent spans for this filter.</div>
              </div>
            ) : (
              visibleSpans.map((span) => {
                const jumpIdx =
                  span.eventId !== null ? stepByEventId.get(span.eventId) : undefined;
                return (
                  <div key={`${span.agentId}-${span.index}`} className="span-card">
                    <div className="span-card-head">
                      <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                        <span className={`ch-dot ${span.agentRole.dotClass}`} aria-hidden="true" />
                        <span className="sp-head">
                          #{span.index + 1} · {span.agentRole.label}
                        </span>
                        {span.eventId !== null && (
                          <span className="chip blue">
                            Event #{span.eventId}
                            {span.eventType ? ` · ${span.eventType}` : ""}
                          </span>
                        )}
                      </div>
                      <VerdictBadge action={span.action} score={span.score} />
                    </div>

                    <ul className="factor-list" style={{ marginBlockStart: "0.35rem" }}>
                      {span.facts.map((fact, i) => (
                        <li key={i}>{fact}</li>
                      ))}
                    </ul>

                    <div className="span-card-foot">
                      <div className="ev-chips">
                        {span.recalledLive > 0 && (
                          <span className="chip blue">Live Mem: {span.recalledLive}</span>
                        )}
                        {span.recalledPatterns > 0 && (
                          <span className="chip violet">TTP Rules: {span.recalledPatterns}</span>
                        )}
                        {span.vectorMatches > 0 && (
                          <span className="chip blue">pgvector: {span.vectorMatches}</span>
                        )}
                        {span.travelExemption && (
                          <span className="chip green">AAL2 Travel Guard</span>
                        )}
                        {span.poisoning && <span className="chip red">Poison Guard</span>}
                      </div>

                      {jumpIdx !== undefined && jumpIdx !== stepIndex && (
                        <button
                          type="button"
                          className="btn sm"
                          style={{ fontSize: "0.6875rem", padding: "0.15rem 0.45rem" }}
                          onClick={() => onSelectStepIdx(jumpIdx)}
                        >
                          Jump → S{jumpIdx + 1}
                        </button>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}

      {paneTab === "sar" && (
        <div className="copilot-sar-pane">
          <div className="sar-seal-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <span className="k">Regulatory SAR Seal</span>
              <span
                className={`chip ${
                  disposition === "sealed" || sarBundle?.sar_artifact_hash
                    ? "green"
                    : "amber"
                }`}
              >
                {disposition === "sealed"
                  ? "Analyst Sealed · Ready"
                  : sarBundle?.sar_artifact_hash
                    ? "SHA-256 Sealed"
                    : "Draft Bundle"}
              </span>
            </div>
            <div className="sar-seal-grid">
              <div>
                <span className="k">Subject</span>
                <div className="mono">{sarBundle?.account_id || mekoDecision.account_id}</div>
              </div>
              <div>
                <span className="k">Trigger Event</span>
                <div className="mono">#{sarBundle?.trigger_event_id ?? mekoDecision.event_id}</div>
              </div>
              <div>
                <span className="k">DA Review</span>
                <div className="mono">
                  {sarBundle?.meko_verdict.devils_advocate_verdict ||
                    mekoDecision.devils_advocate_verdict ||
                    "UPHOLD"}
                </div>
              </div>
              <div>
                <span className="k">Artifact Hash</span>
                <div className="mono">
                  {sarBundle?.sar_artifact_hash
                    ? `${sarBundle.sar_artifact_hash.slice(0, 16)}…`
                    : "Pending block"}
                </div>
              </div>
            </div>
          </div>

          <details open className="fincen-card">
            <summary>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <FileText size={13} aria-hidden="true" />
                FinCEN 5W1H Narrative &amp; Citations
              </span>
              <span className="chip blue">6 Cited Fields</span>
            </summary>
            <div className="fincen-list">
              {fincenItems.map((item) => (
                <div key={item.field} className="fincen-row">
                  <span className="fincen-tag">{item.field}</span>
                  <div style={{ flex: 1, fontSize: "0.71875rem", lineHeight: 1.45 }}>
                    {item.text}{" "}
                    {item.citationLabel && item.citationStepIdx !== undefined && (
                      <button
                        type="button"
                        className="citation-pill"
                        onClick={() => onSelectStepIdx(item.citationStepIdx!)}
                      >
                        [{item.citationLabel}]
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </details>

          <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn sm primary"
              id="fetchLiveArtifactBtn"
              onClick={onVerifyLiveArtifact}
            >
              <CloudDownload size={13} aria-hidden="true" />
              Verify Cloud SAR
            </button>
            <button type="button" className="btn sm" id="copySarBtn" onClick={onCopySar}>
              <Copy size={13} aria-hidden="true" />
              Copy
            </button>
            <button
              type="button"
              className="btn sm"
              id="downloadSarBtn"
              onClick={onDownloadSar}
            >
              <Download size={13} aria-hidden="true" />
              JSON
            </button>
            <button type="button" className="btn sm" onClick={handleDownloadFincen}>
              <FileText size={13} aria-hidden="true" />
              FinCEN .md
            </button>
            <button type="button" className="btn sm" onClick={onOpenSarModal}>
              <Maximize2 size={13} aria-hidden="true" />
              Expand
            </button>
          </div>
          {artifactStatus && (
            <span className="step-counter" id="artifactFetchStatus">
              {artifactStatus}
            </span>
          )}
          <pre className="code-box copilot-code-box" id="sarJson">
            {displayedSarJson || (sarBundle ? JSON.stringify(sarBundle, null, 2) : "")}
          </pre>
        </div>
      )}
    </aside>
  );
}
