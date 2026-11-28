import { useEffect, useId, type RefObject } from "react";
import { CloudDownload, Copy, Download, X } from "lucide-react";
import type { SarBundle } from "../../types/domain";

interface SarDossierModalProps {
  dialogRef: RefObject<HTMLDialogElement | null>;
  sarBundle: SarBundle | null;
  displayedSarJson: string;
  artifactStatus: string;
  onVerifyLiveArtifact: () => void;
  onCopySar: () => void;
  onDownloadSar: () => void;
}

export function SarDossierModal({
  dialogRef,
  sarBundle,
  displayedSarJson,
  artifactStatus,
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

  const kvItems = sarBundle
    ? [
        ["Scenario", sarBundle.scenario],
        ["Account / Event", `${sarBundle.account_id} · #${sarBundle.trigger_event_id}`],
        [
          "Meko Verdict",
          `${sarBundle.meko_verdict.action} (${sarBundle.meko_verdict.risk_score.toFixed(2)})`,
        ],
        ["SHA-256 SAR Hash", sarBundle.sar_artifact_hash || "N/A on non-block"],
      ]
    : [];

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
          {kvItems.map(([k, v]) => (
            <div key={k} className="kv-box">
              <div className="k">{k}</div>
              <div className="v">{v}</div>
            </div>
          ))}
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
