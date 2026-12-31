#!/usr/bin/env python3
"""
Outbound MEKOSUN Fraud & YugabyteDB MCP Server (`mcp.server.mcpserver.MCPServer`).

Exposes 5 cross-client MCP tools so external agents (Claude Desktop, Cursor, Codex,
or Meko WorkbenchLM) can inspect YugabyteDB baselines/motifs/pgvector embeddings,
verify cryptographic AP2 KYA spend mandates, and score or share cross-channel
fraud/travel signals via MEKOSUN's shared collective memory plane.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agents import FraudAgentSystem  # noqa: E402
from src.mandates import verify_agent_transaction  # noqa: E402
from src.meko_client import MekoClient  # noqa: E402
from src.yb_store import YugabyteStore  # noqa: E402

load_dotenv(ROOT / ".env")

mcp = MCPServer(
    name="mekosun-fraud-mcp",
    title="MEKOSUN Fraud & YugabyteDB MCP Server",
    instructions=(
        "Cross-client fraud intelligence, YugabyteDB YSQL/pgvector baselines & motifs, "
        "AP2 KYA mandate verification, and Meko collective memory scoring."
    ),
)

_RUNTIME_LOCK = threading.RLock()
_RUNTIME_STATE: dict[str, Any] = {
    "yb": None,
    "events_indexed": False,
    "systems": {},
    "next_event_id": 98000,
}


def _get_yb_store(ensure_events_indexed: bool = False) -> YugabyteStore:
    with _RUNTIME_LOCK:
        yb: YugabyteStore | None = _RUNTIME_STATE["yb"]
        if yb is None:
            yb_url = os.getenv("YB_DATABASE_URL", "").strip()
            if yb_url:
                try:
                    yb = YugabyteStore(DATA_DIR, database_url=yb_url, mock=False)
                except Exception:
                    yb = YugabyteStore(DATA_DIR, mock=True)
            else:
                yb = YugabyteStore(DATA_DIR, mock=True)
            _RUNTIME_STATE["yb"] = yb

        if ensure_events_indexed and yb.mock and not _RUNTIME_STATE["events_indexed"]:
            events_file = DATA_DIR / "events.jsonl"
            if events_file.is_file():
                with events_file.open("r", encoding="utf-8") as fh:
                    for line in fh:
                        if line.strip():
                            yb.ingest_event_for_index(json.loads(line))
            _RUNTIME_STATE["events_indexed"] = True
        return yb


def _get_agent_system(use_live_meko: bool = False) -> FraudAgentSystem:
    with _RUNTIME_LOCK:
        api_key = os.getenv("MEKO_API_KEY", "").strip()
        live_mode = bool(use_live_meko and api_key)
        cache_key = "live" if live_mode else "mock"
        sys_obj: FraudAgentSystem | None = _RUNTIME_STATE["systems"].get(cache_key)
        if sys_obj is None:
            yb = _get_yb_store(ensure_events_indexed=True)
            live_dp = os.getenv("MEKO_LIVE_DATAPACK_ID", "dp_fraud_live_signals")
            pat_dp = os.getenv("MEKO_PATTERNS_DATAPACK_ID", "dp_fraud_confirmed_patterns")
            meko = MekoClient(
                live_datapack_id=live_dp,
                patterns_datapack_id=pat_dp,
                api_key=api_key,
                mock=not live_mode,
                async_warm_writes=False,
            )
            if live_mode:
                meko.hydrate_patterns_from_cloud(limit=50)
                meko.hydrate_kb_from_cloud(live_dp)
            sys_obj = FraudAgentSystem(yb=yb, meko=meko, use_meko_memory=True)
            _RUNTIME_STATE["systems"][cache_key] = sys_obj
        return sys_obj


@mcp.tool()
def yb_get_account_baseline(account_id: str) -> dict[str, Any]:
    """Retrieve relational account baseline (home country, ASN, avg tx amount, trusted devices) from YugabyteDB."""
    yb = _get_yb_store(ensure_events_indexed=False)
    baseline = yb.get_account_baseline(account_id)
    return {
        "source": "yugabytedb_ysql_live" if not yb.mock else "local_jsonl_fallback",
        "baseline": baseline,
    }


@mcp.tool()
def yb_find_temporal_motifs(
    account_id: str,
    device_hash: str = "",
    beneficiary_id: str = "",
    event_ts: str = "2026-11-23T00:00:00Z",
    window_hours: int = 48,
) -> dict[str, Any]:
    """Query YugabyteDB 48-hour sliding temporal fraud-ring motifs for shared burner devices or mule beneficiaries."""
    yb = _get_yb_store(ensure_events_indexed=True)
    motifs = yb.find_temporal_motifs(
        account_id=account_id,
        device_hash=device_hash or None,
        beneficiary_id=beneficiary_id or None,
        event_ts=event_ts,
        up_to_event_id=999_999_999,
        window_hours=window_hours,
    )
    return {
        "source": "yugabytedb_ysql_live" if not yb.mock else "local_jsonl_fallback",
        "account_id": account_id,
        **motifs,
    }


@mcp.tool()
def yb_vector_match_sequence(
    query_text: str,
    limit: int = 3,
    min_similarity: float = 0.25,
) -> dict[str, Any]:
    """Match an event trajectory against 384-d attack_embeddings via pgvector HNSW cosine distance."""
    yb = _get_yb_store(ensure_events_indexed=False)
    if yb.mock and not yb._attack_embeddings:
        yb.upsert_attack_embedding(
            "ttp_seed_ato_slowburn",
            "Confirmed TTP [ASN-4134 ASN-9009] across channels [login, support, device, transaction] with indicators: credential_stuffing headless_chrome_linux mfa_reset_and_email_change card_probe",
            "slow_burn_ato",
            confirmed=True,
        )
        yb.upsert_attack_embedding(
            "ttp_seed_sim_swap",
            "Confirmed TTP [ASN-398722] across channels [login, device, transaction] with indicators: sim_swap_sms sim_iccid_changed crypto_offramp",
            "novel_zero_day_ato",
            confirmed=True,
        )
    matches = yb.vector_match_sequence(query_text=query_text, limit=limit, min_similarity=min_similarity)
    return {
        "source": "yugabytedb_ysql_live" if not yb.mock else "local_jsonl_fallback",
        "query_text": query_text,
        "matches": matches,
    }


@mcp.tool()
def kya_verify_mandate(
    account_id: str,
    agent_id: str,
    amount: float,
    mcc: str,
    merchant: str,
    prompt_injection_suspected: bool = False,
) -> dict[str, Any]:
    """Verify an autonomous commerce agent's AP2 cryptographic spend mandate before checkout authorization."""
    yb = _get_yb_store(ensure_events_indexed=False)
    mandate = yb.get_active_mandate(account_id=account_id, agent_id=agent_id)
    ev = {
        "event_id": int(time.time() * 1000) % 10_000_000,
        "event_ts": "2026-11-23T12:00:00Z",
        "account_id": account_id,
        "channel": "agent_commerce",
        "amount": float(amount),
        "beneficiary_id": merchant,
        "payload": {
            "agent_id": agent_id,
            "mcc": mcc,
            "merchant": merchant,
            "prompt_injection_suspected": prompt_injection_suspected,
        },
    }
    verification = verify_agent_transaction(mandate, ev)
    return {
        "account_id": account_id,
        "agent_id": agent_id,
        "mandate_found": mandate is not None,
        "mandate_id": mandate.get("mandate_id") if mandate else None,
        "verification": verification,
    }


@mcp.tool()
def score_fraud_event(
    account_id: str,
    channel: str,
    amount: float | None = None,
    geo_country: str = "US",
    ip_asn: str = "",
    device_hash: str = "",
    beneficiary_id: str = "",
    message: str = "",
    ticket_type: str = "",
    verified_customer: bool = False,
    travel_country: str = "",
    use_live_meko: bool = False,
    purpose: str = "fraud_detection",
) -> dict[str, Any]:
    """Score a multi-channel fraud/support/payment event using MEKOSUN agents & persistent shared memory."""
    sys_obj = _get_agent_system(use_live_meko=use_live_meko)
    baseline = sys_obj.yb.get_account_baseline(account_id)
    with _RUNTIME_LOCK:
        _RUNTIME_STATE["next_event_id"] += 1
        ev_id = int(_RUNTIME_STATE["next_event_id"])

    payload: dict[str, Any] = {}
    if channel == "support":
        payload = {
            "ticket_type": ticket_type or ("travel_notice" if travel_country else "general_inquiry"),
            "verified_customer": verified_customer,
            "travel_country": travel_country or geo_country,
            "message": message,
        }
    elif channel == "transaction":
        payload = {
            "tx_type": "wire_transfer" if beneficiary_id else "card_present",
            "is_new_beneficiary": bool(beneficiary_id),
        }
    elif channel == "login":
        payload = {"status": "success", "mfa_method": "passkey"}

    ev = {
        "event_id": ev_id,
        "event_ts": "2026-11-23T12:00:00Z",
        "account_id": account_id,
        "channel": channel,
        "device_hash": device_hash or baseline["trusted_devices"][0],
        "ip_asn": ip_asn or baseline["home_asn"],
        "geo_country": geo_country or baseline["home_country"],
        "amount": amount,
        "beneficiary_id": beneficiary_id or None,
        "purpose": purpose,
        "payload": payload,
    }
    decision = sys_obj.process_event(ev)
    return {
        "meko_mode": "live" if not sys_obj.meko.mock else "mock",
        "yb_mode": "yugabytedb_ysql_live" if not sys_obj.yb.mock else "local_jsonl_fallback",
        "decision": decision,
    }


def build_client_config() -> dict[str, Any]:
    return {
        "mcpServers": {
            "mekosun-fraud-mcp": {
                "command": sys.executable,
                "args": [str(Path(__file__).resolve()), "--transport", "stdio"],
                "cwd": str(ROOT),
            }
        }
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MEKOSUN Fraud & YugabyteDB MCP Server.")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
        help="MCP server transport (default: stdio).",
    )
    parser.add_argument(
        "--print-config",
        action="store_true",
        help="Print Claude Desktop / Cursor / WorkbenchLM MCP JSON config and exit.",
    )
    args = parser.parse_args()

    if args.print_config:
        print(json.dumps(build_client_config(), indent=2))
        return

    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
