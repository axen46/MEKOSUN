import { useMemo, useState } from "react";
import {
  Activity,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  CloudDownload,
  Copy,
  Download,
  Maximize2,
  Minimize2,
  PhoneOff,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import type { DecisionRecord, SarBundle, TraceSpan } from "../../types/domain";
import { parseDecision, parseTraceSpan } from "../../utils/parseDecision";
import { VerdictBadge, riskBarColor } from "../../components/ui/VerdictBadge";

type CopilotPaneTab = "explain" | "spans" | "sar";
type SpanFilter = "all" | "escalations" | "memory";
type AnalystDisposition = "open" | "sealed" | "cleared";

interface CaseCopilotPaneProps {
  baseDecision: DecisionRecord | undefined;
  mekoDecision: DecisionRecord | undefined;
  stepIndex: number;
  totalSteps: number;
  allDecisions: DecisionRecord[];
  traceSpans: TraceSpan[];
  sarBundle: SarBundle | null;
  displayedSarJson: string;
  artifactStatus: string;
  isExpanded: boolean;
  isReplayingLive: boolean;
  onToggleExpand: () => void;
  onSelectStepIdx: (idx: number) => void;
  onReplayLive: () => void;
  onVerifyLiveArtifact: () => void;
  onCopySar: () => void;
  onDownloadSar: () => void;
  onOpenSarModal: () => void;
}

export function CaseCopilotPane({
  baseDecision,
  mekoDecision,
  stepIndex,
  totalSteps,
  allDecisions,
  traceSpans,
  sarBundle,
  displayedSarJson,
  artifactStatus,
  isExpanded,
  isReplayingLive,
  onToggleExpand,
  onSelectStepIdx,
  onReplayLive,
  onVerifyLiveArtifact,
  onCopySar,
  onDownloadSar,
  onOpenSarModal,
}: CaseCopilotPaneProps) {
  const [paneTab, setPaneTab] = useState<CopilotPaneTab>("explain");
  const [spanFilter, setSpanFilter] = useState<SpanFilter>("all");
  const [customerChoice, setCustomerChoice] = useState<"pending" | "aborted" | "held">(
    "pending"
  );
  const [dispositions, setDispositions] = useState<Record<string, AnalystDisposition>>({});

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
  const pVal = mekoDecision.conformal_p_value ?? 0.05;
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

  const dispositionKey = `${mekoDecision.account_id}-${mekoDecision.event_id}`;
  const disposition = dispositions[dispositionKey] ?? "open";
  const setDisposition = (next: AnalystDisposition) => {
    setDispositions((prev) => ({ ...prev, [dispositionKey]: next }));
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
          <p>
            {mekoDecision.account_id} · Event #{mekoDecision.event_id} ·{" "}
            {parsed.channel.label}
          </p>
        </div>

        <div className="copilot-header-actions">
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
            aria-label={isExpanded ? "Split view layout" : "Expand Forensics"}
            aria-pressed={isExpanded}
            title={isExpanded ? "Restore split view" : "Expand Forensics width"}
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

      <div className="copilot-tabs" role="tablist" aria-label="Case Inspector Mode">
        <button
          type="button"
          role="tab"
          className="copilot-tab"
          aria-selected={paneTab === "explain"}
          onClick={() => setPaneTab("explain")}
        >
          Explainability
        </button>
        <button
          type="button"
          role="tab"
          className="copilot-tab"
          aria-selected={paneTab === "spans"}
          onClick={() => setPaneTab("spans")}
        >
          Trace Spans ({traceSpans.length})
        </button>
        <button
          type="button"
          role="tab"
          className="copilot-tab"
          aria-selected={paneTab === "sar"}
          onClick={() => setPaneTab("sar")}
        >
          Cloud SAR
        </button>
      </div>

      {paneTab === "explain" && (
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
                      background: baseDecision ? riskBarColor(baseDecision.action) : "var(--text-muted)",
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
                <span className="k">Devil&apos;s Advocate:</span>
                <span className="chip violet">
                  {mekoDecision.devils_advocate_verdict || "CONFIRMED"}
                </span>
              </div>
            </div>

            <div
              className="conformal-ring-wrap"
              aria-label={`Conformal certainty ${certaintyPct} percent, p equals ${mekoDecision.conformal_p_value ?? "N/A"}`}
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
              <span className="k">Conformal</span>
              <span className="mono" style={{ fontSize: "0.6875rem", color: "var(--text-secondary)" }}>
                p={mekoDecision.conformal_p_value ?? "—"}
              </span>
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
              <div className="k">Vector Similarity</div>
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
              <div className="k">Active Guardrail</div>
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
                onClick={() => setDisposition("sealed")}
              >
                <CheckCircle2 size={13} aria-hidden="true" />
                Seal &amp; Approve Verdict
              </button>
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
                onClick={() => setDisposition("cleared")}
              >
                <XCircle size={13} aria-hidden="true" />
                Override Benign
              </button>
            </div>

            <div className="disposition-meta-row">
              <span className="mono" style={{ fontSize: "0.6875rem", color: "var(--text-muted)" }}>
                Trace: {mekoDecision.conversation_id || "Fast-path"}
                {mekoDecision.artifact_hash
                  ? ` · SAR ${mekoDecision.artifact_hash.slice(0, 14)}…`
                  : ""}
              </span>
              <div style={{ display: "flex", gap: "0.35rem" }}>
                <button
                  type="button"
                  className="btn sm"
                  onClick={() => setPaneTab("spans")}
                >
                  <Activity size={12} aria-hidden="true" />
                  Spans ({traceSpans.length})
                </button>
                <button
                  type="button"
                  className="btn sm primary"
                  onClick={() => setPaneTab("sar")}
                >
                  Cloud SAR
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {paneTab === "spans" && (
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
              <span className={`chip ${sarBundle?.sar_artifact_hash ? "green" : "amber"}`}>
                {sarBundle?.sar_artifact_hash ? "SHA-256 Sealed" : "Draft Bundle"}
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
              Download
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
