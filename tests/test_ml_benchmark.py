from __future__ import annotations

import numpy as np

from scripts.run_hard_benchmark import run_hard_benchmark
from src.ml_scorer import CalibratedFraudMLModel, adapt_baf_row, adapt_paysim_row


def test_public_dataset_adapters_paysim_and_baf() -> None:
    ps = adapt_paysim_row(
        {
            "step": 12,
            "type": "TRANSFER",
            "amount": 5000.0,
            "nameOrig": "C111",
            "oldbalanceOrg": 5000.0,
            "newbalanceOrig": 0.0,
            "nameDest": "M222",
            "oldbalanceDest": 0.0,
            "newbalanceDest": 5000.0,
            "isFraud": 1,
        }
    )
    assert ps["source_dataset"] == "PaySim"
    assert ps["payload"]["drained_ratio"] == 1.0
    assert ps["label"] == 1

    baf = adapt_baf_row(
        {
            "income": 0.8,
            "name_email_similarity": 0.15,
            "intended_balcon_amount": 2500.0,
            "velocity_6h": 8000.0,
            "velocity_24h": 12000.0,
            "foreign_request": 1,
            "device_fraud_count": 2,
            "month": 11,
            "fraud_bool": 1,
        }
    )
    assert baf["source_dataset"] == "NeurIPS_BAF"
    assert baf["geo_country"] == "DE"
    assert baf["label"] == 1


def test_calibrated_ml_model_and_hard_benchmark_gain() -> None:
    report = run_hard_benchmark(seed=2026)
    silo = report["models"]["calibrated_ml_siloed"]
    hybrid = report["models"]["hybrid_ml_plus_meko_memory"]
    assert hybrid["pr_auc"] > silo["pr_auc"]
    assert hybrid["recall_at_1pct_fpr"] > silo["recall_at_1pct_fpr"]
    # Realistic noisy out-of-time benchmark (not trivially 100%/0%)
    assert hybrid["pr_auc"] < 1.0
    assert hybrid["brier_score"] > 0.0

    # Unit sanity on exact metric computation
    m = CalibratedFraudMLModel.evaluate_metrics(
        np.array([0, 0, 1, 1]), np.array([0.1, 0.2, 0.8, 0.9])
    )
    assert m["roc_auc"] == 1.0
    assert m["pr_auc"] == 1.0
