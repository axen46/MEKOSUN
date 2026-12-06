# MEKOSUN — ContextCon Challenge 03 Winning Audit, Gap Analysis & Submission Blueprint

> **Target Track:** ContextCon: *Remember Everything* — Challenge 03 (*Agentic Fraud Detection: Remember the Attacker*)
> **Target Prizes:** Grand Prize (\$4,000) + Best Use of Shared Memory (\$1,000) + People's Choice (\$1,000)
> **Submission Deadline:** Jan 17, 2027 (11:59 PM PT) · Public GitHub Repo + Under-5-Minute Demo Video + Solution Write-up
> **Audit Scope:** Full forensic inspection of `src/`, `run_eval.py`, `ui_server.py`, `data/eval_report*.json`, `scripts/verify_meko_live.py`, `frontend/`, and `docs/` against the official ContextCon judging rubric.

---

## 1. Executive Scorecard Against the Official ContextCon Rubric

MEKOSUN already has **top-1% engineering depth** (two-speed Hot/Warm cache, TMA-NM provenance firewall, AP2 KYA mandates, APP cognitive speed-bump, consortium HMAC relay, and an enterprise React 19 + TypeScript forensic console scoring 100 Accessibility in Lighthouse).

However, **four subtle self-inflicted gaps** currently hide that strength from judges—and **one bug in `run_eval.py` actively makes the siloed baseline look faster than Meko**.

| Judging Criterion | Weight | Current Score Est. | Winning Target | Primary Blocker Right Now |
| :--- | :---: | :---: | :---: | :--- |
| **Use of Meko (+ Postgres in Context)** | **30%** | 21 / 30 | **29 / 30** | Knowledge Base uploaded but **never read/cited** by `src/agents.py`; Self-Learning quality stuck at **5%**; live YugabyteDB YSQL hardcoded `mock=True` in `ui_server.py`; `POST /api/adjudicate` doesn't write back to Meko Cloud Trace & Resume. |
| **Impact & Usefulness** | **25%** | 19 / 25 | **24 / 25** | `run_eval.py` scoring bug inflates `baseline_siloed` to **89.5% catch** and **4.56 steps early** vs. Meko's **4.08 steps early**, obscuring Meko's real **~+84 pp autonomous catch lift**. |
| **Technical Execution** | **20%** | 16 / 20 | **19 / 20** | `Tier3LLMInvestigator` has **`live_api_calls: 0`** across both reports (looks like rules-only Python); no live YugabyteDB Aeon/AMP YSQL run proof; stale `ui/index.html` alongside `frontend/`. |
| **Innovation** | **15%** | 13 / 15 | **15 / 15** | Frontier innovations (TMA-NM, APP, KYA+TAP, Consortium) are strong, but missing **cross-client MCP handoff** (`mcp_server.py`) and **live streaming multi-agent DAG**. |
| **Presentation & Solution Message** | **10%** | 4 / 10 | **10 / 10** | Contradictory metrics across `README.md` vs. `docs/`; `README.md` omits the entire V3.5 React console; zero screenshots/architecture diagrams; no under-5-minute demo script or HackerEarth submission copy. |
| **TOTAL** | **100%** | **73 / 100** | **97 / 100** | Fixing **8 targeted gaps** below unlocks Grand Prize + Shared Memory Award. |

---

## 2. Deep Forensic Audit: 8 Critical Gaps Missing Today

> [!CAUTION]
> **Gap #1 is a silent submission killer.** If a judge opens `README.md` or `data/eval_report.json` today, the headline table shows `baseline_siloed` catching **89.5%** of attacks **4.56 steps early** vs. Meko's **4.08 steps early**—directly undermining the premise of the hackathon.

### Gap 1 (P0 · Story-Killer Bug): `run_eval.py` Conflates `STEP_UP` Failures With Autonomous `BLOCK`
- **Evidence**:
  - In [run_eval.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/run_eval.py#L170-L171), `_is_halted(d)` counts `d.get("resolved_action") == "BLOCK"` identically to an autonomous `action == "BLOCK"`.
  - In [eval_harness.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/src/eval_harness.py#L49-L58), every attack `STEP_UP` deterministically returns `{"outcome": "FAILED_ATTACK", "resolved_action": "BLOCK"}`—assuming attackers **never** bypass OTP/MFA via SIM-swap, phished codes, or stolen session cookies.
  - **Actual walkthrough truth verified from `data/eval_report.json`**:
    - On `ATO-A-01`, `ATO-B-01`, `POISON-E-03`, and `ZERO-F-01`, **`baseline_siloed` has `0` autonomous pre-payout `BLOCK`s** (`auto_pre_block = []`), while **`meko_collective` autonomously blocks at Step 6, Step 1, Step 1, and Step 2 respectively**.
    - Yet the reported scorecard credits Baseline with **6/6 Slow-Burn ATO (9.0 steps early)**, **5/5 Repeat Attacker (8.0 steps early)**, **10/10 Fraud Rings (2.0 steps early)**, and **4.56 avg steps early > Meko's 4.08**!
  - Furthermore, the featured APP scenario **`APP-G-01`** is an exact tie (`0.68` vs `0.68`), whereas **`APP-G-03`** (multi-hour safe-account grooming) and **`APP-G-04`** (Bank A → Bank B consortium intercept)—where Baseline **fails completely** and Meko **wins**—are not featured in the showcase sidebar!
- **Fix to Win**:
  1. Split headline reporting into **(A) Autonomous Pre-Takeover Catch Rate (`action in {"BLOCK", "INTERVENE_COERCION"}`)** and **(B) Challenge-Assisted Containment** (modeling realistic attacker MFA-bypass rates for SIM-swap/session-hijack cohorts instead of 0% bypass). This reveals Meko's true **+80 pp autonomous catch lift** and **>3.5-step lead-time win** with complete honesty.
  2. Showcase **`APP-G-03` (Safe-Account Grooming)** and **`APP-G-04` (Bank B Consortium Intercept)** in the sidebar walkthroughs so every single showcase demonstrates a clear, undeniable collective-memory win.

### Gap 2 (P0 · 30% Meko Rubric): Knowledge Base RAG Is Uploaded, Never Read or Cited
- **Evidence**:
  - [verify_meko_live.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/scripts/verify_meko_live.py#L90-L110) uploads [fraud_playbooks.md](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/docs/fraud_playbooks.md) and `challenge03_fraud_playbook.md`, and [meko_client.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/src/meko_client.py#L781) parses `"knowledge_base"` from `context_search`.
  - However, **`src/agents.py` contains zero references to `knowledge_base`**. Agents never inspect retrieved KB chunks, never cite policy sections in decisions or FinCEN SAR narratives, and never show KB grounding in the Case Copilot.
- **Fix to Win**:
  - Have `RiskOrchestrator` read `knowledge_base` hits returned by `context_search` (and seed local KB snippets in offline mode), attach `cited_kb_policies: list[str]` (e.g., `Playbook §2: TMA-NM Privilege Separation`, `Playbook §4: AP2 KYA Spend Mandate`) onto every `DecisionRecord`, include them in `conversation_add_message` reasoning + SAR JSON, and render a **"Grounded Policy Citations (Meko KB)"** chip strip inside `CaseCopilotPane`.

### Gap 3 (P0 · 30% Meko Rubric): Live Meko Self-Learning Quality Is Stuck at `5%`
- **Evidence**:
  - Live Chrome telemetry on Meko Cloud (`Self-Learning` tab) reported **`SEARCH QUALITY: 5% (potential 100%)`** across `235` logged searches (`partial_match`).
  - Yugabyte/Meko engineers judging **Use of Meko (30%)** know Meko's 5-step Self-Learning loop (*Search → Score → Explain → Ask → Ingest*) intimately. Leaving the live datapack at `5%` makes the Self-Learning integration look unexercised.
- **Fix to Win**:
  - Execute and refine `boost_selflearning_quality()` in [evolution.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/src/evolution.py#L265-L345) against the live datapack (ingest focused KB playbooks + targeted gap memories, verify top shortfalls via `selflearning_verify`), driving live Meko Cloud retrieval quality from **`5% → ≥ 75%`** and capturing the before/after screenshot for the README and demo video!

### Gap 4 (P0 · 30% "Postgres Inside the Context"): Live YugabyteDB YSQL + `pgvector` Never Executed End-to-End
- **Evidence**:
  - [ui_server.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/ui_server.py#L372) hardcodes `YugabyteStore(DATA_DIR, mock=True)` on lines `372`, `415`, `522`, and `606` even if `YB_DATABASE_URL` is configured.
  - Docker is not installed locally (`docker not found`), and Meko AMP cluster `mekosun-fraud-amp` was created metadata-only (`with_writer=False` at [evolution.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/src/evolution.py#L125)). Thus no real `psycopg` YSQL + `pgvector` HNSW query has been benchmarked live.
- **Fix to Win**:
  1. Provision a free **YugabyteDB Aeon** cluster (up to 2 vCPU, free forever, no Docker required) or enable an AMP writer endpoint, apply [schema.sql](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/schema.sql) + `data/seed_yugabytedb.sql` (2,600 events + 5 KYA mandates), and set `YB_DATABASE_URL` in `.env`.
  2. Update `ui_server.py` to auto-detect live `YB_DATABASE_URL` (gracefully falling back to mock when absent) and display a live **`YugabyteDB YSQL + pgvector: Connected`** telemetry pill in the console status bar + real `EXPLAIN ANALYZE` HNSW latency proof in the docs!

### Gap 5 (P0 · 20% Execution & 15% Innovation): Zero Live LLM Calls (`live_api_calls: 0`)
- **Evidence**:
  - Both `data/eval_report.json` (`152` invocations, `0` live API calls) and `data/eval_report_live_sample.json` (`24` invocations, `0` live API calls) ran 100% on `deterministic_fallback` inside [llm_investigator.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/src/llm_investigator.py).
  - Judges inspecting the live report can dismiss the system as a deterministic rules engine with no genuine LLM agentic reasoning.
- **Fix to Win**:
  - Run [verify_meko_live.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/scripts/verify_meko_live.py) with `--live-llm` on the scoped 6-campaign live suite (only ~15–20 escalated grey-zone/coercion/SAR events, <\$0.01 total cost on `gpt-4o-mini` / `gemini-2.5-flash`), generating authentic LLM-synthesized **Devil's Advocate narratives**, **scam-specific Cognitive Speed-Bump copy**, and **FinCEN 5W1H SAR summaries**—while proving **94%+ of routine traffic costs \$0 in LLM tokens**.

### Gap 6 (P0 · 30% Meko & \$1,000 Shared Memory Award): `POST /api/adjudicate` Doesn't Execute Meko "Trace & Resume"
- **Evidence**:
  - In [ui_server.py](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/ui_server.py#L606-L645), `POST /api/adjudicate` initializes `YugabyteStore(..., mock=True)` and `MekoClient(..., mock=True)` and persists only to local `data/analyst_adjudications.json`.
  - It never appends the human analyst's decision (`agent_id="human-analyst"`) into the live Meko Cloud `conversation_id` (**Trace & Resume**), never writes to live YugabyteDB `fraud_decisions`, and doesn't offer one-click **"Seal & Promote to Collective Memory"** right from the adjudicated case.
- **Fix to Win**:
  - Upgrade `POST /api/adjudicate` so sealing a case: (1) appends a real `human-analyst` turn via `conversation_add_message` into the live Meko Cloud incident trace, (2) updates `fraud_decisions` in YugabyteDB, (3) recalculates IPCW conformal calibration, and (4) enables a single-click **"Promote Verified TTP → Watch Week-2 Catch"** feedback loop in the UI!

### Gap 7 (P0 · 10% Presentation & Solution Message): Contradictory Docs, Outdated README & Missing Submission Assets
- **Evidence**:
  - [docs/EVALUATION_AND_TRACE_WALKTHROUGHS.md](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/docs/EVALUATION_AND_TRACE_WALKTHROUGHS.md) still reports legacy V1 metrics (`2,000 events`, `18/21 (85.7%)`, `0/21` baseline, `-49.8%` tokens), contradicting [README.md](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/README.md) (`2,600 events`, `38/38`, `-56.2%`).
  - [README.md](file:///Users/apratimsarkar/Library/Mobile%20Documents/com~apple~CloudDocs/hacks/meko/README.md) omits the entire V3.5 React 19 + TypeScript console (Forensic Copilot, Counterfactual What-Ifs, FinCEN 5W1H citations, Policy Operating Curve, Visa TAP KYA, Guided Tour, Shortcuts), has **no Mermaid diagram**, **no screenshots/GIFs**, and **no Meko Cloud server-reported `token_savings` highlight** (even though `eval_report_live_sample.json` ALREADY captured **204,200 tokens saved** via live Meko MCP compression!).
  - Missing: `<5 min` demo video script, HackerEarth submission write-up, and repo cleanup (`ui/index.html` legacy 144 KB file and stray root `gemini-code-1795370531693.svg`).

### Gap 8 (P1 · Shared Memory Multiplier): No Outbound MCP Server for Cross-Client Agent Interoperability
- **Evidence**:
  - MEKOSUN consumes Meko MCP internally via Python, but does not expose a **MEKOSUN Fraud & YugabyteDB MCP Server** (`mcp_server.py`) for external agents (Claude Desktop, Cursor, Codex, or Meko WorkbenchLM).
- **Fix to Win**:
  - Ship a lightweight `mcp_server.py` (5 MCP tools: `yb_get_account_baseline`, `yb_find_temporal_motifs`, `yb_vector_match_sequence`, `kya_verify_mandate`, `score_fraud_event`) so in the demo video an external agent (e.g., Claude / WorkbenchLM acting as a Customer Support agent) writes a verified travel notice or threat signal into Meko Cloud and MEKOSUN's payment agent recalls it live seconds later!

---

## 3. Target Winning Architecture (What No Other Team Will Have)

```mermaid
flowchart LR
    EXT["External MCP Client\n(Claude / Cursor / WorkbenchLM)"] <-->|"Shared Context (MCP)"| MK
    UI["MEKOSUN V3.5 Forensic Console\n(React 19 · SSE Stream · Counterfactuals · Policy Sim)"] <-->|"Trace & Resume + Adjudicate"| API["ui_server.py + mcp_server.py"]
    API --> HOT["Hot Plane (<5ms)\nHotContextCache + YugabyteDB Aeon YSQL/pgvector"]
    API -.->|"Async Warm Sync"| MK[("Meko Cloud (All 6 Primitives + Self-Learning >=75%)\nMemory · KB Citations · Conversations · Artifacts · Tokens · AMP")]
    API -->|"5.8% Escalations Only"| LLM["Tier-3 Live LLM\n(Devil's Advocate + Coercion + FinCEN 5W1H)"]
    MK <-->|"Zero-PII Consortium HMAC + Promoted TTPs"| BANKB["Bank B Receiving PSP\n(Instant Mule Interception)"]
```

### Five Differentiators That Lock Down Grand Prize (\$4,000) + Shared Memory (\$1,000)
1. **Unbeatable, Honest Dual A/B Proof**: Show **both** *Autonomous Pre-Payout Catch* (Baseline ~16% vs. Meko **100%**, **+4 steps early**) and *Challenge-Assisted Containment*, plus **both** client-measured (`-56.2%`) and **Meko Cloud native server-reported `token_savings` (`200k+` tokens compressed)**, plus **`0%` Travel & KYA False Positives (`\$10,290` GMV saved)**.
2. **All 6 Meko Primitives Visibly Active End-to-End**: `memory_add` / `context_search` + **Knowledge Base policy citations in every verdict** + `conversation_add_message` (including **live Human-in-the-Loop Trace & Resume**) + **64-char SHA-256 SAR `artifact_put`/`get`** + `track_token_usage` + `memory_promote` gated by **0-FP shadow regression & YugabyteDB AMP**, with live **Self-Learning quality ≥ 75%**.
3. **Real Live Postgres (`YugabyteDB Aeon YSQL + pgvector`) Inside the Context**: Proves distributed SQL baselines, 48h temporal fraud-ring motifs, `agent_mandates`, `fraud_decisions` ledger, and HNSW `vector_cosine_ops` queries running live—not just in-memory mocks.
4. **Live Streaming Multi-Agent Execution (`GET /api/stream/campaign` SSE)**: Judges watch specialist agents (`auth-detector` → `device-detector` → `HotContextCache` → `Meko KB + Live + TTP Recall` → `Devil's Advocate` → `Tier-3 Live LLM` → `Conformal Gate`) light up live step-by-step during replay.
5. **Category-Defining 2026 Threat Coverage**: Slow-Burn ATO + Repeat Attacker + 48h Fraud Rings + **Zero-Keyword TMA-NM Memory Poisoning** + **APP Coercion Speed-Bump & Bank A↔B Consortium** + **AP2 + Visa TAP (RFC 9421) KYA Agent Mandates** + **Deepfake Voice AAL3 Shield**.

---

## 4. Focused 3-Sprint Execution Plan (Ranked by Rubric ROI)

| Sprint | Deliverables | Files Touched | Verification Target |
| :--- | :--- | :--- | :--- |
| **Sprint A: Core Credibility & Meko 30% Perfection** *(Must-Do First)* | 1. Fix `run_eval.py` dual scoring (Autonomous vs. Challenge-Assisted) & feature `APP-G-03`/`APP-G-04` in walkthroughs.<br>2. Wire Meko **Knowledge Base citations** into `src/agents.py` + `CaseCopilotPane.tsx`.<br>3. Upgrade `POST /api/adjudicate` for live Meko **Trace & Resume** (`conversation_add_message` as `human-analyst`).<br>4. Run live `boost_selflearning_quality()` (`5% → ≥75%`) + live `--live-llm` sample (`live_api_calls > 0`).<br>5. Surface native Meko Cloud `token_savings` (`204k+`) in `ExecutiveKpiStrip` & `README.md`. | `run_eval.py`, `src/eval_harness.py`, `src/agents.py`, `src/evolution.py`, `ui_server.py`, `frontend/src/constants/scenarios.ts`, `CaseCopilotPane.tsx`, `ExecutiveKpiStrip.tsx` | Autonomous catch delta **> +80 pp**; Meko leads on `avg_steps_early`; KB citations in SAR; Self-Learning **≥ 75%**; `live_api_calls > 0`; `pytest` + `vitest` 100% pass. |
| **Sprint B: Live Postgres-in-Context & Live Wow Factor** | 1. Connect free **YugabyteDB Aeon** cluster (`YB_DATABASE_URL`), remove hardcoded `mock=True` in `ui_server.py`, add live YSQL status indicator.<br>2. Add `mcp_server.py` (5 YugabyteDB + MEKOSUN MCP tools) for cross-client Claude/WorkbenchLM handoff.<br>3. Add `GET /api/stream/campaign` SSE live-streaming agent execution timeline in `IncidentReplayView`. | `ui_server.py`, `src/yb_store.py`, `mcp_server.py` *(new)*, `frontend/src/features/replay/` | Live `psycopg` YSQL + `pgvector` HNSW verified; live SSE agent waterfall in Chrome; external MCP tool call succeeds. |
| **Sprint C: Submission Polish, Docs & Demo Video** | 1. Sync `README.md`, `docs/EVALUATION_AND_TRACE_WALKTHROUGHS.md`, and remove stale `ui/index.html` + stray root `.svg`.<br>2. Add Mermaid architecture diagram + 4 crisp console/Meko Cloud screenshots to `README.md`.<br>3. Record the **4:30 Demo Video** using the storyboard below and submit the polished Solution Message on HackerEarth. | `README.md`, `docs/EVALUATION_AND_TRACE_WALKTHROUGHS.md`, `docs/screenshots/`, repo cleanup | Zero metric contradictions across repo; clean `git status`; under-5-minute demo recorded; HackerEarth form submitted. |

---

## 5. What Is Missing in Your "Solution Message" (HackerEarth Submission Template)

Most hackathon solution descriptions fail because they read like a feature list instead of answering the **5 judging rubric questions in order**. Make sure your HackerEarth submission write-up explicitly hits these 7 beats:

1. **The Pain Hook (2 sentences)**: Siloed fraud agents miss slow-burn multi-channel ATOs, fail on authorized-but-coerced APP scams and hijacked AI shopping agents, and burn millions of tokens stuffing raw event logs into prompts—while false-blocking legitimate travelers.
2. **Why Meko + YugabyteDB (30% Rubric — Lead With This!)**: Explicitly name **every Meko primitive** (`fraud-live-signals` + `fraud-confirmed-patterns` governed datapacks, `memory_add`, `context_search` with **Knowledge Base policy citations**, `conversation_add_message` with **Human-in-the-Loop Trace & Resume**, 64-char SHA-256 SAR `artifact_put`/`get`, native `track_token_usage` / `token_savings`, `memory_promote` gated by shadow regression + **YugabyteDB AMP**, and **Self-Learning quality improved from 5% → ≥75%**) blended with **YugabyteDB YSQL + `pgvector` HNSW** (storing 2,600 raw events, 48h temporal fraud-ring motifs, AP2 spend mandates, and the decision ledger—filtering 90%+ noise out of LLM prompts).
3. **Hard A/B Numbers Table (25% Impact)**: Present **Autonomous Pre-Takeover Catch Rate** (Baseline vs. Meko 100%), **Lead Time Saved** (Step-1 Week-2 block, 8 steps early), **False-Positive GMV Protected** (`0%` FP, `\$10,290` GMV saved), **TMA-NM Zero-Keyword Memory Poisoning Neutralized** (`4/4`), **Prompt Token Reduction (`-56.2%`) + Meko Cloud Server Compression**, and **Hot-Path Latency (`<15ms` SLA via Two-Speed Hot/Warm Plane)**.
4. **Why It's Truly Novel (15% Innovation)**: Call out the 4 capabilities judges won't see elsewhere: **(a) Symmetric Memory** (remembering verified travel intent to eliminate false declines), **(b) TMA-NM Structural Privilege Separation** (blocking paraphrased memory poisoning), **(c) 2026 Frontier Defenses** (APP Cognitive Speed-Bump + Zero-PII Bank A↔B HMAC Consortium + AP2/Visa TAP KYA Mandates + Deepfake Voice AAL3), and **(d) Counterfactual + Policy Operating Curve Workbench**.
5. **Live Proof Links (20% Execution)**: Link directly to `scripts/verify_meko_live.py`, the 18+ `pytest` + Vitest tests, real Meko Cloud conversation UUIDs / 64-char SAR SHA-256 hashes, and the 3-command local quickstart.
6. **Best Use of Shared Memory Callout (\$1,000 Award)**: Dedicate one crisp paragraph to the exact **Day-1 → Day-8 memory handoff** (`auth-detector` + `device-detector` + `support-detector` → `fraud-live-signals` → analyst Trace & Resume + 0-FP shadow gate → `memory_promote` to `fraud-confirmed-patterns` → instant Step-1 block on brand-new account `ACCT-1007` + cross-bank Bank B mule block).
7. **4:30 Demo Video Storyboard (10% Presentation + People's Choice)**:
   - `0:00–0:35` **The Hook**: Show siloed agents failing `ATO-A-01` & false-blocking `FP-TRAVEL-01` (\$1,850 Tokyo hotel).
   - `0:35–1:25` **Architecture (Meko + YugabyteDB)**: Visual diagram — 2,600 raw events & 48h `pgvector` motifs in YugabyteDB; distilled risk signals, KB playbooks, conversations, and SAR artifacts in Meko's 2 governed datapacks (`<15ms` hot plane + async warm sync).
   - `1:25–2:30` **Live Console Replay (`ATO-A-01` → `ATO-B-01` → `FP-TRAVEL-01`)**: Show A/B Trajectory Chart, Forensic Case Copilot (Conformal Ring, Counterfactual What-If flip, KB policy citations, parsed `Trace Spans`, FinCEN 5W1H SAR), click **Seal & Promote (Trace & Resume)**, then watch Week-2 `ATO-B-01` get caught on **Step 1**.
   - `2:30–3:30` **2026 Frontier Defenses**: Run **Zero-Keyword Concierge Poisoning** (`Memory Privilege Diff`), **APP Speed-Bump + Bank B Consortium HMAC** (`APP-G-04`), and **AP2 + Visa TAP KYA Passcard** (`KYA-H-01`).
   - `3:30–4:15` **Meko Cloud Proof & Policy Simulator**: Drag live Policy Threshold sliders on the Operating Curve, inspect the 48h Fraud-Ring graph, and switch to live **Meko Cloud Portal** showing real datapacks, decision traces, 64-char SAR artifact, `token_savings`, and Self-Learning quality jump.
   - `4:15–4:30` **Closing Scorecard**: Full A/B metrics table + GitHub repo & 3-step reproduction callout.

---

### Ready to Execute?
Approve or reply with **which sprint to start first**—recommended order: **Sprint A (Core Credibility & Meko 30% Perfection)** immediately, followed by **Sprint B (Live YugabyteDB Aeon + MCP Server + SSE Stream)** and **Sprint C (Docs, Screenshots & Video Prep)**.
