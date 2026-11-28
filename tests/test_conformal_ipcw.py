from __future__ import annotations

from src.conformal import ConformalCalibrator


def test_ipcw_calibration_ignores_fraud_and_weights_benign() -> None:
    cal = ConformalCalibrator()
    p_before = cal.compute_p_value(0.85)
    # Fraud adjudications must not dilute the benign calibration distribution
    for _ in range(50):
        cal.observe_adjudicated(score=0.92, is_fraud=True, propensity=1.0)
    assert cal.compute_p_value(0.85) == p_before

    # High-score adjudicated benign with propensity=0.5 adds weight=2.0
    cal.observe_adjudicated(score=0.90, is_fraud=False, propensity=0.5)
    assert cal.compute_p_value(0.85) > p_before


def test_psi_drift_monitor_detects_distribution_shift() -> None:
    cal = ConformalCalibrator()
    for _ in range(300):
        cal.observe_live_score(0.05)
    for _ in range(100):
        cal.observe_live_score(0.06)
    stable = cal.get_drift_report()
    assert stable["status"] == "STABLE"
    assert stable["psi"] < 0.10

    # Inject substantial high-risk distribution shift
    for _ in range(450):
        cal.observe_live_score(0.75)
    shifted = cal.get_drift_report()
    assert shifted["status"] == "DRIFT_ALERT"
    assert shifted["psi"] >= 0.25
