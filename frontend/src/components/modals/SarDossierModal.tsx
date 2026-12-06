import { useEffect, useId, type RefObject } from "react";
import { CloudDownload, Copy, Download, FileText, Printer, X } from "lucide-react";
import type { DecisionRecord, SarBundle } from "../../types/domain";
import { buildExecutiveCaseBriefMarkdown } from "../../utils/parseDecision";
import { CopyChip } from "../ui/CopyChip";

interface SarDossierModalProps {
  dialogRef: RefObject<HTMLDialogElement | null>;
  sarBundle: SarBundle | null;
  displayedSarJson: string;
  artifactStatus: string;
  scenarioName?: string;
  baseDecisions?: DecisionRecord[];
  allDecisions?: DecisionRecord[];
  selectedDecision?: DecisionRecord;
  onVerifyLiveArtifact: () => void;
  onCopySar: () => void;
  onDownloadSar: () => void;
}

export function SarDossierModal({
  dialogRef,
  sarBundle,
  displayedSarJson,
  artifactStatus,
  scenarioName = "",
  baseDecisions = [],
  allDecisions = [],
  selectedDecision,
  onVerifyLiveArtifact,
  onCopySar,
  onDownloadSar,
}: SarDossierModalProps) {
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || typeof HTMLDialogElement === "undefined") return;

    const onClose = () => {
      dialog.returnValue = "";
    };
    dialog.addEventListener("close", onClose);

    if ("closedBy" in HTMLDialogElement.prototype) {
      return () => dialog.removeEventListener("close", onClose);
    }

    const isOutside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return (
        e.clientX < r.left ||
        e.clientX > r.right ||
        e.clientY < r.top ||
        e.clientY > r.bottom
      );
    };
    let pressedOut = false;
    const onPointerDown = (e: PointerEvent) => {
      pressedOut = isOutside(e);
    };
    const onPointerUp = (e: PointerEvent) => {
      if (pressedOut && isOutside(e)) {
        dialog.close();
      }
    };
    dialog.addEventListener("pointerdown", onPointerDown);
    dialog.addEventListener("pointerup", onPointerUp);
    return () => {
      dialog.removeEventListener("close", onClose);
      dialog.removeEventListener("pointerdown", onPointerDown);
      dialog.removeEventListener("pointerup", onPointerUp);
    };
  }, [dialogRef]);

  const handleDownloadBrief = () => {
    if (!sarBundle || !selectedDecision) return;
    const md = buildExecutiveCaseBriefMarkdown(
      sarBundle.scenario,
      scenarioName,
      baseDecisions,
      allDecisions,
      selectedDecision,
      sarBundle
    );
    const blob = new Blob([md], { type: "text/markdown" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `case_brief_${sarBundle.scenario}_${sarBundle.account_id}.md`;
    a.click();
  };

  return (
    <dialog
      ref={dialogRef}
      id="sarModal"
      className="sar-dialog"
      aria-labelledby={titleId}
      {...({ closedby: "any" } as Record<string, unknown>)}
    >
      <div className="dialog-inner">
        <div className="dialog-head">
          <h1 id={titleId}>Suspicious Activity Report (SAR) Evidence Dossier</h1>
          <form method="dialog">
            <button type="submit" className="btn sm" aria-label="Close SAR modal">
              Close <X size={13} aria-hidden="true" />
            </button>
          </form>
        </div>

        <div className="summary-grid" id="modalSarKv">
          {sarBundle ? (
            <>
              <div className="kv-box">
                <div className="k">Scenario</div>
                <div className="v">{sarBundle.scenario}</div>
              </div>
              <div className="kv-box">
                <div className="k">Account / Event</div>
                <div className="v" style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
                  <CopyChip value={sarBundle.account_id} title="Copy account ID" />
                  <CopyChip
                    value={String(sarBundle.trigger_event_id)}
                    label={`#${sarBundle.trigger_event_id}`}
                    title="Copy trigger event ID"
                  />
                </div>
              </div>
              <div className="kv-box">
                <div className="k">Meko Verdict</div>
                <div className="v">
                  {sarBundle.meko_verdict.action} ({sarBundle.meko_verdict.risk_score.toFixed(2)})
                </div>
              </div>
              <div className="kv-box">
                <div className="k">SHA-256 SAR Hash</div>
                <div className="v">
                  {sarBundle.sar_artifact_hash ? (
                    <CopyChip
                      value={sarBundle.sar_artifact_hash}
                      label={`${sarBundle.sar_artifact_hash.slice(0, 18)}…`}
                      title="Copy full SHA-256 SAR artifact hash"
                    />
                  ) : (
                    "N/A on non-block"
                  )}
                </div>
              </div>
            </>
          ) : null}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn primary"
            id="modalFetchArtifactBtn"
            onClick={onVerifyLiveArtifact}
          >
            <CloudDownload size={14} aria-hidden="true" />
            Verify Live via Meko artifact_get
          </button>
          <button type="button" className="btn" id="modalCopySarBtn" onClick={onCopySar}>
            <Copy size={14} aria-hidden="true" />
            Copy SAR JSON
          </button>
          <button type="button" className="btn" id="modalDownloadSarBtn" onClick={onDownloadSar}>
            <Download size={14} aria-hidden="true" />
            Download JSON
          </button>
          {selectedDecision && (
            <button
              type="button"
              className="btn"
              id="modalDownloadBriefBtn"
              onClick={handleDownloadBrief}
            >
              <FileText size={14} aria-hidden="true" />
              Download Brief (.md)
            </button>
          )}
          <button
            type="button"
            className="btn"
            id="modalPrintSarBtn"
            onClick={() => window.print?.()}
          >
            <Printer size={14} aria-hidden="true" />
            Print / PDF
          </button>
          <span className="step-counter" id="modalArtifactStatus">
            {artifactStatus}
          </span>
        </div>

        <pre className="code-box" id="modalSarJson" style={{ maxBlockSize: 380 }}>
          {displayedSarJson}
        </pre>

        <div className="dialog-foot">
          <form method="dialog">
            <button type="submit" className="btn primary" value="done" autoFocus>
              Done
            </button>
          </form>
        </div>
      </div>
    </dialog>
  );
}
