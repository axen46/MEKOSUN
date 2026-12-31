"""
Bounded Tier-3 LLM Investigator for Grey-Zone Escalations, Coercion Warnings & FinCEN SARs.

Design principle:
  - Never called on routine ALLOW traffic (keeps 90%+ of payment volume at $0 LLM cost).
  - Auto-detects OPENAI_API_KEY or GEMINI_API_KEY when `allow_live_api=True`.
  - Degrades cleanly to structured deterministic investigative synthesis when offline or unconfigured.
"""

from __future__ import annotations

import os
from typing import Any

import httpx


class Tier3LLMInvestigator:
    """Selective LLM synthesis layer invoked strictly on escalated/coercion/SAR cases."""

    def __init__(self, allow_live_api: bool = False, timeout_seconds: float = 8.0) -> None:
        self.allow_live_api = allow_live_api
        self.timeout_seconds = timeout_seconds
        self.openai_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

        self.total_events_seen: int = 0
        self.invocations: int = 0
        self.live_api_calls: int = 0
        self.fallback_calls: int = 0

    def _active_provider(self) -> str:
        if self.allow_live_api:
            if len(self.openai_key) >= 20 and not self.openai_key.startswith("sk-your-"):
                return "openai"
            if len(self.gemini_key) >= 20 and not self.gemini_key.startswith("AIzaYour"):
                return "gemini"
        return "deterministic_fallback"

    def _call_llm_if_enabled(self, prompt: str) -> tuple[str | None, str]:
        provider = self._active_provider()
        if provider == "deterministic_fallback":
            return None, provider

        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                if provider == "openai":
                    resp = client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {self.openai_key}"},
                        json={
                            "model": "gpt-4o-mini",
                            "messages": [
                                {"role": "system", "content": "You are a concise BFSI financial crime investigator."},
                                {"role": "user", "content": prompt},
                            ],
                            "max_tokens": 180,
                            "temperature": 0.1,
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    txt = data["choices"][0]["message"]["content"].strip()
                    self.live_api_calls += 1
                    return txt, "openai:gpt-4o-mini"

                if provider == "gemini":
                    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
                    url = (
                        "https://generativelanguage.googleapis.com/v1beta/models/"
                        f"{model}:generateContent?key={self.gemini_key}"
                    )
                    resp = client.post(
                        url,
                        json={
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"maxOutputTokens": 180, "temperature": 0.1},
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    candidates = data.get("candidates") or []
                    txt = candidates[0]["content"]["parts"][0]["text"].strip()
                    self.live_api_calls += 1
                    return txt, f"gemini:{model}"
        except Exception:
            pass

        return None, "deterministic_fallback"

    def record_event_seen(self) -> None:
        self.total_events_seen += 1

    def synthesize_investigation(
        self,
        ev: dict[str, Any],
        action: str,
        combined_risk: float,
        da: dict[str, Any],
        coercion_cues: list[str] | None = None,
        mandate_violations: list[str] | None = None,
        warm_submit_fn: Any = None,
        quarantined_context_count: int = 0,
        owasp_codes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Draft an immediate audit/speed-bump summary; offload any live API enrichment asynchronously."""
        self.invocations += 1
        acct = str(ev.get("account_id") or "")
        amt = ev.get("amount")
        amt_str = f"${float(amt):,.2f}" if amt is not None else "non-monetary"
        channel = str(ev.get("channel") or "transaction")
        factors = "; ".join(da.get("prosecution_factors") or [])
        rebuttal = "; ".join(da.get("defense_rebuttal") or [])
        sec_note = (
            f" ReadPathQuarantined={quarantined_context_count}."
            if quarantined_context_count > 0
            else ""
        )
        owasp_note = f" OWASP=[{','.join(owasp_codes)}]." if owasp_codes else ""

        prompt = (
            f"Account={acct}, Channel={channel}, Amount={amt_str}, Decision={action}, "
            f"Risk={combined_risk:.2f}. Prosecution=[{factors}]. Defense=[{rebuttal}].{sec_note}{owasp_note} "
            "Write a 2-sentence audit summary (or scam-specific customer pause warning if INTERVENE_COERCION)."
        )
        # Never block hot scoring on remote LLM latency when a background worker is provided
        if warm_submit_fn is not None and self._active_provider() != "deterministic_fallback":
            fallback_narrative = self._build_fallback_narrative(
                acct, amt_str, channel, action, combined_risk, factors, rebuttal, coercion_cues, mandate_violations
            )
            result = {
                "provider": f"{self._active_provider()}_async_warm",
                "narrative": fallback_narrative,
            }

            def _warm_enrich() -> None:
                llm_text, live_prov = self._call_llm_if_enabled(prompt)
                if llm_text:
                    result["provider"] = live_prov
                    result["narrative"] = llm_text
                else:
                    self.fallback_calls += 1

            warm_submit_fn(_warm_enrich)
            return result

        llm_text, provider = self._call_llm_if_enabled(prompt)
        if llm_text:
            return {"provider": provider, "narrative": llm_text}

        self.fallback_calls += 1
        return {
            "provider": provider,
            "narrative": self._build_fallback_narrative(
                acct, amt_str, channel, action, combined_risk, factors, rebuttal, coercion_cues, mandate_violations
            ),
        }

    def _build_fallback_narrative(
        self,
        acct: str,
        amt_str: str,
        channel: str,
        action: str,
        combined_risk: float,
        factors: str,
        rebuttal: str,
        coercion_cues: list[str] | None,
        mandate_violations: list[str] | None,
    ) -> str:
        if action == "INTERVENE_COERCION":
            cues_txt = ", ".join(coercion_cues or ["active phone call", "pasted new beneficiary"])
            return (
                f"COGNITIVE SPEED-BUMP ({acct}): Hold {amt_str} wire for 180s cooling-off. "
                f"Detected scam coercion cues ({cues_txt}); legitimate tax/bank staff never ask you "
                f"to move funds while on an active call."
            )
        if mandate_violations:
            return (
                f"KYA MANDATE SAR ({acct}): Blocked delegated AI agent transaction ({amt_str}) due to "
                f"signed policy breach ({', '.join(mandate_violations)}). {factors}."
            )
        if action == "STEP_UP":
            return (
                f"GREY-ZONE ESCALATION ({acct}): Challenging {channel} ({amt_str}, risk={combined_risk:.2f}) "
                f"via WebAuthn passkey. Signals=[{factors}]; Exculpatory=[{rebuttal}]."
            )
        return (
            f"FINCEN SAR SUMMARY ({acct}): Blocked {channel} ({amt_str}, risk={combined_risk:.2f}). "
            f"Corroboration: {factors}."
        )

    def get_stats(self) -> dict[str, Any]:
        rate = (self.invocations / max(1, self.total_events_seen)) * 100.0
        return {
            "invocations": self.invocations,
            "total_events_seen": self.total_events_seen,
            "invocation_rate_pct": round(rate, 2),
            "live_api_calls": self.live_api_calls,
            "fallback_calls": self.fallback_calls,
            "active_provider": self._active_provider(),
        }
