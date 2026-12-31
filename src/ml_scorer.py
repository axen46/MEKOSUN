"""
Calibrated NumPy/SciPy Tier-1 Fraud ML Scorer & Public Benchmark Adapters (V3.6).

Zero heavy ML dependencies required: uses `numpy` and `scipy.optimize.minimize` (L-BFGS-B)
for L2-regularized class-balanced Logistic Regression with post-hoc Platt/temperature
calibration on a validation split, plus exact ROC-AUC, PR-AUC (Average Precision),
Recall@1%FPR, Recall@5%FPR, Brier Score, and 10-bin ECE metrics.

Also provides schema adapters for:
  - Kaggle PaySim mobile-money fraud rows (`adapt_paysim_row`)
  - NeurIPS Bank Account Fraud (BAF) rows (`adapt_baf_row`)
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.optimize import minimize

FEATURE_NAMES: tuple[str, ...] = (
    "log_amount",
    "amount_to_baseline_ratio",
    "is_foreign_country",
    "is_untrusted_device",
    "is_new_beneficiary",
    "is_high_risk_channel",
    "velocity_zscore",
    "active_call_flag",
    "pasted_account_flag",
    "name_email_mismatch",
    "device_fraud_history",
    "prior_memory_signals",
    "temporal_motif_flag",
    "ttp_vector_similarity",
)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    z_clip = np.clip(z, -35.0, 35.0)
    return 1.0 / (1.0 + np.exp(-z_clip))


def extract_feature_vector(
    ev: dict[str, Any],
    baseline: dict[str, Any],
    *,
    memory_signals: int = 0,
    motif_flag: bool = False,
    ttp_sim: float = 0.0,
) -> np.ndarray:
    """Extract a normalized 14-d feature vector from an event + account baseline + memory."""
    payload = ev.get("payload") or {}
    amt = max(0.0, float(ev.get("amount") or 0.0))
    avg_amt = max(10.0, float(baseline.get("avg_tx_amount") or 100.0))
    home_country = str(baseline.get("home_country") or "US")
    trusted_devices = set(baseline.get("trusted_devices") or [])

    channel = str(ev.get("channel") or "transaction").lower()
    is_high_risk_ch = 1.0 if channel in ("transaction", "agent_commerce", "support") else 0.0
    dev = ev.get("device_hash")
    is_untrusted_dev = 1.0 if (dev and dev not in trusted_devices) else 0.0
    is_foreign = 1.0 if (ev.get("geo_country") and str(ev.get("geo_country")) != home_country) else 0.0
    is_new_ben = 1.0 if payload.get("is_new_beneficiary") else 0.0

    vec = np.array(
        [
            math.log1p(amt) / 10.0,
            min(5.0, amt / avg_amt) / 5.0,
            is_foreign,
            is_untrusted_dev,
            is_new_ben,
            is_high_risk_ch,
            min(5.0, max(-2.0, float(payload.get("velocity_zscore") or 0.0))) / 5.0,
            1.0 if payload.get("active_call_during_tx") else 0.0,
            1.0 if payload.get("pasted_beneficiary_account") else 0.0,
            min(1.0, max(0.0, 1.0 - float(payload.get("name_email_similarity", 1.0)))),
            min(3.0, max(0.0, float(payload.get("device_fraud_count") or 0.0))) / 3.0,
            min(4.0, max(0.0, float(memory_signals))) / 4.0,
            1.0 if motif_flag else 0.0,
            min(1.0, max(0.0, float(ttp_sim))),
        ],
        dtype=np.float64,
    )
    return vec


class CalibratedFraudMLModel:
    """L2-regularized Logistic Regression (L-BFGS-B) + Platt/temperature calibration."""

    def __init__(self, l2_reg: float = 1.0, class_weight_balanced: bool = True) -> None:
        self.l2_reg = float(l2_reg)
        self.class_weight_balanced = class_weight_balanced
        self.w_: np.ndarray | None = None
        self.b_: float = 0.0
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None
        self.platt_a_: float = 1.0
        self.platt_b_: float = 0.0

    def _standardize(self, X: np.ndarray, fit: bool = False) -> np.ndarray:
        if fit or self.mean_ is None or self.std_ is None:
            self.mean_ = X.mean(axis=0)
            std = X.std(axis=0)
            self.std_ = np.where(std < 1e-8, 1.0, std)
        return (X - self.mean_) / self.std_

    def fit(self, X: np.ndarray, y: np.ndarray, cal_frac: float = 0.2) -> "CalibratedFraudMLModel":
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        n = X.shape[0]
        if n < 10:
            raise ValueError("Need at least 10 samples to fit CalibratedFraudMLModel")

        split = int(max(5, min(n - 5, round(n * (1.0 - cal_frac)))))
        X_tr, y_tr = X[:split], y[:split]
        X_cal, y_cal = X[split:], y[split:]

        Xs_tr = self._standardize(X_tr, fit=True)
        d = Xs_tr.shape[1]

        if self.class_weight_balanced:
            pos = max(1.0, float(y_tr.sum()))
            neg = max(1.0, float(len(y_tr) - pos))
            w_pos = len(y_tr) / (2.0 * pos)
            w_neg = len(y_tr) / (2.0 * neg)
            sample_w = np.where(y_tr > 0.5, w_pos, w_neg)
        else:
            sample_w = np.ones_like(y_tr)

        def loss_and_grad(params: np.ndarray) -> tuple[float, np.ndarray]:
            w = params[:d]
            b = params[d]
            z = Xs_tr @ w + b
            p = _sigmoid(z)
            eps = 1e-12
            bce = -np.mean(sample_w * (y_tr * np.log(p + eps) + (1.0 - y_tr) * np.log(1.0 - p + eps)))
            reg = 0.5 * (self.l2_reg / len(y_tr)) * float(np.dot(w, w))
            err = sample_w * (p - y_tr) / len(y_tr)
            grad_w = Xs_tr.T @ err + (self.l2_reg / len(y_tr)) * w
            grad_b = float(np.sum(err))
            return float(bce + reg), np.concatenate([grad_w, [grad_b]])

        res = minimize(loss_and_grad, np.zeros(d + 1, dtype=np.float64), jac=True, method="L-BFGS-B")
        self.w_ = res.x[:d]
        self.b_ = float(res.x[d])

        # Post-hoc Platt calibration against true (unweighted) base-rate labels on held-out slice
        if len(y_cal) >= 10 and 0 < int(y_cal.sum()) < len(y_cal):
            raw_logits = self._standardize(X_cal, fit=False) @ self.w_ + self.b_

            def platt_loss(ab: np.ndarray) -> float:
                a, b = ab[0], ab[1]
                p = _sigmoid(a * raw_logits + b)
                eps = 1e-12
                return float(
                    -np.mean(y_cal * np.log(p + eps) + (1.0 - y_cal) * np.log(1.0 - p + eps))
                    + 1e-3 * ((a - 1.0) ** 2 + b**2)
                )

            p_res = minimize(platt_loss, np.array([1.0, 0.0]), method="L-BFGS-B", bounds=[(0.1, 5.0), (-8.0, 8.0)])
            self.platt_a_ = float(p_res.x[0])
            self.platt_b_ = float(p_res.x[1])
        else:
            self.platt_a_, self.platt_b_ = 1.0, 0.0
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        assert self.w_ is not None
        Xs = self._standardize(np.asarray(X, dtype=np.float64), fit=False)
        logits = Xs @ self.w_ + self.b_
        return _sigmoid(self.platt_a_ * logits + self.platt_b_)

    @staticmethod
    def evaluate_metrics(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> dict[str, float]:
        """Compute exact ROC-AUC, PR-AUC (AP), Recall@1%FPR, Recall@5%FPR, Brier, and ECE."""
        yt = np.asarray(y_true, dtype=np.float64)
        yp = np.clip(np.asarray(y_prob, dtype=np.float64), 0.0, 1.0)
        n = len(yt)
        pos = int(yt.sum())
        neg = n - pos

        # Sort descending by predicted probability
        order = np.argsort(-yp, kind="mergesort")
        y_sorted = yt[order]
        tp_cum = np.cumsum(y_sorted)
        fp_cum = np.cumsum(1.0 - y_sorted)

        tpr = tp_cum / max(1, pos)
        fpr = fp_cum / max(1, neg)
        precision = tp_cum / np.maximum(1.0, tp_cum + fp_cum)

        # ROC-AUC via trapezoidal integration
        fpr_curve = np.concatenate([[0.0], fpr, [1.0]])
        tpr_curve = np.concatenate([[0.0], tpr, [1.0]])
        roc_auc = float(np.trapezoid(tpr_curve, fpr_curve) if hasattr(np, "trapezoid") else np.trapz(tpr_curve, fpr_curve))

        # Exact Average Precision (PR-AUC step sum at positive instances)
        pr_auc = float(np.sum(precision * y_sorted) / max(1, pos))

        def _recall_at_fpr(target_fpr: float) -> float:
            mask = fpr <= target_fpr
            return float(tpr[mask][-1]) if np.any(mask) else 0.0

        brier = float(np.mean((yp - yt) ** 2))

        ece = 0.0
        for b in range(n_bins):
            lo = b / n_bins
            hi = (b + 1) / n_bins
            mask = (yp >= lo) & (yp < hi if b < n_bins - 1 else yp <= hi)
            cnt = int(mask.sum())
            if cnt > 0:
                ece += (cnt / n) * abs(float(yp[mask].mean()) - float(yt[mask].mean()))

        return {
            "roc_auc": round(roc_auc, 4),
            "pr_auc": round(pr_auc, 4),
            "recall_at_1pct_fpr": round(_recall_at_fpr(0.01), 4),
            "recall_at_5pct_fpr": round(_recall_at_fpr(0.05), 4),
            "brier_score": round(brier, 4),
            "ece": round(float(ece), 4),
            "positives": pos,
            "total": n,
        }


def adapt_paysim_row(row: dict[str, Any]) -> dict[str, Any]:
    """Adapt a Kaggle PaySim mobile-money row into MEKOSUN's canonical event schema."""
    step = int(row.get("step") or 1)
    day = 1 + (step // 24)
    hour = step % 24
    tx_type = str(row.get("type") or "PAYMENT").upper()
    amt = float(row.get("amount") or 0.0)
    old_orig = float(row.get("oldbalanceOrg") or 0.0)
    new_orig = float(row.get("newbalanceOrig") or 0.0)
    dest = str(row.get("nameDest") or "")
    drained_ratio = (old_orig - new_orig) / max(1.0, old_orig) if old_orig > 0 else 0.0

    return {
        "event_id": step * 1000 + (abs(hash(row.get("nameOrig", ""))) % 999),
        "event_ts": f"2026-11-{min(28, day):02d}T{hour:02d}:00:00Z",
        "account_id": str(row.get("nameOrig") or "PS-ORIG"),
        "channel": "transaction",
        "device_hash": f"ps_dev_{row.get('nameOrig', 'orig')}",
        "ip_asn": "ASN-PAYSIM",
        "geo_country": "US",
        "amount": round(amt, 2),
        "beneficiary_id": dest or None,
        "source_dataset": "PaySim",
        "label": int(row.get("isFraud") or 0),
        "payload": {
            "tx_type": tx_type.lower(),
            "is_new_beneficiary": dest.startswith("M") or tx_type in ("TRANSFER", "CASH_OUT"),
            "old_balance_orig": old_orig,
            "new_balance_orig": new_orig,
            "drained_ratio": round(drained_ratio, 4),
            "old_balance_dest": float(row.get("oldbalanceDest") or 0.0),
            "new_balance_dest": float(row.get("newbalanceDest") or 0.0),
        },
    }


def adapt_baf_row(row: dict[str, Any]) -> dict[str, Any]:
    """Adapt a NeurIPS Bank Account Fraud (BAF) row into MEKOSUN's canonical event schema."""
    foreign = bool(int(row.get("foreign_request") or 0))
    vel_6h = float(row.get("velocity_6h") or 0.0)
    vel_24h = float(row.get("velocity_24h") or 0.0)
    dev_fraud_cnt = int(row.get("device_fraud_count") or 0)
    balcon = float(row.get("intended_balcon_amount") or 0.0)
    month = max(1, min(12, int(row.get("month") or 11)))

    return {
        "event_id": abs(hash((month, vel_6h, balcon))) % 1_000_000,
        "event_ts": f"2026-{month:02d}-15T12:00:00Z",
        "account_id": f"BAF-{abs(hash((row.get('income', 0.5), month))) % 9000 + 1000}",
        "channel": "login" if balcon <= 0 else "transaction",
        "device_hash": f"baf_dev_{dev_fraud_cnt}",
        "ip_asn": "ASN-BAF-FOREIGN" if foreign else "ASN-BAF-HOME",
        "geo_country": "DE" if foreign else "US",
        "amount": round(max(0.0, balcon), 2),
        "beneficiary_id": None,
        "source_dataset": "NeurIPS_BAF",
        "label": int(row.get("fraud_bool") or 0),
        "payload": {
            "income_decile": float(row.get("income") or 0.5),
            "name_email_similarity": float(row.get("name_email_similarity") or 0.5),
            "velocity_6h": vel_6h,
            "velocity_24h": vel_24h,
            "velocity_zscore": round((vel_6h - 3000.0) / 1500.0, 3),
            "device_fraud_count": dev_fraud_cnt,
            "foreign_request": foreign,
        },
    }
