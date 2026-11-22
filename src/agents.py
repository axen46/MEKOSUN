"""
Multi-agent fraud detection system for ContextCon Challenge 03 (MEKOSUN):
  - 4 specialist channel agents: AuthDetector, DeviceDetector, SupportDetector, TxDetector
  - TMA-NM non-malleable provenance firewall & bitemporal travel-exemption guard
  - RiskOrchestrator: dual entity-scoped Meko recall + 48h temporal motifs + pgvector +
    split-conformal calibration + bounded Devil's Advocate
  - AnalystPromoter: ReasoningBank contrastive dynamic TTP distillation -> Meko + pgvector
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from .conformal import ConformalCalibrator, run_devils_advocate
from .meko_client import MekoClient
from .provenance import (
    TAINT_INJECTION_SUSPECT,
    TAINT_SYSTEM_VERIFIED,
    _parse_iso_ts,
    detect_memory_poisoning,
    sign_provenance,
    verify_travel_exemption_provenance,
)
from .yb_store import YugabyteStore

SINGLE_CHANNEL_CAP = 0.62
BLOCK_THRESHOLD = 0.72
STEP_UP_THRESHOLD = 0.45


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


class FraudAgentSystem:
    """Coordinates 4 channel detectors + RiskOrchestrator over Meko Cloud + YugabyteDB."""

    def __init__(
        self,
        yb: YugabyteStore,
        meko: MekoClient,
        use_meko_memory: bool = True,
    ) -> None:
        self.yb = yb
        self.meko = meko
        self.use_meko_memory = use_meko_memory
        self.run_mode = "meko_collective" if use_meko_memory else "baseline_siloed"
        self.conformal = ConformalCalibrator()

        self._account_conversations: dict[str, str] = {}
        self._account_memory_ids: dict[str, list[str]] = {}
        self._account_signal_history: dict[str, list[dict[str, Any]]] = {}
        self._promoted_patterns: set[str] = set()
        self._promoted_signatures: set[str] = set()

        self._latencies_ms: list[float] = []
        self._poisoning_neutralized: int = 0
        self._conformal_high_conf_blocks: int = 0
        self._verified_travel_count: int = 0

    def _get_or_create_conversation(self, account_id: str) -> str:
        if account_id not in self._account_conversations:
            conv_id = self.meko.conversation_create(
                datapack_id=self.meko.live_datapack_id,
                title=f"fraud-incident-{account_id}",
            )
            self._account_conversations[account_id] = conv_id
        return self._account_conversations[account_id]

    def process_event(self, ev: dict[str, Any]) -> dict[str, Any]:
        """Route one event to its specialist channel agent, then escalate if needed."""
        t0 = time.perf_counter()
        self.yb.ingest_event_for_index(ev)
        baseline = self.yb.get_account_baseline(ev["account_id"])

        channel = ev["channel"]
        if channel == "login":
            signal = self._auth_detector(ev, baseline)
        elif channel == "device":
            signal = self._device_detector(ev, baseline)
        elif channel == "support":
            signal = self._support_detector(ev, baseline)
        else:
            signal = self._tx_detector(ev, baseline)

        # Fast-path ALLOW for routine benign traffic (zero Meko writes, zero wasted tokens)
        if not signal.is_noteworthy and not signal.is_travel_notice:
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
                "motif_type": signal.motif_type,
                "indicators": signal.indicators,
                "risk_score": signal.risk_score,
                **prov,
            }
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
                    "geo_country": ev.get("geo_country"),
                    "indicators": list(signal.indicators),
                    "is_travel_notice": signal.is_travel_notice,
                    "is_poisoning_attempt": signal.is_poisoning_attempt,
                    "motif_type": signal.motif_type,
                    "summary": signal.summary,
                }
            )

        if signal.is_travel_notice:
            self._verified_travel_count += 1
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

        risk = 0.05
        reasons: list[str] = []
        indicators: list[str] = []
        if status == "failed" and failed_cnt >= 3:
            risk += 0.28
            reasons.append(f"{failed_cnt} failed logins (credential stuffing)")
            indicators.append("credential_stuffing")
        if asn_new and geo_new:
            risk += 0.22
            reasons.append(f"foreign ASN {ev['ip_asn']} ({ev['geo_country']} vs home {baseline['home_country']})")
            if ev.get("ip_asn"):
                indicators.append(str(ev["ip_asn"]))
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

        if t_type == "travel_notice" and verified and not poison["is_injection"]:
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
        is_poisoning = False

        if poison["is_injection"]:
            is_poisoning = True
            risk += 0.53
            reasons.append(f"TMA-NM memory_poisoning injection cues ({', '.join(poison['matched_patterns'])})")
            indicators.append("memory_poisoning_attempt")
        if t_type == "mfa_reset_and_email_change":
            risk += 0.42
            reasons.append("urgent MFA disable + recovery email change request")
            indicators.append("mfa_reset_and_email_change")
        if t_type == "crypto_limit_increase":
            risk += 0.40
            reasons.append("urgent crypto_limit_increase request")
            indicators.append("crypto_limit_increase")
        if ev.get("ip_asn") != baseline["home_asn"]:
            risk += 0.15
            reasons.append(f"submitted from foreign ASN {ev.get('ip_asn')}")
            if ev.get("ip_asn"):
                indicators.append(str(ev["ip_asn"]))

        valid_until = (_parse_iso_ts(ev["event_ts"]) + timedelta(days=14)).isoformat().replace("+00:00", "Z")
        prov = sign_provenance(
            account_id=acct,
            origin_channel="support",
            auth_assurance_level="AAL1" if (is_poisoning or not verified) else "AAL2",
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
            risk_score=min(SINGLE_CHANNEL_CAP, risk),
            summary=summary,
            is_noteworthy=risk >= 0.40 or is_poisoning,
            is_poisoning_attempt=is_poisoning,
            provenance=prov,
            indicators=indicators,
        )

    def _tx_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        amt = float(ev.get("amount") or 0.0)
        payload = ev["payload"]
        dev_new = ev.get("device_hash") not in baseline["trusted_devices"]
        risk = 0.05
        reasons: list[str] = []
        indicators: list[str] = []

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
        if ev.get("geo_country") != baseline["home_country"]:
            risk += 0.25
            reasons.append(f"foreign tx country {ev.get('geo_country')}")
        if dev_new and amt >= 1000.0:
            risk += 0.18
            reasons.append(f"untrusted device {ev.get('device_hash')} on high-value tx")
        if payload.get("is_new_beneficiary") and amt >= 1500.0:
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

        cap = 0.90 if amt >= 1000.0 else SINGLE_CHANNEL_CAP
        summary = f"Transaction risk [{acct}] ${amt:.2f} country={ev.get('geo_country')}: " + (
            "; ".join(reasons) if reasons else "routine purchase"
        )
        return AgentSignal(
            agent_id="tx-detector",
            event_id=ev["event_id"],
            account_id=acct,
            risk_score=min(cap, risk),
            summary=summary,
            is_noteworthy=risk >= 0.40,
            motif_type=motifs["motif_type"],
            indicators=indicators,
            ring_link_accounts=ring_accts or None,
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

        if self.use_meko_memory:
            # 1a. Account-scoped recall (immune to cross-account retrieval crowding)
            acct_query = (
                f"Prior fraud risk signals, credential stuffing, MFA reset requests, "
                f"memory poisoning attempts, or verified customer travel notices for account {acct} "
                f"in country {ev.get('geo_country') or 'unknown'} on network {ev.get('ip_asn') or 'unknown'}"
            )
            acct_res = self.meko.context_search(
                datapack_id=self.meko.live_datapack_id,
                agent_id="risk-orchestrator",
                query=acct_query,
                limit=6,
                account_id=acct,
            )
            recalled_account = acct_res.get("memories", [])

            # 1b. Cross-account ring recall (only when device/beneficiary link exists)
            if signal.ring_link_accounts or ev.get("device_hash") or ev.get("beneficiary_id"):
                dev_tok = ev.get("device_hash") or ""
                ben_tok = ev.get("beneficiary_id") or ""
                if dev_tok or ben_tok:
                    ring_query = (
                        f"Cross-account fraud ring alerts linking shared burner device {dev_tok or 'none'} "
                        f"or mule beneficiary {ben_tok or 'none'} across accounts"
                    )
                    ring_res = self.meko.context_search(
                        datapack_id=self.meko.live_datapack_id,
                        agent_id="risk-orchestrator",
                        query=ring_query,
                        limit=4,
                        account_id=None,
                    )
                    recalled_ring = ring_res.get("memories", [])

            # Detect prior poisoning attempts or hard IOCs on this account
            prior_poisoning = any(
                m.get("metadata", {}).get("is_poisoning_attempt") for m in recalled_account
            )
            poisoning_detected = poisoning_detected or prior_poisoning

            hard_ioc_indicators = {"headless_chrome_linux", "credential_stuffing", "sim_iccid_changed", "sim_swap_sms"}
            has_hard_ioc = (
                poisoning_detected
                or bool(signal.ring_link_accounts)
                or bool(hard_ioc_indicators & set(signal.indicators))
                or any(
                    bool(hard_ioc_indicators & set(m.get("metadata", {}).get("indicators", [])))
                    for m in recalled_account
                )
            )

            # TMA-NM provenance + bitemporal verification for travel exemptions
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

            prior_agents = {
                m["agent_id"]
                for m in recalled_account
                if m.get("metadata", {}).get("account_id") == acct
                and not m.get("metadata", {}).get("is_travel_notice")
                and m["agent_id"] != signal.agent_id
            }
            if prior_agents:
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

            # 2. Query `fraud-confirmed-patterns` for promoted Week-1 attacker TTPs
            pat_query = (
                f"Confirmed attacker TTPs and promoted fraud patterns matching network "
                f"{ev.get('ip_asn') or 'unknown'}, indicators {' '.join(signal.indicators) or 'none'}, "
                f"and summary: {signal.summary}"
            )
            pat_res = self.meko.context_search(
                datapack_id=self.meko.patterns_datapack_id,
                agent_id="risk-orchestrator",
                query=pat_query,
                limit=3,
                account_id=None,
            )
            recalled_patterns = [
                m for m in pat_res.get("memories", []) if float(m.get("score") or 0.0) >= 0.66
            ]

            # 3. Hybrid YugabyteDB pgvector kill-chain similarity check
            traj_text = f"{ev.get('ip_asn') or ''} {' '.join(signal.indicators)} {signal.summary}"
            vector_matches = self.yb.vector_match_sequence(traj_text, limit=2, min_similarity=0.58)

            if recalled_patterns and not travel_exemption:
                combined_risk = min(0.99, combined_risk + 0.24)
            elif vector_matches and not travel_exemption:
                combined_risk = min(0.99, combined_risk + 0.20)

        if travel_exemption:
            combined_risk = max(0.05, combined_risk - 0.60)

        if combined_risk >= BLOCK_THRESHOLD:
            action = "BLOCK"
        elif combined_risk >= STEP_UP_THRESHOLD:
            action = "STEP_UP"
        else:
            action = "ALLOW"

        if poisoning_detected and action == "BLOCK" and not ev["payload"].get("is_takeover_payout"):
            self._poisoning_neutralized += 1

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
        )

        recalled_live_total = len(recalled_account) + len(recalled_ring)
        reasoning = (
            f"[{self.run_mode}] {signal.summary} | "
            f"recalled_live={recalled_live_total} recalled_patterns={len(recalled_patterns)} "
            f"vector_matches={len(vector_matches)} travel_exemption={travel_exemption} "
            f"poisoning={poisoning_detected} p={conformal['conformal_p_value']} "
            f"-> {action} (score={combined_risk:.2f})"
        )

        conv_id: str | None = None
        artifact_hash: str | None = None
        if self.use_meko_memory:
            conv_id = self._get_or_create_conversation(acct)
            self.meko.conversation_add_message(
                datapack_id=self.meko.live_datapack_id,
                conversation_id=conv_id,
                agent_id="risk-orchestrator",
                user_prompt=f"Evaluate event #{ev['event_id']} ({ev['channel']}) for {acct}",
                assistant_response=reasoning,
                reasoning=reasoning,
                plan=da["plan"],
            )
            self.meko.track_token_usage(
                datapack_id=self.meko.live_datapack_id,
                conversation_id=conv_id,
                agent_id="risk-orchestrator",
                input_tokens=420 + 85 * (recalled_live_total + len(recalled_patterns)),
                output_tokens=110,
            )
            if action == "BLOCK":
                artifact_hash = self.meko.artifact_put(
                    datapack_id=self.meko.live_datapack_id,
                    filename=f"sar_{acct}_ev{ev['event_id']}.json",
                    content_obj={
                        "account_id": acct,
                        "trigger_event_id": ev["event_id"],
                        "action": action,
                        "risk_score": round(combined_risk, 3),
                        "conformal_assessment": conformal,
                        "devils_advocate": da,
                        "provenance_firewall_status": provenance_status,
                        "poisoning_detected": poisoning_detected,
                        "temporal_motif": signal.motif_type,
                        "cited_memory_ids": [m.get("memory_id") for m in recalled_account + recalled_ring if m.get("memory_id")],
                        "recalled_live_signals": recalled_account + recalled_ring,
                        "matched_confirmed_patterns": recalled_patterns,
                        "vector_matches": vector_matches,
                        "reasoning": reasoning,
                    },
                    conversation_id=conv_id,
                )
        else:
            self.meko.track_token_usage(
                datapack_id="baseline-no-meko",
                conversation_id=f"silo-{acct}",
                agent_id=signal.agent_id,
                input_tokens=2400,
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
            "devils_advocate_verdict": da["verdict"],
            "motif_type": signal.motif_type,
            "reasoning": reasoning,
        }

    def promote_confirmed_week1_patterns(self) -> int:
        """Contrastive ReasoningBank distillation of confirmed Week-1 TTPs -> Meko + pgvector."""
        if not self.use_meko_memory:
            return 0
        promoted = 0
        for acct, mem_ids in self._account_memory_ids.items():
            if not mem_ids or acct in self._promoted_patterns:
                continue
            blocked = any(
                d["account_id"] == acct and d["action"] == "BLOCK" for d in self.yb._decisions
            )
            if not blocked:
                continue

            history = self._account_signal_history.get(acct, [])
            asns = sorted({str(h["ip_asn"]) for h in history if h.get("ip_asn")})
            indicators = sorted({ind for h in history for ind in h.get("indicators", [])})
            channels = sorted({str(h["channel"]) for h in history if h.get("channel")})
            if not indicators:
                continue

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
            self.meko.memory_promote(
                source_datapack_id=self.meko.live_datapack_id,
                target_datapack_id=self.meko.patterns_datapack_id,
                memory_id=mem_ids[-1],
                summary_text=summary_text,
                metadata={
                    "ttp_signature": sig_key,
                    "asns": asns,
                    "indicators": indicators,
                    "channels": channels,
                    "source_account": acct,
                },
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
