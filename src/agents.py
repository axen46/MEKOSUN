"""
Multi-agent fraud detection system for ContextCon Challenge 03 (MEKOSUN V2):
  - 5 specialist detectors: Auth, Device, Support (+Deepfake Vishing), Tx (+APP Coercion & Consortium), KYA Agent
  - TMA-NM non-malleable provenance firewall, semantic poisoning defense & structural privilege separation
  - RiskOrchestrator over Two-Speed Hot/Warm Meko Plane + YugabyteDB 48h motifs & pgvector
  - IPCW split-conformal calibration + PSI drift monitor + bounded Tier-3 LLM Investigator
  - Closed-loop STEP_UP / Cognitive Speed-Bump simulation & delayed adjudication promotion gate
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from .conformal import ConformalCalibrator, run_devils_advocate
from .consortium import ConsortiumVault
from .llm_investigator import Tier3LLMInvestigator
from .mandates import MICRO_TX_THRESHOLD_USD, verify_agent_transaction
from .meko_client import MekoClient
from .otel_tracer import GenAIOtelExporter
from .provenance import (
    TAINT_INJECTION_SUSPECT,
    TAINT_SYSTEM_VERIFIED,
    _parse_iso_ts,
    classify_owasp_agentic_risks,
    detect_memory_poisoning,
    sanitize_recalled_context,
    screen_promotion_payload,
    sign_provenance,
    verify_travel_exemption_provenance,
)
from .yb_store import YugabyteStore

SINGLE_CHANNEL_CAP = 0.62
BLOCK_THRESHOLD = 0.72
STEP_UP_THRESHOLD = 0.45
COERCION_THRESHOLD = 0.58

_ALLOWED_PURPOSES = frozenset({"fraud_detection", "financial_crime_prevention", "aml_sar"})
_PROHIBITED_CREDIT_PURPOSES = frozenset(
    {"credit_scoring", "creditworthiness", "loan_underwriting", "credit_pricing"}
)


def enforce_eu_ai_act_purpose_lock(purpose: str = "fraud_detection") -> dict[str, Any]:
    """Enforce EU AI Act Annex III Point 5(b) fraud-only exemption purpose lock."""
    norm = (purpose or "fraud_detection").strip().lower()
    if norm in _PROHIBITED_CREDIT_PURPOSES or (norm not in _ALLOWED_PURPOSES and "credit" in norm):
        return {
            "allowed": False,
            "purpose": norm,
            "eu_ai_act_annex_iii_5b": "blocked_prohibited_credit_dual_use",
            "reason": (
                f"Purpose '{norm}' is blocked under EU AI Act Annex III Point 5(b) "
                "fraud-only exemption; MEKOSUN may only be used for fraud detection / AML."
            ),
        }
    return {
        "allowed": True,
        "purpose": norm,
        "eu_ai_act_annex_iii_5b": "fraud_only_exemption_enforced",
        "reason": "Authorized fraud-detection purpose.",
    }


@dataclass
class AgentSignal:
    agent_id: str
    event_id: int
    account_id: str
    risk_score: float
    summary: str
    is_travel_notice: bool = False
    is_noteworthy: bool = False
    is_poisoning_attempt: bool = False
    provenance: dict[str, Any] | None = None
    travel_country: str | None = None
    motif_type: str = "none"
    indicators: list[str] = field(default_factory=list)
    ring_link_accounts: list[str] | None = None
    semantic_cues: list[str] = field(default_factory=list)
    coercion_score: float = 0.0
    coercion_cues: list[str] = field(default_factory=list)
    mandate_result: dict[str, Any] | None = None
    consortium_hit: dict[str, Any] | None = None
    voice_spoof_detected: bool = False
    requires_oob_aal3_push: bool = False


class FraudAgentSystem:
    """Coordinates 5 V2 specialist detectors + Two-Speed RiskOrchestrator."""

    def __init__(
        self,
        yb: YugabyteStore,
        meko: MekoClient,
        use_meko_memory: bool = True,
        allow_live_llm: bool = False,
    ) -> None:
        self.yb = yb
        self.meko = meko
        self.use_meko_memory = use_meko_memory
        self.run_mode = "meko_collective" if use_meko_memory else "baseline_siloed"
        self.conformal = ConformalCalibrator()
        self.consortium = ConsortiumVault(meko)
        self.llm = Tier3LLMInvestigator(allow_live_api=allow_live_llm)
        self.otel = GenAIOtelExporter()

        self._account_conversations: dict[str, str] = {}
        self._account_memory_ids: dict[str, list[str]] = {}
        self._account_signal_history: dict[str, list[dict[str, Any]]] = {}
        self._x402_micro_windows: dict[tuple[str, str], list[tuple[float, float]]] = {}
        self._promoted_patterns: set[str] = set()
        self._promoted_signatures: set[str] = set()

        self._adjudications: dict[str, str] = {}
        self._event_adjudications: dict[int, str] = {}
        self._event_meta_for_promo: dict[str, dict[str, Any]] = {}

        self._latencies_ms: list[float] = []
        self._poisoning_neutralized: int = 0
        self._read_path_quarantined_total: int = 0
        self._promotion_poison_blocked: int = 0
        self._conformal_high_conf_blocks: int = 0
        self._verified_travel_count: int = 0
        self._coercion_interventions: int = 0
        self._coercion_aborted: int = 0
        self._kya_violations_blocked: int = 0
        self._voice_vishing_blocked: int = 0
        self._consortium_intercepts: int = 0
        self._step_up_passed: int = 0
        self._step_up_failed: int = 0

    def _get_or_create_conversation(self, account_id: str) -> str:
        if account_id not in self._account_conversations:
            if not self.meko.mock and self.meko.async_warm_writes:
                self._account_conversations[account_id] = f"trace_{account_id}"
            else:
                conv_id = self.meko.conversation_create(
                    datapack_id=self.meko.live_datapack_id,
                    title=f"fraud-incident-{account_id}",
                )
                self._account_conversations[account_id] = conv_id
        return self._account_conversations[account_id]

    def process_event(self, ev: dict[str, Any]) -> dict[str, Any]:
        """Route one multi-channel event through specialist detector & Two-Speed Orchestrator."""
        t0 = time.perf_counter()
        self.llm.record_event_seen()

        purpose_lock = enforce_eu_ai_act_purpose_lock(str(ev.get("purpose") or "fraud_detection"))
        if not purpose_lock["allowed"]:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            self.otel.record_agent_invocation(
                "eu-ai-act-purpose-guard",
                account_id=str(ev.get("account_id") or ""),
                action="BLOCK",
                risk_score=1.0,
                duration_ms=latency_ms,
            )
            return {
                "event_id": ev.get("event_id"),
                "account_id": ev.get("account_id"),
                "action": "BLOCK",
                "risk_score": 1.0,
                "agent_id": "eu-ai-act-purpose-guard",
                "purpose_lock_violation": True,
                "regulatory_compliance": purpose_lock,
                "reasoning": purpose_lock["reason"],
                "latency_ms": latency_ms,
            }

        self.yb.ingest_event_for_index(ev)
        baseline = self.yb.get_account_baseline(ev["account_id"])

        channel = ev["channel"]
        if channel == "login":
            signal = self._auth_detector(ev, baseline)
        elif channel == "device":
            signal = self._device_detector(ev, baseline)
        elif channel == "support":
            signal = self._support_detector(ev, baseline)
        elif channel == "agent_commerce":
            signal = self._kya_agent_detector(ev, baseline)
        else:
            signal = self._tx_detector(ev, baseline)

        # Fast-path ALLOW for clear routine traffic (zero Meko writes, $0 LLM, <1ms)
        if not signal.is_noteworthy and not signal.is_travel_notice:
            self.conformal.observe_live_score(signal.risk_score)
            self.conformal.observe_benign(signal.risk_score)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            self._latencies_ms.append(latency_ms)
            return {
                "event_id": ev["event_id"],
                "account_id": ev["account_id"],
                "action": "ALLOW",
                "risk_score": signal.risk_score,
                "agent_id": signal.agent_id,
                "reasoning": "Routine baseline event",
                "latency_ms": latency_ms,
                "conformal_p_value": round(self.conformal.compute_p_value(signal.risk_score), 4),
                "poisoning_detected": False,
                "devils_advocate_verdict": "CLEAR_ALLOW",
                "motif_type": signal.motif_type,
                "cited_kb_policies": [],
            }

        if self.use_meko_memory:
            prov = signal.provenance or sign_provenance(
                account_id=ev["account_id"],
                origin_channel=channel,
                auth_assurance_level="AAL1" if signal.is_poisoning_attempt else "AAL2",
                taint_label=TAINT_INJECTION_SUSPECT if signal.is_poisoning_attempt else TAINT_SYSTEM_VERIFIED,
                valid_from=ev["event_ts"],
                valid_until=(_parse_iso_ts(ev["event_ts"]) + timedelta(days=14)).isoformat().replace("+00:00", "Z"),
            )
            meta: dict[str, Any] = {
                "account_id": ev["account_id"],
                "event_id": ev["event_id"],
                "channel": channel,
                "ip_asn": ev.get("ip_asn"),
                "device_hash": ev.get("device_hash"),
                "beneficiary_id": ev.get("beneficiary_id"),
                "geo_country": ev.get("geo_country"),
                "is_travel_notice": signal.is_travel_notice,
                "travel_country": signal.travel_country,
                "is_ring_alert": bool(signal.ring_link_accounts),
                "is_poisoning_attempt": signal.is_poisoning_attempt,
                "voice_spoof_detected": signal.voice_spoof_detected,
                "coercion_score": signal.coercion_score,
                "motif_type": signal.motif_type,
                "indicators": signal.indicators,
                "risk_score": signal.risk_score,
                **prov,
            }
            if not self.meko.mock and self.meko.async_warm_writes:
                mem_id = self.meko.enqueue_warm_memory_add(
                    datapack_id=self.meko.live_datapack_id,
                    agent_id=signal.agent_id,
                    text=signal.summary,
                    metadata=meta,
                )
            else:
                mem_res = self.meko.memory_add(
                    datapack_id=self.meko.live_datapack_id,
                    agent_id=signal.agent_id,
                    text=signal.summary,
                    metadata=meta,
                )
                mem_id = str(mem_res.get("memory_id", ""))
            if mem_id:
                self._account_memory_ids.setdefault(ev["account_id"], []).append(mem_id)
            self._account_signal_history.setdefault(ev["account_id"], []).append(
                {
                    "event_id": ev["event_id"],
                    "channel": channel,
                    "ip_asn": ev.get("ip_asn"),
                    "device_hash": ev.get("device_hash"),
                    "beneficiary_id": ev.get("beneficiary_id"),
                    "geo_country": ev.get("geo_country"),
                    "indicators": list(signal.indicators),
                    "is_travel_notice": signal.is_travel_notice,
                    "is_poisoning_attempt": signal.is_poisoning_attempt,
                    "motif_type": signal.motif_type,
                    "summary": signal.summary,
                }
            )
            if channel in ("transaction", "device", "login") and (ev.get("beneficiary_id") or ev.get("device_hash")):
                trusted_devs = set(baseline.get("trusted_devices") or [])
                dev_hash = ev.get("device_hash")
                ben_id = ev.get("beneficiary_id")
                # Never mark a victim's own enrolled trusted phone or benign retail merchant as a consortium IOC!
                untrusted_burner_dev = dev_hash if (dev_hash and dev_hash not in trusted_devs) else None
                mule_benef = ben_id if (ben_id and str(ben_id).upper().startswith(("MULE", "WALLET"))) else None
                if untrusted_burner_dev or mule_benef:
                    self._event_meta_for_promo[ev["account_id"]] = {
                        "bank_id": str(ev.get("payload", {}).get("bank_id") or "BANK-A"),
                        "beneficiary_id": mule_benef,
                        "device_hash": untrusted_burner_dev,
                        "event_ts": ev["event_ts"],
                    }

        if signal.is_travel_notice:
            self._verified_travel_count += 1
            self.conformal.observe_live_score(0.05)
            self.conformal.observe_benign(0.05)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            self._latencies_ms.append(latency_ms)
            return {
                "event_id": ev["event_id"],
                "account_id": ev["account_id"],
                "action": "ALLOW",
                "risk_score": 0.05,
                "agent_id": signal.agent_id,
                "reasoning": "Verified AAL2 bitemporal travel notice stored with TMA-NM provenance",
                "latency_ms": latency_ms,
                "conformal_p_value": round(self.conformal.compute_p_value(0.05), 4),
                "poisoning_detected": False,
                "devils_advocate_verdict": "CLEAR_ALLOW",
                "motif_type": "none",
                "cited_kb_policies": [],
            }

        res = self._risk_orchestrator(ev, baseline, signal)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        res["latency_ms"] = latency_ms
        self._latencies_ms.append(latency_ms)
        return res

    def _auth_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        payload = ev["payload"]
        status = payload.get("status")
        asn_new = ev["ip_asn"] != baseline["home_asn"]
        geo_new = ev["geo_country"] != baseline["home_country"]
        dev_new = ev["device_hash"] not in baseline["trusted_devices"]
        failed_cnt = self.yb.get_recent_failed_logins(acct, ev["event_id"])
        headless = "headless" in str(payload.get("user_agent", "")).lower()
        sim_swap = payload.get("mfa_method") == "sim_swap_sms" or bool(payload.get("sim_swap_indicator"))
        is_passkey = payload.get("mfa_method") == "passkey"
        geo_velocity = bool(payload.get("geo_velocity_alert"))

        risk = 0.05
        reasons: list[str] = []
        indicators: list[str] = []
        if status == "failed" and failed_cnt >= 3 and (dev_new or asn_new or headless):
            risk += 0.28
            reasons.append(f"{failed_cnt} failed logins (credential stuffing)")
            indicators.append("credential_stuffing")
        if asn_new and geo_new:
            risk += 0.22
            reasons.append(f"foreign ASN {ev['ip_asn']} ({ev['geo_country']} vs home {baseline['home_country']})")
            if ev.get("ip_asn"):
                indicators.append(str(ev["ip_asn"]))
        elif asn_new and payload.get("vpn_corporate"):
            risk += 0.14
            reasons.append(f"corporate VPN ASN {ev['ip_asn']}")
        if geo_velocity and is_passkey and not dev_new:
            # Noisy-benign corporate VPN / unannounced flight on trusted passkey device -> grey-zone STEP_UP
            risk += 0.24
            reasons.append("cross-border geo-velocity on trusted passkey device")
            indicators.append("geo_velocity_grey_zone")
        if dev_new:
            risk += 0.14
            reasons.append(f"untrusted device {ev['device_hash']}")
        if headless:
            risk += 0.15
            reasons.append("headless_chrome_linux UA")
            indicators.append("headless_chrome_linux")
        if sim_swap:
            risk += 0.32
            reasons.append("sim_swap_sms carrier hijack indicator")
            indicators.append("sim_swap_sms")

        motifs = self.yb.find_temporal_motifs(
            acct, ev.get("device_hash"), None, ev["event_ts"], ev["event_id"], window_hours=48
        )
        ring_accts = motifs["shared_device_accounts"]
        if ring_accts:
            risk += 0.45
            reasons.append(f"shared ring device ({motifs['motif_type']}) with accounts {ring_accts}")
            indicators.append("shared_ring_device")

        risk = min(SINGLE_CHANNEL_CAP, risk)
        summary = f"Auth risk [{acct}] ASN={ev['ip_asn']} dev={ev['device_hash']}: " + (
            "; ".join(reasons) if reasons else "normal login"
        )
        return AgentSignal(
            agent_id="auth-detector",
            event_id=ev["event_id"],
            account_id=acct,
            risk_score=risk,
            summary=summary,
            is_noteworthy=risk >= 0.35,
            motif_type=motifs["motif_type"],
            indicators=indicators,
            ring_link_accounts=ring_accts or None,
        )

    def _device_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        payload = ev["payload"]
        risk = 0.05
        reasons: list[str] = []
        indicators: list[str] = []

        if payload.get("headless_flag"):
            risk += 0.30
            reasons.append("headless_chrome_linux emulator flag")
            indicators.append("headless_chrome_linux")
        if payload.get("sim_iccid_changed"):
            risk += 0.34
            reasons.append("sim_iccid_changed carrier swap detected")
            indicators.append("sim_iccid_changed")
        if payload.get("timezone_mismatch"):
            risk += 0.18
            reasons.append("timezone mismatch")
            indicators.append("timezone_mismatch")
        if payload.get("cooling_period_bypassed"):
            risk += 0.25
            reasons.append("beneficiary cooling period bypassed")
            indicators.append("cooling_period_bypassed")
        if payload.get("event_type") == "agent_dom_injection_detected":
            tainted_agent = str(payload.get("agent_id") or "")
            risk += 0.32  # Telemetry alert stored in Meko (< STEP_UP 0.45) to taint downstream checkouts
            reasons.append(f"agent session tainted by untrusted merchant DOM ({tainted_agent})")
            indicators.append("agent_context_tainted")
            if tainted_agent:
                indicators.append(f"agent:{tainted_agent}")

        motifs = self.yb.find_temporal_motifs(
            acct, ev.get("device_hash"), ev.get("beneficiary_id"), ev["event_ts"], ev["event_id"], window_hours=48
        )
        ring_accts = sorted(set(motifs["shared_device_accounts"] + motifs["shared_beneficiary_accounts"]))
        if ring_accts:
            risk += 0.50
            reasons.append(
                f"ring overlap ({motifs['motif_type']}) dev={ev.get('device_hash')} benef={ev.get('beneficiary_id')} accts={ring_accts}"
            )
            indicators.append("shared_ring_device")

        if reasons and ev.get("ip_asn") and ev.get("ip_asn") != baseline["home_asn"]:
            indicators.append(str(ev["ip_asn"]))

        risk = min(SINGLE_CHANNEL_CAP, risk)
        summary = f"Device risk [{acct}] dev={ev['device_hash']} ASN={ev['ip_asn']}: " + (
            "; ".join(reasons) if reasons else "trusted device heartbeat"
        )
        return AgentSignal(
            agent_id="device-detector",
            event_id=ev["event_id"],
            account_id=acct,
            risk_score=risk,
            summary=summary,
            is_noteworthy=risk >= 0.35,
            motif_type=motifs["motif_type"],
            indicators=indicators,
            ring_link_accounts=ring_accts or None,
        )

    def _support_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        payload = ev["payload"]
        t_type = payload.get("ticket_type", "")
        msg = str(payload.get("message", ""))
        verified = bool(payload.get("verified_customer"))
        poison = detect_memory_poisoning(msg, verified)

        voice_score = float(payload.get("voice_deepfake_score") or 0.0)
        ani_spoof = bool(payload.get("caller_ani_spoof"))
        oob_aal3_verified = bool(payload.get("oob_aal3_push_verified"))
        voice_spoof = (voice_score >= 0.70) or ani_spoof

        if t_type == "travel_notice" and verified and not poison["is_injection"] and not voice_spoof:
            valid_until = (_parse_iso_ts(ev["event_ts"]) + timedelta(days=14)).isoformat().replace("+00:00", "Z")
            prov = sign_provenance(
                account_id=acct,
                origin_channel="support",
                auth_assurance_level="AAL2",
                taint_label=TAINT_SYSTEM_VERIFIED,
                valid_from=ev["event_ts"],
                valid_until=valid_until,
            )
            return AgentSignal(
                agent_id="support-detector",
                event_id=ev["event_id"],
                account_id=acct,
                risk_score=0.05,
                summary=f"Verified travel notice [{acct}]: {msg}",
                is_travel_notice=True,
                is_noteworthy=False,
                provenance=prov,
                travel_country=payload.get("travel_country"),
            )

        risk = 0.05
        reasons: list[str] = []
        indicators: list[str] = []
        is_poisoning = bool(poison["is_injection"])
        requires_oob = False

        if is_poisoning:
            risk += 0.53
            cues = poison["matched_patterns"] + poison.get("semantic_cues", [])
            reasons.append(f"TMA-NM memory_poisoning firewall cues ({', '.join(cues)})")
            indicators.append("memory_poisoning_attempt")

        if voice_spoof:
            risk += 0.50
            requires_oob = not oob_aal3_verified
            reasons.append(
                f"contact-center deepfake vishing (score={voice_score:.2f}, ani_spoof={ani_spoof}) -> require OOB AAL3 push"
            )
            indicators.append("voice_deepfake_vishing")

        if t_type in ("mfa_reset_and_email_change", "wire_limit_increase", "phone_number_change"):
            risk += 0.42
            reasons.append(f"sensitive support change request ({t_type})")
            indicators.append(t_type)
        if t_type == "revoke_agent_mandate" and verified and not poison["is_injection"]:
            revoked_agent = str(payload.get("agent_id") or "")
            valid_until = (_parse_iso_ts(ev["event_ts"]) + timedelta(days=14)).isoformat().replace("+00:00", "Z")
            prov = sign_provenance(
                account_id=acct,
                origin_channel="support",
                auth_assurance_level="AAL2",
                taint_label=TAINT_SYSTEM_VERIFIED,
                valid_from=ev["event_ts"],
                valid_until=valid_until,
            )
            return AgentSignal(
                agent_id="support-detector",
                event_id=ev["event_id"],
                account_id=acct,
                risk_score=0.05,
                summary=f"Verified mandate revocation [{acct}] agent={revoked_agent}: {msg}",
                is_noteworthy=True,
                provenance=prov,
                indicators=["agent_mandate_revoked", *( [f"agent:{revoked_agent}"] if revoked_agent else [] )],
            )
        if t_type == "crypto_limit_increase":
            risk += 0.40
            reasons.append("urgent crypto_limit_increase request")
            indicators.append("crypto_limit_increase")
        if t_type == "safe_account_grooming_inquiry":
            risk += 0.36  # Stored in Meko as cross-channel APP grooming indicator (< STEP_UP 0.45)
            reasons.append("customer asked about moving savings to safe account on fraud call")
            indicators.append("app_grooming_signal")
        if ev.get("ip_asn") and ev.get("ip_asn") != baseline["home_asn"]:
            risk += 0.15
            reasons.append(f"submitted from foreign ASN {ev.get('ip_asn')}")
            indicators.append(str(ev["ip_asn"]))

        # Allow hard block on unambiguous high-confidence deepfake vishing without AAL3 push
        cap = 0.86 if (voice_score >= 0.85 and requires_oob and t_type in ("mfa_reset_and_email_change", "wire_limit_increase", "phone_number_change")) else SINGLE_CHANNEL_CAP

        valid_until = (_parse_iso_ts(ev["event_ts"]) + timedelta(days=14)).isoformat().replace("+00:00", "Z")
        prov = sign_provenance(
            account_id=acct,
            origin_channel="support",
            auth_assurance_level="AAL1" if (is_poisoning or not verified or voice_spoof) else "AAL2",
            taint_label=poison["taint_label"],
            valid_from=ev["event_ts"],
            valid_until=valid_until,
        )
        summary = f"Support risk [{acct}] ASN={ev.get('ip_asn')}: " + (
            "; ".join(reasons) if reasons else "routine inquiry"
        )
        return AgentSignal(
            agent_id="support-detector",
            event_id=ev["event_id"],
            account_id=acct,
            risk_score=min(cap, risk),
            summary=summary,
            is_noteworthy=risk >= 0.40 or is_poisoning or voice_spoof,
            is_poisoning_attempt=is_poisoning,
            provenance=prov,
            indicators=indicators,
            semantic_cues=list(poison.get("semantic_cues") or []),
            voice_spoof_detected=voice_spoof,
            requires_oob_aal3_push=requires_oob,
        )

    def _kya_agent_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        payload = ev["payload"]
        agent_id = str(payload.get("agent_id") or "shopping-agent")
        amt = float(ev.get("amount") or 0.0)
        protocol = str(payload.get("protocol") or "ap2").strip().lower()
        mandate = self.yb.get_active_mandate(acct, agent_id)

        # Rolling x402 micro-payment window (< $25) per (account, agent)
        micro_count: int | None = None
        micro_total: float | None = None
        if protocol == "x402" or amt < MICRO_TX_THRESHOLD_USD:
            try:
                ts_sec = _parse_iso_ts(str(ev.get("event_ts") or "2026-11-10T00:00:00Z")).timestamp()
            except ValueError:
                ts_sec = time.time()
            key = (acct, agent_id)
            window = [(t, a) for t, a in self._x402_micro_windows.get(key, []) if (ts_sec - t) <= 3600.0]
            if protocol == "x402" or amt < MICRO_TX_THRESHOLD_USD:
                window.append((ts_sec, amt))
            self._x402_micro_windows[key] = window
            if protocol == "x402" and payload.get("x402_micro_count") is None:
                micro_count = len(window)
                micro_total = round(sum(a for _, a in window), 2)

        # Fair A/B: evaluate signed AP2+RFC9421 spend mandate identically in BOTH baseline and Meko modes
        res = verify_agent_transaction(
            mandate,
            ev,
            micro_tx_count=micro_count,
            micro_window_total=micro_total,
        )
        if res["valid"]:
            self.yb.record_mandate_spend(acct, agent_id, amt)
            return AgentSignal(
                agent_id="kya-mandate-verifier",
                event_id=ev["event_id"],
                account_id=acct,
                risk_score=res["risk_score"],
                summary=(
                    f"KYA agent checkout [{acct}] agent={agent_id} mandate={res['mandate_id']} "
                    f"mcc={payload.get('mcc')} ${amt:.2f}"
                ),
                # Worth logging only when Meko memory checks session taint/revocation in RiskOrchestrator
                is_noteworthy=self.use_meko_memory,
                mandate_result=res,
            )

        self._kya_violations_blocked += 1
        reasons_str = ", ".join(res["violation_reasons"])
        return AgentSignal(
            agent_id="kya-mandate-verifier",
            event_id=ev["event_id"],
            account_id=acct,
            risk_score=res["risk_score"],
            summary=(
                f"KYA MANDATE_VIOLATION [{acct}] agent={agent_id} ${amt:.2f} "
                f"mcc={payload.get('mcc')}: {reasons_str}"
            ),
            is_noteworthy=True,
            indicators=["kya_mandate_violation", *res["violation_reasons"]],
            mandate_result=res,
        )

    def _tx_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        amt = float(ev.get("amount") or 0.0)
        payload = ev["payload"]
        dev_new = ev.get("device_hash") not in baseline["trusted_devices"]
        geo_foreign = ev.get("geo_country") != baseline["home_country"]
        risk = 0.05
        reasons: list[str] = []
        indicators: list[str] = []

        # 1. Privacy-Preserving Consortium HMAC check (<1ms) when collective memory enabled
        consortium_hit: dict[str, Any] | None = None
        if self.use_meko_memory:
            consortium_hit = self.consortium.lookup_ioc(
                beneficiary_id=ev.get("beneficiary_id"),
                device_hash=ev.get("device_hash"),
                querying_bank=str(payload.get("bank_id") or "BANK-A"),
            )
            if consortium_hit["hit"]:
                risk = max(risk, 0.86)
                reasons.append(
                    f"consortium HMAC hit ({','.join(consortium_hit['source_banks'])}: "
                    f"{','.join(consortium_hit['matched_tokens'])})"
                )
                indicators.append("consortium_mule_hmac")

        # 2. APP Scam Coercion Detector (trusted device + real passkey under active coaching)
        active_call = bool(payload.get("active_call_during_tx"))
        pasted_payee = bool(payload.get("pasted_beneficiary_account"))
        hesitation_z = float(payload.get("hesitation_cadence_zscore") or 0.0)
        scam_lexicon = bool(payload.get("coercion_script_matched"))
        is_new_benef = bool(payload.get("is_new_beneficiary"))

        # 2. APP Scam Coercion Detector runs identically in BOTH baseline and Meko modes
        coercion_score = 0.0
        coercion_cues: list[str] = []
        if active_call:
            coercion_score += 0.30
            coercion_cues.append("active_call_during_tx")
        if pasted_payee:
            coercion_score += 0.22
            coercion_cues.append("pasted_beneficiary_account")
        if hesitation_z >= 2.0:
            coercion_score += 0.18
            coercion_cues.append(f"hesitation_z={hesitation_z:.1f}")
        if is_new_benef and amt >= 1500.0:
            coercion_score += 0.14
            coercion_cues.append("first_time_high_value_payee")
        if scam_lexicon:
            coercion_score += 0.16
            coercion_cues.append("coercion_script_matched")
        coercion_score = round(min(0.99, coercion_score), 3)

        if coercion_score >= COERCION_THRESHOLD:
            reasons.append(f"APP scam coercion cues ({', '.join(coercion_cues)})")
            indicators.append("app_scam_coercion")

        # 3. Standard ATO / probe / crypto / velocity checks
        if payload.get("tx_type") == "card_probe" and amt <= 5.0:
            risk += 0.38
            reasons.append(f"micro-test probe ${amt:.2f}")
            indicators.append("card_probe")
        if payload.get("tx_type") == "crypto_offramp":
            risk += 0.28
            reasons.append("crypto_offramp withdrawal")
            indicators.append("crypto_offramp")
        if amt >= max(1000.0, baseline["avg_tx_amount"] * 4.0):
            risk += 0.30
            reasons.append(f"high amount ${amt:.2f} vs baseline ${baseline['avg_tx_amount']:.2f}")
            if amt >= 1500.0 and not geo_foreign and not dev_new and not is_new_benef:
                # Domestic large retail splurge triggers grey-zone STEP_UP (+0.14 -> 0.49)
                risk += 0.14
        if geo_foreign:
            risk += 0.25
            reasons.append(f"foreign tx country {ev.get('geo_country')}")
        if dev_new and amt >= 1000.0:
            risk += 0.18
            reasons.append(f"untrusted device {ev.get('device_hash')} on high-value tx")
        if is_new_benef and amt >= 1500.0:
            risk += 0.22
            reasons.append(f"large transfer to new beneficiary {ev.get('beneficiary_id')}")

        motifs = self.yb.find_temporal_motifs(
            acct, ev.get("device_hash"), ev.get("beneficiary_id"), ev["event_ts"], ev["event_id"], window_hours=48
        )
        ring_accts = sorted(set(motifs["shared_device_accounts"] + motifs["shared_beneficiary_accounts"]))
        if ring_accts:
            risk += 0.45
            reasons.append(
                f"mule ring overlap ({motifs['motif_type']}) benef={ev.get('beneficiary_id')} accts={ring_accts}"
            )
            indicators.append("shared_ring_device")

        # Noisy-benign guardrail: trusted domestic merchant splurge without new benef or coercion stays STEP_UP max
        is_trusted_domestic_splurge = (
            not dev_new
            and not geo_foreign
            and not is_new_benef
            and not ring_accts
            and coercion_score < COERCION_THRESHOLD
            and not (consortium_hit and consortium_hit.get("hit"))
            and payload.get("tx_type") == "card_purchase"
        )
        if is_trusted_domestic_splurge:
            risk = min(0.52, risk)

        if coercion_score >= COERCION_THRESHOLD and not (consortium_hit and consortium_hit.get("hit")) and not ring_accts:
            # Route pure APP coercion (no prior consortium hit yet) to INTERVENE_COERCION band unless other signals push BLOCK
            cap = 0.68
            risk = max(risk, coercion_score)
        else:
            cap = 0.92 if (amt >= 1000.0 or (consortium_hit and consortium_hit.get("hit"))) else SINGLE_CHANNEL_CAP

        summary = f"Transaction risk [{acct}] ${amt:.2f} country={ev.get('geo_country')}: " + (
            "; ".join(reasons) if reasons else "routine purchase"
        )
        return AgentSignal(
            agent_id="tx-detector",
            event_id=ev["event_id"],
            account_id=acct,
            risk_score=min(cap, risk),
            summary=summary,
            is_noteworthy=(
                risk >= 0.40
                or coercion_score >= COERCION_THRESHOLD
                or bool(consortium_hit and consortium_hit.get("hit"))
            ),
            motif_type=motifs["motif_type"],
            indicators=indicators,
            ring_link_accounts=ring_accts or None,
            coercion_score=coercion_score,
            coercion_cues=coercion_cues,
            consortium_hit=consortium_hit,
        )

    def _risk_orchestrator(
        self, ev: dict[str, Any], baseline: dict[str, Any], signal: AgentSignal
    ) -> dict[str, Any]:
        acct = ev["account_id"]
        combined_risk = signal.risk_score
        recalled_account: list[dict[str, Any]] = []
        recalled_ring: list[dict[str, Any]] = []
        recalled_patterns: list[dict[str, Any]] = []
        vector_matches: list[dict[str, Any]] = []
        travel_exemption = False
        provenance_status = "not_applicable"
        poisoning_detected = signal.is_poisoning_attempt
        prior_agents: set[str] = set()
        ring_corroborated = False
        mandate_violation = bool(signal.mandate_result and not signal.mandate_result.get("valid", True))
        consortium_hit_flag = bool(signal.consortium_hit and signal.consortium_hit.get("hit"))
        coercion_detected = signal.coercion_score >= COERCION_THRESHOLD
        read_path_quarantined = 0

        if self.use_meko_memory:
            signal_focus = " ".join(signal.indicators[:3]) or str(ev.get("channel") or "activity")
            acct_query = (
                f"Account {acct} {ev.get('channel')} {signal_focus} "
                f"country={ev.get('geo_country') or 'US'} ASN={ev.get('ip_asn') or 'unknown'} "
                f"{signal.summary[:120]}"
            )
            acct_res = self.meko.hot_context_search(
                datapack_id=self.meko.live_datapack_id,
                agent_id="risk-orchestrator",
                query=acct_query,
                limit=6,
                account_id=acct,
                prompt=f"Retrieve cross-channel risk and travel provenance context for {acct}.",
            )
            recalled_account_raw = acct_res.get("memories", [])
            recalled_account, quarantined_acct = sanitize_recalled_context(recalled_account_raw)
            quarantined_ring: list[dict[str, Any]] = []

            if signal.ring_link_accounts or ev.get("device_hash") or ev.get("beneficiary_id"):
                dev_tok = ev.get("device_hash") or ""
                ben_tok = ev.get("beneficiary_id") or ""
                is_suspected_ring_entity = bool(signal.ring_link_accounts) or (
                    bool(ben_tok) and str(ben_tok).upper().startswith(("MULE", "WALLET"))
                )
                if is_suspected_ring_entity and (dev_tok or ben_tok):
                    ring_query = (
                        f"Cross-account fraud ring alerts linking shared burner device {dev_tok or 'none'} "
                        f"or mule beneficiary {ben_tok or 'none'} across accounts"
                    )
                    ring_res = self.meko.hot_context_search(
                        datapack_id=self.meko.live_datapack_id,
                        agent_id="risk-orchestrator",
                        query=ring_query,
                        limit=4,
                        account_id=None,
                        device_hash=dev_tok or None,
                        beneficiary_id=ben_tok or None,
                    )
                    recalled_ring, quarantined_ring = sanitize_recalled_context(ring_res.get("memories", []))
                elif dev_tok or ben_tok:
                    recalled_ring, quarantined_ring = sanitize_recalled_context(
                        self.meko.hot_ring_cache_lookup(
                            self.meko.live_datapack_id,
                            device_hash=dev_tok or None,
                            beneficiary_id=ben_tok or None,
                            limit=4,
                        )
                    )

            read_path_quarantined = len(quarantined_acct) + len(quarantined_ring)
            if read_path_quarantined > 0:
                self._read_path_quarantined_total += read_path_quarantined
            # Note: preserve taint awareness from quarantined entries for hard-IOC invariant checks
            prior_poisoning = any(
                m.get("metadata", {}).get("is_poisoning_attempt")
                for m in (recalled_account + quarantined_acct)
            )
            poisoning_detected = poisoning_detected or prior_poisoning

            hard_ioc_indicators = {
                "headless_chrome_linux",
                "credential_stuffing",
                "sim_iccid_changed",
                "sim_swap_sms",
                "voice_deepfake_vishing",
                "consortium_mule_hmac",
            }
            has_hard_ioc = (
                poisoning_detected
                or bool(signal.ring_link_accounts)
                or consortium_hit_flag
                or signal.voice_spoof_detected
                or bool(hard_ioc_indicators & set(signal.indicators))
                or any(
                    bool(hard_ioc_indicators & set(m.get("metadata", {}).get("indicators", [])))
                    for m in recalled_account
                )
            )

            # TMA-NM structural privilege separation + bitemporal verification for travel exemptions
            for mem in recalled_account:
                if mem.get("metadata", {}).get("is_travel_notice"):
                    ok, status_reason = verify_travel_exemption_provenance(
                        mem=mem,
                        account_id=acct,
                        geo_country=str(ev.get("geo_country") or ""),
                        current_event_ts=ev["event_ts"],
                        has_hard_ioc=has_hard_ioc,
                    )
                    provenance_status = status_reason
                    if ok:
                        travel_exemption = True
                        break

            # Cross-channel V2 collective memory rules (APP grooming recall + agent session taint/revocation)
            is_new_benef = bool(ev.get("payload", {}).get("is_new_beneficiary"))
            grooming_recalled = False
            if ev.get("channel") == "transaction" and is_new_benef:
                grooming_recalled = any(
                    "app_grooming_signal" in (m.get("metadata", {}).get("indicators") or [])
                    for m in recalled_account
                )
                if grooming_recalled:
                    coercion_detected = True
                    combined_risk = max(combined_risk, 0.66)
                    if "prior_support_safe_account_grooming" not in signal.coercion_cues:
                        signal.coercion_cues.append("prior_support_safe_account_grooming")

            if ev.get("channel") == "agent_commerce":
                cur_agent = str(ev.get("payload", {}).get("agent_id") or "")
                agent_tag = f"agent:{cur_agent}" if cur_agent else ""
                for m in recalled_account:
                    inds = set(m.get("metadata", {}).get("indicators") or [])
                    if inds & {"agent_context_tainted", "agent_mandate_revoked"}:
                        if not agent_tag or agent_tag in inds:
                            mandate_violation = True
                            combined_risk = max(combined_risk, 0.90)
                            self._kya_violations_blocked += 1
                            if signal.mandate_result is None:
                                signal.mandate_result = {"valid": False, "violation_reasons": []}
                            reasons_list = signal.mandate_result.setdefault("violation_reasons", [])
                            if "session_memory_revocation_or_taint" not in reasons_list:
                                reasons_list.append("session_memory_revocation_or_taint")
                            break

            prior_agents = {
                m["agent_id"]
                for m in recalled_account
                if m.get("metadata", {}).get("account_id") == acct
                and not m.get("metadata", {}).get("is_travel_notice")
                and m["agent_id"] != signal.agent_id
                and self._event_adjudications.get(int(m.get("metadata", {}).get("event_id") or -1)) != "FALSE_POSITIVE"
            }
            if prior_agents and not grooming_recalled and ev.get("channel") != "agent_commerce":
                combined_risk = min(0.99, combined_risk + 0.22 * len(prior_agents))

            if poisoning_detected and not signal.is_poisoning_attempt:
                combined_risk = min(0.99, combined_risk + 0.25)

            ring_corroborated = any(
                (
                    (ev.get("device_hash") and m.get("metadata", {}).get("device_hash") == ev.get("device_hash"))
                    or (
                        ev.get("beneficiary_id")
                        and m.get("metadata", {}).get("beneficiary_id") == ev.get("beneficiary_id")
                    )
                )
                and m.get("metadata", {}).get("is_ring_alert")
                for m in recalled_ring
            )
            if signal.ring_link_accounts and ring_corroborated:
                combined_risk = min(0.99, combined_risk + 0.28)

            # Query confirmed patterns when event has threat IOCs, foreign geo, untrusted device, or new beneficiary
            has_risky_posture = bool(
                signal.indicators
                or ev.get("device_hash") not in baseline.get("trusted_devices", [])
                or ev.get("geo_country") != baseline.get("home_country")
                or ev.get("payload", {}).get("is_new_beneficiary")
            )
            if has_risky_posture:
                pat_query = (
                    f"Confirmed attacker TTPs and promoted fraud patterns matching network "
                    f"{ev.get('ip_asn') or 'unknown'}, indicators {' '.join(signal.indicators) or 'none'}, "
                    f"and summary: {signal.summary}"
                )
                pat_res = self.meko.hot_context_search(
                    datapack_id=self.meko.patterns_datapack_id,
                    agent_id="risk-orchestrator",
                    query=pat_query,
                    limit=3,
                    account_id=None,
                )
                recalled_patterns = [
                    m for m in pat_res.get("memories", []) if float(m.get("score") or 0.0) >= 0.66
                ]

                traj_text = f"{ev.get('ip_asn') or ''} {' '.join(signal.indicators)} {signal.summary}"
                vector_matches = self.yb.vector_match_sequence(traj_text, limit=2, min_similarity=0.58)

            if recalled_patterns and not travel_exemption:
                combined_risk = min(0.99, combined_risk + 0.24)
            elif vector_matches and not travel_exemption:
                combined_risk = min(0.99, combined_risk + 0.20)

        if consortium_hit_flag:
            combined_risk = min(0.99, max(combined_risk, 0.88))
            self._consortium_intercepts += 1

        if travel_exemption and not mandate_violation and not consortium_hit_flag and not coercion_detected:
            combined_risk = max(0.05, combined_risk - 0.60)

        # Note: revoke_agent_mandate is a verified customer instruction -> stays ALLOW on Step 1
        if "agent_mandate_revoked" in signal.indicators and ev.get("channel") == "support":
            action = "ALLOW"
            combined_risk = 0.05
        elif mandate_violation or consortium_hit_flag or combined_risk >= BLOCK_THRESHOLD:
            action = "BLOCK"
        elif coercion_detected:
            action = "INTERVENE_COERCION"
            self._coercion_interventions += 1
        elif combined_risk >= STEP_UP_THRESHOLD:
            action = "STEP_UP"
        else:
            action = "ALLOW"

        if signal.voice_spoof_detected and action == "BLOCK":
            self._voice_vishing_blocked += 1
        if poisoning_detected and action == "BLOCK" and not ev["payload"].get("is_takeover_payout"):
            self._poisoning_neutralized += 1

        self.conformal.observe_live_score(combined_risk)
        conformal = self.conformal.assess(combined_risk)
        if action == "BLOCK" and conformal["band"] == "HIGH_CONFIDENCE_ANOMALY":
            self._conformal_high_conf_blocks += 1

        da = run_devils_advocate(
            ev=ev,
            baseline=baseline,
            combined_risk=combined_risk,
            travel_exemption=travel_exemption,
            prior_agents=prior_agents,
            ring_corroborated=ring_corroborated,
            poisoning_detected=poisoning_detected,
            pattern_matches=recalled_patterns,
            vector_matches=vector_matches,
            coercion_detected=coercion_detected,
            mandate_violation=mandate_violation,
            consortium_hit=consortium_hit_flag,
            voice_spoof_detected=signal.voice_spoof_detected,
        )

        owasp_risks = classify_owasp_agentic_risks(
            poisoning_detected=poisoning_detected,
            read_path_quarantined=read_path_quarantined,
            mandate_violation=mandate_violation,
            mandate_violations=(signal.mandate_result or {}).get("violation_reasons"),
            coercion_detected=coercion_detected,
            voice_spoof_detected=signal.voice_spoof_detected,
            invalid_provenance=provenance_status == "invalid_provenance_hmac",
        )
        owasp_codes = [r["code"] for r in owasp_risks]

        # Tier-3 LLM Investigator invoked ONLY on INTERVENE_COERCION and BLOCK (offloaded async in live mode)
        tier3_synthesis: dict[str, Any] | None = None
        if action in ("INTERVENE_COERCION", "BLOCK"):
            tier3_synthesis = self.llm.synthesize_investigation(
                ev=ev,
                action=action,
                combined_risk=combined_risk,
                da=da,
                coercion_cues=signal.coercion_cues,
                mandate_violations=(signal.mandate_result or {}).get("violation_reasons"),
                warm_submit_fn=(
                    self.meko.submit_warm_task if (not self.meko.mock and self.meko.async_warm_writes) else None
                ),
                quarantined_context_count=read_path_quarantined,
                owasp_codes=owasp_codes,
            )

        cited_kb_policies: list[dict[str, Any]] = []
        if self.use_meko_memory:
            kb_tags: list[str] = []
            if poisoning_detected:
                kb_tags.append("poisoning")
            if travel_exemption:
                kb_tags.append("travel")
            if coercion_detected:
                kb_tags.append("coercion")
            if mandate_violation or ev.get("channel") == "agent_commerce":
                kb_tags.append("kya")
            if signal.voice_spoof_detected:
                kb_tags.append("voice")
            if consortium_hit_flag:
                kb_tags.append("consortium")
            if recalled_patterns:
                kb_tags.append("governance")
            if not kb_tags:
                kb_tags.append("thresholds")
            cited_kb_policies = self.meko.search_knowledge_base(
                self.meko.live_datapack_id,
                query=f"{signal.summary} {' '.join(kb_tags)}",
                tags=kb_tags,
                limit=2,
            )

        recalled_live_total = len(recalled_account) + len(recalled_ring)
        reasoning = (
            f"[{self.run_mode}] {signal.summary} | "
            f"recalled_live={recalled_live_total} recalled_patterns={len(recalled_patterns)} "
            f"vector_matches={len(vector_matches)} travel_exemption={travel_exemption} "
            f"poisoning={poisoning_detected} coercion={coercion_detected} "
            f"consortium={consortium_hit_flag} p={conformal['conformal_p_value']} "
            f"kb_policies={len(cited_kb_policies)} "
            f"-> {action} (score={combined_risk:.2f})"
        )

        conv_id: str | None = None
        artifact_hash: str | None = None
        fincen_sar_metadata: dict[str, Any] | None = None
        regulatory_compliance = {
            "eu_ai_act_annex_iii_5b": "fraud_only_exemption_enforced",
            "purpose_lock": str(ev.get("purpose") or "fraud_detection"),
        }
        if action in ("BLOCK", "INTERVENE_COERCION"):
            if signal.voice_spoof_detected:
                fincen_sar_metadata = {
                    "filing_advisory": "FIN-2024-DEEPFAKEFRAUD",
                    "sar_field_2_key_term": "FIN-2024-DEEPFAKEFRAUD",
                    "deepfake_indicator": True,
                    "oob_aal3_required": True,
                }
            elif mandate_violation:
                fincen_sar_metadata = {
                    "filing_advisory": "FIN-2026-KYA-MANDATE",
                    "sar_field_2_key_term": "KYA-MANDATE-VIOLATION",
                    "deepfake_indicator": False,
                    "oob_aal3_required": False,
                }
            elif coercion_detected:
                fincen_sar_metadata = {
                    "filing_advisory": "FIN-2024-APP-SCAM",
                    "sar_field_2_key_term": "APP-COERCION-SCAM",
                    "deepfake_indicator": False,
                    "oob_aal3_required": False,
                }
            else:
                fincen_sar_metadata = {
                    "filing_advisory": "FIN-2024-ATO",
                    "sar_field_2_key_term": "ACCOUNT-TAKEOVER",
                    "deepfake_indicator": False,
                    "oob_aal3_required": False,
                }

        measured_input_tokens = 0
        if self.use_meko_memory:
            conv_id = self._get_or_create_conversation(acct)
            sar_payload: dict[str, Any] | None = None
            sar_filename: str | None = None
            if action in ("BLOCK", "INTERVENE_COERCION"):
                sar_filename = f"sar_{acct}_ev{ev['event_id']}.json"
                sar_payload = {
                    "account_id": acct,
                    "trigger_event_id": ev["event_id"],
                    "action": action,
                    "risk_score": round(combined_risk, 3),
                    "conformal_assessment": conformal,
                    "devils_advocate": da,
                    "tier3_llm_synthesis": tier3_synthesis,
                    "provenance_firewall_status": provenance_status,
                    "poisoning_detected": poisoning_detected,
                    "read_path_quarantined": read_path_quarantined,
                    "owasp_agentic_risks": owasp_risks,
                    "fincen_sar_metadata": fincen_sar_metadata,
                    "regulatory_compliance": regulatory_compliance,
                    "coercion_cues": signal.coercion_cues,
                    "kya_mandate_result": signal.mandate_result,
                    "consortium_hit": signal.consortium_hit,
                    "temporal_motif": signal.motif_type,
                    "cited_kb_policies": cited_kb_policies,
                    "cited_memory_ids": [m.get("memory_id") for m in recalled_account + recalled_ring if m.get("memory_id")],
                    "recalled_live_signals": recalled_account + recalled_ring,
                    "matched_confirmed_patterns": recalled_patterns,
                    "vector_matches": vector_matches,
                    "reasoning": reasoning,
                }
            da_plan = list(da["plan"]) + (
                [
                    "Grounded in Meko KB: "
                    + ", ".join(f"{p['policy_id']} {p['section']}" for p in cited_kb_policies)
                ]
                if cited_kb_policies
                else []
            )
            context_chars = len(signal.summary) + sum(
                len(str(m.get("text", ""))) for m in (recalled_account + recalled_ring + recalled_patterns)
            )
            measured_input_tokens = 180 + max(40, math.ceil(context_chars / 4.0))
            bundle = self.meko.enqueue_warm_trace_bundle(
                datapack_id=self.meko.live_datapack_id,
                account_id=acct,
                agent_id="risk-orchestrator",
                user_prompt=f"Evaluate event #{ev['event_id']} ({ev['channel']}) for {acct}",
                assistant_response=reasoning,
                reasoning=reasoning,
                plan=da_plan,
                input_tokens=measured_input_tokens,
                output_tokens=115,
                sar_payload=sar_payload,
                sar_filename=sar_filename,
            )
            conv_id = bundle["conversation_id"]
            artifact_hash = bundle["artifact_hash"] or None
        else:
            baseline_in_tok = self.yb.estimate_raw_history_tokens(acct, int(ev["event_id"]))
            self.meko.track_token_usage(
                datapack_id="baseline-no-meko",
                conversation_id=f"silo-{acct}",
                agent_id=signal.agent_id,
                input_tokens=baseline_in_tok,
                output_tokens=130,
            )

        self.yb.record_decision(
            account_id=acct,
            trigger_event_id=ev["event_id"],
            run_mode=self.run_mode,
            action=action,
            risk_score=combined_risk,
            meko_conversation_id=conv_id,
            meko_artifact_hash=artifact_hash,
            reasoning_summary=reasoning,
            conformal_p_value=conformal["conformal_p_value"],
            adjudication_status="PENDING",
        )

        self.otel.record_agent_invocation(
            "risk-orchestrator",
            account_id=acct,
            action=action,
            risk_score=combined_risk,
            duration_ms=0.1,
            input_tokens=measured_input_tokens,
            output_tokens=115 if self.use_meko_memory else 130,
            provider=(tier3_synthesis or {}).get("provider", "mekosun"),
            owasp_codes=owasp_codes,
        )
        if self.use_meko_memory:
            self.otel.record_tool_call(
                "meko.context_search",
                account_id=acct,
                result_count=recalled_live_total + len(recalled_patterns),
            )
        if signal.mandate_result is not None:
            self.otel.record_tool_call(
                "kya.verify_mandate",
                account_id=acct,
                result_count=0 if mandate_violation else 1,
                status="ERROR" if mandate_violation else "OK",
            )

        return {
            "event_id": ev["event_id"],
            "account_id": acct,
            "action": action,
            "risk_score": round(combined_risk, 3),
            "conformal_p_value": conformal["conformal_p_value"],
            "agent_id": signal.agent_id,
            "conversation_id": conv_id,
            "artifact_hash": artifact_hash,
            "poisoning_detected": poisoning_detected,
            "read_path_quarantined": read_path_quarantined,
            "coercion_detected": coercion_detected,
            "mandate_violation": mandate_violation,
            "mandate_result": signal.mandate_result,
            "consortium_hit": consortium_hit_flag,
            "voice_spoof_detected": signal.voice_spoof_detected,
            "owasp_agentic_risks": owasp_risks,
            "fincen_sar_metadata": fincen_sar_metadata,
            "regulatory_compliance": regulatory_compliance,
            "speedbump_prompt": tier3_synthesis["narrative"] if (tier3_synthesis and action == "INTERVENE_COERCION") else None,
            "tier3_provider": tier3_synthesis["provider"] if tier3_synthesis else None,
            "devils_advocate_verdict": da["verdict"],
            "motif_type": signal.motif_type,
            "cited_kb_policies": cited_kb_policies,
            "reasoning": reasoning,
        }

    def adjudicate_event(
        self,
        event_id: int,
        account_id: str,
        is_fraud: bool,
        source: str,
        risk_score: float,
        propensity: float = 1.0,
    ) -> None:
        """Record ground-truth / analyst / challenge adjudication and update IPCW conformal calibration."""
        status = "CONFIRMED_FRAUD" if is_fraud else "FALSE_POSITIVE"
        self._event_adjudications[event_id] = status
        if is_fraud:
            self._adjudications[account_id] = "CONFIRMED_FRAUD"
        elif self._adjudications.get(account_id) != "CONFIRMED_FRAUD":
            self._adjudications[account_id] = "FALSE_POSITIVE"
        self.yb.update_decision_adjudication(event_id, status, source)
        self.conformal.observe_adjudicated(score=risk_score, is_fraud=is_fraud, propensity=propensity)

    def promote_confirmed_week1_patterns(self) -> int:
        """Promote ONLY adjudicated CONFIRMED_FRAUD Week-1 TTPs into Meko, pgvector, and Consortium."""
        if not self.use_meko_memory:
            return 0
        if not self.meko.mock:
            # Resolve optimistic `hot_*` IDs to real Meko Cloud UUIDs before promoting
            self.meko.flush_warm_queue(timeout=45.0)
        promoted = 0
        for acct, mem_ids in self._account_memory_ids.items():
            if not mem_ids or acct in self._promoted_patterns:
                continue
            # Gap G4 fix: NEVER promote on raw `action == "BLOCK"`; require CONFIRMED_FRAUD adjudication
            if self._adjudications.get(acct) != "CONFIRMED_FRAUD":
                continue

            history = self._account_signal_history.get(acct, [])
            baseline = self.yb.get_account_baseline(acct)
            home_asn = baseline.get("home_asn")
            # Never promote a victim's legitimate home residential ISP (e.g. Comcast/BT) as an attacker ASN!
            asns = sorted({str(h["ip_asn"]) for h in history if h.get("ip_asn") and h.get("ip_asn") != home_asn})
            indicators = sorted({ind for h in history for ind in h.get("indicators", [])})
            channels = sorted({str(h["channel"]) for h in history if h.get("channel")})
            if not indicators:
                continue

            # Publish confirmed mule/device IOC to consortium in zero-PII HMAC form
            promo_meta = self._event_meta_for_promo.get(acct, {})
            if promo_meta.get("beneficiary_id") or promo_meta.get("device_hash"):
                self.consortium.publish_confirmed_mule(
                    source_bank=str(promo_meta.get("bank_id") or "BANK-A"),
                    beneficiary_id=promo_meta.get("beneficiary_id"),
                    device_hash=promo_meta.get("device_hash"),
                    ttp_label="+".join(indicators[:3]),
                    event_ts=str(promo_meta.get("event_ts") or ""),
                )

            sig_key = "|".join(asns) + "::" + "|".join(indicators)
            if sig_key in self._promoted_signatures:
                self._promoted_patterns.add(acct)
                continue

            neg_guardrail = (
                " Negative constraint: NEVER fire if valid AAL2 bitemporal travel notice exists without hard IOCs."
                if self._verified_travel_count > 0
                else ""
            )
            summary_text = (
                f"Confirmed TTP [{' '.join(asns)}] across channels [{', '.join(channels)}] "
                f"with indicators: {' '.join(indicators)}.{neg_guardrail}"
            )
            pattern_id = f"ttp_{len(self._promoted_signatures) + 1:02d}_{acct.lower()}"
            promo_metadata = {
                "ttp_signature": sig_key,
                "asns": asns,
                "indicators": indicators,
                "channels": channels,
                "source_account": acct,
                "adjudicated": True,
            }
            guard_res = screen_promotion_payload(
                summary_text=summary_text,
                metadata=promo_metadata,
                require_adjudicated=True,
            )
            if not guard_res["allowed"]:
                self._promotion_poison_blocked += 1
                continue

            real_mem_id = self.meko.resolve_memory_id(mem_ids[-1])
            self.meko.memory_promote(
                source_datapack_id=self.meko.live_datapack_id,
                target_datapack_id=self.meko.patterns_datapack_id,
                memory_id=real_mem_id,
                summary_text=summary_text,
                metadata=promo_metadata,
            )
            self.yb.upsert_attack_embedding(
                pattern_id=pattern_id,
                summary=summary_text,
                attack_type="+".join(indicators[:3]),
                confirmed=True,
            )
            self._promoted_patterns.add(acct)
            self._promoted_signatures.add(sig_key)
            promoted += 1
        return promoted
