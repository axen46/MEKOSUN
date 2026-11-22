"""
Split-Conformal Risk Calibrator & Bounded Devil's Advocate Verification.

Provides distribution-free conformal p-values calibrated over benign baseline scores
and structured prosecution/defense reasoning for Meko traces and SAR artifacts.
"""

from __future__ import annotations

from collections import deque
from typing import Any


class ConformalCalibrator:
    """Distribution-free split-conformal anomaly calibrator."""

    def __init__(self, max_window: int = 1000) -> None:
        seed_scores = [0.05] * 180 + [0.12] * 12 + [0.19] * 5 + [0.28] * 2 + [0.38] * 1
        self._cal_scores: deque[float] = deque(seed_scores, maxlen=max_window)

    def observe_benign(self, score: float) -> None:
        """Append a routine benign score to the empirical calibration window."""
        self._cal_scores.append(float(score))

    def compute_p_value(self, score: float) -> float:
        """Compute empirical conformal p-value (smaller => stronger anomaly)."""
        n = len(self._cal_scores)
        ge_count = sum(1 for s in self._cal_scores if s >= score)
        return (1.0 + ge_count) / (1.0 + n)

    def assess(self, score: float, alpha: float = 0.01) -> dict[str, Any]:
        """Classify combined risk into conformal confidence bands."""
        p_val = self.compute_p_value(score)
        if p_val <= alpha and score >= 0.72:
            band = "HIGH_CONFIDENCE_ANOMALY"
        elif score >= 0.45:
            band = "CONFORMAL_GRAY_ZONE"
        else:
            band = "BENIGN_IN_DISTRIBUTION"
        return {
            "conformal_p_value": round(p_val, 4),
            "alpha": alpha,
            "calibration_n": len(self._cal_scores),
            "band": band,
        }


def run_devils_advocate(
    ev: dict[str, Any],
    baseline: dict[str, Any],
    combined_risk: float,
    travel_exemption: bool,
    prior_agents: set[str],
    ring_corroborated: bool,
    poisoning_detected: bool,
    pattern_matches: list[dict[str, Any]],
    vector_matches: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run bounded prosecution vs. exculpatory rebuttal checks for trace auditability."""
    prosecution_factors: list[str] = []
    defense_rebuttal: list[str] = []

    if prior_agents:
        prosecution_factors.append(
            f"Cross-channel corroboration from {len(prior_agents)} prior agent(s): {sorted(prior_agents)}"
        )
    if ring_corroborated:
        prosecution_factors.append("Temporal fraud-ring device/beneficiary linkage verified across accounts")
    if poisoning_detected:
        prosecution_factors.append("TMA-NM firewall flagged unverified policy-override / memory-poisoning input")
    if pattern_matches:
        prosecution_factors.append(f"Matched {len(pattern_matches)} promoted TTP pattern(s) in institutional memory")
    if vector_matches:
        prosecution_factors.append(f"Matched {len(vector_matches)} behavioral kill-chain embedding(s) via pgvector")
    if not prosecution_factors:
        prosecution_factors.append(f"Single-channel anomaly at risk={combined_risk:.2f}")

    if travel_exemption:
        defense_rebuttal.append("Verified AAL2 bitemporal travel notice matches destination country with valid HMAC")
    if ev.get("device_hash") in baseline.get("trusted_devices", []):
        defense_rebuttal.append("Event originated from an enrolled trusted device")
    amt = ev.get("amount")
    avg_tx = float(baseline.get("avg_tx_amount") or 100.0)
    if amt is not None and float(amt) <= 2.5 * avg_tx:
        defense_rebuttal.append(f"Transaction amount ${float(amt):.2f} is within 2.5x account baseline ${avg_tx:.2f}")
    if not ring_corroborated:
        defense_rebuttal.append("No cross-account temporal ring overlap on this event")
    if not poisoning_detected:
        defense_rebuttal.append("No unverified prompt-injection or provenance tampering indicators")

    if travel_exemption:
        verdict = "DOWNGRADE_EXCULPATORY"
    elif combined_risk >= 0.72:
        verdict = "UPHOLD_BLOCK"
    elif combined_risk >= 0.45:
        verdict = "REQUIRE_STEP_UP"
    else:
        verdict = "CLEAR_ALLOW"

    plan = [
        f"Verify {ev.get('channel', 'event')} anomaly against {ev.get('account_id', 'account')} baseline and 48h temporal motifs.",
        "Query entity-scoped live memory, provenance-signed travel notices, and promoted TTP knowledge.",
        f"Execute conformal calibration and Devil's Advocate check -> {verdict} (score={combined_risk:.2f}).",
    ]
    if verdict == "UPHOLD_BLOCK":
        plan.append("Persist evidence-grounded SAR artifact and lock takeover payout path.")

    return {
        "prosecution_factors": prosecution_factors,
        "defense_rebuttal": defense_rebuttal,
        "verdict": verdict,
        "plan": plan,
    }
