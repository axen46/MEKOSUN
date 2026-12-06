import { useEffect, useId, useState, type RefObject } from "react";
import { Compass, Play, ShieldCheck, X } from "lucide-react";
import type { EvalReport } from "../../types/domain";

export const WELCOME_STORAGE_KEY = "mekosun_welcome_seen";

interface WelcomeModalProps {
  dialogRef: RefObject<HTMLDialogElement | null>;
  report: EvalReport | null;
  onStartAutoDemo: () => void;
  onStartGuidedTour: () => void;
}

export function WelcomeModal({
  dialogRef,
  report,
  onStartAutoDemo,
  onStartGuidedTour,
}: WelcomeModalProps) {
  const titleId = useId();
  const [dontShowAgain, setDontShowAgain] = useState(true);

  const persistPreference = () => {
    try {
      if (dontShowAgain) {
        window.localStorage.setItem(WELCOME_STORAGE_KEY, "true");
      } else {
        window.localStorage.removeItem(WELCOME_STORAGE_KEY);
      }
    } catch {
      /* ignore storage errors */
    }
  };

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const onClose = () => {
      dialog.returnValue = "";
      persistPreference();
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
    const onDown = (e: PointerEvent) => {
      pressedOut = isOutside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOut && isOutside(e)) dialog.close();
    };
    dialog.addEventListener("pointerdown", onDown);
    dialog.addEventListener("pointerup", onUp);
    return () => {
      dialog.removeEventListener("close", onClose);
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dialogRef, dontShowAgain]);

  const m = report?.meko_collective;
  const op = m?.operational_metrics;
  const catchRateText = m
    ? `${(m.pre_takeover_catch_rate * 100).toFixed(0)}% Autonomous Catch · $${Number(
        op?.fraud_loss_prevented_usd || 0
      ).toLocaleString()} Prevented`
    : "100% Autonomous Catch · $172,320 Prevented";
  const fpRateText = m
    ? `${(m.false_positive_rate * 100).toFixed(1)}% Travel/KYA False Blocks`
    : "0.0% Travel/KYA False Blocks";

  const closeAndRun = (cb?: () => void) => {
    persistPreference();
    dialogRef.current?.close();
    cb?.();
  };

  return (
    <dialog
      ref={dialogRef}
      id="welcomeModal"
      className="welcome-dialog"
      aria-labelledby={titleId}
      {...({ closedby: "any" } as Record<string, unknown>)}
    >
      <div className="dialog-inner">
        <div className="welcome-hero">
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div className="brand-icon" aria-hidden="true">
              <ShieldCheck size={19} strokeWidth={2.2} />
            </div>
            <div>
              <div className="welcome-eyebrow">
                MEKOSUN V3.5 · Collective Memory Operations
              </div>
              <h1 id={titleId} className="welcome-title">
                Real-Time Cross-Agent Fraud Defense
              </h1>
            </div>
          </div>

          <form method="dialog">
            <button
              type="submit"
              className="btn sm"
              aria-label="Close welcome dialog"
              onClick={persistPreference}
            >
              <X size={14} aria-hidden="true" />
            </button>
          </form>
        </div>

        <p style={{ fontSize: "0.84375rem", color: "var(--text-secondary)", margin: 0 }}>
          Watch how cross-channel memory, structural TMA-NM prompt isolation, zero-PII
          consortium HMAC relays, and cryptographic KYA mandates halt multi-step attacks
          before payout without blocking legitimate customers.
        </p>

        <div className="welcome-metrics">
          <div className="kv-box">
            <div className="k">Pre-Payout Defense</div>
            <div className="v">{catchRateText}</div>
          </div>
          <div className="kv-box">
            <div className="k">Zero Customer Friction</div>
            <div className="v">{fpRateText}</div>
          </div>
          <div className="kv-box">
            <div className="k">Frontier Guardrails</div>
            <div className="v">TMA-NM Firewall + Zero-PII Bank Consortium</div>
          </div>
        </div>

        <div className="welcome-actions">
          <button
            type="button"
            className="btn primary"
            id="startAutoDemoBtn"
            onClick={() => closeAndRun(onStartAutoDemo)}
          >
            <Play size={14} aria-hidden="true" />
            Start 60s Auto-Play Demo
          </button>
          <button
            type="button"
            className="btn"
            id="startManualTourBtn"
            onClick={() => closeAndRun(onStartGuidedTour)}
          >
            <Compass size={14} aria-hidden="true" />
            Step-by-Step Guided Tour
          </button>
          <button
            type="button"
            className="btn"
            id="exploreConsoleBtn"
            onClick={() => closeAndRun()}
          >
            Explore Console Directly
          </button>
        </div>

        <label className="preset-autorun-toggle" style={{ marginInlineStart: 0 }}>
          <input
            type="checkbox"
            checked={dontShowAgain}
            onChange={(e) => setDontShowAgain(e.target.checked)}
          />
          Don&apos;t show automatically on next visit
        </label>
      </div>
    </dialog>
  );
}
