# MEKOSUN — HackerEarth ContextCon Solution Submission & 4:30 Demo Script

Use this copy directly when submitting **Challenge 03 (*Agentic Fraud Detection: Remember the Attacker*)** on HackerEarth. Every number below is verified against `data/eval_report.json` and `data/eval_report_live_sample.json`.

---

## 1. Project Tagline
**MEKOSUN:** Collective-memory multi-agent fraud defense uniting **Meko Cloud** (all 6 primitives + Self-Learning + Trace & Resume) and **YugabyteDB** (YSQL + `pgvector`) to halt multi-channel ATOs 8 steps early, defeat zero-keyword memory poisoning, stop coerced APP scams across banks with zero PII, and slash false travel declines to `0%`.

---

## 2. Solution Write-Up (Structured for the 5 Judging Criteria)

### The Problem
Enterprise fraud teams run siloed detectors (login, device, contact-center support, payments, AI agent commerce) that suffer from three fatal blind spots:
1. **Amnesia Across Channels & Accounts:** Slow-burn ATOs stay under single-channel thresholds until payout, and repeat attackers compromise fresh accounts tomorrow because confirmed TTPs are never shared.
2. **Collateral Damage & Prompt Bloat:** Uncorroborated alerts falsely block legitimate overseas travelers, while stuffing raw 20-event account histories into LLM prompts wastes hundreds of thousands of tokens.
3. **2026 Frontier Attacks:** Paraphrased support-ticket memory poisoning, Authorized Push Payment (APP) scams where coached victims pass WebAuthn on their own phones, and hijacked AI shopping agents (`agent_commerce`) bypass legacy rules.

### How We Use Meko Cloud + YugabyteDB (30% Criterion)
We split state across a **Two-Speed Hot/Warm Plane** so operational transaction scoring stays sub-millisecond in-process while **Meko Cloud** handles cross-agent collective cognition:
* **`fraud-live-signals` + `fraud-confirmed-patterns` (Governed Datapacks):** Active specialist signals (`auth-detector`, `device-detector`, `support-detector`, `tx-detector`, `kya-mandate-verifier`) write TMA-NM-signed memories via `memory_add`; confirmed Week-1 incidents promote via `memory_promote` only after delayed adjudication + zero-FP shadow regression + YugabyteDB AMP branch checks (`11` promoted patterns).
* **Grounded Knowledge Base RAG (`context_search` -> `cited_kb_policies`):** Our Fraud Ops V2 playbooks live inside Meko Knowledge Base (`meko_cloud_kb`). Every escalated decision cites the governing playbook clause (`207` full citations; `30` live sample citations including `11` live `meko_cloud_kb` hits) inside the verdict, SAR JSON, and React Forensic Copilot.
* **Trace & Resume + Immutable SAR Artifacts:** `RiskOrchestrator` opens per-account conversations (`conversation_add_message`), uploads full 64-char SHA-256 FinCEN SAR bundles (`artifact_put`/`artifact_get`), and supports live **Human-in-the-Loop Trace & Resume** via `POST /api/adjudicate` appending `human-analyst` disposition turns directly into Meko Cloud.
* **Meko Native Token Compression & Self-Learning:** `track_token_usage` + `context_search` returned **`213,200` max server-reported tokens saved** live (`209,800` latest across `214,000` corpus tokens), and running `boost_selflearning_quality()` lifted `fraud-live-signals` search quality from `5%` to **`55%` (`1d`)** / **`31%` (`14d`)**.
* **YugabyteDB (YSQL + `pgvector` HNSW + Outbound MCP):** Keeps high-volume relational baselines (`accounts`), 48h temporal fraud-ring motifs across `2,600` `raw_events`, AP2 spend mandates (`agent_mandates`), 384-d `attack_embeddings`, and `fraud_decisions` out of LLM prompts (`schema.sql`, `scripts/init_yugabytedb_aeon.py`), plus an **Outbound MEKOSUN MCP Server (`mcp_server.py`)** exposing 5 YugabyteDB & fraud tools to external clients (Claude Desktop, Cursor, WorkbenchLM).

### Measurable Impact (25% Criterion)
On our `2,600`-event / `120`-account / `40`-campaign benchmark (`run_eval.py --compare`), separating **autonomous agent containment** (`BLOCK` / `INTERVENE_COERCION`) from downstream WebAuthn `STEP_UP` reveals:
* **Autonomous Pre-Takeover Catch Rate:** **`38/38 (100.0%)`** vs. **`6/38 (15.8%)`** siloed baseline (**`+84.2 pp`** lift; `100%` vs `89.5%` even when crediting `STEP_UP`).
* **Lead Time Saved:** **`3.21` steps before payout** overall vs. `0.50` baseline, and **Step-1 Week-2 containment (`8.0` steps early)** on repeat attackers (`ATO-B-01`).
* **False Positives Eliminated:** **`0/8 (0.0%)`** on travel & valid-KYA traps (**\$10,290.00 GMV saved**) vs. `5/8 (62.5%)` in baseline, with **`0` (`0.0%`) false `BLOCK`s** across `2,330` noisy-benign transactions.
* **Fraud Loss Prevented & Token Savings:** **\$172,320.45** saved (`$0.00` missed) vs. \$28,446.99 baseline (\$143,873.46 missed); **-60.2% measured client prompt tokens** (`140,445` vs. `352,542`) plus **`213,200` max Meko Cloud compressed tokens saved** live.

### Technical Execution & Innovation (35% Combined Criteria)
* **TMA-NM Structural Privilege Separation:** Prevents paraphrased, zero-keyword executive concierge poisoning (`4/4` neutralized) via write-time HMAC taint provenance (`SYSTEM_VERIFIED` AAL2 required for travel exemptions).
* **APP Speed-Bump & Zero-PII Bank Consortium:** Halts coerced victims holding real passkeys (`APP-G-03`) and shares salted HMAC-SHA256 mule tokens (`APP-G-04`) so Bank B blocks mule payouts without exchanging customer PII.
* **KYA + Deepfake Vishing:** Enforces cryptographic AP2 checkout mandates & DOM taint tracking (`KYA-H-01`), plus Out-of-Band `AAL3` gates for synthetic voice calls.
* **Bounded Tier-3 Escalation & Verified Suite:** Only `5.85%` of traffic invokes Tier-3 synthesis (supports live OpenAI/Gemini via `--live-llm` or deterministic fallback when unconfigured), while the React 19 + TypeScript console adds **Live SSE Multi-Agent Pipeline Streaming**, **What-If Counterfactuals**, **Conformal Certainty Rings**, and an **Interactive Policy Threshold Simulator**. Verified by **`21 passed` `pytest`**, **`Vitest`**, and live Meko Cloud smoke tests (`scripts/verify_meko_live.py`).

### Best Use of Shared Memory Award Callout (\$1,000 Track)
Every cross-boundary save traces directly through shared memory:
1. `auth-detector`, `device-detector`, and `support-detector` distill partial channel signals into `fraud-live-signals` (never dumping `2,600` raw events).
2. `risk-orchestrator` queries those shared signals to stop `ATO-A-01` at Step 6, then **Human-in-the-Loop Trace & Resume** seals the incident -> `memory_promote` advances verified TTPs (after `0`-FP shadow gating) into `fraud-confirmed-patterns` -> **Week-2 repeat attacker `ATO-B-01` is stopped cold on Step 1** on brand-new account `ACCT-1007`.
3. Simultaneously, an external MCP client calling `score_fraud_event` via `mcp_server.py` (e.g., logging `ACCT-1026` support travel verification) shares live context immediately with the payment detector, preventing false blocks.

---

## 3. 4:30 Demo Video Recording Shot List

| Timestamp | Visual On Screen | Key Talking Points |
| :--- | :--- | :--- |
| **`0:00–0:35` · Hook** | `Incident Replay` on `ATO-A-01` & `FP-TRAVEL-01` | Siloed agents miss slow-burn ATOs autonomously (`15.8%`), false-block \$1,850 Tokyo travel (`62.5%` FP), and waste `352k` prompt tokens. |
| **`0:35–1:25` · Architecture** | Architecture diagram in [README.md](../README.md) | 2,600 raw events, 48h `pgvector` motifs & AP2 mandates stay in YugabyteDB; distilled risk signals, KB playbooks, conversations, and 64-char SAR artifacts live in Meko Cloud's Two-Speed Plane (`<1ms` in-proc hot scoring). |
| **`1:25–2:30` · Live SSE & Copilot** | Click **Stream Agents** on `ATO-A-01`, switch to `ATO-B-01` & `FP-TRAVEL-01` | Watch the 6-stage **Live Multi-Agent Pipeline** light up; inspect **Grounded Policy Citations (Meko KB)**, What-If Counterfactual flip, FinCEN 5W1H SAR, click **Seal & Approve Verdict** (**Trace & Resume**), then show `ATO-B-01` caught at **Step 1**. |
| **`2:30–3:25` · 2026 Frontier Lab** | Open **Firewall Sandbox** & `APP-G-04` / `KYA-H-01` | Run paraphrased **Zero-Keyword Concierge Poisoning** (`INJECTION_SUSPECT`), show **Bank A→B Consortium HMAC (`0.99` `BLOCK`, zero PII)** on `APP-G-04`, and **AP2 KYA Mandate Check** on `KYA-H-01`. |
| **`3:25–4:15` · Policy Sim & Cloud Proof** | Open **Ring & Benchmarks**, **Self-Learning**, & Meko Cloud Portal | Drag Policy Threshold sliders on the Pareto Curve; inspect Self-Learning telemetry (`5% -> 55%` `1d` / `31%` `14d`) and live Meko Cloud datapacks showing `213,200` tokens saved and 64-char SAR artifacts. |
| **`4:15–4:30` · Scorecard Close** | Full Dual A/B Table + `mcp_server.py --print-config` | Recap `100%` autonomous catch (`+84.2 pp`), `0%` FP traps (`\$10,290` GMV saved), `-60.2%` prompt tokens, and 3-command reproduction. |
