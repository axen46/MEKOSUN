# Evaluation Methodology, Threshold Calibration & Decision Trace Walkthroughs

This document details the scoring design, single-channel threshold calibration, verified A/B results, and the three showcase decision-trace walkthroughs generated from [`data/eval_report.json`](../data/eval_report.json).

---

## 1. Threshold Calibration & Scoring Design

### Why Single-Channel Agents Are Capped (`SINGLE_CHANNEL_CAP = 0.62`)
In production fraud systems, a single ambiguous signal on one channel (such as a foreign login or a new device) cannot safely trigger an automatic `BLOCK` without causing unacceptable false positives for legitimate travelers. In [`src/agents.py`](../src/agents.py):
* **Non-payout single-channel cap:** Individual detectors (`auth-detector`, `device-detector`, `support-detector`, and low-value `tx-detector` probes) cap solo risk at `0.62`, which triggers `STEP_UP` (`>= 0.45`) and writes a distilled signal to Meko—without unilaterally crossing the `BLOCK` threshold (`>= 0.72`).
* **High-value uncorroborated foreign transactions:** A high-value overseas charge (`>= $1,000`) on an untrusted device can exceed `0.72` on its own when the transaction agent has no cross-channel context, realistically reproducing the false-positive pain point of siloed systems.
* **Meko cross-agent lift:** With Meko enabled, `risk-orchestrator` corroborates signals across distinct agents in `dp_fraud_live_signals` (`+0.22` per additional agent), matches promoted Week-1 TTPs in `dp_fraud_confirmed_patterns` (`+0.24`), checks shared fraud-ring alerts (`+0.28`), and applies verified travel exemptions (`-0.60`) recalled from `support-detector`.

### Per-Account Fraud-Ring Scoring (`run_eval.py`)
* **Archetypes A & B (`slow_burn_ato`, `repeat_attacker`):** Scored per campaign—a campaign counts as caught if a `BLOCK` occurs strictly *before* the final wire payout step.
* **Archetype C (`fraud_ring`):** Each ring spans 3–4 accounts sharing a burner device (`dev_ring_01..04`) and mule beneficiary (`MULE-RING-01..04`). Account 0 is the "patient zero" account that establishes the first link; **downstream ring accounts (10 accounts across 4 rings)** are scored individually on whether they are blocked strictly before their own payout step.
* **Archetype D (`benign_fp_trap`):** 6 legitimate overseas travel scenarios (`is_attack_gt = false`) scored on whether any event is falsely blocked.

---

## 2. Verified A/B Scorecard (`--seed 42`, 2,000 Events)

| Metric | Siloed Baseline (`baseline_siloed`) | Meko Collective Memory (`meko_collective`) | Delta |
| :--- | :--- | :--- | :--- |
| **Pre-takeover catch rate** | 0 / 21 (0.0%) | **18 / 21 (85.7%)** | **+85.7 pp** |
| **Avg steps caught early** | 0.0 steps | **4.0 steps before payout** | **+4.0 steps** |
| **Slow-burn ATO (Week 1)** | 0 / 6 (0.0 early) | **3 / 6 (4.0 steps early)** | +3 caught |
| **Repeat attacker (Week 2)** | 0 / 5 (0.0 early) | **5 / 5 (8.0 steps early)** | +5 caught |
| **Fraud rings (downstream)** | 0 / 10 (0.0 early) | **10 / 10 (2.0 steps early)** | +10 caught |
| **Travel false positives** | 5 / 6 (83.3%) | **0 / 6 (0.0%)** | **-83.3 pp** |
| **Promoted Week-1 patterns** | 0 | **14** (`dp_fraud_confirmed_patterns`) | — |
| **Live risk memories stored** | 0 | **160** (filtered from 2,000 events) | 92% noise filtered |
| **Total tokens used** | 389,620 (369,600 in / 20,020 out) | **195,690** (178,750 in / 16,940 out) | **-49.8%** |

---

## 3. Showcase Decision Trace Walkthroughs

### Walkthrough 1: Slow-Burn Account Takeover (`ATO-A-01` · `ACCT-1001`)
* **Meko Trace ID:** `conv_10b8383bad`
* **Outcome:** Blocked at **Step 6 (Event #40)** — **4 steps before** the $5,377.70 wire transfer.
* **Step-by-Step Comparison:**
  1. **Steps 1–5 (Events #9, #10, #12, #13, #37 — `auth-detector`):** Attacker runs 4 credential-stuffing failures then a successful login from foreign `ASN-4134` (`RU` vs. home `US`) using `headless_chrome_linux` on untrusted device `dev_atk_52bde63f14`. Both modes issue `STEP_UP` (`0.56–0.62`); Meko persists the distilled signals to `dp_fraud_live_signals`.
  2. **Step 6 (Event #40 — `device-detector`):** Emulator flag + timezone mismatch scores `0.53` solo.
     * *Baseline:* Issues `STEP_UP` (`0.53`), letting the attacker proceed to MFA reset (Event #44), $1.43 probe (Event #46), and $5,377.70 wire (Event #48).
     * *Meko Collective:* `risk-orchestrator` calls `context_search` (`recalled_live=6`), corroborates with `auth-detector`, escalates to **`BLOCK` (`0.75`)**, and saves SAR artifact `98dfdf1ed47a9c23`.

### Walkthrough 2: Repeat Attacker Caught on Step 1 (`ATO-B-01` · `ACCT-1007`)
* **Meko Trace ID:** `conv_96b173484e`
* **Outcome:** Blocked at **Step 1 (Event #1180)** — **8 steps before** the $7,101.59 wire transfer.
* **Step-by-Step Comparison:**
  1. **Day-7 Promotion:** 14 confirmed Week-1 attack patterns are promoted via `memory_promote` into `dp_fraud_confirmed_patterns`.
  2. **Step 1 (Event #1180 — `auth-detector`):** On Day 8, the attacker probes a brand-new Singapore account (`ACCT-1007`) from `ASN-4134` (`RU`) with `headless_chrome_linux` on `dev_atk_7c880eba40`.
     * *Baseline:* Cold start (`0.56` → `STEP_UP`); attacker progresses through 7 steps until the $7,101.59 wire to `MULE-RPT-001` at Step 9 (Event #1206).
     * *Meko Collective:* `risk-orchestrator` queries `dp_fraud_confirmed_patterns` (`recalled_patterns=3`), recognizes the promoted Week-1 TTP immediately, escalates to **`BLOCK` (`0.80`)**, and saves SAR artifact `d5389769cb705e53` on the very first probe.

### Walkthrough 3: Legitimate Overseas Traveler False Positive Avoided (`FP-TRAVEL-01` · `ACCT-1026`)
* **Meko Trace ID:** `conv_b9823d114a`
* **Outcome:** **`ALLOW` (`0.39`)** on Event #335 ($1,850.00 Tokyo hotel charge) vs. false **`BLOCK` (`0.78`)** in baseline.
* **Step-by-Step Comparison:**
  1. **Step 1 (Event #182 — `support-detector`):** `ACCT-1026` submits a verified travel notice for Tokyo, Japan with a new personal phone (`dev_legit_6e97ad8f1b`). Meko stores this notice in `dp_fraud_live_signals`.
  2. **Step 3 (Event #318 — `auth-detector`):** Customer logs in from `JP` (`ASN-4713`); Meko applies `travel_exemption=True` (`0.05` → `ALLOW`).
  3. **Step 4 (Event #335 — `tx-detector`):** Customer pays **$1,850.00** at Park Hyatt Tokyo (vs. $187.55 average spend).
     * *Baseline:* `tx-detector` has no access to the support ticket and triggers a false **`BLOCK` (`0.78`)**.
     * *Meko Collective:* `risk-orchestrator` recalls the travel notice (`recalled_live=8`, `travel_exemption=True`), lowers risk to **`0.39` (`ALLOW`)**, and logs the full audit explanation.
