"""
Heuristic-Weighted Split-Conformal Risk Calibrator, PSI Drift Monitor & Devil's Advocate (V2).

Provides:
  1. Distribution-free empirical conformal p-values updated only from adjudicated
     (non-censored) benign observations using fixed inverse-propensity heuristic weights.
  2. Label-free Population Stability Index (PSI) drift monitor alerting before
     30-90 day chargebacks reveal distribution shift.
  3. Bounded Devil's Advocate rebuttal/prosecution reasoning supporting ATO, APP coercion,
     KYA mandate violations, deepfake voice vishing, and consortium relay verdicts.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Any

_PSI_NUM_BINS = 10
_PSI_EPS = 0.005


def _bin_index(score: float) -> int:
    clipped = max(0.0, min(0.9999, float(score)))
    return int(clipped * _PSI_NUM_BINS)


class ConformalCalibrator:
    """Distribution-free IPCW split-conformal anomaly calibrator + label-free PSI monitor."""

    def __init__(self, max_window: int = 1000) -> None:
        seed_scores = [0.05] * 180 + [0.12] * 12 + [0.19] * 5 + [0.28] * 2 + [0.38] * 1
        self._cal_entries: deque[tuple[float, float]] = deque(
            ((s, 1.0) for s in seed_scores),
            maxlen=max_window,
        )
        # Reference window built from first 300 stationary events (or seed fallback) for PSI drift
        self._ref_scores: list[float] = []
        self._ref_window_target: int = 300
        self._ref_hist = [0.0] * _PSI_NUM_BINS
        for s in seed_scores:
            self._ref_hist[_bin_index(s)] += 1.0
        self._live_scores: deque[float] = deque(maxlen=500)
        self._adjudicated_benign_count: int = 0
        self._adjudicated_fraud_count: int = 0

    def observe_benign(self, score: float) -> None:
        """Append a routine benign observation (unit propensity weight=1.0)."""
        self.observe_adjudicated(score=score, is_fraud=False, propensity=1.0)

    def observe_adjudicated(
        self,
        score: float,
        is_fraud: bool,
        propensity: float = 1.0,
    ) -> None:
        """Record an adjudicated outcome into the IPCW calibration bank (benign only)."""
        if is_fraud:
            self._adjudicated_fraud_count += 1
            return
        self._adjudicated_benign_count += 1
        bounded_p = max(0.05, min(1.0, float(propensity)))
        weight = min(20.0, 1.0 / bounded_p)
        self._cal_entries.append((float(score), weight))

    def observe_live_score(self, score: float) -> None:
        """Record final decision risk score into warm-up reference or rolling PSI window."""
        val = float(score)
        if len(self._ref_scores) < self._ref_window_target:
            self._ref_scores.append(val)
            if len(self._ref_scores) == self._ref_window_target:
                hist = [0.0] * _PSI_NUM_BINS
                for s in self._ref_scores:
                    hist[_bin_index(s)] += 1.0
                self._ref_hist = hist
            return
        self._live_scores.append(val)

    def compute_p_value(self, score: float) -> float:
        """Compute IPCW weighted empirical conformal p-value (smaller => stronger anomaly)."""
        total_w = sum(w for _, w in self._cal_entries)
        ge_w = sum(w for s, w in self._cal_entries if s >= score)
        return (1.0 + ge_w) / (1.0 + total_w)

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
            "calibration_n": len(self._cal_entries),
            "band": band,
        }

    def get_drift_report(self) -> dict[str, Any]:
        """Compute Population Stability Index (PSI) between reference benign scores and live window."""
        n_live = len(self._live_scores)
        if n_live < 20:
            return {
                "psi": 0.0,
                "status": "WARMING_UP",
                "live_samples": n_live,
                "adjudicated_benign": self._adjudicated_benign_count,
                "adjudicated_fraud": self._adjudicated_fraud_count,
            }

        ref_total = max(1.0, sum(self._ref_hist))
        live_hist = [0.0] * _PSI_NUM_BINS
        for s in self._live_scores:
            live_hist[_bin_index(s)] += 1.0

        psi = 0.0
        for r_cnt, l_cnt in zip(self._ref_hist, live_hist):
            r_pct = max(_PSI_EPS, r_cnt / ref_total)
            l_pct = max(_PSI_EPS, l_cnt / float(n_live))
            psi += (l_pct - r_pct) * math.log(l_pct / r_pct)

        if psi >= 0.25:
            status = "DRIFT_ALERT"
        elif psi >= 0.10:
            status = "MODERATE_DRIFT"
        else:
            status = "STABLE"

        return {
            "psi": round(psi, 4),
            "status": status,
            "live_samples": n_live,
            "adjudicated_benign": self._adjudicated_benign_count,
            "adjudicated_fraud": self._adjudicated_fraud_count,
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
    coercion_detected: bool = False,
    mandate_violation: bool = False,
    consortium_hit: bool = False,
    voice_spoof_detected: bool = False,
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
    if coercion_detected:
        prosecution_factors.append(
            "APP coercion telemetry detected (live call during transfer + pasted payee + hesitation cadence)"
        )
    if mandate_violation:
        prosecution_factors.append("KYA cryptographic spend mandate verification failed (out-of-policy or hijacked agent)")
    if consortium_hit:
        prosecution_factors.append("Privacy-preserving multi-bank consortium HMAC matched confirmed external mule IOC")
    if voice_spoof_detected:
        prosecution_factors.append("Contact-center acoustic liveness detector flagged likely synthetic voice vishing")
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
    if not ring_corroborated and not consortium_hit:
        defense_rebuttal.append("No cross-account or cross-bank mule ring overlap on this event")
    if not poisoning_detected:
        defense_rebuttal.append("No unverified prompt-injection or provenance tampering indicators")

    if travel_exemption and not mandate_violation and not consortium_hit:
        verdict = "DOWNGRADE_EXCULPATORY"
    elif mandate_violation:
        verdict = "MANDATE_VIOLATION"
    elif combined_risk >= 0.72 or consortium_hit:
        verdict = "UPHOLD_BLOCK"
    elif coercion_detected and combined_risk >= 0.58:
        verdict = "INTERVENE_COERCION"
    elif combined_risk >= 0.45:
        verdict = "REQUIRE_STEP_UP"
    else:
        verdict = "CLEAR_ALLOW"

    plan = [
        f"Verify {ev.get('channel', 'event')} anomaly against {ev.get('account_id', 'account')} baseline, 48h temporal motifs, and consortium HMAC set.",
        "Query HotContextCache & YugabyteDB for entity signals, KYA spend mandates, provenance-signed travel notices, and promoted TTP knowledge.",
        f"Execute IPCW conformal calibration and Devil's Advocate check -> {verdict} (score={combined_risk:.2f}).",
    ]
    if verdict in ("UPHOLD_BLOCK", "MANDATE_VIOLATION"):
        plan.append("Persist evidence-grounded SAR artifact and quarantine decision pending adjudication.")
    elif verdict == "INTERVENE_COERCION":
        plan.append("Serve Cognitive Speed-Bump scam-specific warning prior to wire release.")

    return {
        "prosecution_factors": prosecution_factors,
        "defense_rebuttal": defense_rebuttal,
        "verdict": verdict,
        "plan": plan,
    }
