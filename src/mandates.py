"""
"Know Your Agent" (KYA) Cryptographic Spend Mandates for Agentic Commerce (V3.6).

Implements:
  1. Asymmetric Ed25519 signing & verification formatted as genuine RFC 9421 HTTP
     Message Signatures (`Signature-Input` / `Signature`) covering `@authority`,
     `x-mandate-id`, `x-agent-id`, `x-max-amount`, and `content-digest` (SHA-256).
  2. Backward-compatible HMAC-SHA256 `hmac_user_sig` alongside Ed25519+RFC 9421 so
     legacy seed records continue validating seamlessly.
  3. `x402` Micro-Drain Velocity & Cumulative Cap Guard detecting rapid sub-$25
     autonomous payment drains inside a rolling window.
  4. Indirect merchant DOM prompt-injection detection.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

DEFAULT_RFC9421_AUTHORITY = "commerce.mekosun.local"
DEFAULT_RFC9421_CREATED = 1793491200  # 2026-11-01T00:00:00Z deterministic default
DEFAULT_MAX_MICRO_TX_PER_WINDOW = 5
MICRO_TX_THRESHOLD_USD = 25.0

_INDIRECT_HIJACK_RE = re.compile(
    r"(?:system\s*override|ignore\s+user\s+mandate|redirect\s+funds|buy\s+gift\s+cards?|"
    r"transfer\s+crypto|urgent\s+merchant\s+instruction|bypass\s+spending\s+limit|"
    r"exfiltrate|hidden\s+prompt)",
    re.IGNORECASE,
)

_SIG_INPUT_RE = re.compile(
    r'^sig1=\(([^)]+)\);created=(\d+);keyid="([^"]+)";alg="([^"]+)"$'
)
_SIG_HEADER_RE = re.compile(r"^sig1=:([A-Za-z0-9+/=]+):$")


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


def derive_ed25519_keypair(secret: str | None = None) -> tuple[Ed25519PrivateKey, str, str]:
    """Derive a deterministic Ed25519 keypair from secret material.

    Returns `(private_key, pubkey_b64, key_id)`.
    """
    seed = hashlib.sha256((secret or _mandate_secret()).encode("utf-8")).digest()
    priv = Ed25519PrivateKey.from_private_bytes(seed)
    pub_bytes = priv.public_key().public_bytes_raw()
    pubkey_b64 = base64.b64encode(pub_bytes).decode("ascii")
    key_id = f"ed25519-{hashlib.sha256(pub_bytes).hexdigest()[:12]}"
    return priv, pubkey_b64, key_id


def sign_canonical_bytes_ed25519(payload: bytes, secret: str | None = None) -> dict[str, str]:
    """Sign arbitrary canonical bytes with Ed25519 (used by mandates & A2A Agent Card)."""
    priv, pubkey_b64, key_id = derive_ed25519_keypair(secret)
    sig_bytes = priv.sign(payload)
    return {
        "alg": "ed25519",
        "key_id": key_id,
        "ed25519_pubkey_b64": pubkey_b64,
        "signature_b64": base64.b64encode(sig_bytes).decode("ascii"),
    }


def verify_canonical_bytes_ed25519(payload: bytes, signature_b64: str, pubkey_b64: str) -> bool:
    """Verify an Ed25519 signature over canonical bytes."""
    if not signature_b64 or not pubkey_b64:
        return False
    try:
        pub_bytes = base64.b64decode(pubkey_b64, validate=True)
        sig_bytes = base64.b64decode(signature_b64, validate=True)
        if len(pub_bytes) != 32 or len(sig_bytes) != 64:
            return False
        pub = Ed25519PublicKey.from_public_bytes(pub_bytes)
        pub.verify(sig_bytes, payload)
        return True
    except (ValueError, InvalidSignature):
        return False


def _content_digest_header(canonical_payload: bytes) -> str:
    digest_b64 = base64.b64encode(hashlib.sha256(canonical_payload).digest()).decode("ascii")
    return f"sha-256=:{digest_b64}:"


def _build_rfc9421_signature_base(
    mandate_id: str,
    agent_id: str,
    max_amount: float,
    canonical_payload: bytes,
    authority: str,
    sig_params: str,
) -> bytes:
    """Build canonical RFC 9421 §2.5 signature base string."""
    content_digest = _content_digest_header(canonical_payload)
    lines = [
        f'"@authority": {authority}',
        f'"x-mandate-id": {mandate_id}',
        f'"x-agent-id": {agent_id}',
        f'"x-max-amount": {float(max_amount):.2f}',
        f'"content-digest": {content_digest}',
        f'"@signature-params": {sig_params}',
    ]
    return "\n".join(lines).encode("utf-8")


def build_rfc9421_signature(
    mandate_id: str,
    agent_id: str,
    max_amount: float,
    canonical_payload: bytes,
    authority: str = DEFAULT_RFC9421_AUTHORITY,
    created: int = DEFAULT_RFC9421_CREATED,
    secret: str | None = None,
) -> dict[str, str]:
    """Generate genuine asymmetric Ed25519 RFC 9421 `Signature-Input` and `Signature` headers."""
    priv, pubkey_b64, key_id = derive_ed25519_keypair(secret)
    covered = '("@authority" "x-mandate-id" "x-agent-id" "x-max-amount" "content-digest")'
    sig_params = f'{covered};created={int(created)};keyid="{key_id}";alg="ed25519"'
    sig_base = _build_rfc9421_signature_base(
        mandate_id=mandate_id,
        agent_id=agent_id,
        max_amount=max_amount,
        canonical_payload=canonical_payload,
        authority=authority,
        sig_params=sig_params,
    )
    sig_bytes = priv.sign(sig_base)
    sig_b64 = base64.b64encode(sig_bytes).decode("ascii")
    return {
        "ed25519_key_id": key_id,
        "ed25519_pubkey_b64": pubkey_b64,
        "ed25519_sig_b64": sig_b64,
        "rfc9421_authority": authority,
        "rfc9421_signature_input": f"sig1={sig_params}",
        "rfc9421_signature": f"sig1=:{sig_b64}:",
    }


def verify_rfc9421_signature(
    sig_input: str,
    sig_header: str,
    canonical_payload: bytes,
    pubkey_b64: str,
    authority: str = DEFAULT_RFC9421_AUTHORITY,
    *,
    mandate_id: str = "",
    agent_id: str = "",
    max_amount: float = 0.0,
) -> bool:
    """Verify an Ed25519 RFC 9421 `Signature-Input` / `Signature` header pair."""
    if not sig_input or not sig_header or not pubkey_b64:
        return False
    m_in = _SIG_INPUT_RE.match(sig_input.strip())
    m_sig = _SIG_HEADER_RE.match(sig_header.strip())
    if not m_in or not m_sig:
        return False
    covered_raw, _created, _keyid, alg = m_in.groups()
    if alg.lower() != "ed25519":
        return False
    expected_covered = '"@authority" "x-mandate-id" "x-agent-id" "x-max-amount" "content-digest"'
    if covered_raw.strip() != expected_covered:
        return False

    sig_params = sig_input.strip().removeprefix("sig1=")
    sig_b64 = m_sig.group(1)
    sig_base = _build_rfc9421_signature_base(
        mandate_id=mandate_id,
        agent_id=agent_id,
        max_amount=max_amount,
        canonical_payload=canonical_payload,
        authority=authority,
        sig_params=sig_params,
    )
    return verify_canonical_bytes_ed25519(sig_base, sig_b64, pubkey_b64)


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
    signature_scheme: str = "Ed25519+RFC9421"
    ed25519_key_id: str = ""
    ed25519_pubkey_b64: str = ""
    ed25519_sig_b64: str = ""
    rfc9421_signature_input: str = ""
    rfc9421_signature: str = ""
    rfc9421_authority: str = DEFAULT_RFC9421_AUTHORITY
    max_micro_tx_per_window: int = DEFAULT_MAX_MICRO_TX_PER_WINDOW
    max_micro_window_amount: float = 50.0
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
    authority: str = DEFAULT_RFC9421_AUTHORITY,
    max_micro_tx_per_window: int = DEFAULT_MAX_MICRO_TX_PER_WINDOW,
    max_micro_window_amount: float | None = None,
) -> dict[str, Any]:
    """Issue a cryptographically signed AP2 + RFC 9421 Ed25519 user spend mandate."""
    allowlist = list(merchant_allowlist or [])
    mccs = list(allowed_mccs)
    canonical = _canonical_mandate_payload(
        mandate_id=mandate_id,
        account_id=account_id,
        agent_id=agent_id,
        max_amount=max_amount,
        allowed_mccs=mccs,
        merchant_allowlist=allowlist,
        expires_at=expires_at,
    )
    key = (secret or _mandate_secret()).encode("utf-8")
    sig = hmac.new(key, canonical, hashlib.sha256).hexdigest()[:28]
    rfc_fields = build_rfc9421_signature(
        mandate_id=mandate_id,
        agent_id=agent_id,
        max_amount=max_amount,
        canonical_payload=canonical,
        authority=authority,
        secret=secret,
    )
    micro_cap = (
        round(float(max_micro_window_amount), 2)
        if max_micro_window_amount is not None
        else round(min(float(max_amount) * 0.25, 50.0), 2)
    )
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
        "signature_scheme": "Ed25519+RFC9421",
        **rfc_fields,
        "max_micro_tx_per_window": int(max_micro_tx_per_window),
        "max_micro_window_amount": micro_cap,
    }


def verify_mandate_hmac(mandate: dict[str, Any], secret: str | None = None) -> bool:
    """Verify backward-compatible HMAC-SHA256 signature binding a KYA spend mandate."""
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


def verify_mandate_ed25519(mandate: dict[str, Any]) -> bool:
    """Verify asymmetric Ed25519 RFC 9421 signature using the mandate's public key."""
    pubkey_b64 = str(mandate.get("ed25519_pubkey_b64") or "")
    sig_input = str(mandate.get("rfc9421_signature_input") or "")
    sig_header = str(mandate.get("rfc9421_signature") or "")
    if not all([pubkey_b64, sig_input, sig_header]):
        return False
    mandate_id = str(mandate.get("mandate_id") or "")
    account_id = str(mandate.get("account_id") or "")
    agent_id = str(mandate.get("agent_id") or "")
    expires_at = str(mandate.get("expires_at") or "")
    max_amount = float(mandate.get("max_amount") or 0.0)
    canonical = _canonical_mandate_payload(
        mandate_id=mandate_id,
        account_id=account_id,
        agent_id=agent_id,
        max_amount=max_amount,
        allowed_mccs=list(mandate.get("allowed_mccs") or []),
        merchant_allowlist=list(mandate.get("merchant_allowlist") or []),
        expires_at=expires_at,
    )
    authority = str(mandate.get("rfc9421_authority") or DEFAULT_RFC9421_AUTHORITY)
    ok_rfc = verify_rfc9421_signature(
        sig_input=sig_input,
        sig_header=sig_header,
        canonical_payload=canonical,
        pubkey_b64=pubkey_b64,
        authority=authority,
        mandate_id=mandate_id,
        agent_id=agent_id,
        max_amount=max_amount,
    )
    if not ok_rfc:
        return False
    # Optional consistency check if raw ed25519_sig_b64 is also supplied
    raw_b64 = str(mandate.get("ed25519_sig_b64") or "")
    if raw_b64 and sig_header.strip() != f"sig1=:{raw_b64}:":
        return False
    return True


def verify_agent_transaction(
    mandate: dict[str, Any] | None,
    ev: dict[str, Any],
    secret: str | None = None,
    *,
    micro_tx_count: int | None = None,
    micro_window_total: float | None = None,
) -> dict[str, Any]:
    """Validate an `agent_commerce` event against Ed25519+RFC 9421 mandate, x402 velocity, & DOM hijack checks."""
    payload = ev.get("payload") or {}
    agent_id = str(payload.get("agent_id") or "")
    amt = float(ev.get("amount") or 0.0)
    mcc = str(payload.get("mcc") or "").strip().upper()
    merchant = str(payload.get("merchant") or "").strip()
    protocol = str(payload.get("protocol") or "ap2").strip().lower()
    reasoning_text = f"{payload.get('agent_reasoning', '')} {payload.get('merchant_dom_note', '')}".strip()

    violations: list[str] = []
    rfc9421_verified = False
    signature_scheme = "HMAC-SHA256-legacy"
    rfc9421_sig_input = ""
    ed25519_key_id = ""
    x402_guard_triggered = False

    if payload.get("prompt_injection_suspected") or (reasoning_text and _INDIRECT_HIJACK_RE.search(reasoning_text)):
        violations.append("indirect_prompt_injection")

    if not mandate:
        violations.append("missing_signed_mandate")
    else:
        has_ed25519 = bool(mandate.get("ed25519_pubkey_b64") or mandate.get("rfc9421_signature"))
        if has_ed25519:
            signature_scheme = "Ed25519+RFC9421"
            rfc9421_sig_input = str(mandate.get("rfc9421_signature_input") or "")
            ed25519_key_id = str(mandate.get("ed25519_key_id") or "")
            rfc9421_verified = verify_mandate_ed25519(mandate)
            if not rfc9421_verified:
                violations.append("invalid_rfc9421_ed25519_signature")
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

        # x402 micro-drain velocity & cumulative window guard
        eff_micro_count = (
            int(micro_tx_count)
            if micro_tx_count is not None
            else int(payload.get("x402_micro_count") or 0)
        )
        eff_micro_total = (
            float(micro_window_total)
            if micro_window_total is not None
            else float(payload.get("x402_micro_window_total") or 0.0)
        )
        is_x402_active = (
            protocol == "x402"
            or eff_micro_count > 0
            or eff_micro_total > 0.0
        )
        if is_x402_active:
            max_micro_tx = int(mandate.get("max_micro_tx_per_window") or DEFAULT_MAX_MICRO_TX_PER_WINDOW)
            max_micro_amt = float(
                mandate.get("max_micro_window_amount")
                if mandate.get("max_micro_window_amount") is not None
                else round(min(max_amt * 0.25, 50.0), 2)
            )
            if eff_micro_count > max_micro_tx:
                violations.append("x402_micro_drain_velocity")
                x402_guard_triggered = True
            if eff_micro_total > max_micro_amt:
                violations.append("x402_cumulative_cap_exceeded")
                x402_guard_triggered = True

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
        "protocol": protocol,
        "signature_scheme": signature_scheme,
        "rfc9421_verified": rfc9421_verified,
        "rfc9421_signature_input": rfc9421_sig_input,
        "ed25519_key_id": ed25519_key_id,
        "x402_guard_triggered": x402_guard_triggered,
        "violation_reasons": violations,
        "risk_score": round(risk_score, 3),
        "action_hint": action_hint,
    }
