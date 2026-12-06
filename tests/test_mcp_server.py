from __future__ import annotations

import asyncio
from pathlib import Path

import mcp_server
from src.yb_store import YugabyteStore

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def test_mcp_server_registers_all_five_tools_and_yugabyte_healthcheck() -> None:
    tools = asyncio.run(mcp_server.mcp.list_tools())
    names = {t.name for t in tools}
    assert {
        "yb_get_account_baseline",
        "yb_find_temporal_motifs",
        "yb_vector_match_sequence",
        "kya_verify_mandate",
        "score_fraud_event",
    }.issubset(names)

    with YugabyteStore(DATA_DIR, mock=True) as yb:
        health = yb.healthcheck()
        assert health["connected"] is False
        assert health["mode"] == "local_jsonl_fallback"
        assert health["accounts"] >= 100


def test_mcp_server_tools_and_cross_turn_shared_memory() -> None:
    base = mcp_server.yb_get_account_baseline("ACCT-1001")
    assert base["baseline"]["account_id"] == "ACCT-1001"

    motifs = mcp_server.yb_find_temporal_motifs(
        account_id="ACCT-1012",
        event_ts="2026-11-20T00:00:00Z",
        window_hours=48,
    )
    assert "motif_type" in motifs

    vec_res = mcp_server.yb_vector_match_sequence(
        "ASN-4134 headless_chrome_linux credential_stuffing mfa_reset_and_email_change card_probe"
    )
    assert len(vec_res["matches"]) >= 1

    kya_res = mcp_server.kya_verify_mandate(
        account_id="ACCT-1043",
        agent_id="shopping-agent-v1",
        amount=495.0,
        mcc="5947",
        merchant="UntrustedGiftCards.io",
        prompt_injection_suspected=True,
    )
    assert kya_res["verification"]["valid"] is False

    # Cross-turn MCP shared memory: external support client records verified travel -> payment recalls it cleanly
    t1 = mcp_server.score_fraud_event(
        account_id="ACCT-1026",
        channel="support",
        geo_country="JP",
        ticket_type="travel_notice",
        verified_customer=True,
        travel_country="JP",
        message="Customer verified in Tokyo through 2026-12-01",
    )
    assert t1["decision"]["action"] == "ALLOW"

    t2 = mcp_server.score_fraud_event(
        account_id="ACCT-1026",
        channel="transaction",
        amount=1850.0,
        geo_country="JP",
        ip_asn="ASN-4713",
    )
    assert t2["decision"]["action"] in ("ALLOW", "STEP_UP")
    assert "travel_exemption=True" in t2["decision"]["reasoning"] or t2["decision"]["action"] == "ALLOW"
