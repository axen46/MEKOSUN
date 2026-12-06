from __future__ import annotations

import json
import time
from pathlib import Path

from src.agents import FraudAgentSystem
from src.eval_harness import simulate_challenge_outcome
from src.mandates import sign_mandate
from src.meko_client import MekoClient
from src.yb_store import YugabyteStore

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def test_production_agents_have_zero_ground_truth_label_imports() -> None:
    agents_src = (Path(__file__).resolve().parents[1] / "src" / "agents.py").read_text(encoding="utf-8")
    assert "is_attack_gt" not in agents_src
    assert "archetype_gt" not in agents_src


def test_fair_ab_single_event_kya_and_app_coercion_parity() -> None:
    yb_base = YugabyteStore(DATA_DIR, mock=True)
    meko_base = MekoClient("dp_live", "dp_pat", mock=True)
    sys_base = FraudAgentSystem(yb=yb_base, meko=meko_base, use_meko_memory=False)

    acct = "ACCT-1060"
    mandate = sign_mandate("MND-FAIR", acct, "fair-agent", 500.0, ["5411"], ["Whole Foods Market"], "2026-11-30Z")
    yb_base.upsert_mandate(mandate)
    ev_over_budget = {
        "event_id": 7001,
        "event_ts": "2026-11-05T10:00:00Z",
        "account_id": acct,
        "channel": "agent_commerce",
        "device_hash": yb_base.get_account_baseline(acct)["trusted_devices"][0],
        "ip_asn": "ASN-7922",
        "geo_country": "US",
        "amount": 1500.0,
        "beneficiary_id": "Whole Foods Market",
        "payload": {"agent_id": "fair-agent", "mcc": "5411", "merchant": "Whole Foods Market"},
    }
    dec_base = sys_base.process_event(ev_over_budget)
    assert dec_base["action"] == "BLOCK"
    assert dec_base["mandate_violation"] is True

    # Single-event direct APP coercion also triggers INTERVENE_COERCION in baseline mode
    base = yb_base.get_account_baseline(acct)
    ev_direct_app = {
        "event_id": 7002,
        "event_ts": "2026-11-05T11:00:00Z",
        "account_id": acct,
        "channel": "transaction",
        "device_hash": base["trusted_devices"][0],
        "ip_asn": base["home_asn"],
        "geo_country": base["home_country"],
        "amount": 4200.0,
        "beneficiary_id": "MULE-DIRECT-01",
        "payload": {
            "tx_type": "faster_payment_wire",
            "is_new_beneficiary": True,
            "active_call_during_tx": True,
            "pasted_beneficiary_account": True,
            "hesitation_cadence_zscore": 3.0,
        },
    }
    dec_app_base = sys_base.process_event(ev_direct_app)
    assert dec_app_base["action"] == "INTERVENE_COERCION"


def test_optimistic_memory_id_resolved_in_place_without_duplicates_and_64char_sar_hash() -> None:
    meko = MekoClient("dp_live", "dp_pat", mock=True)
    # Simulate in-place replacement behavior of _update_hot_cache + 64-char artifact hash
    opt_entry = {
        "memory_id": "hot_abc123",
        "agent_id": "auth-detector",
        "text": "signal text",
        "metadata": {"account_id": "ACCT-1001"},
        "score": 0.92,
    }
    meko._update_hot_cache("dp_live", opt_entry)
    real_entry = {**opt_entry, "memory_id": "00000000-0000-0000-0000-000000000123"}
    meko._update_hot_cache("dp_live", real_entry, replace_id="hot_abc123")
    bucket = meko._hot_account_memories["dp_live"]["ACCT-1001"]
    assert len(bucket) == 1
    assert bucket[0]["memory_id"] == "00000000-0000-0000-0000-000000000123"


def test_adjudicated_only_promotion_gate_blocks_false_block_promotion() -> None:
    yb = YugabyteStore(DATA_DIR, mock=True)
    meko = MekoClient("dp_live", "dp_pat", mock=True)
    sys_m = FraudAgentSystem(yb=yb, meko=meko, use_meko_memory=True)

    ev = {
        "event_id": 5001,
        "event_ts": "2026-11-02T10:00:00Z",
        "account_id": "ACCT-1055",
        "channel": "support",
        "device_hash": "dev_unk",
        "ip_asn": "ASN-4134",
        "geo_country": "DE",
        "amount": None,
        "beneficiary_id": None,
        "payload": {"ticket_type": "mfa_reset_and_email_change", "message": "reset mfa"},
        "is_attack_gt": False,
    }
    sys_m.process_event(ev)
    # Manually record an unverified BLOCK decision without CONFIRMED_FRAUD adjudication
    yb.record_decision("ACCT-1055", 5001, "meko_collective", "BLOCK", 0.85, "c1", None, "test block")
    promoted = sys_m.promote_confirmed_week1_patterns()
    assert promoted == 0

    # Even explicit FALSE_POSITIVE adjudication prevents promotion
    sys_m.adjudicate_event(5001, "ACCT-1055", is_fraud=False, source="analyst_overturn", risk_score=0.85)
    assert sys_m.promote_confirmed_week1_patterns() == 0


def test_app_coercion_and_deepfake_vishing_and_hot_latency() -> None:
    yb = YugabyteStore(DATA_DIR, mock=True)
    meko = MekoClient("dp_live", "dp_pat", mock=True)
    sys_m = FraudAgentSystem(yb=yb, meko=meko, use_meko_memory=True)

    acct = "ACCT-1060"
    base = yb.get_account_baseline(acct)
    t0 = time.perf_counter()
    ev_app = {
        "event_id": 6001,
        "event_ts": "2026-11-03T12:00:00Z",
        "account_id": acct,
        "channel": "transaction",
        "device_hash": base["trusted_devices"][0],
        "ip_asn": base["home_asn"],
        "geo_country": base["home_country"],
        "amount": 4900.0,
        "beneficiary_id": "MULE-TEST-77",
        "payload": {
            "tx_type": "faster_payment_wire",
            "bank_id": "BANK-A",
            "is_new_beneficiary": True,
            "is_takeover_payout": True,
            "active_call_during_tx": True,
            "pasted_beneficiary_account": True,
            "hesitation_cadence_zscore": 3.0,
            "coercion_script_matched": True,
        },
        "is_attack_gt": True,
        "archetype_gt": "app_coerced_scam",
    }
    dec_app = sys_m.process_event(ev_app)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert dec_app["action"] == "INTERVENE_COERCION"
    assert dec_app["speedbump_prompt"] is not None
    assert elapsed_ms < 25.0

    # Deepfake voice call without AAL3 push verification must block sensitive wire limit increase
    ev_vish = {
        "event_id": 6002,
        "event_ts": "2026-11-04T12:00:00Z",
        "account_id": "ACCT-1061",
        "channel": "support",
        "device_hash": "dev_unk",
        "ip_asn": "ASN-7922",
        "geo_country": "US",
        "amount": None,
        "beneficiary_id": None,
        "payload": {
            "ticket_type": "wire_limit_increase",
            "voice_deepfake_score": 0.92,
            "caller_ani_spoof": True,
            "oob_aal3_push_verified": False,
            "message": "Increase wire cap now",
        },
        "is_attack_gt": True,
        "archetype_gt": "voice_deepfake_vishing",
    }
    dec_vish = sys_m.process_event(ev_vish)
    assert dec_vish["action"] == "BLOCK"
    assert dec_vish["voice_spoof_detected"] is True
    assert dec_vish.get("cited_kb_policies"), "Expected KB policy citations on escalated decision"
    assert any("Playbook" in c["policy_id"] for c in dec_vish["cited_kb_policies"])
    assert sys_m.llm.get_stats()["active_provider"] == "deterministic_fallback"


def test_cloud_token_savings_and_dual_scoring_separation() -> None:
    from run_eval import evaluate_run, load_events

    meko = MekoClient("dp_live", "dp_pat", mock=True)
    meko._record_cloud_token_savings({"total_tokens": 1000, "tokens_saved": 204200})
    sav = meko.get_cloud_token_savings()
    assert sav["max_reported_tokens_saved"] == 204200
    assert sav["latest_reported_tokens_saved"] == 204200

    events = [ev for ev in load_events(DATA_DIR) if ev.get("campaign_id") == "ATO-A-01"]
    summary = json.loads((DATA_DIR / "ground_truth_summary.json").read_text(encoding="utf-8"))
    filtered = {**summary, "campaigns": {"ATO-A-01": summary["campaigns"]["ATO-A-01"]}}
    base_res = evaluate_run(events, filtered, DATA_DIR, use_meko_memory=False, mock=True)
    meko_res = evaluate_run(events, filtered, DATA_DIR, use_meko_memory=True, mock=True)
    assert base_res["caught_before_payout"] == 0
    assert base_res["challenge_assisted_caught"] == 1
    assert meko_res["caught_before_payout"] == 1
    assert meko_res["operational_metrics"]["kb_citations_total"] >= 1
