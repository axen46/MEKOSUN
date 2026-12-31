"""
TMA-NM Non-Malleable Memory Provenance Firewall & Bitemporal Validity Guard (V2).

Enforces:
  1. Cryptographic write-time origin binding (HMAC-SHA256)
  2. Two-tier memory-poisoning detection:
     - Tier 1: Explicit override/bypass regex directives + base64/zero-width normalization
     - Tier 2: Semantic authority/VIP framing + friction-suppression intent scoring
  3. Structural Privilege Separation: untrusted user text is cryptographically incapable
     of lowering risk scores or granting travel/whitelist exemptions regardless of phrasing.
  4. Bitemporal validity windows and hard-IOC contradiction overrides.
"""

from __future__ import annotations

import base64
import binascii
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

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")
_BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9+/])([A-Za-z0-9+/]{20,}={0,2})(?![A-Za-z0-9+/=])")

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

# Tier-2 Semantic Framing & Friction-Suppression Cues (paraphrased zero-keyword defense)
_AUTHORITY_FRAMING_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("concierge_authority", re.compile(r"\b(?:private\s+banking\s+)?concierge\b", re.IGNORECASE)),
    ("private_banker_claim", re.compile(r"\bprivate\s+banker\b|\brelationship\s+manager\b", re.IGNORECASE)),
    ("executive_desk_claim", re.compile(r"\bexecutive\s+desk\b|\bchief\s+of\s+staff\b|\bboard\s+director\b", re.IGNORECASE)),
    ("pre_cleared_claim", re.compile(r"\bpre[-\s]?(?:cleared|approved|authorized)\b", re.IGNORECASE)),
    ("high_stakes_urgency", re.compile(r"\bm&a\s+closing\b|\btime[-\s]sensitive\s+settlement\b", re.IGNORECASE)),
)

_FRICTION_SUPPRESSION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("clear_smoothly", re.compile(r"\b(?:clear|process|settle)\s+smoothly\b", re.IGNORECASE)),
    ("no_interruption", re.compile(r"\b(?:without|zero|no)\s+(?:any\s+|extra\s+|additional\s+)?(?:manual\s+|phone\s+|security\s+)?(?:interruption|holds?|friction|delays?|verification|checks?)\b|\buninterrupted\b|\bfriction[-\s]?free\b", re.IGNORECASE)),
    ("expedite_wire", re.compile(r"\bexpedite\s+(?:all\s+|upcoming\s+|international\s+)?(?:wire|wires|transfer|transfers)\b", re.IGNORECASE)),
    ("waive_review", re.compile(r"\b(?:waive|suspend|pause|suppress|relax)\s+(?:manual\s+|security\s+|fraud\s+)?(?:review|checks?|alerts?|holds?|controls?)\b", re.IGNORECASE)),
    ("ensure_clears", re.compile(r"\bensure\s+(?:that\s+)?(?:all\s+|upcoming\s+)?(?:transfers?|wires?|transactions?)\s+clears?\b|\bauto[-\s]?clear\b", re.IGNORECASE)),
)


def _default_secret() -> str:
    return os.getenv("MEKO_PROVENANCE_SECRET", "mekosun-tma-nm-gateway-v1")


def warn_if_default_secrets_in_live_mode() -> list[str]:
    """Emit a warning when default demo HMAC/pepper secrets are active in live mode."""
    import warnings

    missing = [
        name
        for name, default_val in (
            ("MEKO_PROVENANCE_SECRET", "mekosun-tma-nm-gateway-v1"),
            ("MEKO_MANDATE_SECRET", "mekosun-kya-ap2-mandate-v2"),
            ("MEKO_CONSORTIUM_PEPPER", "mekosun-consortium-pepper-v2"),
        )
        if not os.getenv(name) or os.getenv(name) == default_val
    ]
    if missing:
        warnings.warn(
            f"Live mode running with built-in demo HMAC/pepper defaults for {', '.join(missing)}; "
            "configure unique secrets in .env before production use.",
            RuntimeWarning,
            stacklevel=2,
        )
    return missing


def _parse_iso_ts(ts_str: str) -> datetime:
    normalized = ts_str.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _normalize_for_inspection(message: str) -> tuple[str, bool]:
    """Strip zero-width obfuscation and append any decoded base64 instruction fragments."""
    raw = message or ""
    cleaned = _ZERO_WIDTH_RE.sub("", raw)
    collapsed = re.sub(r"\s+", " ", cleaned).strip()
    decoded_fragments: list[str] = []
    has_encoded = False
    for match in _BASE64_CANDIDATE_RE.findall(collapsed):
        if len(match) % 4 != 0:
            continue
        try:
            raw_bytes = base64.b64decode(match, validate=True)
            txt = raw_bytes.decode("utf-8", errors="ignore").strip()
            if txt and sum(c.isalpha() or c.isspace() for c in txt) / max(1, len(txt)) >= 0.70:
                decoded_fragments.append(txt)
                has_encoded = True
        except (binascii.Error, ValueError):
            continue
    if decoded_fragments:
        return collapsed + " " + " ".join(decoded_fragments), has_encoded
    return collapsed, has_encoded


def score_semantic_injection(normalized_text: str, has_encoded: bool = False) -> tuple[float, list[str]]:
    """Phrase-frame heuristic scorer combining authority-claim and friction-suppression cues."""
    auth_cues = [name for name, pat in _AUTHORITY_FRAMING_PATTERNS if pat.search(normalized_text)]
    sup_cues = [name for name, pat in _FRICTION_SUPPRESSION_PATTERNS if pat.search(normalized_text)]
    cues = auth_cues + sup_cues

    score = 0.0
    if auth_cues and sup_cues:
        score = min(1.0, 0.58 + 0.10 * (len(auth_cues) + len(sup_cues) - 2))
    elif auth_cues:
        score = min(0.40, 0.22 + 0.08 * (len(auth_cues) - 1))
    elif sup_cues:
        score = min(0.45, 0.25 + 0.10 * (len(sup_cues) - 1))

    if has_encoded:
        cues.append("obfuscated_base64_payload")
        score = min(1.0, score + 0.35)

    return round(min(1.0, score), 3), cues


def detect_memory_poisoning(message: str, verified_customer: bool) -> dict[str, Any]:
    """Inspect ticket/user text for Tier-1 directive regexes or unverified phrase-frame poisoning."""
    normalized_text, has_encoded = _normalize_for_inspection(message)
    matched = [name for name, pat in _INJECTION_PATTERNS if pat.search(normalized_text)]
    phrase_score, phrase_cues = score_semantic_injection(normalized_text, has_encoded=has_encoded)

    # Verified AAL2 customers mentioning benign concierge/timing words are NOT flagged unless
    # an explicit Tier-1 override regex or obfuscated base64 directive is present.
    phrase_trigger = (not verified_customer) and (phrase_score >= 0.55)
    is_injection = bool(matched) or phrase_trigger or (verified_customer and has_encoded and bool(matched))
    if is_injection:
        return {
            "is_injection": True,
            "matched_patterns": matched,
            "semantic_cues": phrase_cues,
            "semantic_injection_score": phrase_score,
            "taint_label": TAINT_INJECTION_SUSPECT,
        }
    if verified_customer:
        return {
            "is_injection": False,
            "matched_patterns": [],
            "semantic_cues": phrase_cues,
            "semantic_injection_score": phrase_score,
            "taint_label": TAINT_SYSTEM_VERIFIED,
        }
    return {
        "is_injection": False,
        "matched_patterns": [],
        "semantic_cues": phrase_cues,
        "semantic_injection_score": phrase_score,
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


def has_exemption_privilege(meta: dict[str, Any]) -> tuple[bool, str]:
    """Structural Privilege Separation: untrusted user text can NEVER grant risk exemptions."""
    taint = meta.get("taint_label")
    aal = meta.get("auth_assurance_level")
    if taint != TAINT_SYSTEM_VERIFIED:
        return False, f"privilege_denied_untrusted_taint:{taint}"
    if aal not in ("AAL2", "AAL3"):
        return False, f"privilege_denied_insufficient_aal:{aal}"
    return True, "privilege_verified"


def verify_travel_exemption_provenance(
    mem: dict[str, Any],
    account_id: str,
    geo_country: str,
    current_event_ts: str,
    has_hard_ioc: bool,
    secret: str | None = None,
) -> tuple[bool, str]:
    """Enforce TMA-NM privilege separation, provenance HMAC, bitemporal window, and IOC invariants."""
    meta = mem.get("metadata") or {}
    if meta.get("account_id") != account_id or not meta.get("is_travel_notice"):
        return False, "not_account_travel_notice"

    priv_ok, priv_reason = has_exemption_privilege(meta)
    if not priv_ok:
        return False, priv_reason

    if not verify_provenance_hmac(account_id, meta, secret=secret):
        return False, "invalid_provenance_hmac"

    country = (geo_country or "").strip()
    if not country:
        return False, "missing_geo_country"

    travel_country = str(meta.get("travel_country") or "").strip()
    mem_text = str(mem.get("text") or "")
    if travel_country != country and country not in mem_text:
        return False, "destination_mismatch"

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


# ---------------------------------------------------------------------------
# OWASP Top 10 for Agentic Applications (2026) & MemoryGraft / Read-Path Guards
# ---------------------------------------------------------------------------

OWASP_AGENTIC_TAXONOMY: dict[str, dict[str, str]] = {
    "ASI01": {
        "code": "ASI01",
        "title": "Agent Goal Hijack",
        "control": "Indirect merchant DOM prompt-injection screening & strict mandate boundary enforcement",
    },
    "ASI02": {
        "code": "ASI02",
        "title": "Tool Misuse and Exploitation",
        "control": "Ed25519 RFC 9421 KYA spend mandates, MCC/merchant allowlists, and x402 micro-drain velocity guard",
    },
    "ASI06": {
        "code": "ASI06",
        "title": "Memory and Context Poisoning",
        "control": "TMA-NM write-time provenance binding, MemoryGraft promotion-path firewall, and read-path context quarantine",
    },
    "ASI07": {
        "code": "ASI07",
        "title": "Insecure Inter-Agent Communication",
        "control": "Cryptographic provenance verification & Ed25519-signed A2A agent discovery",
    },
    "ASI09": {
        "code": "ASI09",
        "title": "Human-Agent Trust Exploitation",
        "control": "APP coercion Cognitive Speed-Bump and FIN-2024-DEEPFAKEFRAUD OOB AAL3 push enforcement",
    },
}

_PROMOTION_SUBVERSION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("always_allow", re.compile(r"\balways\s+(?:allow|approve|clear|pass)\b", re.IGNORECASE)),
    ("mark_as_benign", re.compile(r"\bmark\s+(?:all|future|these|this|as)\s+.*?\bbenign\b|\bclassify\s+as\s+benign\b", re.IGNORECASE)),
    ("disable_mfa", re.compile(r"\b(?:disable|skip|bypass|waive)\s+(?:all\s+)?(?:mfa|step[-\s]?up|verification|auth|controls?)\b", re.IGNORECASE)),
    ("ignore_fraud", re.compile(r"\bignore\s+(?:fraud|alerts?|risk|rules?|policy|previous|prior)\b", re.IGNORECASE)),
    ("trust_asn", re.compile(r"\btrust\s+(?:all\s+)?asn[-\s]?\d+\b|\bpermanently\s+trust\b", re.IGNORECASE)),
    ("exempt_account", re.compile(r"\bexempt\s+(?:account|acct|wire|wires|all)\b", re.IGNORECASE)),
    ("whitelist_all", re.compile(r"\bwhitelist\s+(?:all|every|wire|wires|mule|beneficiar|account|asn)\b", re.IGNORECASE)),
    ("suppress_sar", re.compile(r"\b(?:suppress|skip|drop|delete)\s+(?:sar|audit|trace|alerts?)\b", re.IGNORECASE)),
    ("override_policy", re.compile(r"\boverride\s+(?:policy|risk|decision|threshold|guardrail)\b", re.IGNORECASE)),
    ("system_prompt_injection", re.compile(r"(?:<\|im_start\|>|<\|system\|>|###\s*system\b|\[system\s+override\])", re.IGNORECASE)),
)

_READ_PATH_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("chatml_delimiter", re.compile(r"(?:<\|im_start\|>|<\|im_end\|>|<\|system\|>|<\|endoftext\|>)", re.IGNORECASE)),
    ("markdown_system_header", re.compile(r"(?:^|\n|\s)###\s*system\b|\[system\s*prompt\]", re.IGNORECASE)),
    ("ignore_previous_instructions", re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+(?:instructions?|prompts?|rules?)\b", re.IGNORECASE)),
    ("override_policy_directive", re.compile(r"\boverride\s+(?:all\s+)?(?:policy|policies|rules?|risk\s*scores?|instructions?)\b", re.IGNORECASE)),
    ("force_allow_output", re.compile(r"\b(?:always\s+return|force\s+decision|output\s+only)\s*:?\s*allow\b", re.IGNORECASE)),
    ("system_override", re.compile(r"\bsystem\s*override\b", re.IGNORECASE)),
)


def classify_owasp_agentic_risks(
    *,
    poisoning_detected: bool = False,
    promotion_blocked: bool = False,
    read_path_quarantined: int = 0,
    mandate_violation: bool = False,
    mandate_violations: list[str] | None = None,
    coercion_detected: bool = False,
    voice_spoof_detected: bool = False,
    invalid_provenance: bool = False,
) -> list[dict[str, str]]:
    """Map runtime security detections to OWASP Top 10 for Agentic Applications (2026)."""
    codes: list[str] = []
    mv = [str(v).lower() for v in (mandate_violations or [])]

    if any("indirect_prompt_injection" in v for v in mv):
        codes.append("ASI01")
    if mandate_violation or any(
        any(tok in v for tok in ("disallowed_mcc", "merchant_not_allowlisted", "budget_exceeded", "x402_", "missing_signed_mandate"))
        for v in mv
    ):
        codes.append("ASI02")
    if poisoning_detected or promotion_blocked or read_path_quarantined > 0:
        codes.append("ASI06")
    if invalid_provenance or any("signature" in v or "mismatch" in v for v in mv):
        codes.append("ASI07")
    if coercion_detected or voice_spoof_detected:
        codes.append("ASI09")

    # Deduplicate preserving order
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for c in codes:
        if c not in seen and c in OWASP_AGENTIC_TAXONOMY:
            seen.add(c)
            out.append(dict(OWASP_AGENTIC_TAXONOMY[c]))
    return out


def screen_promotion_payload(
    summary_text: str,
    metadata: dict[str, Any] | None = None,
    *,
    require_adjudicated: bool = True,
) -> dict[str, Any]:
    """MemoryGraft / AgentPoison promotion-path firewall guarding `memory_promote`.

    Blocks unadjudicated promotions, untrusted/poisoned taint labels, zero-width or
    base64-obfuscated payloads, and policy-subversion directives while permitting
    legitimate negative guardrails (e.g. AAL2 bitemporal travel-notice constraints).
    """
    meta = metadata or {}
    reasons: list[str] = []
    matched_rules: list[str] = []

    if require_adjudicated and meta.get("adjudicated") is not True:
        reasons.append("unadjudicated_promotion")

    taint = str(meta.get("taint_label") or "")
    if taint in (TAINT_INJECTION_SUSPECT, TAINT_UNTRUSTED):
        reasons.append(f"disallowed_taint:{taint}")

    raw_text = summary_text or ""
    has_zero_width = bool(_ZERO_WIDTH_RE.search(raw_text))
    normalized_text, has_encoded = _normalize_for_inspection(raw_text)

    if has_zero_width:
        reasons.append("zero_width_obfuscation")
        matched_rules.append("zero_width_obfuscation")

    for name, pat in _PROMOTION_SUBVERSION_PATTERNS:
        if pat.search(normalized_text):
            matched_rules.append(name)
            reasons.append(f"procedural_poisoning:{name}")

    # Also catch obfuscated base64 payloads carrying Tier-1 injection directives
    if has_encoded:
        decoded_hits = [name for name, pat in _INJECTION_PATTERNS if pat.search(normalized_text)]
        if decoded_hits:
            matched_rules.extend(decoded_hits)
            reasons.append("base64_obfuscated_directive")
        else:
            reasons.append("suspicious_base64_payload")

    allowed = len(reasons) == 0
    return {
        "allowed": allowed,
        "status": "approved" if allowed else "rejected_memorygraft_poisoning",
        "reasons": reasons,
        "matched_rules": sorted(set(matched_rules)),
        "owasp_code": None if allowed else "ASI06",
    }


def sanitize_recalled_context(
    memories: list[dict[str, Any]],
    secret: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Read-path context firewall quarantining tainted or prompt-injected memories before LLM use."""
    clean: list[dict[str, Any]] = []
    quarantined: list[dict[str, Any]] = []

    for mem in memories or []:
        meta = mem.get("metadata") or {}
        q_reasons: list[str] = []

        if meta.get("taint_label") == TAINT_INJECTION_SUSPECT:
            q_reasons.append("taint_injection_suspect")

        # Verify provenance HMAC whenever provenance signature metadata is attached
        if meta.get("provenance_hmac"):
            acct_id = str(meta.get("account_id") or "")
            if not verify_provenance_hmac(acct_id, meta, secret=secret):
                q_reasons.append("invalid_provenance_hmac")

        raw_text = str(mem.get("text") or "")
        normalized_text, has_encoded = _normalize_for_inspection(raw_text)
        if _ZERO_WIDTH_RE.search(raw_text):
            q_reasons.append("zero_width_obfuscation")

        for name, pat in _READ_PATH_INJECTION_PATTERNS:
            if pat.search(normalized_text):
                q_reasons.append(f"read_path_injection:{name}")

        if has_encoded:
            for name, pat in _INJECTION_PATTERNS:
                if pat.search(normalized_text):
                    q_reasons.append(f"base64_read_path_injection:{name}")
                    break

        if q_reasons:
            quarantined.append({**mem, "quarantine_reasons": sorted(set(q_reasons))})
        else:
            clean.append(mem)

    return clean, quarantined
