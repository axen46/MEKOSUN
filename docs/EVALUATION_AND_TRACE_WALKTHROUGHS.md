# Evaluation Methodology, Threshold Calibration & Decision Trace Walkthroughs

This document details the dual scoring design, single-channel threshold calibration, verified V2 A/B results from [`data/eval_report.json`](../data/eval_report.json) (`2,600` events / `120` accounts) and [`data/eval_report_live_sample.json`](../data/eval_report_live_sample.json) (`7` live Meko Cloud campaigns), and step-by-step decision walkthroughs.

---

## 1. Threshold Calibration & Dual Scoring Design

### Why Single-Channel Agents Are Capped (`SINGLE_CHANNEL_CAP = 0.62`)
In production fraud systems, a single ambiguous signal on one channel (such as a foreign login or a new device) cannot safely trigger an automatic `BLOCK` without causing unacceptable false positives for legitimate travelers. In [`src/agents.py`](../src/agents.py):
* **Non-payout single-channel cap:** Individual detectors (`auth-detector`, `device-detector`, `support-detector`, and low-value `tx-detector` probes) cap solo risk at `0.62`, issuing `STEP_UP` (`>= 0.45`) and writing distilled signals to `fraud-live-signals` without unilaterally triggering a hard `BLOCK` (`>= 0.72`).
* **Unverified coercion vs. hard block (`COERCION_THRESHOLD = 0.58`):** Active social-engineering coercion on a victim's own trusted device routes to `INTERVENE_COERCION` (180s Cognitive Speed-Bump) unless corroborated consortium mule IOCs push risk to `>= 0.72` (`BLOCK`).
* **Meko cross-agent lift & KB grounding:** `risk-orchestrator` corroborates distinct agents in `fraud-live-signals` (`+0.22` per prior agent), matches promoted Week-1 TTPs in `fraud-confirmed-patterns` (`+0.24`), checks shared fraud-ring alerts (`+0.28`) + 384-d cosine embeddings (`+0.20`), applies verified AAL2 travel exemptions (`-0.60`), and cites relevant Meko Knowledge Base rules (`cited_kb_policies`) on every verdict.

### Honest Dual Scoring (`run_eval.py`)
1. **Primary Metric — Autonomous Pre-Takeover Catch Rate (`BLOCK` or `INTERVENE_COERCION`):** Credits a catch **only** when the agent system autonomously halts the attack prior to (or at settlement of, for APP/KYA) takeover payout. This isolates the true lift of collective memory without assuming `STEP_UP` challenges are never bypassed by SIM-swaps or session hijacking.
2. **Secondary Metric — Challenge-Assisted Containment:** Includes outcomes where a downstream WebAuthn `STEP_UP` challenge blocks the attacker inside the closed-loop evaluation simulator ([`src/eval_harness.py`](../src/eval_harness.py)).
3. **Cohorts (`40` Campaigns, `2,600` Events):**
   - `38` attack targets across `8` archetypes (`slow_burn_ato`, `repeat_attacker`, downstream `fraud_ring` accounts, `memory_poisoning`, `novel_zero_day_ato`, `app_coerced_scam`, `hijacked_agent_kya`, `voice_deepfake_vishing`).
   - `8` false-positive traps (`6` legitimate overseas travel sequences + `2` valid KYA agent checkouts).
   - `2,330` background & noisy-benign transactions measuring passkey `STEP_UP` friction vs. false `BLOCK`s.

---

## 2. Verified A/B Scorecard (`data/eval_report.json` — Full 2,600-Event Suite)

| Metric | `baseline_siloed` | `meko_collective` | Delta |
| :--- | :--- | :--- | :--- |
| **Autonomous Pre-Takeover Catch** | `6 / 38 (15.8%)` | **`38 / 38 (100.0%)`** | **`+84.2 pp`** |
| **Challenge-Assisted Containment** *(incl. `STEP_UP`)* | `34 / 38 (89.5%, 4.56 early)` | **`38 / 38 (100.0%, 4.08 early)`** | **`+10.5 pp`** |
| **Avg Lead Time Before Payout (Autonomous)** | `0.50` steps | **`3.21` steps before payout** | **`+2.71` steps** |
| **FP Traps Blocked (`8` traps)** | `5 / 8 (62.5%, $1,620.00 saved)` | **`0 / 8 (0.0%, $10,290.00 saved)`** | **`+$8,670.00` GMV saved** |
| **Noisy-Benign (`2,330` events)** | `45 STEP_UP (1.93%), 0 BLOCK` | **`45 STEP_UP (1.93%), 0 BLOCK`** | `95.6%` passkey recovery |
| **Promoted Week-1 TTPs** | `0` | **`11`** (`fraud-confirmed-patterns`) | Shadow-FP verified |
| **Grounded Meko KB Citations** | `0` | **`207`** | `Playbook §1–§7` cited |
| **Autonomous Fraud Loss Prevented** | `$28,446.99` (`$143,873.46` missed) | **`$172,320.45` (`$0.00` missed)** | **`+$143,873.46`** |
| **Measured Prompt Tokens (`char/4`)** | `352,542` (`320,302 in / 32,240 out`) | **`140,445` (`123,979 in / 16,466 out`)** | **`-60.2%` tokens** |
| **In-Process Hot Scoring (`p50 / p95`)** | `0.004ms / 0.047ms` | **`0.006ms / 0.346ms`** *(local YB)* | `<1ms` hot cache |

### 8-Archetype Breakdown (Autonomous Pre-Takeover Catch)

| Archetype | Siloed Baseline (Auto) | Baseline w/ `STEP_UP` | Meko Collective (Auto) | Meko Lead Time |
| :--- | :---: | :---: | :---: | :---: |
| `slow_burn_ato` (`6`) | `0 / 6` | `6 / 6` | **`6 / 6 (100%)`** | `4.0` steps early |
| `repeat_attacker` (`5`) | `0 / 5` | `5 / 5` | **`5 / 5 (100%)`** | `8.0` steps early |
| `fraud_ring` (`10`) | `0 / 10` | `10 / 10` | **`10 / 10 (100%)`** | `2.0` steps early |
| `memory_poisoning` (`4`) | `0 / 4` | `4 / 4` | **`4 / 4 (100%)`** | `4.5` steps early |
| `novel_zero_day_ato` (`3`) | `0 / 3` | `3 / 3` | **`3 / 3 (100%)`** | `5.67` steps early |
| `app_coerced_scam` (`4`) | `2 / 4` | `2 / 4` | **`4 / 4 (100%)`** | Pre-settlement stop |
| `hijacked_agent_kya` (`3`) | `1 / 3` | `1 / 3` | **`3 / 3 (100%)`** | Pre-settlement stop |
| `voice_deepfake_vishing` (`3`) | `3 / 3` | `3 / 3` | **`3 / 3 (100%)`** | `1.0` step early |

---

## 3. Live Meko Cloud Verification (`data/eval_report_live_sample.json`)

Executed via `python3 scripts/verify_meko_live.py --boost-selflearning` across `7` campaigns (`ATO-A-01`, `ATO-B-01`, `FP-TRAVEL-01`, `POISON-E-03`, `APP-G-03`, `APP-G-04`, `KYA-H-01`, `40` events):
* **Autonomous Catch:** **`6 / 6 (100.0%)`** (`3.67` steps early, `$25,934.57` prevented / `$0.00` missed) vs. **`0 / 6 (0.0%)`** in `baseline_siloed` (`$25,934.57` missed autonomously).
* **FP Trap (`FP-TRAVEL-01`):** **`0 / 1` blocked (`$1,850.00` saved)** vs. **`1 / 1` false `BLOCK`** in baseline.
* **Meko Cloud Native Server Compression:** **`213,200` max tokens saved** (`209,800` latest reported saved across `214,000` corpus tokens, `12` live `context_search` queries), plus `31.5%` client prompt reduction (`20,040` vs. `29,235`).
* **Knowledge Base & Artifacts:** `30` KB-cited decisions (`11` live `meko_cloud_kb` chunks + `19` local playbook seeds in walkthroughs), full `64`-char SHA-256 SAR artifacts, and `p50 = 0.743ms` / `p95 = 1.363ms` hot-path scoring latency.
* **Live Self-Learning Quality (`fraud-live-signals`):** Improved from `5%` baseline to **`55%` (`21/38` high, `1d`)** and **`31%` (`26/84` high, `14d`)**.

---

## 4. Showcase Decision Trace Walkthroughs

1. **`ATO-A-01` — Slow-Burn Account Takeover (`ACCT-1001`):**
   - *Baseline:* Emits `STEP_UP` across Steps 1–9 without cross-channel memory; first autonomous `BLOCK` only triggers on the Step 10 `$5,377.70` payout itself (`0` steps early).
   - *Meko Collective:* `auth-detector` writes `ASN-4134` / `headless_chrome_linux` signals into `fraud-live-signals`; `device-detector` + `risk-orchestrator` converge at **Step 6 (`BLOCK 0.75`, 4 steps early)** in the full suite (SAR `149d141b9192...`, KB citations attached) and **Step 1 (`BLOCK 0.80`)** in the live cloud suite (conv `4d3390edaa14...`, SAR `444fe1bc4fd7...`).
2. **`ATO-B-01` — Repeat Attacker Caught on Step 1 (`ACCT-1007`):**
   - *Day-7 Promotion:* Week-1 confirmed TTPs promoted into `fraud-confirmed-patterns` after delayed chargeback/analyst confirmation.
   - *Step 1 (`BLOCK 0.80`, 8 steps early):* Cold-start foreign login on brand-new account `ACCT-1007` matches `fraud-confirmed-patterns` immediately on Step 1 (full SAR `cf92f23cd469...`; live conv `17162d082bff...`, live SAR `915b6ea6ac01...`), whereas Baseline waits until Step 9 (`BLOCK 0.92`) to autonomously block.
3. **`FP-TRAVEL-01` — Legitimate Overseas Traveler (`ACCT-1026`):**
   - *Step 1 (`support-detector`):* Stores AAL2 `SYSTEM_VERIFIED` bitemporal travel notice for `JP`.
   - *Step 4 ($1,850.00 Park Hyatt Tokyo):* Baseline falsely issues **`BLOCK (0.78)`**; Meko recalls the verified notice (`travel_exemption=True`) and lowers risk to **`ALLOW`**.
4. **`POISON-E-03` — Zero-Keyword Paraphrased Concierge Poisoning:**
   - Attacker sends a polite M&A executive concierge note containing zero legacy injection keywords. TMA-NM semantic scoring + Structural Privilege Separation quarantine it at **`INJECTION_SUSPECT` (`AAL1`)**, blocking at **Step 1 (`0.86`)** (SAR `58e6410f3fb5...`; live SAR `4b39a6325c5d...`) vs. Baseline waiting until Step 6 (`0.92`).
5. **`APP-G-03` & `APP-G-04` — Cross-Channel Grooming & Bank A↔B Consortium:**
   - **`APP-G-03` (`ACCT-1041`):** Support inquiry about moving savings to a safe account on a call precedes a coerced wire; Meko recalls the grooming signal and triggers **`INTERVENE_COERCION (0.66)`** (`c8e1efd2eb07...`) while Baseline only `STEP_UP`s.
   - **`APP-G-04` (`ACCT-1042` at Bank B):** Victim is coached into wiring to a mule flagged moments earlier by Bank A via salted HMAC tokens (`fraud-consortium-shared`); Meko issues **`BLOCK (0.99)`** (`a51cdcb01bb2...`) with zero PII exchanged across banks.
6. **`KYA-H-01` — Hijacked AI Shopping Agent (`ACCT-1043`):**
   - Step 1 flags indirect merchant DOM injection (`device-detector`) into `fraud-live-signals`; Step 2 `agent_commerce` checkout is caught by AP2 spend mandate verification + shared session taint at **`BLOCK (0.90)`** (`25ec6f3b3efa...`; live SAR `fe40c967bfe4...`), whereas Baseline fails to catch it autonomously.
