#!/usr/bin/env python3
"""
A/B Evaluation Runner for ContextCon Challenge 03 (Agentic Fraud Detection).

Runs the deterministic 2,000-event stream in two modes:
  - Mode A (`baseline_siloed`): 4 agents + YugabyteDB, NO Meko shared memory
  - Mode B (`meko_collective`): 4 agents + YugabyteDB + 2 Meko datapacks + Day-7 promotion

Scoring:
  - `slow_burn_ato` & `repeat_attacker`: scored per campaign (blocked strictly before payout step)
  - `fraud_ring`: scored per downstream ring account (accounts after the first linked account)
    blocked strictly before that account's own payout step
  - `benign_fp_trap`: scored on false positives (legitimate travel scenarios incorrectly blocked)

Exports metrics and 3 complete trace walkthroughs to `data/eval_report.json`.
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
) -> dict[str, Any]:
    yb = YugabyteStore(data_dir=data_dir, mock=mock)
    meko = MekoClient(
        live_datapack_id=os.getenv("MEKO_LIVE_DATAPACK_ID", "dp_fraud_live_signals"),
        patterns_datapack_id=os.getenv("MEKO_PATTERNS_DATAPACK_ID", "dp_fraud_confirmed_patterns"),
        mock=mock or not use_meko_memory,
    )
    system = FraudAgentSystem(yb=yb, meko=meko, use_meko_memory=use_meko_memory)

    promoted_done = False
    promoted_count = 0
    decisions_by_campaign: dict[str, list[dict[str, Any]]] = defaultdict(list)
    payout_amounts_by_campaign: dict[str, list[float]] = defaultdict(list)
    payout_amounts_by_acct: dict[str, float] = defaultdict(float)
    fp_high_value_gmv_by_campaign: dict[str, float] = defaultdict(float)

    try:
        for ev in events:
            if not promoted_done and ev["event_ts"] >= WEEK2_CUTOFF_TS:
                promoted_count = system.promote_confirmed_week1_patterns()
                promoted_done = True

            res = system.process_event(ev)
            cid = ev.get("campaign_id")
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
    steps_early_list: list[int] = []
    per_archetype: dict[str, dict[str, Any]] = {}

    for cid, meta in attack_campaigns.items():
        arch = meta["archetype"]
        bucket = per_archetype.setdefault(arch, {"caught": 0, "total": 0, "avg_steps_early": []})
        trace = decisions_by_campaign.get(cid, [])

        if arch == "fraud_ring":
            # Group events per account in chronological order; skip patient-zero (index 0)
            # since no cross-account link exists yet before account 1 appears.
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
                block_idx = next(
                    (i for i, d in enumerate(acct_trace[:payout_idx]) if d["action"] == "BLOCK"),
                    None,
                )
                if block_idx is not None:
                    caught_before_payout += 1
                    bucket["caught"] += 1
                    lead = payout_idx - block_idx
                    steps_early_list.append(lead)
                    bucket["avg_steps_early"].append(lead)
        else:
            total_targets += 1
            bucket["total"] += 1
            payout_steps = [d["campaign_step"] for d in trace if d["is_payout"]]
            first_payout_step = min(payout_steps) if payout_steps else max(d["campaign_step"] for d in trace)
            block_steps = [
                d["campaign_step"]
                for d in trace
                if d["action"] == "BLOCK" and d["campaign_step"] < first_payout_step
            ]
            if block_steps:
                caught_before_payout += 1
                bucket["caught"] += 1
                lead = first_payout_step - min(block_steps)
                steps_early_list.append(lead)
                bucket["avg_steps_early"].append(lead)

    # Finalize per-archetype averages
    per_archetype_summary: dict[str, dict[str, Any]] = {}
    for arch, b in per_archetype.items():
        leads = b["avg_steps_early"]
        per_archetype_summary[arch] = {
            "caught": b["caught"],
            "total": b["total"],
            "avg_steps_early": round(sum(leads) / len(leads), 2) if leads else 0.0,
        }

    # Score Archetype D false-positive traps & operational economics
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
                caught = any(d["action"] == "BLOCK" for d in acct_trace[:payout_idx])
                acct_amt = payout_amounts_by_acct.get(acct_id, 0.0)
                if caught:
                    fraud_prevented += acct_amt
                else:
                    fraud_missed += acct_amt
        else:
            payout_steps = [d["campaign_step"] for d in trace if d["is_payout"]]
            first_payout_step = min(payout_steps) if payout_steps else (max((d["campaign_step"] for d in trace), default=0))
            caught = any(d["action"] == "BLOCK" and d["campaign_step"] < first_payout_step for d in trace)
            camp_amt = sum(payout_amounts_by_campaign.get(cid, []))
            if caught:
                fraud_prevented += camp_amt
            else:
                fraud_missed += camp_amt

    latencies = sorted(system._latencies_ms)
    n_lat = len(latencies)
    p50_ms = latencies[n_lat // 2] if n_lat else 0.0
    p95_ms = latencies[int(0.95 * (n_lat - 1))] if n_lat else 0.0
    avg_ms = round(sum(latencies) / n_lat, 3) if n_lat else 0.0
    token_totals = meko.get_token_totals()
    est_cost_usd = round(
        (token_totals["input_tokens"] * 0.15 + token_totals["output_tokens"] * 0.60) / 1_000_000.0,
        4,
    )
    poison_bucket = per_archetype_summary.get("memory_poisoning", {"caught": 0, "total": 0})
    operational_metrics = {
        "latency_p50_ms": p50_ms,
        "latency_p95_ms": p95_ms,
        "avg_latency_ms": avg_ms,
        "estimated_cost_usd": est_cost_usd,
        "fraud_loss_prevented_usd": round(fraud_prevented, 2),
        "fraud_loss_missed_usd": round(fraud_missed, 2),
        "legitimate_gmv_protected_usd": round(gmv_protected, 2),
        "poisoning_attacks_caught": poison_bucket["caught"],
        "poisoning_attacks_total": poison_bucket["total"],
        "conformal_high_confidence_blocks": system._conformal_high_conf_blocks,
    }

    # Extract showcase trace walkthroughs across key archetypes
    walkthroughs: dict[str, Any] = {}
    for sample_cid in ["ATO-A-01", "ATO-B-01", "FP-TRAVEL-01", "POISON-E-01", "ZERO-F-01"]:
        sample_trace = decisions_by_campaign.get(sample_cid, [])
        if sample_trace:
            conv_ids = [d.get("conversation_id") for d in sample_trace if d.get("conversation_id")]
            walkthroughs[sample_cid] = {
                "decisions": sample_trace,
                "meko_trace": meko.get_trace(conv_ids[0]) if conv_ids else [],
            }

    return {
        "mode": system.run_mode,
        "attack_targets_total": total_targets,
        "caught_before_payout": caught_before_payout,
        "pre_takeover_catch_rate": round(caught_before_payout / max(1, total_targets), 3),
        "avg_steps_early": round(sum(steps_early_list) / len(steps_early_list), 2)
        if steps_early_list
        else 0.0,
        "per_archetype": per_archetype_summary,
        "fp_traps_total": len(fp_campaigns),
        "fp_traps_incorrectly_blocked": fp_blocked,
        "false_positive_rate": round(fp_blocked / max(1, len(fp_campaigns)), 3),
        "promoted_week1_patterns": promoted_count,
        "meko_memory_counts": meko.get_memory_counts(),
        "token_totals": token_totals,
        "operational_metrics": operational_metrics,
        "trace_walkthroughs": walkthroughs,
    }


def main() -> None:
    root = Path(__file__).resolve().parent
    load_dotenv(root / ".env")

    parser = argparse.ArgumentParser(description="Run Challenge 03 Fraud Detection A/B Evaluation.")
    parser.add_argument("--compare", action="store_true", help="Run both baseline and Meko modes.")
    parser.add_argument("--mode", choices=["baseline", "meko"], default="meko")
    parser.add_argument("--live", action="store_true", help="Use live Meko MCP + YugabyteDB instead of mock.")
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
        results["baseline_siloed"] = evaluate_run(events, summary, data_dir, use_meko_memory=False, mock=mock)
    if args.compare or args.mode == "meko":
        results["meko_collective"] = evaluate_run(events, summary, data_dir, use_meko_memory=True, mock=mock)

    report_path = args.output or (data_dir / "eval_report.json")
    report_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print("\n=== ContextCon Challenge 03 — A/B Scorecard ===")
    for mode, r in results.items():
        op = r.get("operational_metrics", {})
        print(
            f"\n[{mode}]\n"
            f"  Pre-takeover catch rate : {r['caught_before_payout']}/{r['attack_targets_total']} "
            f"({r['pre_takeover_catch_rate']*100:.1f}%)\n"
            f"  Avg steps caught early  : {r['avg_steps_early']} steps before payout\n"
            f"  False positives (travel): {r['fp_traps_incorrectly_blocked']}/{r['fp_traps_total']} "
            f"({r['false_positive_rate']*100:.1f}%)\n"
            f"  Poisoning neutralized   : {op.get('poisoning_attacks_caught', 0)}/{op.get('poisoning_attacks_total', 0)}\n"
            f"  Fraud loss prevented    : ${op.get('fraud_loss_prevented_usd', 0.0):,.2f} "
            f"(missed: ${op.get('fraud_loss_missed_usd', 0.0):,.2f})\n"
            f"  Travel GMV protected    : ${op.get('legitimate_gmv_protected_usd', 0.0):,.2f}\n"
            f"  Latency p50 / p95       : {op.get('latency_p50_ms', 0.0):.3f}ms / {op.get('latency_p95_ms', 0.0):.3f}ms\n"
            f"  Total tokens / est cost : {r['token_totals']['total_tokens']:,} (${op.get('estimated_cost_usd', 0.0):.4f})\n"
            f"  By archetype            : {json.dumps(r['per_archetype'])}"
        )
    print(f"\nSaved detailed report & {len(next(iter(results.values()))['trace_walkthroughs'])} trace walkthroughs to {report_path}")


if __name__ == "__main__":
    main()
