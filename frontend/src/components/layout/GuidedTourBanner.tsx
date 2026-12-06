import { ChevronLeft, ChevronRight, Compass, Pause, Play, Radio, X } from "lucide-react";
import type { WorkspaceTabId } from "../../types/domain";

export interface TourBeat {
  id: string;
  title: string;
  summary: string;
  tab: WorkspaceTabId;
  cid?: string;
  actionLabel?: string;
}

export const TOUR_BEATS: ReadonlyArray<TourBeat> = [
  {
    id: "ato",
    title: "1/5 · Slow-Burn ATO Early Catch (ATO-A-01)",
    summary:
      "Cross-agent memory recalls prior suspicious logins so Meko halts the takeover 4 steps early before wire payout.",
    tab: "replay",
    cid: "ATO-A-01",
    actionLabel: "Stream Live SSE",
  },
  {
    id: "poison",
    title: "2/5 · Zero-Keyword Poisoning Neutralized (POISON-E-03)",
    summary:
      "Structural privilege separation quarantines untrusted concierge framing so only SYSTEM_VERIFIED AAL2 proofs grant exemptions.",
    tab: "sandbox",
    actionLabel: "Run POISON-E-03 Probe",
  },
  {
    id: "frontier",
    title: "3/5 · APP Speed-Bump & KYA Mandate Lab",
    summary:
      "Simulate coerced push-payment speed-bumps with Zero-PII Bank A↔B HMAC relay and 5-point AP2 AI agent spend mandates.",
    tab: "frontier",
    actionLabel: "Run APP Mule Relay",
  },
  {
    id: "policy",
    title: "4/5 · Policy Operating Curve & Temporal Fraud Ring",
    summary:
      "Sweep risk thresholds live across 2,600 events and isolate 48h burner-device rings in YugabyteDB.",
    tab: "intelligence",
    actionLabel: "Focus 48h Ring Graph",
  },
  {
    id: "governance",
    title: "5/5 · Closed-Loop Self-Learning & KB Remediation",
    summary:
      "Audit retrieval blindspots, one-click remediate weak policy queries into Meko KB, and promote shadow-tested TTPs.",
    tab: "governance",
    actionLabel: "Refresh Live Telemetry",
  },
];

interface GuidedTourBannerProps {
  beatIdx: number;
  autoDemoRunning?: boolean;
  autoDemoSeconds?: number;
  onSelectBeat: (idx: number) => void;
  onRunBeatAction?: (beat: TourBeat) => void;
  onToggleAutoDemo?: () => void;
  onClose: () => void;
}

export function GuidedTourBanner({
  beatIdx,
  autoDemoRunning = false,
  autoDemoSeconds = 0,
  onSelectBeat,
  onRunBeatAction,
  onToggleAutoDemo,
  onClose,
}: GuidedTourBannerProps) {
  const beat = TOUR_BEATS[beatIdx] ?? TOUR_BEATS[0]!;
  const progressPct = Math.max(0, Math.min(100, Math.round((autoDemoSeconds / 60) * 100)));

  return (
    <aside className="tour-banner" aria-label="Guided platform tour">
      <div className="tour-banner-top">
        <div className="tour-banner-main">
          <span className="chip violet">
            <Compass size={12} aria-hidden="true" />
            {autoDemoRunning ? "60s Auto-Demo" : "Guided Tour"}
          </span>
          <div>
            <div style={{ fontWeight: 700, fontSize: "0.8125rem" }}>{beat.title}</div>
            <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
              {beat.summary}
            </div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", flexWrap: "wrap" }}>
          <div className="tour-dots" role="group" aria-label="Tour step quick jump">
            {TOUR_BEATS.map((b, i) => (
              <button
                key={b.id}
                type="button"
                className={`tour-dot${i === beatIdx ? " active" : ""}`}
                aria-label={`Jump to tour step ${i + 1}`}
                aria-pressed={i === beatIdx}
                onClick={() => onSelectBeat(i)}
              >
                {i + 1}
              </button>
            ))}
          </div>

          {onToggleAutoDemo && (
            <button
              type="button"
              className={`btn sm${autoDemoRunning ? " live-run" : ""}`}
              id="toggleAutoDemoBtn"
              onClick={onToggleAutoDemo}
            >
              {autoDemoRunning ? (
                <>
                  <Pause size={12} aria-hidden="true" />
                  Pause Demo ({autoDemoSeconds}s / 60s)
                </>
              ) : (
                <>
                  <Play size={12} aria-hidden="true" />
                  60s Auto-Demo
                </>
              )}
            </button>
          )}

          {beat.actionLabel && onRunBeatAction && (
            <button
              type="button"
              className="btn sm live-run"
              onClick={() => onRunBeatAction(beat)}
            >
              <Radio size={12} aria-hidden="true" />
              {beat.actionLabel}
            </button>
          )}

          <button
            type="button"
            className="btn sm"
            aria-disabled={beatIdx <= 0 ? "true" : undefined}
            onClick={() => {
              if (beatIdx > 0) onSelectBeat(beatIdx - 1);
            }}
          >
            <ChevronLeft size={13} aria-hidden="true" />
            Prev
          </button>
          <button
            type="button"
            className="btn sm primary"
            onClick={() => {
              if (beatIdx < TOUR_BEATS.length - 1) onSelectBeat(beatIdx + 1);
              else onClose();
            }}
          >
            {beatIdx < TOUR_BEATS.length - 1 ? "Next Beat" : "Finish Tour"}
            <ChevronRight size={13} aria-hidden="true" />
          </button>
          <button
            type="button"
            className="btn sm"
            aria-label="Exit guided tour"
            onClick={onClose}
          >
            <X size={13} aria-hidden="true" />
          </button>
        </div>
      </div>

      {(autoDemoRunning || autoDemoSeconds > 0) && (
        <div className="auto-demo-progress" aria-label={`Demo timer ${autoDemoSeconds} of 60 seconds`}>
          <div className="auto-demo-fill" style={{ inlineSize: `${progressPct}%` }} />
        </div>
      )}
    </aside>
  );
}
