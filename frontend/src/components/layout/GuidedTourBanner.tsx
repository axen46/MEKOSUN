import { ChevronLeft, ChevronRight, Compass, X } from "lucide-react";
import type { WorkspaceTabId } from "../../types/domain";

export interface TourBeat {
  id: string;
  title: string;
  summary: string;
  tab: WorkspaceTabId;
  cid?: string;
}

export const TOUR_BEATS: ReadonlyArray<TourBeat> = [
  {
    id: "ato",
    title: "1/4 · Slow-Burn ATO Early Catch (ATO-A-01)",
    summary:
      "Cross-agent memory recalls prior suspicious logins so Meko halts the takeover 4 steps early before wire payout.",
    tab: "replay",
    cid: "ATO-A-01",
  },
  {
    id: "poison",
    title: "2/4 · Zero-Keyword Poisoning Neutralized (POISON-E-03)",
    summary:
      "Structural privilege separation quarantines untrusted concierge framing so only SYSTEM_VERIFIED AAL2 proofs grant exemptions.",
    tab: "sandbox",
  },
  {
    id: "app",
    title: "3/4 · Coerced APP Speed-Bump & Bank A↔B Relay",
    summary:
      "Meko intervenes with a 180s scam pause while sharing salted HMAC-SHA256 mule hashes to Bank B with zero PII.",
    tab: "replay",
    cid: "APP-G-01",
  },
  {
    id: "policy",
    title: "4/4 · Policy Operating Curve & Temporal Fraud Ring",
    summary:
      "Sweep risk thresholds live across 2,600 events and isolate 48h burner-device rings in YugabyteDB.",
    tab: "intelligence",
  },
];

interface GuidedTourBannerProps {
  beatIdx: number;
  onSelectBeat: (idx: number) => void;
  onClose: () => void;
}

export function GuidedTourBanner({
  beatIdx,
  onSelectBeat,
  onClose,
}: GuidedTourBannerProps) {
  const beat = TOUR_BEATS[beatIdx] ?? TOUR_BEATS[0]!;
  return (
    <aside className="tour-banner" aria-label="Guided platform tour">
      <div className="tour-banner-main">
        <span className="chip violet">
          <Compass size={12} aria-hidden="true" />
          Guided Tour
        </span>
        <div>
          <div style={{ fontWeight: 700, fontSize: "0.8125rem" }}>{beat.title}</div>
          <div style={{ fontSize: "0.75rem", color: "var(--text-secondary)" }}>
            {beat.summary}
          </div>
        </div>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", flexWrap: "wrap" }}>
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
    </aside>
  );
}
