# Financial Fraud Operations Playbook (Meko Knowledge Base Seed)

> **Target Datapack:** `fraud-live-signals` (upload via `knowledgebase_upload_document`)
> **Audience:** `auth-detector`, `device-detector`, `support-detector`, `tx-detector`, and `risk-orchestrator`
> **Purpose:** Authoritative policy reference for PSD2 SCA step-up rules, Account Takeover (ATO) kill-chain thresholds, cross-account fraud-ring escalation, verified travel exemptions, and regulatory SAR artifact generation.

---

## 1. Decision Thresholds & Zero-Trust Single-Channel Calibration

All agents evaluate events on a normalized `[0.00, 0.99]` risk scale governed by three action bands:

| Action Band | Combined Risk Score | Required Action |
| :--- | :--- | :--- |
| **`ALLOW`** | `< 0.45` | Approve silently; do **not** write routine benign events to Meko memory. |
| **`STEP_UP`** | `0.45 – 0.71` | Require Strong Customer Authentication (SCA) challenge and persist distilled risk signal via `memory_add`. |
| **`BLOCK`** | `>= 0.72` | Freeze transaction/session immediately, log trace via `conversation_add_message`, and generate a SAR evidence artifact via `artifact_put`. |

### Zero-Trust Single-Channel Guardrail
* **Rule:** Non-payout single-channel anomalies are capped at **`0.62`** (`SINGLE_CHANNEL_CAP`). No single channel detector may unilaterally `BLOCK` an account on ambiguous login, device, or support signals alone.
* **Corroboration Requirement:** Escalating from `STEP_UP` to `BLOCK` before a payout requires at least one of:
  1. **Cross-agent corroboration** in `fraud-live-signals` (`+0.22` per additional distinct channel agent flagging the same `account_id`).
  2. **Promoted attacker TTP match** in `fraud-confirmed-patterns` (`+0.24`).
  3. **Confirmed cross-account fraud-ring overlap** in YugabyteDB + Meko (`+0.28`).

---

## 2. PSD2 Strong Customer Authentication (SCA) & Step-Up Rules

Under PSD2 SCA principles, multi-factor authentication (at least two independent factors: knowledge, possession, or inherence) is mandatory whenever an event exhibits elevated risk or touches sensitive account settings:

* **Mandatory SCA Triggers (`STEP_UP` minimum):**
  * Three or more failed login attempts within 15 minutes (`credential_stuffing`).
  * Login from a foreign ASN or country outside the account's YugabyteDB `home_country` / `home_asn` baseline.
  * Enrollment of a previously unseen device fingerprint (`device_hash` absent from `accounts.trusted_devices`).
  * Addition of a new external transfer beneficiary (`is_new_beneficiary = true`) or modification of MFA/recovery email settings.
  * High-value transactions exceeding `4x` the account's `avg_tx_amount` or `$1,000`.
* **SMS Fallback Restriction:** When `mfa_method = sms_fallback` occurs alongside a foreign ASN and untrusted device, treat possession factor strength as degraded and write a risk signal to `fraud-live-signals` immediately.
* **Dynamic Linking:** High-value wire transfers (`>= $1,000`) to a new beneficiary must bind the SCA challenge to both the exact transfer amount and `beneficiary_id`.

---

## 3. Account Takeover (ATO) Kill-Chain Policy

Agents must recognize and halt multi-step ATO chains **before** the final payout stage:

1. **Stage 1 — Reconnaissance / Credential Stuffing (`auth-detector`):** Rapid failed logins (`>= 3`) from hosting/VPN ASNs (e.g., `ASN-4134`, `ASN-9009`, `ASN-14061`) or automated user agents (`headless_chrome_linux`). Action: `STEP_UP`, log signal to `fraud-live-signals`.
2. **Stage 2 — Device & Session Takeover (`device-detector`):** New device enrollment with `headless_flag = true`, `timezone_mismatch = true`, or `cooling_period_bypassed = true`. If `auth-detector` already logged a risk signal for this account in `fraud-live-signals`, escalate immediately to **`BLOCK`**.
3. **Stage 3 — Social-Engineering MFA Reset (`support-detector`):** Urgent customer ticket requesting MFA disablement and recovery email change from a non-home ASN. Always run `context_search` before fulfilling; if prior auth or device risk exists, **`BLOCK`** and deny the reset.
4. **Stage 4 — Card Probe & Payout (`tx-detector`):** Small verification probe (`$1.00 – $5.00`, `card_probe`) followed by a large wire transfer (`>= $3,500`) to a newly added external beneficiary. Immediate **`BLOCK`** + SAR artifact generation.

---

## 4. Cross-Account Fraud-Ring Escalation Policy

Fraud rings often use clean-looking individual logins to evade per-account rules. Agents must combine YugabyteDB relational entity joins with Meko collective memory:

* **Detection Query (YugabyteDB):** Query `raw_events` via `idx_raw_events_device` and `idx_raw_events_benef` to identify distinct `account_id` values sharing the same `device_hash` or `beneficiary_id`.
* **Ring Alert Propagation (Meko):** As soon as a second account shares a burner device (`dev_ring_*`) or mule beneficiary (`MULE-RING-*`) with a prior account, tag the Meko memory with `is_ring_alert = true` and include the shared `device_hash` and `beneficiary_id`.
* **Immediate Downstream Block:** Any subsequent account linking to an active ring device or mule beneficiary receives a `+0.28` corroboration boost in `risk-orchestrator`, forcing a **`BLOCK`** before its payout transaction executes.

---

## 5. Verified Travel & Benign-Intent Exemption Policy

Reducing false positives on legitimate customers is a first-class operational objective:

* **Capture (`support-detector`):** When a verified customer (`verified_customer = true`) submits a `travel_notice` ticket specifying destination country/city and optional new personal device activation, persist the notice to `fraud-live-signals` with `is_travel_notice = true`.
* **Recall & Exemption (`risk-orchestrator`):** Before blocking a foreign login or overseas card-present lodging/travel charge (`>= $1,000`), check `context_search` results for a matching `account_id` + `geo_country` travel notice.
* **Risk Adjustment:** When a verified travel notice matches the transaction's `geo_country` and no confirmed attacker TTP or fraud-ring link is present, set `travel_exemption = true` and apply a **`-0.60` risk reduction**, converting a false `BLOCK` into `ALLOW` while preserving the full audit trace.

---

## 6. Governance: Pattern Promotion & SAR Audit Artifacts

* **One-Way Pattern Promotion (`memory_promote`):** Only a datapack Maintainer/Analyst may promote confirmed incident memories from `fraud-live-signals` into `fraud-confirmed-patterns`. Promoted entries must summarize the reusable TTP (ASN, user-agent/emulator indicators, kill-chain sequence) without leaking raw PII.
* **Mandatory SAR Artifact (`artifact_put`):** Every `BLOCK` decision must persist a JSON evidence bundle (`sar_<account_id>_ev<event_id>.json`) recording `account_id`, `trigger_event_id`, `risk_score`, `recalled_live_signals`, `matched_confirmed_patterns`, and `reasoning`, and write the returned `artifact_hash` and `meko_conversation_id` to YugabyteDB (`fraud_decisions`) for 2-minute regulatory auditability.
