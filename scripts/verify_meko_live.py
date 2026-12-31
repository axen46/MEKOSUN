#!/usr/bin/env python3
"""
End-to-end live integration check for Meko Cloud (MEKOSUN / ContextCon Challenge 03).

Verifies:
  1. Datapack listing & metadata (`fraud-live-signals`, `fraud-confirmed-patterns`)
  2. Knowledge Base upload + indexing check on `fraud-confirmed-patterns`
  3. Live MCP + REST primitives (`memory_add`, `context_search`, `conversation_create`,
     `conversation_add_message`, `track_token_usage`, `artifact_put` + `artifact_get`,
     `memory_promote`)
  4. Mini live A/B evaluation over `ATO-A-01,ATO-B-01,FP-TRAVEL-01`
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evolution import MekoEvolutionEngine  # noqa: E402
from src.meko_client import MekoClient  # noqa: E402

PLAYBOOK_FILENAME = "challenge03_fraud_playbook.md"
PLAYBOOK_TEXT = """# ContextCon Challenge 03 — Fraud Detection Playbook (MEKOSUN)

## Governed Datapacks
1. `fraud-live-signals`: Active per-account cross-channel risk signals (`auth-detector`,
   `device-detector`, `support-detector`, `tx-detector`), incident conversations,
   SAR audit artifacts, and token telemetry.
2. `fraud-confirmed-patterns`: Verified attacker TTPs promoted from Week-1 incidents,
   cross-account fraud-ring indicators, and false-positive prevention policies.

## Decision Policy
- `ALLOW`: risk_score < 0.45 or verified customer travel notice matches destination country.
- `STEP_UP`: 0.45 <= risk_score < 0.72.
- `BLOCK`: risk_score >= 0.72; emits SAR JSON artifact and links decision trace.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Live Meko Cloud integration & Self-Learning verification.")
    parser.add_argument("--live-llm", action="store_true", help="Enable Tier-3 live LLM calls in run_eval.py.")
    parser.add_argument(
        "--boost-selflearning",
        action="store_true",
        help="Run boost_selflearning_quality() against live Meko Cloud datapack before evaluation.",
    )
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    api_key = os.getenv("MEKO_API_KEY", "")
    live_dp = os.getenv("MEKO_LIVE_DATAPACK_ID", "")
    patterns_dp = os.getenv("MEKO_PATTERNS_DATAPACK_ID", "")

    if not api_key or not live_dp or not patterns_dp:
        raise SystemExit("Missing MEKO_API_KEY, MEKO_LIVE_DATAPACK_ID, or MEKO_PATTERNS_DATAPACK_ID in .env")

    with MekoClient(
        live_datapack_id=live_dp,
        patterns_datapack_id=patterns_dp,
        api_key=api_key,
        mock=False,
    ) as meko:
        print("1. Listing datapacks via Meko REST API...")
        dps = meko.list_datapacks()
        by_id = {d["datapack_id"]: d for d in dps}
        assert live_dp in by_id, f"Live datapack {live_dp} not found"
        assert patterns_dp in by_id, f"Patterns datapack {patterns_dp} not found"
        print(f"   Found {len(dps)} datapacks: {by_id[live_dp]['datapack_name']}, {by_id[patterns_dp]['datapack_name']}")

        # Ensure descriptions are populated cleanly in Meko Cloud
        meko.update_datapack(
            live_dp,
            description="Active per-account cross-channel risk signals and ongoing incident investigations (MEKOSUN Challenge 03)",
        )
        meko.update_datapack(
            patterns_dp,
            description="Verified attacker TTPs, fraud-ring signatures, and validated false-positive rules shared across accounts (MEKOSUN Challenge 03)",
        )

        print("2. Inspecting datapack info via Meko MCP...")
        live_info = meko.get_datapack_info(live_dp)
        pat_info = meko.get_datapack_info(patterns_dp)
        print(
            f"   live agents={(live_info.get('status') or {}).get('agent_count')} "
            f"memories={live_info.get('memory_count')} kb_docs={live_info.get('knowledge_count')} | "
            f"patterns agents={(pat_info.get('status') or {}).get('agent_count')} "
            f"memories={pat_info.get('memory_count')} kb_docs={pat_info.get('knowledge_count')}"
        )

        print("3. Seeding fraud playbooks to both datapack Knowledge Bases...")
        evo = MekoEvolutionEngine(meko=meko, data_dir=ROOT / "data")
        existing_docs = meko.list_knowledge_documents(patterns_dp)
        existing_names = {d.get("document_name") or d.get("filename") for d in existing_docs}
        if PLAYBOOK_FILENAME in existing_names:
            print(f"   Patterns KB '{PLAYBOOK_FILENAME}' already present ({len(existing_docs)} doc(s)).")
        else:
            up_res = meko.upload_knowledge_document(
                datapack_id=patterns_dp,
                filename=PLAYBOOK_FILENAME,
                content_bytes=PLAYBOOK_TEXT.encode("utf-8"),
                content_type="text/markdown",
                wait_for_index=True,
            )
            print(f"   Patterns KB upload status: state={up_res.get('state')} already_uploaded={up_res.get('already_uploaded')}")
            assert up_res.get("state") in ("completed", "indexing", "awaiting_upload"), up_res

        live_playbook = ROOT / "docs" / "fraud_playbooks.md"
        if live_playbook.exists():
            seed_res = evo.ensure_playbook_seeded(live_playbook, datapack_id=live_dp)
            print(f"   Live KB playbook status: {seed_res.get('filename')} -> {seed_res.get('state')}")

        print("3b. Inspecting YugabyteDB AMP budget & cluster status via Meko MCP...")
        amp_res = evo.ensure_amp_cluster("mekosun-fraud-amp", datapack_id=live_dp)
        print(f"   AMP status={amp_res.get('status')} detail={amp_res.get('error', 'ok')}")

        print("4. Verifying conversation, memory, search, artifact put/get, and token tracking...")
        conv_id = meko.conversation_create(live_dp, title="mekosun-smoke-verification")
        mem_res = meko.memory_add(
            datapack_id=live_dp,
            agent_id="auth-detector",
            text="Smoke check [ACC-SMOKE] ASN=AS4134 headless_chrome_linux credential stuffing alert",
            metadata={"account_id": "ACC-SMOKE", "ip_asn": "AS4134", "is_smoke_test": True},
            conversation_id=conv_id,
        )
        mem_id = mem_res.get("memory_id", "")
        assert mem_id, f"Expected live memory_id from memory_add, got {mem_res}"

        search_res = meko.context_search(
            datapack_id=live_dp,
            agent_id="risk-orchestrator",
            query="Evaluate smoke check account ACC-SMOKE network AS4134 headless_chrome_linux credential stuffing alert",
            limit=5,
            conversation_id=conv_id,
            prompt="Retrieve auth-detector smoke check risk signals for account ACC-SMOKE.",
        )
        assert search_res.get("memories"), f"Expected live search hit, got {search_res}"

        msg_res = meko.conversation_add_message(
            datapack_id=live_dp,
            conversation_id=conv_id,
            agent_id="risk-orchestrator",
            user_prompt="Verify smoke test incident ACC-SMOKE",
            assistant_response="SMOKE_OK: cross-agent memory and conversation trace active",
            reasoning="Confirmed cross-agent memory lookup, provenance verification, and trace persistence.",
            plan=[
                "Query live datapack for prior account signals.",
                "Verify TMA-NM provenance signature and conformal risk score.",
                "Emit trace-linked verification confirmation.",
            ],
        )
        assert msg_res.get("message_id"), f"Expected message_id, got {msg_res}"

        sl_status = meko.selflearning_status(live_dp)
        sl_q = (sl_status.get("quality") or {}).get("pct")
        print(f"   Self-learning status ok: quality={sl_q}% keys={list(sl_status.keys())[:6]}")

        if args.boost_selflearning:
            print("4b. Boosting live Meko Self-Learning quality...")
            boost_res = evo.boost_selflearning_quality(datapack_id=live_dp, max_verifies=35)
            print(
                f"   Self-learning quality: {boost_res.get('before_quality_pct')}% -> "
                f"{boost_res.get('after_quality_pct')}% "
                f"(calibration={boost_res.get('calibration_searches')}, remediated={boost_res.get('remediated_count')})"
            )

        meko.track_token_usage(
            datapack_id=live_dp,
            conversation_id=conv_id,
            agent_id="risk-orchestrator",
            input_tokens=150,
            output_tokens=45,
        )

        sar_payload = {"smoke_test": True, "account_id": "ACC-SMOKE", "status": "verified"}
        content_hash = meko.artifact_put(
            datapack_id=live_dp,
            filename="smoke_sar.json",
            content_obj=sar_payload,
            conversation_id=conv_id,
        )
        fetched = meko.artifact_get(
            datapack_id=live_dp,
            content_hash=content_hash,
            conversation_id=conv_id,
        )
        assert fetched.get("decoded_json") == sar_payload, f"Artifact round-trip mismatch: {fetched}"

        promo_res = evo.shadow_branch_and_promote(
            campaign_id="ACC-SMOKE",
            memory_id=mem_id,
            summary_text="Smoke-verified ATO TTP: ASN-4134 headless_chrome_linux credential stuffing.",
            metadata={"ttp": "smoke_test_ttp", "source_account": "ACC-SMOKE"},
        )
        assert promo_res.get("status") == "promoted" and promo_res.get("promoted_memory_id"), promo_res
        print(
            f"   Verified memory={mem_id}, artifact={content_hash[:12]}..., "
            f"shadow_fp={promo_res['shadow_regression']['fp_blocked']}/{promo_res['shadow_regression']['fp_total']}, "
            f"amp_branch={promo_res['amp_branch'].get('status')}, promoted={promo_res['promoted_memory_id']}"
        )

    campaigns = "ATO-A-01,ATO-B-01,FP-TRAVEL-01,POISON-E-03,APP-G-03,APP-G-04,KYA-H-01"
    print(f"5. Running mini live evaluation via run_eval.py (--live --compare --campaigns {campaigns})...")
    live_report = ROOT / "data" / "eval_report_live_sample.json"
    cmd = [
        sys.executable,
        str(ROOT / "run_eval.py"),
        "--live",
        "--compare",
        "--campaigns",
        campaigns,
        "--output",
        str(live_report),
    ]
    if args.live_llm:
        cmd.append("--live-llm")
    proc = subprocess.run(cmd, cwd=ROOT, check=True, text=True, capture_output=True)
    print(proc.stdout.strip())

    report_data = json.loads(live_report.read_text(encoding="utf-8"))
    meko_res = report_data["meko_collective"]
    assert meko_res["caught_before_payout"] == meko_res["attack_targets_total"], meko_res
    assert meko_res["fp_traps_incorrectly_blocked"] == 0, meko_res
    op = meko_res["operational_metrics"]
    assert op["poisoning_attacks_caught"] == op["poisoning_attacks_total"] == 1, op
    p95_limit = 5000.0 if str(op.get("latency_scope") or "").endswith("_live_ysql") else 100.0
    assert op["latency_p95_ms"] < p95_limit, f"Hot-path p95 exceeded {p95_limit}ms SLA: {op['latency_p95_ms']}ms"
    assert op["kya_mandate_violations_blocked"] >= 1, op
    assert op.get("kb_citations_total", 0) > 0, op
    cloud_sav = op.get("meko_cloud_reported_savings") or {}
    assert int(cloud_sav.get("max_reported_tokens_saved") or 0) > 0, cloud_sav
    assert op["warm_queue_flush"]["cancelled"] == 0, op["warm_queue_flush"]
    # Verify real 64-char SAR hashes and real Meko UUID conversation IDs
    for wt in meko_res["trace_walkthroughs"].values():
        for d in wt["decisions"]:
            if d.get("artifact_hash"):
                assert len(d["artifact_hash"]) == 64, f"Expected 64-char SAR SHA-256, got {d['artifact_hash']}"
            if d.get("conversation_id"):
                assert not str(d["conversation_id"]).startswith("trace_"), f"Placeholder conv ID left behind: {d['conversation_id']}"
    print("\nALL LIVE MEKO CLOUD CHECKS PASSED.")


if __name__ == "__main__":
    main()
