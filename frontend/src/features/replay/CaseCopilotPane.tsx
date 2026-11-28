import { useState } from "react";
import {
  CloudDownload,
  Copy,
  Download,
  Maximize2,
  PhoneOff,
  ShieldAlert,
} from "lucide-react";
import type { DecisionRecord, SarBundle, TraceSpan } from "../../types/domain";
import { parseDecision } from "../../utils/parseDecision";
import { VerdictBadge } from "../../components/ui/VerdictBadge";

type CopilotPaneTab = "explain" | "spans" | "sar";

interface CaseCopilotPaneProps {
  baseDecision: DecisionRecord | undefined;
  mekoDecision: DecisionRecord | undefined;
  traceSpans: TraceSpan[];
  sarBundle: SarBundle | null;
  displayedSarJson: string;
  artifactStatus: string;
  onVerifyLiveArtifact: () => void;
  onCopySar: () => void;
  onDownloadSar: () => void;
  onOpenSarModal: () => void;
}

function getPlaybookSteps(action: string): ReadonlyArray<string> {
  if (action === "BLOCK") {
    return [
      "Enforce hard settlement freeze and invalidate active session tokens.",
      "Share privacy-preserving HMAC indicators with federated consortium peers.",
      "Review Cloud SAR evidence bundle before closing analyst disposition.",
    ];
  }
  if (action === "INTERVENE_COERCION") {
    return [
      "Maintain 180s customer cooling-off friction and out-of-band confirmation.",
      "Verify beneficiary IBAN against consortium coercion watchlist.",
    ];
  }
  if (action === "STEP_UP") {
    return [
      "Require hardware passkey / out-of-band AAL3 step-up before transfer.",
      "Monitor downstream kill-chain steps for velocity or beneficiary mutation.",
    ];
  }
  return [
    "No coercion, poisoning, or mandate anomalies detected at this checkpoint.",
    "Preserve low-friction customer experience with continuous telemetry logging.",
  ];
}

export function CaseCopilotPane({
  baseDecision,
  mekoDecision,
  traceSpans,
  sarBundle,
  displayedSarJson,
  artifactStatus,
  onVerifyLiveArtifact,
  onCopySar,
  onDownloadSar,
  onOpenSarModal,
}: CaseCopilotPaneProps) {
  const [paneTab, setPaneTab] = useState<CopilotPaneTab>("explain");
  const [customerChoice, setCustomerChoice] = useState<"pending" | "aborted" | "held">(
    "pending"
  );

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

  return (
    <aside className="panel copilot-sticky" aria-label="Agent Copilot & Forensic Dossier">
      <div className="panel-head" style={{ marginBlockEnd: "0.55rem" }}>
        <div className="panel-title">
          <h3>
            Forensic Case Copilot · Step {mekoDecision.campaign_step}
          </h3>
          <p>
            {mekoDecision.account_id} · Event #{mekoDecision.event_id} ·{" "}
            {parsed.channel.label}
          </p>
        </div>
        <VerdictBadge action={mekoDecision.action} score={mekoDecision.risk_score} />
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
          <div className="summary-grid">
            <div className="kv-box">
              <div className="k">Baseline → Meko</div>
              <div className="v">
                {baseDecision ? `${baseDecision.action} (${baseDecision.risk_score.toFixed(2)})` : "—"} →{" "}
                {mekoDecision.action} ({mekoDecision.risk_score.toFixed(2)})
              </div>
            </div>
            <div className="kv-box">
              <div className="k">Conformal Certainty</div>
              <div className="v">
                {certaintyPct}% (p={mekoDecision.conformal_p_value ?? "—"})
              </div>
              <div className="confidence-track" aria-hidden="true">
                <div
                  className="confidence-fill"
                  style={{ inlineSize: `${certaintyPct}%` }}
                />
              </div>
            </div>
            <div className="kv-box">
              <div className="k">Devil&apos;s Advocate</div>
              <div className="v">{mekoDecision.devils_advocate_verdict || "—"}</div>
            </div>
            <div className="kv-box">
              <div className="k">Memory Recall</div>
              <div className="v">
                {parsed.telemetry.recalledLive} live · {parsed.telemetry.recalledPatterns} TTP ·{" "}
                {parsed.telemetry.vectorMatches} vec
              </div>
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

          <div className="kv-box">
            <div className="k" style={{ marginBlockEnd: "0.35rem" }}>
              Analyst Playbook &amp; Recommended Disposition
            </div>
            <ul className="factor-list">
              {getPlaybookSteps(mekoDecision.action).map((step, idx) => (
                <li key={idx}>{step}</li>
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

          <div className="kv-box copilot-footer-box">
            <div className="k">Meko Trace &amp; Immutable Hash</div>
            <div className="v">
              Trace: {mekoDecision.conversation_id || "Fast-path (no trace)"}
              {mekoDecision.artifact_hash
                ? ` · SAR ${mekoDecision.artifact_hash.slice(0, 18)}…`
                : ""}
            </div>
            <div style={{ display: "flex", gap: "0.45rem", flexWrap: "wrap", marginBlockStart: "0.55rem" }}>
              <button
                type="button"
                className="btn sm"
                onClick={() => setPaneTab("spans")}
              >
                Inspect Trace Spans ({traceSpans.length})
              </button>
              <button
                type="button"
                className="btn sm primary"
                onClick={() => setPaneTab("sar")}
              >
                Open Cloud SAR Evidence
              </button>
            </div>
          </div>
        </div>
      )}

      {paneTab === "spans" && (
        <div className="span-list copilot-span-list scroller-y" id="traceSpans">
          {traceSpans.length === 0 ? (
            <div className="span-row">
              <div className="sp-body">
                No Meko conversation trace spans for this scenario.
              </div>
            </div>
          ) : (
            traceSpans.map((span, idx) => (
              <div key={`${span.prompt}-${idx}`} className="span-row">
                <div className="sp-head">
                  Span #{idx + 1} · {span.agent_id} · {span.prompt}
                </div>
                <div className="sp-body">
                  {span.response.replace(/^\[[^\]]+\]\s*/, "")}
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {paneTab === "sar" && (
        <div className="copilot-sar-pane">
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
