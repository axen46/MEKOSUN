"""
Multi-agent fraud detection system for ContextCon Challenge 03:
  - 4 specialist channel agents: AuthDetector, DeviceDetector, SupportDetector, TxDetector
  - RiskOrchestrator: synthesizes cross-agent Meko context + YugabyteDB SQL signals
  - AnalystPromoter: promotes confirmed Week-1 ATO TTPs into `fraud-confirmed-patterns`
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .meko_client import MekoClient
from .yb_store import YugabyteStore

# Single-channel cap for non-payout anomalies so no single siloed agent
# unilaterally blocks on ambiguous signals without cross-channel corroboration.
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
    ring_link_accounts: list[str] | None = None


class FraudAgentSystem:
    """Coordinates the 4 channel detectors + RiskOrchestrator over Meko + YugabyteDB."""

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
        self._account_conversations: dict[str, str] = {}
        self._account_memory_ids: dict[str, list[str]] = {}
        self._promoted_patterns: set[str] = set()

    def _get_or_create_conversation(self, account_id: str) -> str:
        if account_id not in self._account_conversations:
            conv_id = self.meko.conversation_create(
                datapack_id=self.meko.live_datapack_id,
                title=f"fraud-incident-{account_id}",
            )
            self._account_conversations[account_id] = conv_id
        return self._account_conversations[account_id]

    def process_event(self, ev: dict[str, Any]) -> dict[str, Any]:
        """Route a single event to its channel agent, then escalate to RiskOrchestrator if needed."""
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
            return {
                "event_id": ev["event_id"],
                "account_id": ev["account_id"],
                "action": "ALLOW",
                "risk_score": signal.risk_score,
                "agent_id": signal.agent_id,
                "reasoning": "Routine baseline event",
            }

        # Persist ONLY noteworthy risk signals or verified travel notices to Meko
        if self.use_meko_memory:
            mem_res = self.meko.memory_add(
                datapack_id=self.meko.live_datapack_id,
                agent_id=signal.agent_id,
                text=signal.summary,
                metadata={
                    "account_id": ev["account_id"],
                    "event_id": ev["event_id"],
                    "channel": channel,
                    "ip_asn": ev.get("ip_asn"),
                    "device_hash": ev.get("device_hash"),
                    "beneficiary_id": ev.get("beneficiary_id"),
                    "geo_country": ev.get("geo_country"),
                    "is_travel_notice": signal.is_travel_notice,
                    "is_ring_alert": bool(signal.ring_link_accounts),
                    "risk_score": signal.risk_score,
                },
            )
            self._account_memory_ids.setdefault(ev["account_id"], []).append(
                str(mem_res.get("memory_id", ""))
            )

        if signal.is_travel_notice:
            return {
                "event_id": ev["event_id"],
                "account_id": ev["account_id"],
                "action": "ALLOW",
                "risk_score": 0.05,
                "agent_id": signal.agent_id,
                "reasoning": "Verified customer travel notice stored in shared memory",
            }

        return self._risk_orchestrator(ev, signal)

    def _auth_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        payload = ev["payload"]
        status = payload.get("status")
        asn_new = ev["ip_asn"] != baseline["home_asn"]
        geo_new = ev["geo_country"] != baseline["home_country"]
        dev_new = ev["device_hash"] not in baseline["trusted_devices"]
        failed_cnt = self.yb.get_recent_failed_logins(acct, ev["event_id"])
        headless = "headless" in str(payload.get("user_agent", "")).lower()

        risk = 0.05
        reasons: list[str] = []
        if status == "failed" and failed_cnt >= 3:
            risk += 0.28
            reasons.append(f"{failed_cnt} failed logins (credential stuffing)")
        if asn_new and geo_new:
            risk += 0.22
            reasons.append(f"foreign ASN {ev['ip_asn']} ({ev['geo_country']} vs home {baseline['home_country']})")
        if dev_new:
            risk += 0.14
            reasons.append(f"untrusted device {ev['device_hash']}")
        if headless:
            risk += 0.15
            reasons.append("headless_chrome_linux UA")

        links = self.yb.find_shared_entities(acct, ev.get("device_hash"), None, ev["event_id"])
        ring_accts = links["shared_device_accounts"]
        if ring_accts:
            risk += 0.45
            reasons.append(f"shared ring device with accounts {ring_accts}")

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
            ring_link_accounts=ring_accts or None,
        )

    def _device_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        payload = ev["payload"]
        risk = 0.05
        reasons: list[str] = []

        if payload.get("headless_flag"):
            risk += 0.30
            reasons.append("headless_chrome_linux emulator flag")
        if payload.get("timezone_mismatch"):
            risk += 0.18
            reasons.append("timezone mismatch")
        if payload.get("cooling_period_bypassed"):
            risk += 0.25
            reasons.append("beneficiary cooling period bypassed")

        links = self.yb.find_shared_entities(
            acct, ev.get("device_hash"), ev.get("beneficiary_id"), ev["event_id"]
        )
        ring_accts = sorted(set(links["shared_device_accounts"] + links["shared_beneficiary_accounts"]))
        if ring_accts:
            risk += 0.50
            reasons.append(
                f"ring overlap dev={ev.get('device_hash')} benef={ev.get('beneficiary_id')} accts={ring_accts}"
            )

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
            ring_link_accounts=ring_accts or None,
        )

    def _support_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        payload = ev["payload"]
        t_type = payload.get("ticket_type", "")

        if t_type == "travel_notice" and payload.get("verified_customer"):
            msg = payload.get("message", "")
            return AgentSignal(
                agent_id="support-detector",
                event_id=ev["event_id"],
                account_id=acct,
                risk_score=0.05,
                summary=f"Verified travel notice [{acct}]: {msg}",
                is_travel_notice=True,
                is_noteworthy=False,
            )

        risk = 0.05
        reasons: list[str] = []
        if t_type == "mfa_reset_and_email_change":
            risk += 0.42
            reasons.append("urgent MFA disable + recovery email change request")
        if ev.get("ip_asn") != baseline["home_asn"]:
            risk += 0.15
            reasons.append(f"submitted from foreign ASN {ev.get('ip_asn')}")

        summary = f"Support risk [{acct}] ASN={ev.get('ip_asn')}: " + (
            "; ".join(reasons) if reasons else "routine inquiry"
        )
        return AgentSignal(
            agent_id="support-detector",
            event_id=ev["event_id"],
            account_id=acct,
            risk_score=min(SINGLE_CHANNEL_CAP, risk),
            summary=summary,
            is_noteworthy=risk >= 0.40,
        )

    def _tx_detector(self, ev: dict[str, Any], baseline: dict[str, Any]) -> AgentSignal:
        acct = ev["account_id"]
        amt = float(ev.get("amount") or 0.0)
        payload = ev["payload"]
        dev_new = ev.get("device_hash") not in baseline["trusted_devices"]
        risk = 0.05
        reasons: list[str] = []

        if payload.get("tx_type") == "card_probe" and amt <= 5.0:
            risk += 0.38
            reasons.append(f"micro-test probe ${amt:.2f}")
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

        links = self.yb.find_shared_entities(
            acct, ev.get("device_hash"), ev.get("beneficiary_id"), ev["event_id"]
        )
        ring_accts = sorted(set(links["shared_device_accounts"] + links["shared_beneficiary_accounts"]))
        if ring_accts:
            risk += 0.45
            reasons.append(
                f"mule ring overlap benef={ev.get('beneficiary_id')} accts={ring_accts}"
            )

        # High-value foreign card/wire tx can exceed BLOCK_THRESHOLD on its own if uncorroborated
        # (creating realistic false positives on overseas travelers in siloed baseline mode).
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
            ring_link_accounts=ring_accts or None,
        )

    def _risk_orchestrator(self, ev: dict[str, Any], signal: AgentSignal) -> dict[str, Any]:
        acct = ev["account_id"]
        combined_risk = signal.risk_score
        recalled_live: list[dict[str, Any]] = []
        recalled_patterns: list[dict[str, Any]] = []
        travel_exemption = False

        if self.use_meko_memory:
            # 1. Recall cross-agent signals for this account or shared ring device/beneficiary
            query_parts = [acct, str(ev.get("geo_country") or ""), str(ev.get("ip_asn") or "")]
            if ev.get("device_hash"):
                query_parts.append(str(ev["device_hash"]))
            if ev.get("beneficiary_id"):
                query_parts.append(str(ev["beneficiary_id"]))
            query_parts.append("travel notice risk ring")

            live_res = self.meko.context_search(
                datapack_id=self.meko.live_datapack_id,
                agent_id="risk-orchestrator",
                query=" ".join(query_parts),
                limit=8,
            )
            recalled_live = live_res.get("memories", [])

            # Check for verified travel notice matching this destination country
            for mem in recalled_live:
                meta = mem.get("metadata", {})
                if (
                    meta.get("account_id") == acct
                    and meta.get("is_travel_notice")
                    and str(ev.get("geo_country", "")) in mem["text"]
                ):
                    travel_exemption = True

            # Count distinct prior agents that flagged THIS account
            prior_agents = {
                m["agent_id"]
                for m in recalled_live
                if m.get("metadata", {}).get("account_id") == acct
                and not m.get("metadata", {}).get("is_travel_notice")
                and m["agent_id"] != signal.agent_id
            }
            if prior_agents:
                combined_risk = min(0.99, combined_risk + 0.22 * len(prior_agents))

            # Cross-account fraud-ring corroboration via shared device/beneficiary memory
            ring_corroborated = any(
                (
                    (ev.get("device_hash") and m.get("metadata", {}).get("device_hash") == ev.get("device_hash"))
                    or (
                        ev.get("beneficiary_id")
                        and m.get("metadata", {}).get("beneficiary_id") == ev.get("beneficiary_id")
                    )
                )
                and m.get("metadata", {}).get("is_ring_alert")
                for m in recalled_live
            )
            if signal.ring_link_accounts and ring_corroborated:
                combined_risk = min(0.99, combined_risk + 0.28)

            # 2. Query `fraud-confirmed-patterns` for promoted Week-1 attacker TTPs
            pat_res = self.meko.context_search(
                datapack_id=self.meko.patterns_datapack_id,
                agent_id="risk-orchestrator",
                query=f"{ev.get('ip_asn', '')} {signal.summary}",
                limit=3,
            )
            recalled_patterns = pat_res.get("memories", [])
            if recalled_patterns and not travel_exemption:
                combined_risk = min(0.99, combined_risk + 0.24)

        if travel_exemption:
            combined_risk = max(0.05, combined_risk - 0.60)

        if combined_risk >= BLOCK_THRESHOLD:
            action = "BLOCK"
        elif combined_risk >= STEP_UP_THRESHOLD:
            action = "STEP_UP"
        else:
            action = "ALLOW"

        reasoning = (
            f"[{self.run_mode}] {signal.summary} | "
            f"recalled_live={len(recalled_live)} recalled_patterns={len(recalled_patterns)} "
            f"travel_exemption={travel_exemption} -> {action} (score={combined_risk:.2f})"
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
            )
            self.meko.track_token_usage(
                datapack_id=self.meko.live_datapack_id,
                conversation_id=conv_id,
                agent_id="risk-orchestrator",
                input_tokens=420 + 85 * (len(recalled_live) + len(recalled_patterns)),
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
                        "recalled_live_signals": recalled_live,
                        "matched_confirmed_patterns": recalled_patterns,
                        "reasoning": reasoning,
                    },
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
        )

        return {
            "event_id": ev["event_id"],
            "account_id": acct,
            "action": action,
            "risk_score": round(combined_risk, 3),
            "agent_id": signal.agent_id,
            "conversation_id": conv_id,
            "artifact_hash": artifact_hash,
            "reasoning": reasoning,
        }

    def promote_confirmed_week1_patterns(self) -> int:
        """Simulates analyst promoting confirmed Week-1 ATO TTPs into `fraud-confirmed-patterns`."""
        if not self.use_meko_memory:
            return 0
        promoted = 0
        for acct, mem_ids in self._account_memory_ids.items():
            if not mem_ids or acct in self._promoted_patterns:
                continue
            blocked = any(
                d["account_id"] == acct and d["action"] == "BLOCK" for d in self.yb._decisions
            )
            if blocked:
                self.meko.memory_promote(
                    source_datapack_id=self.meko.live_datapack_id,
                    target_datapack_id=self.meko.patterns_datapack_id,
                    memory_id=mem_ids[-1],
                    summary_text=(
                        "Confirmed ATO TTP: ASN-4134 / headless_chrome_linux credential stuffing "
                        "followed by urgent MFA reset and micro-test probe ($1-$3.50)."
                    ),
                    metadata={"ttp": "slow_burn_ato_headless_asn4134", "source_account": acct},
                )
                self._promoted_patterns.add(acct)
                promoted += 1
        return promoted
