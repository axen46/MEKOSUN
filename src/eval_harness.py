"""
Evaluation-only challenge simulation & delayed adjudication harness (ContextCon Challenge 03).

Kept strictly separate from `src/agents.py` so the online detection system never reads
ground-truth benchmark labels (`is_attack_gt`, `archetype_gt`).
"""

from __future__ import annotations

from typing import Any

from .agents import FraudAgentSystem


def simulate_challenge_outcome(
    system: FraudAgentSystem,
    ev: dict[str, Any],
    decision: dict[str, Any],
) -> dict[str, Any] | None:
    """Closed-loop simulation of STEP_UP (WebAuthn) and INTERVENE_COERCION (Cognitive Speed-Bump)."""
    action = decision.get("action")
    acct = ev["account_id"]
    ev_id = int(ev["event_id"])
    score = float(decision.get("risk_score") or 0.5)
    is_atk = bool(ev.get("is_attack_gt"))

    if action == "STEP_UP":
        is_app_coerced = ev.get("archetype_gt") == "app_coerced_scam"
        if (not is_atk) or is_app_coerced:
            # Legitimate customers AND coached APP victims hold the real passkey -> STEP_UP passes
            passed = True if is_app_coerced else (((ev_id * 2654435761) % 100) < 96)
            if passed:
                if not is_app_coerced:
                    system._step_up_passed += 1
                system.adjudicate_event(
                    ev_id,
                    acct,
                    is_fraud=is_app_coerced,
                    source="coerced_victim_passkey_slip" if is_app_coerced else "step_up_passkey",
                    risk_score=score,
                    propensity=0.85,
                )
                return {
                    "outcome": "PASSED_COERCED_VICTIM" if is_app_coerced else "PASSED_BENIGN",
                    "resolved_action": "ALLOW",
                }
            return {"outcome": "ABANDONED_BENIGN", "resolved_action": "STEP_UP"}

        system._step_up_failed += 1
        system.adjudicate_event(
            ev_id,
            acct,
            is_fraud=True,
            source="step_up_failed",
            risk_score=score,
            propensity=1.0,
        )
        return {"outcome": "FAILED_ATTACK", "resolved_action": "BLOCK"}

    if action == "INTERVENE_COERCION":
        if is_atk:
            system._coercion_aborted += 1
            system.adjudicate_event(
                ev_id,
                acct,
                is_fraud=True,
                source="coercion_speedbump_abort",
                risk_score=score,
                propensity=1.0,
            )
            if system.use_meko_memory and ev.get("beneficiary_id"):
                system.consortium.publish_confirmed_mule(
                    source_bank=str(ev.get("payload", {}).get("bank_id") or "BANK-A"),
                    beneficiary_id=ev.get("beneficiary_id"),
                    device_hash=None,  # Customer's own phone is NOT a mule device
                    ttp_label="app_bank_impersonation_scam",
                    event_ts=ev["event_ts"],
                )
            return {"outcome": "VICTIM_ABORTED_SCAM", "resolved_action": "BLOCK"}
        system.adjudicate_event(
            ev_id,
            acct,
            is_fraud=False,
            source="coercion_confirmed_safe",
            risk_score=score,
            propensity=0.90,
        )
        return {"outcome": "CONFIRMED_SAFE", "resolved_action": "ALLOW"}

    return None


def adjudicate_week1_delayed_labels(
    system: FraudAgentSystem,
    week1_events: list[dict[str, Any]],
) -> dict[str, int]:
    """Simulate Week-1 analyst / network chargeback resolution prior to pattern promotion."""
    gt_attack_by_acct: dict[str, bool] = {}
    for ev in week1_events:
        acct = ev["account_id"]
        if ev.get("is_attack_gt"):
            gt_attack_by_acct[acct] = True
        else:
            gt_attack_by_acct.setdefault(acct, False)

    confirmed_fraud = 0
    false_positives = 0
    for d in list(system.yb._decisions):
        acct = d["account_id"]
        if d["action"] not in ("BLOCK", "INTERVENE_COERCION"):
            continue
        ev_id = int(d["trigger_event_id"])
        if ev_id in system._event_adjudications:
            continue
        is_atk = gt_attack_by_acct.get(acct, False)
        system.adjudicate_event(
            ev_id,
            acct,
            is_fraud=is_atk,
            source="analyst_week1_review" if is_atk else "false_block_dispute",
            risk_score=float(d["risk_score"]),
            propensity=0.75 if is_atk else 1.0,
        )
        if is_atk:
            confirmed_fraud += 1
        else:
            false_positives += 1
    return {"confirmed_fraud": confirmed_fraud, "false_positives": false_positives}
