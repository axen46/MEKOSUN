import { useEffect, useId, useRef, useState } from "react";
import { HelpCircle } from "lucide-react";

export const GLOSSARY = {
  IPCW: "Inverse Probability of Censoring Weighting — keeps fraud calibration unbiased even when blocked transactions never settle.",
  Conformal:
    "Distribution-free certainty bound (1 − p) that guarantees bounded false-positive rates across shifting attack traffic.",
  AAL2: "NIST Authenticator Assurance Level 2 (passkey/biometric/hardware 2FA) — required before honoring overseas travel exemptions.",
  "TMA-NM":
    "Trust-Aware Memory Architecture — HMAC-signs and quarantines untrusted support tickets so prompt injections cannot whitelist wires.",
  KYA: "Know Your Agent (AP2) — enforces user-signed cryptographic spend caps, merchant allowlists, and MCC rules on autonomous AI agents.",
  PSI: "Population Stability Index — label-free drift monitor (<0.10 stable, 0.10–0.25 watch, >0.25 retrain).",
  "HMAC Zero-PII":
    "Salted HMAC-SHA256 hash of a mule beneficiary shared across banks so Bank B blocks the mule without exposing customer PII.",
  DevilsAdvocate:
    "Adversarial second-opinion verifier that challenges high-risk escalations to suppress false blocks.",
} as const;

export type GlossaryTerm = keyof typeof GLOSSARY;

interface InfoTipProps {
  term: GlossaryTerm;
  align?: "left" | "right" | "center";
}

export function InfoTip({ term, align = "center" }: InfoTipProps) {
  const tipId = useId();
  const wrapRef = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
      }
    };
    const onPointerDown = (e: PointerEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("pointerdown", onPointerDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("pointerdown", onPointerDown);
    };
  }, [open]);

  const description = GLOSSARY[term];

  return (
    <span
      ref={wrapRef}
      className={`info-tip-wrap${open ? " is-open" : ""}`}
    >
      <button
        type="button"
        className="info-tip-btn"
        aria-label={`Explain ${term}`}
        aria-describedby={open ? tipId : undefined}
        aria-expanded={open}
        onClick={(e) => {
          e.stopPropagation();
          setOpen((prev) => !prev);
        }}
      >
        <HelpCircle size={12} aria-hidden="true" />
      </button>
      <span
        id={tipId}
        role="tooltip"
        className={`info-tip-popover align-${align}`}
      >
        <strong>{term}</strong>
        <span>{description}</span>
      </span>
    </span>
  );
}
