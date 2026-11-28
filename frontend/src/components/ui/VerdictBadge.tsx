import type { FocusEvent, FormEvent } from "react";
import type { VerdictAction } from "../../types/domain";

const ACTION_SYMBOL: Record<VerdictAction, string> = {
  ALLOW: "✓",
  STEP_UP: "⚡",
  INTERVENE_COERCION: "⏸",
  BLOCK: "⛔",
};

interface VerdictBadgeProps {
  action: VerdictAction | string;
  score?: number;
  customLabel?: string;
}

export function VerdictBadge({ action, score, customLabel }: VerdictBadgeProps) {
  const act = (action || "ALLOW") as VerdictAction;
  const sym = ACTION_SYMBOL[act] ?? "•";
  const text = customLabel
    ? `${sym} ${customLabel}`
    : score !== undefined
      ? `${sym} ${act} ${score.toFixed(2)}`
      : `${sym} ${act}`;

  return <span className={`badge ${act}`}>{text}</span>;
}

export function channelDotClass(agentId: string): string {
  if (agentId.includes("kya")) return "ch-kya";
  if (agentId.includes("auth")) return "ch-auth";
  if (agentId.includes("device")) return "ch-device";
  if (agentId.includes("support")) return "ch-support";
  return "ch-tx";
}

export function riskBarColor(action: VerdictAction | string): string {
  if (action === "BLOCK") return "var(--rose)";
  if (action === "INTERVENE_COERCION") return "var(--violet)";
  if (action === "STEP_UP") return "var(--amber)";
  return "var(--emerald)";
}

/**
 * Synchronizes post-interaction validation state (`:user-invalid` + fallback) with
 * `aria-invalid` and dynamically links `data-error` into `aria-describedby` only while invalid.
 */
export function syncFieldAria(
  el: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement,
  markInteracted = false
): void {
  const supportsUserInvalid =
    typeof CSS !== "undefined" && typeof CSS.supports === "function"
      ? CSS.supports("selector(:user-invalid)")
      : false;

  if (!supportsUserInvalid && markInteracted) {
    el.classList.toggle("user-invalid-fallback", !el.validity.valid);
  }

  const invalid = supportsUserInvalid
    ? el.matches(":user-invalid")
    : el.classList.contains("user-invalid-fallback");

  el.setAttribute("aria-invalid", invalid ? "true" : "false");
  const errId = el.dataset.error;
  if (!errId) return;
  const current = (el.getAttribute("aria-describedby") || "")
    .split(/\s+/)
    .filter((id) => id && id !== errId);
  if (invalid) current.push(errId);
  if (current.length > 0) {
    el.setAttribute("aria-describedby", current.join(" "));
  } else {
    el.removeAttribute("aria-describedby");
  }
}

export const fieldValidationHandlers = {
  onBlur: (e: FocusEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const el = e.currentTarget;
    const changed = "defaultValue" in el ? el.value !== el.defaultValue : true;
    syncFieldAria(el, changed);
  },
  onInput: (e: FormEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const el = e.currentTarget;
    syncFieldAria(el, el.classList.contains("user-invalid-fallback"));
  },
  onInvalid: (e: FormEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    syncFieldAria(e.currentTarget, true);
  },
};
