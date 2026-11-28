"""
"Know Your Agent" (KYA) Cryptographic Spend Mandates for Agentic Commerce (V2).

Inspired by Google AP2 / Visa TAP / Mastercard Agent Pay protocols:
Binds an autonomous shopping/finance agent (`agent_id`) to a cryptographically signed
user mandate (`max_amount`, `allowed_mccs`, `merchant_allowlist`, `expires_at`) and
detects out-of-mandate purchases or indirect merchant DOM prompt-injection hijacks.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

_INDIRECT_HIJACK_RE = re.compile(
    r"(?:system\s*override|ignore\s+user\s+mandate|redirect\s+funds|buy\s+gift\s+cards?|"
    r"transfer\s+crypto|urgent\s+merchant\s+instruction|bypass\s+spending\s+limit|"
    r"exfiltrate|hidden\s+prompt)",
    re.IGNORECASE,
)


def _mandate_secret() -> str:
    return os.getenv("MEKO_MANDATE_SECRET", "mekosun-kya-ap2-mandate-v2")


def _parse_iso_ts(ts_str: str) -> datetime:
    normalized = ts_str.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@dataclass
class SpendMandate:
    mandate_id: str
    account_id: str
    agent_id: str
    max_amount: float
    allowed_mccs: list[str]
    merchant_allowlist: list[str]
    expires_at: str
    hmac_user_sig: str
    spent_amount: float = 0.0
    extra_metadata: dict[str, Any] = field(default_factory=dict)


def _canonical_mandate_payload(
    mandate_id: str,
    account_id: str,
    agent_id: str,
    max_amount: float,
    allowed_mccs: list[str],
    merchant_allowlist: list[str],
    expires_at: str,
) -> bytes:
    mccs = ",".join(sorted(m.strip().upper() for m in allowed_mccs))
    merchants = ",".join(sorted(m.strip().lower() for m in merchant_allowlist))
    raw = f"{mandate_id}|{account_id}|{agent_id}|{float(max_amount):.2f}|{mccs}|{merchants}|{expires_at}"
    return raw.encode("utf-8")


def sign_mandate(
    mandate_id: str,
    account_id: str,
    agent_id: str,
    max_amount: float,
    allowed_mccs: list[str],
    merchant_allowlist: list[str] | None,
    expires_at: str,
    secret: str | None = None,
) -> dict[str, Any]:
    """Issue a cryptographically signed AP2-style user spend mandate for an AI agent."""
    allowlist = list(merchant_allowlist or [])
    mccs = list(allowed_mccs)
    key = (secret or _mandate_secret()).encode("utf-8")
    sig = hmac.new(
        key,
        _canonical_mandate_payload(
            mandate_id=mandate_id,
            account_id=account_id,
            agent_id=agent_id,
            max_amount=max_amount,
            allowed_mccs=mccs,
            merchant_allowlist=allowlist,
            expires_at=expires_at,
        ),
        hashlib.sha256,
    ).hexdigest()[:28]
    return {
        "mandate_id": mandate_id,
        "account_id": account_id,
        "agent_id": agent_id,
        "max_amount": round(float(max_amount), 2),
        "allowed_mccs": mccs,
        "merchant_allowlist": allowlist,
        "expires_at": expires_at,
        "spent_amount": 0.0,
        "hmac_user_sig": sig,
    }


def verify_mandate_hmac(mandate: dict[str, Any], secret: str | None = None) -> bool:
    """Verify user cryptographic signature binding a KYA spend mandate."""
    mandate_id = str(mandate.get("mandate_id") or "")
    account_id = str(mandate.get("account_id") or "")
    agent_id = str(mandate.get("agent_id") or "")
    expires_at = str(mandate.get("expires_at") or "")
    sig = str(mandate.get("hmac_user_sig") or "")
    if not all([mandate_id, account_id, agent_id, expires_at, sig]):
        return False
    key = (secret or _mandate_secret()).encode("utf-8")
    expected = hmac.new(
        key,
        _canonical_mandate_payload(
            mandate_id=mandate_id,
            account_id=account_id,
            agent_id=agent_id,
            max_amount=float(mandate.get("max_amount") or 0.0),
            allowed_mccs=list(mandate.get("allowed_mccs") or []),
            merchant_allowlist=list(mandate.get("merchant_allowlist") or []),
            expires_at=expires_at,
        ),
        hashlib.sha256,
    ).hexdigest()[:28]
    return hmac.compare_digest(expected, sig)


def verify_agent_transaction(
    mandate: dict[str, Any] | None,
    ev: dict[str, Any],
    secret: str | None = None,
) -> dict[str, Any]:
    """Validate an `agent_commerce` event against its signed KYA mandate and hijack heuristics."""
    payload = ev.get("payload") or {}
    agent_id = str(payload.get("agent_id") or "")
    amt = float(ev.get("amount") or 0.0)
    mcc = str(payload.get("mcc") or "").strip().upper()
    merchant = str(payload.get("merchant") or "").strip()
    reasoning_text = f"{payload.get('agent_reasoning', '')} {payload.get('merchant_dom_note', '')}".strip()

    violations: list[str] = []

    if payload.get("prompt_injection_suspected") or (reasoning_text and _INDIRECT_HIJACK_RE.search(reasoning_text)):
        violations.append("indirect_prompt_injection")

    if not mandate:
        violations.append("missing_signed_mandate")
    else:
        if not verify_mandate_hmac(mandate, secret=secret):
            violations.append("invalid_mandate_signature")
        if str(mandate.get("account_id") or "") != str(ev.get("account_id") or ""):
            violations.append("mandate_account_mismatch")
        if str(mandate.get("agent_id") or "") != agent_id:
            violations.append("agent_id_mismatch")

        try:
            exp_dt = _parse_iso_ts(str(mandate.get("expires_at") or ""))
            ev_dt = _parse_iso_ts(str(ev.get("event_ts") or ""))
            if ev_dt > exp_dt:
                violations.append("mandate_expired")
        except ValueError:
            violations.append("invalid_mandate_expiry")

        max_amt = float(mandate.get("max_amount") or 0.0)
        spent = float(mandate.get("spent_amount") or 0.0)
        if amt > max_amt or (spent + amt) > max_amt:
            violations.append("budget_exceeded")

        allowed_mccs = {str(m).strip().upper() for m in (mandate.get("allowed_mccs") or [])}
        if allowed_mccs and mcc not in allowed_mccs:
            violations.append(f"disallowed_mcc:{mcc or 'UNKNOWN'}")

        allowlist = {str(m).strip().lower() for m in (mandate.get("merchant_allowlist") or []) if m}
        if allowlist and merchant.lower() not in allowlist:
            violations.append(f"merchant_not_allowlisted:{merchant or 'UNKNOWN'}")

    valid = len(violations) == 0
    if valid:
        risk_score = 0.06
        action_hint = "ALLOW"
    else:
        risk_score = min(0.98, 0.78 + 0.06 * len(violations))
        action_hint = "BLOCK"

    return {
        "valid": valid,
        "mandate_id": mandate.get("mandate_id") if mandate else None,
        "agent_id": agent_id,
        "violation_reasons": violations,
        "risk_score": round(risk_score, 3),
        "action_hint": action_hint,
    }
