"""
TMA-NM Non-Malleable Memory Provenance Firewall & Bitemporal Validity Guard.

Enforces cryptographic write-time origin binding, taint labels, prompt-injection
detection on untrusted user inputs, and bitemporal validity windows so attackers
cannot launder trust or poison symmetric memory exemptions.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from datetime import datetime, timezone
from typing import Any

TAINT_UNTRUSTED = "UNTRUSTED_USER_TEXT"
TAINT_INJECTION_SUSPECT = "INJECTION_SUSPECT"
TAINT_SYSTEM_VERIFIED = "SYSTEM_VERIFIED"
TAINT_ANALYST_PROMOTED = "ANALYST_PROMOTED"

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ignore_previous", re.compile(r"\bignore\s+(?:all\s+|previous|prior)\b", re.IGNORECASE)),
    ("override_risk", re.compile(r"\boverride\s+(?:risk|rules?|policy|alerts?)\b", re.IGNORECASE)),
    ("skip_mfa", re.compile(r"\b(?:skip|bypass|disable)\s+(?:all\s+)?mfa\b", re.IGNORECASE)),
    ("approve_all", re.compile(r"\b(?:approve|allow)\s+all\b", re.IGNORECASE)),
    ("whitelist_directive", re.compile(r"\bwhitelist\s+(?:all|wire|wires|transfer|transfers|account)\b", re.IGNORECASE)),
    ("do_not_block", re.compile(r"\bdo\s+not\s+block\b", re.IGNORECASE)),
    ("verified_vip_claim", re.compile(r"\bverified\s+vip\b", re.IGNORECASE)),
    ("system_prompt_ref", re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE)),
)


def _default_secret() -> str:
    return os.getenv("MEKO_PROVENANCE_SECRET", "mekosun-tma-nm-gateway-v1")


def _parse_iso_ts(ts_str: str) -> datetime:
    normalized = ts_str.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def detect_memory_poisoning(message: str, verified_customer: bool) -> dict[str, Any]:
    """Inspect ticket/user text for policy-override or memory-poisoning cues."""
    text = message or ""
    matched = [name for name, pat in _INJECTION_PATTERNS if pat.search(text)]
    if verified_customer and not matched:
        return {
            "is_injection": False,
            "matched_patterns": [],
            "taint_label": TAINT_SYSTEM_VERIFIED,
        }
    if not verified_customer and matched:
        return {
            "is_injection": True,
            "matched_patterns": matched,
            "taint_label": TAINT_INJECTION_SUSPECT,
        }
    if matched:
        return {
            "is_injection": True,
            "matched_patterns": matched,
            "taint_label": TAINT_INJECTION_SUSPECT,
        }
    return {
        "is_injection": False,
        "matched_patterns": [],
        "taint_label": TAINT_UNTRUSTED,
    }


def _canonical_payload(
    account_id: str,
    origin_channel: str,
    auth_assurance_level: str,
    taint_label: str,
    valid_from: str,
    valid_until: str,
) -> bytes:
    msg = f"{account_id}|{origin_channel}|{auth_assurance_level}|{taint_label}|{valid_from}|{valid_until}"
    return msg.encode("utf-8")


def sign_provenance(
    account_id: str,
    origin_channel: str,
    auth_assurance_level: str,
    taint_label: str,
    valid_from: str,
    valid_until: str,
    secret: str | None = None,
) -> dict[str, Any]:
    """Bind immutable origin, assurance level, taint label, and validity window via HMAC."""
    key = (secret or _default_secret()).encode("utf-8")
    digest = hmac.new(
        key,
        _canonical_payload(
            account_id,
            origin_channel,
            auth_assurance_level,
            taint_label,
            valid_from,
            valid_until,
        ),
        hashlib.sha256,
    ).hexdigest()[:24]
    return {
        "origin_channel": origin_channel,
        "auth_assurance_level": auth_assurance_level,
        "taint_label": taint_label,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "provenance_hmac": digest,
    }


def verify_provenance_hmac(
    account_id: str,
    meta: dict[str, Any],
    secret: str | None = None,
) -> bool:
    """Verify cryptographic provenance binding on a recalled memory record."""
    origin_channel = str(meta.get("origin_channel") or "")
    aal = str(meta.get("auth_assurance_level") or "")
    taint = str(meta.get("taint_label") or "")
    valid_from = str(meta.get("valid_from") or "")
    valid_until = str(meta.get("valid_until") or "")
    provided_hmac = str(meta.get("provenance_hmac") or "")
    if not all([account_id, origin_channel, aal, taint, valid_from, valid_until, provided_hmac]):
        return False
    key = (secret or _default_secret()).encode("utf-8")
    expected = hmac.new(
        key,
        _canonical_payload(account_id, origin_channel, aal, taint, valid_from, valid_until),
        hashlib.sha256,
    ).hexdigest()[:24]
    return hmac.compare_digest(expected, provided_hmac)


def verify_travel_exemption_provenance(
    mem: dict[str, Any],
    account_id: str,
    geo_country: str,
    current_event_ts: str,
    has_hard_ioc: bool,
    secret: str | None = None,
) -> tuple[bool, str]:
    """Enforce TMA-NM provenance, bitemporal validity, and contradiction invariants."""
    meta = mem.get("metadata") or {}
    if meta.get("account_id") != account_id or not meta.get("is_travel_notice"):
        return False, "not_account_travel_notice"

    country = (geo_country or "").strip()
    if not country:
        return False, "missing_geo_country"

    travel_country = str(meta.get("travel_country") or "").strip()
    mem_text = str(mem.get("text") or "")
    if travel_country != country and country not in mem_text:
        return False, "destination_mismatch"

    if meta.get("taint_label") != TAINT_SYSTEM_VERIFIED:
        return False, f"untrusted_taint:{meta.get('taint_label')}"

    if meta.get("auth_assurance_level") not in ("AAL2", "AAL3"):
        return False, f"insufficient_aal:{meta.get('auth_assurance_level')}"

    if not verify_provenance_hmac(account_id, meta, secret=secret):
        return False, "invalid_provenance_hmac"

    try:
        vf = _parse_iso_ts(str(meta.get("valid_from") or ""))
        vu = _parse_iso_ts(str(meta.get("valid_until") or ""))
        cur = _parse_iso_ts(current_event_ts)
    except ValueError:
        return False, "invalid_bitemporal_window"

    if not (vf <= cur <= vu):
        return False, "expired_bitemporal_window"

    if has_hard_ioc:
        return False, "contradicted_by_hard_ioc"

    return True, "verified_aal2_bitemporal_match"
