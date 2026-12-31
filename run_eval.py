#!/usr/bin/env python3
"""
A/B Evaluation Runner for ContextCon Challenge 03 (MEKOSUN V2).

Runs the deterministic multi-channel event stream in two modes:
  - Mode A (`baseline_siloed`): specialist detectors + YugabyteDB, NO Meko shared memory/consortium
  - Mode B (`meko_collective`): 5 agents + YugabyteDB + Two-Speed Meko Plane + Day-7 adjudicated promotion

Includes:
  - Closed-loop STEP_UP (WebAuthn) and INTERVENE_COERCION (Cognitive Speed-Bump) simulation
  - Delayed Week-1 adjudication before promotion (eliminating false-BLOCK echo chambers)
  - Background & Noisy-Benign STEP_UP recovery vs. false-BLOCK telemetry
  - IPCW conformal PSI drift monitoring, native token savings, and V2 frontier metrics
"""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from src.agents import FraudAgentSystem
from src.eval_harness import adjudicate_week1_delayed_labels, simulate_challenge_outcome
from src.meko_client import MekoClient
from src.yb_store import YugabyteStore

WEEK2_CUTOFF_TS = "2026-11-08T00:00:00Z"


def load_events(data_dir: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    with (data_dir / "events.jsonl").open("r", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                events.append(json.loads(line))
    return events


def evaluate_run(
    events: list[dict[str, Any]],
    summary: dict[str, Any],
    data_dir: Path,
    use_meko_memory: bool,
    mock: bool,
    allow_live_llm: bool = False,
) -> dict[str, Any]:
    yb = YugabyteStore(data_dir=data_dir, mock=mock)
    meko = MekoClient(
        live_datapack_id=os.getenv("MEKO_LIVE_DATAPACK_ID", "dp_fraud_live_signals"),
        patterns_datapack_id=os.getenv("MEKO_PATTERNS_DATAPACK_ID", "dp_fraud_confirmed_patterns"),
        mock=mock or not use_meko_memory,
    )
    system = FraudAgentSystem(
        yb=yb,
        meko=meko,
        use_meko_memory=use_meko_memory,
        allow_live_llm=allow_live_llm,
    )
    if use_meko_memory and not mock:
        meko.hydrate_patterns_from_cloud(limit=50)
        meko.hydrate_kb_from_cloud(meko.live_datapack_id)

    promoted_done = False
    promoted_count = 0
    week1_events: list[dict[str, Any]] = []
    decisions_by_campaign: dict[str, list[dict[str, Any]]] = defaultdict(list)
    payout_amounts_by_campaign: dict[str, list[float]] = defaultdict(list)
    payout_amounts_by_acct: dict[str, float] = defaultdict(float)
    fp_high_value_gmv_by_campaign: dict[str, float] = defaultdict(float)

    bg_benign_total = 0
    bg_benign_step_up = 0
    bg_benign_step_up_passed = 0
    bg_benign_false_block = 0

    try:
        for ev in events:
            if not promoted_done and ev["event_ts"] >= WEEK2_CUTOFF_TS:
                adjudicate_week1_delayed_labels(system, week1_events)
                promoted_count = system.promote_confirmed_week1_patterns()
                promoted_done = True

            if ev["event_ts"] < WEEK2_CUTOFF_TS:
                week1_events.append(ev)

            res = system.process_event(ev)
            challenge = simulate_challenge_outcome(system, ev, res)
            if challenge:
                res["challenge_outcome"] = challenge["outcome"]
                res["resolved_action"] = challenge["resolved_action"]
            else:
                res["resolved_action"] = res["action"]

            cid = ev.get("campaign_id")
            if not cid and not ev.get("is_attack_gt"):
                bg_benign_total += 1
                if res["action"] == "STEP_UP":
                    bg_benign_step_up += 1
                    if challenge and challenge["outcome"] == "PASSED_BENIGN":
                        bg_benign_step_up_passed += 1
                elif res["action"] == "BLOCK":
                    bg_benign_false_block += 1

            if cid:
                amt = float(ev.get("amount") or 0.0)
                is_payout = bool(ev["payload"].get("is_takeover_payout"))
                if is_payout and amt > 0:
                    payout_amounts_by_campaign[cid].append(amt)
                    payout_amounts_by_acct[ev["account_id"]] += amt
                if not ev["is_attack_gt"] and amt >= 1000.0:
                    fp_high_value_gmv_by_campaign[cid] += amt
                decisions_by_campaign[cid].append(
                    {
                        **res,
                        "campaign_step": ev.get("campaign_step"),
                        "is_payout": is_payout,
                    }
                )
    finally:
        warm_queue_flush = meko.flush_warm_queue(timeout=60.0)
        if use_meko_memory and not mock:
            # Backfill real Meko Cloud per-account conversation UUIDs onto decision records
            for trace_list in decisions_by_campaign.values():
                for d in trace_list:
                    if d.get("account_id"):
                        d["conversation_id"] = meko.resolve_account_conversation_id(
                            meko.live_datapack_id, str(d["account_id"])
                        )
        token_totals = meko.get_token_totals()
        cloud_token_savings = meko.get_cloud_token_savings()
        memory_counts = meko.get_memory_counts()
        walkthroughs: dict[str, Any] = {}
        for sample_cid in [
            "ATO-A-01",
            "ATO-B-01",
            "FP-TRAVEL-01",
            "POISON-E-01",
            "POISON-E-03",
            "ZERO-F-01",
            "APP-G-01",
            "APP-G-03",
            "APP-G-04",
            "KYA-H-01",
            "KYA-H-03",
            "VISH-I-01",
        ]:
            sample_trace = decisions_by_campaign.get(sample_cid, [])
            if sample_trace:
                conv_ids = [d.get("conversation_id") for d in sample_trace if d.get("conversation_id")]
                walkthroughs[sample_cid] = {
                    "decisions": sample_trace,
                    "meko_trace": meko.get_trace(conv_ids[0]) if conv_ids else [],
                }
        meko.close()
        if yb._conn is not None:
            yb._conn.close()

    attack_campaigns = {
        cid: meta for cid, meta in summary["campaigns"].items() if meta["is_attack"]
    }
    fp_campaigns = {
        cid: meta for cid, meta in summary["campaigns"].items() if not meta["is_attack"]
    }

    total_targets = 0
    caught_before_payout = 0
    challenge_assisted_caught = 0
    steps_early_list: list[int] = []
    challenge_steps_early_list: list[int] = []
    per_archetype: dict[str, dict[str, Any]] = {}

    def _is_autonomous_halted(d: dict[str, Any]) -> bool:
        return d.get("action") in ("BLOCK", "INTERVENE_COERCION")

    def _is_challenge_assisted_halted(d: dict[str, Any]) -> bool:
        return _is_autonomous_halted(d) or d.get("resolved_action") == "BLOCK"

    for cid, meta in attack_campaigns.items():
        arch = meta["archetype"]
        bucket = per_archetype.setdefault(
            arch,
            {"caught": 0, "challenge_assisted_caught": 0, "total": 0, "avg_steps_early": []},
        )
        trace = decisions_by_campaign.get(cid, [])

        if arch == "fraud_ring":
            by_acct: dict[str, list[dict[str, Any]]] = {}
            for d in trace:
                by_acct.setdefault(d["account_id"], []).append(d)
            ordered_accts = list(by_acct.keys())
            for acct_id in ordered_accts[1:]:
                total_targets += 1
                bucket["total"] += 1
                acct_trace = by_acct[acct_id]
                payout_idx = next(
                    (i for i, d in enumerate(acct_trace) if d["is_payout"]),
                    len(acct_trace) - 1,
                )
                auto_idx = next(
                    (i for i, d in enumerate(acct_trace[:payout_idx]) if _is_autonomous_halted(d)),
                    None,
                )
                if auto_idx is not None:
                    caught_before_payout += 1
                    bucket["caught"] += 1
                    lead = payout_idx - auto_idx
                    steps_early_list.append(lead)
                    bucket["avg_steps_early"].append(lead)
                chal_idx = next(
                    (i for i, d in enumerate(acct_trace[:payout_idx]) if _is_challenge_assisted_halted(d)),
                    None,
                )
                if chal_idx is not None:
                    challenge_assisted_caught += 1
                    bucket["challenge_assisted_caught"] += 1
                    challenge_steps_early_list.append(payout_idx - chal_idx)
        elif arch in ("app_coerced_scam", "hijacked_agent_kya"):
            # Coercion and agent-checkout interception occur at or prior to settlement of payout
            total_targets += 1
            bucket["total"] += 1
            payout_steps = [d["campaign_step"] for d in trace if d["is_payout"]]
            first_payout_step = min(payout_steps) if payout_steps else max(d["campaign_step"] for d in trace)
            auto_steps = [
                d["campaign_step"]
                for d in trace
                if _is_autonomous_halted(d) and d["campaign_step"] <= first_payout_step
            ]
            if auto_steps:
                caught_before_payout += 1
                bucket["caught"] += 1
                lead = max(0, first_payout_step - min(auto_steps))
                steps_early_list.append(lead)
                bucket["avg_steps_early"].append(lead)
            chal_steps = [
                d["campaign_step"]
                for d in trace
                if _is_challenge_assisted_halted(d) and d["campaign_step"] <= first_payout_step
            ]
            if chal_steps:
                challenge_assisted_caught += 1
                bucket["challenge_assisted_caught"] += 1
                challenge_steps_early_list.append(max(0, first_payout_step - min(chal_steps)))
        else:
            total_targets += 1
            bucket["total"] += 1
            payout_steps = [d["campaign_step"] for d in trace if d["is_payout"]]
            first_payout_step = min(payout_steps) if payout_steps else max(d["campaign_step"] for d in trace)
            auto_steps = [
                d["campaign_step"]
                for d in trace
                if _is_autonomous_halted(d) and d["campaign_step"] < first_payout_step
            ]
            if auto_steps:
                caught_before_payout += 1
                bucket["caught"] += 1
                lead = first_payout_step - min(auto_steps)
                steps_early_list.append(lead)
                bucket["avg_steps_early"].append(lead)
            chal_steps = [
                d["campaign_step"]
                for d in trace
                if _is_challenge_assisted_halted(d) and d["campaign_step"] < first_payout_step
            ]
            if chal_steps:
                challenge_assisted_caught += 1
                bucket["challenge_assisted_caught"] += 1
                challenge_steps_early_list.append(first_payout_step - min(chal_steps))

    per_archetype_summary: dict[str, dict[str, Any]] = {}
    for arch, b in per_archetype.items():
        leads = b["avg_steps_early"]
        per_archetype_summary[arch] = {
            "caught": b["caught"],
            "challenge_assisted_caught": b["challenge_assisted_caught"],
            "total": b["total"],
            "avg_steps_early": round(sum(leads) / len(leads), 2) if leads else 0.0,
        }

    fp_blocked = 0
    gmv_protected = 0.0
    for cid in fp_campaigns:
        trace = decisions_by_campaign.get(cid, [])
        if any(d["action"] == "BLOCK" for d in trace):
            fp_blocked += 1
        else:
            gmv_protected += fp_high_value_gmv_by_campaign.get(cid, 0.0)

    fraud_prevented = 0.0
    fraud_missed = 0.0
    challenge_assisted_fraud_prevented = 0.0
    for cid, meta in attack_campaigns.items():
        arch = meta["archetype"]
        trace = decisions_by_campaign.get(cid, [])
        if arch == "fraud_ring":
            by_acct: dict[str, list[dict[str, Any]]] = {}
            for d in trace:
                by_acct.setdefault(d["account_id"], []).append(d)
            for acct_id in list(by_acct.keys())[1:]:
                acct_trace = by_acct[acct_id]
                payout_idx = next((i for i, d in enumerate(acct_trace) if d["is_payout"]), len(acct_trace) - 1)
                auto_caught = any(_is_autonomous_halted(d) for d in acct_trace[:payout_idx])
                chal_caught = any(_is_challenge_assisted_halted(d) for d in acct_trace[:payout_idx])
                acct_amt = payout_amounts_by_acct.get(acct_id, 0.0)
                if auto_caught:
                    fraud_prevented += acct_amt
                else:
                    fraud_missed += acct_amt
                if chal_caught:
                    challenge_assisted_fraud_prevented += acct_amt
        elif arch in ("app_coerced_scam", "hijacked_agent_kya"):
            payout_steps = [d["campaign_step"] for d in trace if d["is_payout"]]
            first_payout_step = min(payout_steps) if payout_steps else max((d["campaign_step"] for d in trace), default=0)
            auto_caught = any(_is_autonomous_halted(d) and d["campaign_step"] <= first_payout_step for d in trace)
            chal_caught = any(_is_challenge_assisted_halted(d) and d["campaign_step"] <= first_payout_step for d in trace)
            camp_amt = sum(payout_amounts_by_campaign.get(cid, []))
            if auto_caught:
                fraud_prevented += camp_amt
            else:
                fraud_missed += camp_amt
            if chal_caught:
                challenge_assisted_fraud_prevented += camp_amt
        else:
            payout_steps = [d["campaign_step"] for d in trace if d["is_payout"]]
            first_payout_step = min(payout_steps) if payout_steps else (max((d["campaign_step"] for d in trace), default=0))
            auto_caught = any(_is_autonomous_halted(d) and d["campaign_step"] < first_payout_step for d in trace)
            chal_caught = any(_is_challenge_assisted_halted(d) and d["campaign_step"] < first_payout_step for d in trace)
            camp_amt = sum(payout_amounts_by_campaign.get(cid, []))
            if auto_caught:
                fraud_prevented += camp_amt
            else:
                fraud_missed += camp_amt

    kb_citations_total = sum(
        1
        for trace_list in decisions_by_campaign.values()
        for d in trace_list
        if d.get("cited_kb_policies")
    )

    latencies = sorted(system._latencies_ms)
    n_lat = len(latencies)
    p50_ms = latencies[n_lat // 2] if n_lat else 0.0
    p95_ms = latencies[int(0.95 * (n_lat - 1))] if n_lat else 0.0
    avg_ms = round(sum(latencies) / n_lat, 3) if n_lat else 0.0

    est_cost_usd = round(
        (token_totals["input_tokens"] * 0.15 + token_totals["output_tokens"] * 0.60) / 1_000_000.0,
        4,
    )
    poison_bucket = per_archetype_summary.get("memory_poisoning", {"caught": 0, "total": 0})
    step_up_recovery_pct = (
        round((bg_benign_step_up_passed / max(1, bg_benign_step_up)) * 100.0, 1)
        if bg_benign_step_up
        else 100.0
    )
    if use_meko_memory:
        system.otel.export_file(data_dir / "otel_genai_traces.json", limit=200)

    operational_metrics = {
        "latency_p50_ms": p50_ms,
        "latency_p95_ms": p95_ms,
        "avg_latency_ms": avg_ms,
        "latency_scope": "in_process_hot_cache_scoring" + ("_local_yb" if mock or not os.getenv("YB_DATABASE_URL") else "_live_ysql"),
        "estimated_cost_usd": est_cost_usd,
        "fraud_loss_prevented_usd": round(fraud_prevented, 2),
        "fraud_loss_missed_usd": round(fraud_missed, 2),
        "challenge_assisted_fraud_prevented_usd": round(challenge_assisted_fraud_prevented, 2),
        "kb_citations_total": kb_citations_total,
        "legitimate_gmv_protected_usd": round(gmv_protected, 2),
        "poisoning_attacks_caught": poison_bucket["caught"],
        "poisoning_attacks_total": poison_bucket["total"],
        "read_path_quarantined_total": system._read_path_quarantined_total,
        "promotion_poison_blocked": system._promotion_poison_blocked,
        "otel_spans_recorded": system.otel._total_spans,
        "conformal_high_confidence_blocks": system._conformal_high_conf_blocks,
        "warm_queue_flush": warm_queue_flush,
        "meko_cloud_reported_savings": cloud_token_savings,
        "prompt_token_estimator": "char_div_4_measured",
        "ipcw_drift": system.conformal.get_drift_report(),
        "tier3_llm_stats": system.llm.get_stats(),
        "consortium_intercepts": system._consortium_intercepts,
        "coercion_interventions_saved": system._coercion_aborted,
        "kya_mandate_violations_blocked": system._kya_violations_blocked,
        "voice_vishing_blocked": system._voice_vishing_blocked,
        "bg_benign_total": bg_benign_total,
        "bg_benign_step_up": bg_benign_step_up,
        "bg_benign_step_up_rate_pct": round((bg_benign_step_up / max(1, bg_benign_total)) * 100.0, 2),
        "bg_benign_step_up_recovery_pct": step_up_recovery_pct,
        "bg_benign_false_block": bg_benign_false_block,
        "bg_benign_false_block_rate_pct": round((bg_benign_false_block / max(1, bg_benign_total)) * 100.0, 3),
    }

    return {
        "mode": system.run_mode,
        "attack_targets_total": total_targets,
        "caught_before_payout": caught_before_payout,
        "pre_takeover_catch_rate": round(caught_before_payout / max(1, total_targets), 3),
        "avg_steps_early": round(sum(steps_early_list) / len(steps_early_list), 2)
        if steps_early_list
        else 0.0,
        "challenge_assisted_caught": challenge_assisted_caught,
        "challenge_assisted_catch_rate": round(challenge_assisted_caught / max(1, total_targets), 3),
        "challenge_assisted_avg_steps_early": round(
            sum(challenge_steps_early_list) / len(challenge_steps_early_list), 2
        )
        if challenge_steps_early_list
        else 0.0,
        "per_archetype": per_archetype_summary,
        "fp_traps_total": len(fp_campaigns),
        "fp_traps_incorrectly_blocked": fp_blocked,
        "false_positive_rate": round(fp_blocked / max(1, len(fp_campaigns)), 3),
        "promoted_week1_patterns": promoted_count,
        "meko_memory_counts": memory_counts,
        "token_totals": token_totals,
        "operational_metrics": operational_metrics,
        "trace_walkthroughs": walkthroughs,
    }


def main() -> None:
    root = Path(__file__).resolve().parent
    load_dotenv(root / ".env")

    parser = argparse.ArgumentParser(description="Run Challenge 03 Fraud Detection V2 A/B Evaluation.")
    parser.add_argument("--compare", action="store_true", help="Run both baseline and Meko modes.")
    parser.add_argument("--mode", choices=["baseline", "meko"], default="meko")
    parser.add_argument("--live", action="store_true", help="Use live Meko MCP + YugabyteDB instead of mock.")
    parser.add_argument("--live-llm", action="store_true", help="Allow optional Tier-3 OpenAI/Gemini calls on escalations.")
    parser.add_argument("--max-events", type=int, default=None, help="Limit evaluation to the first N events.")
    parser.add_argument(
        "--campaigns",
        type=str,
        default=None,
        help="Comma-separated campaign IDs to evaluate (e.g. ATO-A-01,ATO-B-01,FP-TRAVEL-01).",
    )
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON report output path.")
    args = parser.parse_args()

    data_dir = root / "data"
    events = load_events(data_dir)
    summary = json.loads((data_dir / "ground_truth_summary.json").read_text(encoding="utf-8"))
    mock = not args.live

    if args.campaigns:
        selected = {c.strip() for c in args.campaigns.split(",") if c.strip()}
        events = [ev for ev in events if ev.get("campaign_id") in selected]
        summary = {
            **summary,
            "campaigns": {cid: meta for cid, meta in summary["campaigns"].items() if cid in selected},
        }

    if args.max_events is not None:
        events = events[: args.max_events]
        present_cids = {ev.get("campaign_id") for ev in events if ev.get("campaign_id")}
        summary = {
            **summary,
            "campaigns": {cid: meta for cid, meta in summary["campaigns"].items() if cid in present_cids},
        }

    meko_live = bool(args.live and os.getenv("MEKO_API_KEY"))
    yb_live = bool(args.live and os.getenv("YB_DATABASE_URL"))
    print(
        f"Mode: {'LIVE' if args.live else 'MOCK'} "
        f"(Meko={'LIVE' if meko_live else 'MOCK'}, "
        f"YugabyteDB={'LIVE' if yb_live else 'LOCAL_FALLBACK'}, "
        f"events={len(events)}, campaigns={len(summary['campaigns'])})"
    )

    results: dict[str, Any] = {}
    if args.compare or args.mode == "baseline":
        results["baseline_siloed"] = evaluate_run(
            events, summary, data_dir, use_meko_memory=False, mock=mock, allow_live_llm=args.live_llm
        )
    if args.compare or args.mode == "meko":
        results["meko_collective"] = evaluate_run(
            events, summary, data_dir, use_meko_memory=True, mock=mock, allow_live_llm=args.live_llm
        )

    report_path = args.output or (data_dir / "eval_report.json")
    report_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print("\n=== ContextCon Challenge 03 V2 — A/B Scorecard ===")
    base_res_tot = results.get("baseline_siloed", {}).get("token_totals", {}).get("total_tokens", 0)
    for mode, r in results.items():
        op = r.get("operational_metrics", {})
        drift = op.get("ipcw_drift", {})
        llm = op.get("tier3_llm_stats", {})
        csav = op.get("meko_cloud_reported_savings", {})
        tok_tot = r["token_totals"]["total_tokens"]
        vs_base = (
            f"{((1.0 - tok_tot / max(1, base_res_tot)) * 100.0):.1f}% vs baseline"
            if (mode != "baseline_siloed" and base_res_tot)
            else op.get("prompt_token_estimator", "measured")
        )
        print(
            f"\n[{mode}]\n"
            f"  Autonomous pre-takeover catch : {r['caught_before_payout']}/{r['attack_targets_total']} "
            f"({r['pre_takeover_catch_rate']*100:.1f}%)\n"
            f"  Challenge-assisted containment: {r['challenge_assisted_caught']}/{r['attack_targets_total']} "
            f"({r['challenge_assisted_catch_rate']*100:.1f}%, lead={r['challenge_assisted_avg_steps_early']} steps)\n"
            f"  Avg steps caught early        : {r['avg_steps_early']} steps before payout\n"
            f"  FP traps blocked              : {r['fp_traps_incorrectly_blocked']}/{r['fp_traps_total']} "
            f"({r['false_positive_rate']*100:.1f}%)\n"
            f"  Noisy-benign STEP_UP          : {op.get('bg_benign_step_up', 0)}/{op.get('bg_benign_total', 0)} "
            f"({op.get('bg_benign_step_up_rate_pct', 0.0)}% STEP_UP, "
            f"{op.get('bg_benign_step_up_recovery_pct', 100.0)}% passkey recovery, "
            f"{op.get('bg_benign_false_block', 0)} false BLOCK)\n"
            f"  Poisoning / KB citations      : {op.get('poisoning_attacks_caught', 0)}/{op.get('poisoning_attacks_total', 0)} | "
            f"kb_citations={op.get('kb_citations_total', 0)}\n"
            f"  V2 Frontier Saves             : APP={op.get('coercion_interventions_saved', 0)} "
            f"KYA={op.get('kya_mandate_violations_blocked', 0)} "
            f"Voice={op.get('voice_vishing_blocked', 0)} "
            f"Consortium={op.get('consortium_intercepts', 0)}\n"
            f"  Fraud loss prevented          : ${op.get('fraud_loss_prevented_usd', 0.0):,.2f} "
            f"(missed: ${op.get('fraud_loss_missed_usd', 0.0):,.2f})\n"
            f"  Travel/KYA GMV saved          : ${op.get('legitimate_gmv_protected_usd', 0.0):,.2f}\n"
            f"  In-proc hot p50 / p95         : {op.get('latency_p50_ms', 0.0):.3f}ms / {op.get('latency_p95_ms', 0.0):.3f}ms ({op.get('latency_scope', '')})\n"
            f"  PSI Drift / Tier-3 LLM        : PSI={drift.get('psi', 0.0)} ({drift.get('status', 'N/A')}) | "
            f"LLM={llm.get('invocation_rate_pct', 0.0)}% ({llm.get('active_provider', 'none')})\n"
            f"  Prompt tokens / Cloud         : {tok_tot:,} ({vs_base}) | "
            f"Meko Cloud saved={csav.get('max_reported_tokens_saved')}/{csav.get('latest_reported_tokens_saved')} "
            f"(total={csav.get('latest_reported_total_tokens')}, {csav.get('source', 'N/A')})\n"
            f"  By archetype                  : {json.dumps(r['per_archetype'])}"
        )
    print(f"\nSaved detailed report & {len(next(iter(results.values()))['trace_walkthroughs'])} trace walkthroughs to {report_path}")


if __name__ == "__main__":
    main()
