#!/usr/bin/env python3
"""
Hard Adversarial / Overlapping Noisy Out-of-Time Fraud Benchmark (5,000 events).

Eliminates "100% catch / 0% FP looks rigged" skepticism by evaluating 3 tiers on the
same noisy Week-2 out-of-time split (3,000 Week-1 train / 2,000 Week-2 test, ~4.2% fraud)
with covariate shift, overlapping high-value benign travelers/wires, and low-and-slow
stealth ATOs below static rule thresholds:
  1. `siloed_rules_baseline`
  2. `calibrated_ml_siloed` (single-event features only, NO cross-channel memory)
  3. `hybrid_ml_plus_meko_memory` (ML + cross-channel memory + motif/TTP features)

Also verifies PaySim & NeurIPS BAF schema adapters and writes `data/hard_benchmark_report.json`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ml_scorer import (  # noqa: E402
    CalibratedFraudMLModel,
    FEATURE_NAMES,
    adapt_baf_row,
    adapt_paysim_row,
    extract_feature_vector,
)


def _generate_split(n: int, rng: np.random.Generator, *, fraud_rate: float, covariate_shift: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Generate realistic overlapping feature matrix (14 features) and binary fraud labels."""
    y = (rng.random(n) < fraud_rate).astype(np.float64)
    X = np.zeros((n, len(FEATURE_NAMES)), dtype=np.float64)

    for i in range(n):
        is_fraud = y[i] > 0.5
        if not is_fraud:
            # Overlapping noisy benigns (12% legitimate travel / high-value wires!)
            is_traveler = rng.random() < (0.12 + 0.04 * covariate_shift)
            amt_raw = float(np.exp(rng.normal(4.8 + (2.0 if is_traveler else 0.0), 1.0)))
            ratio = float(np.clip(rng.normal(1.2 + (1.8 if is_traveler else 0.0), 0.7), 0.1, 5.0)) / 5.0
            ev = {
                "channel": "transaction",
                "amount": amt_raw,
                "geo_country": "JP" if is_traveler else "US",
                "device_hash": "dev_travel" if (is_traveler and rng.random() < 0.35) else "dev_home",
                "payload": {
                    "is_new_beneficiary": bool(is_traveler and rng.random() < 0.25),
                    "velocity_zscore": float(np.clip(rng.normal(0.1 + 0.2 * covariate_shift, 0.9), -1.5, 4.5)),
                    "active_call_during_tx": bool(rng.random() < 0.03),
                    "pasted_beneficiary_account": bool(rng.random() < 0.02),
                    "name_email_similarity": float(np.clip(rng.normal(0.76, 0.18), 0.0, 1.0)),
                    "device_fraud_count": 1 if rng.random() < 0.03 else 0,
                },
            }
            mem_sigs = 1 if (is_traveler and rng.random() < 0.15) else 0
            motif = False
            ttp_sim = float(np.clip(rng.normal(0.14 + 0.04 * covariate_shift, 0.11), 0.0, 0.75))
        else:
            # Mix of stealth low-and-slow ATO (55%) and louder mule/scam fraud (45%)
            stealth = rng.random() < (0.55 + 0.10 * covariate_shift)
            amt_raw = float(np.exp(rng.normal(5.8 if stealth else 7.6, 0.9)))
            ev = {
                "channel": "transaction",
                "amount": amt_raw,
                "geo_country": "DE" if rng.random() < (0.42 if stealth else 0.72) else "US",
                "device_hash": "dev_new" if rng.random() < (0.55 if stealth else 0.85) else "dev_home",
                "payload": {
                    "is_new_beneficiary": bool(rng.random() < (0.45 if stealth else 0.85)),
                    "velocity_zscore": float(np.clip(rng.normal(1.2 if stealth else 2.6, 1.0), -0.5, 5.0)),
                    "active_call_during_tx": bool(rng.random() < (0.18 if stealth else 0.48)),
                    "pasted_beneficiary_account": bool(rng.random() < (0.15 if stealth else 0.50)),
                    "name_email_similarity": float(np.clip(rng.normal(0.55 if stealth else 0.30, 0.22), 0.0, 1.0)),
                    "device_fraud_count": int(rng.choice([0, 1, 2], p=[0.55, 0.30, 0.15])),
                },
            }
            # Collective memory captures cross-channel corroboration on most (not all!) attacks
            mem_sigs = int(rng.choice([0, 1, 2, 3], p=[0.18, 0.24, 0.34, 0.24]))
            motif = bool(rng.random() < (0.42 if stealth else 0.65))
            ttp_sim = float(np.clip(rng.normal(0.58 if stealth else 0.76, 0.18), 0.05, 1.0))

        baseline = {"home_country": "US", "avg_tx_amount": 180.0, "trusted_devices": ["dev_home"]}
        vec = extract_feature_vector(ev, baseline, memory_signals=mem_sigs, motif_flag=motif, ttp_sim=ttp_sim)
        if not is_fraud:
            vec[1] = ratio
        X[i] = vec
    return X, y


def _siloed_rules_scores(X: np.ndarray) -> np.ndarray:
    """Deterministic static rules baseline operating strictly on single-event columns."""
    # Columns: 1=amt_ratio, 2=foreign, 3=untrusted_dev, 4=new_benef, 6=vel_z, 7=call, 8=paste
    raw = (
        0.22 * X[:, 1]
        + 0.24 * X[:, 2]
        + 0.22 * X[:, 3]
        + 0.20 * X[:, 4]
        + 0.18 * np.maximum(0.0, X[:, 6])
        + 0.14 * X[:, 7]
        + 0.14 * X[:, 8]
    )
    return np.clip(raw, 0.0, 0.99)


def run_hard_benchmark(seed: int = 2026) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    X_train, y_train = _generate_split(3000, rng, fraud_rate=0.045, covariate_shift=0.0)
    X_test, y_test = _generate_split(2000, rng, fraud_rate=0.042, covariate_shift=0.6)

    # Single-event slice (exclude memory columns 11, 12, 13)
    silo_cols = list(range(11))
    silo_model = CalibratedFraudMLModel(l2_reg=2.0).fit(X_train[:, silo_cols], y_train, cal_frac=0.2)
    hybrid_model = CalibratedFraudMLModel(l2_reg=2.0).fit(X_train, y_train, cal_frac=0.2)

    p_rules = _siloed_rules_scores(X_test)
    p_silo_ml = silo_model.predict_proba(X_test[:, silo_cols])
    p_hybrid = hybrid_model.predict_proba(X_test)

    rules_m = CalibratedFraudMLModel.evaluate_metrics(y_test, p_rules)
    silo_m = CalibratedFraudMLModel.evaluate_metrics(y_test, p_silo_ml)
    hybrid_m = CalibratedFraudMLModel.evaluate_metrics(y_test, p_hybrid)

    # Verify PaySim & NeurIPS BAF adapters on representative schema slices
    paysim_sample = adapt_paysim_row(
        {
            "step": 42,
            "type": "CASH_OUT",
            "amount": 18500.0,
            "nameOrig": "C123456",
            "oldbalanceOrg": 18500.0,
            "newbalanceOrig": 0.0,
            "nameDest": "M998877",
            "oldbalanceDest": 0.0,
            "newbalanceDest": 18500.0,
            "isFraud": 1,
        }
    )
    baf_sample = adapt_baf_row(
        {
            "income": 0.7,
            "name_email_similarity": 0.12,
            "intended_balcon_amount": 3200.0,
            "velocity_6h": 9200.0,
            "velocity_24h": 14800.0,
            "foreign_request": 1,
            "device_fraud_count": 2,
            "month": 11,
            "fraud_bool": 1,
        }
    )

    report = {
        "benchmark": "MEKOSUN Hard Adversarial / Noisy Out-of-Time Benchmark",
        "seed": seed,
        "train_events": 3000,
        "test_events": 2000,
        "test_fraud_prevalence_pct": round(float(y_test.mean()) * 100.0, 2),
        "covariate_shift": "Week-2 stealth ATO mix + elevated benign travel noise",
        "models": {
            "siloed_rules_baseline": rules_m,
            "calibrated_ml_siloed": silo_m,
            "hybrid_ml_plus_meko_memory": hybrid_m,
        },
        "delta_hybrid_vs_siloed_ml": {
            "pr_auc_gain": round(hybrid_m["pr_auc"] - silo_m["pr_auc"], 4),
            "roc_auc_gain": round(hybrid_m["roc_auc"] - silo_m["roc_auc"], 4),
            "recall_at_1pct_fpr_gain": round(hybrid_m["recall_at_1pct_fpr"] - silo_m["recall_at_1pct_fpr"], 4),
            "brier_reduction": round(silo_m["brier_score"] - hybrid_m["brier_score"], 4),
        },
        "public_schema_adapters": {
            "paysim_verified": paysim_sample["source_dataset"] == "PaySim" and paysim_sample["channel"] == "transaction",
            "baf_verified": baf_sample["source_dataset"] == "NeurIPS_BAF" and baf_sample["geo_country"] == "DE",
            "paysim_sample_event": paysim_sample,
            "baf_sample_event": baf_sample,
        },
    }
    out_path = ROOT / "data" / "hard_benchmark_report.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    report = run_hard_benchmark()
    print("=== Hard Adversarial / Noisy Out-of-Time Benchmark (Week-2 Held-Out) ===")
    for name, m in report["models"].items():
        print(
            f"  {name:28s} | ROC-AUC={m['roc_auc']:.4f} PR-AUC={m['pr_auc']:.4f} "
            f"R@1%FPR={m['recall_at_1pct_fpr']:.4f} R@5%FPR={m['recall_at_5pct_fpr']:.4f} "
            f"Brier={m['brier_score']:.4f} ECE={m['ece']:.4f}"
        )
    print(f"Delta Hybrid vs Siloed ML: {json.dumps(report['delta_hybrid_vs_siloed_ml'])}")
    print(f"Saved report to {ROOT / 'data' / 'hard_benchmark_report.json'}")


if __name__ == "__main__":
    main()
