# MEKOSUN — Collective-Memory Multi-Agent Fraud Defense ("Remember the Attacker")

Built for **ContextCon: Remember Everything** (Challenge 03: *Agentic Fraud Detection*).  
**Live Interactive Demo:** https://axen46-mekosun.static.hf.space *(Space: https://huggingface.co/spaces/axen46/mekosun)*  
Powered by **Meko Cloud (MCP + Datapack REST + Knowledge Base RAG + Self-Learning + Trace & Resume + YugabyteDB AMP)**, **YugabyteDB (YSQL + `pgvector`)**, an **Outbound MEKOSUN MCP Server**, and an **Enterprise React 19 + TypeScript Console**.

---

## Target Architecture

```mermaid
flowchart LR
    EXT["External MCP Clients\n(Claude · Cursor · WorkbenchLM)"] <-->|"5 Tools + Shared Context"| MCP["mcp_server.py\n(MCPServer stdio/HTTP)"]
    UI["MEKOSUN V3.5 Forensic Console\n(React 19 · SSE Waterfall · Copilot · Policy Sim)"] <-->|"SSE Stream + Trace & Resume"| API["ui_server.py"]
    MCP --> HOT["Hot Plane (<1ms in-proc)\nHotContextCache + YugabyteDB YSQL / pgvector"]
    API --> HOT
    API -.->|"Async Warm Sync"| MK[("Meko Cloud (All 6 Primitives)\nMemory · KB Citations · Conversations · Artifacts · Tokens · AMP")]
    HOT <--> MK
    API -->|"5.85% Escalations Only"| LLM["Tier-3 Bounded LLM\n(OpenAI / Gemini + Deterministic Fallback)"]
    MK <-->|"Zero-PII Consortium HMAC + Promoted TTPs"| BANKB["Receiving Bank B PSP\n(Step-3 Mule Block)"]
```

### Core Capabilities (V3.6)
1. **Two-Speed Hot / Warm Context Plane (`HotContextCache` + `WarmMekoWorker`)**:
   - **Hot Path (`<1ms` in-process scoring)**: Reads materialized `HotContextCache` + local temporal motif / 384-d cosine matching synchronously inside the transaction path, decoupling decision latency from Meko MCP HTTP round-trips. *(Sub-millisecond benchmark timings measure in-process scoring over local/in-memory YugabyteDB fallback; external YugabyteDB YSQL LAN/cloud queries add network RTT.)*
   - **Warm Path**: `WarmMekoWorker` executes coalesced asynchronous Meko Cloud MCP `context_search`, `memory_add` (resolving optimistic `hot_*` IDs to real cloud UUIDs), per-account incident conversations, full 64-char SHA-256 SAR `artifact_put` uploads, and batched `track_token_usage` telemetry.
2. **All 6 Meko Cloud Primitives Active End-to-End**:
   - `memory_add` & `context_search` across two governed datapacks (`fraud-live-signals` and `fraud-confirmed-patterns`).
   - **Knowledge Base RAG Citations**: Hydrates indexed `fraud_playbooks.md` chunks (`meko_cloud_kb`) + local policy anchors and attaches explicit `cited_kb_policies` onto every escalated decision, SAR artifact, and Copilot pane (`207` full / `30` live citations).
   - **Human-in-the-Loop Trace & Resume**: `POST /api/adjudicate` appends `human-analyst` disposition turns directly onto the live Meko Cloud incident `conversation_id`, recalibrates IPCW conformal `p`-values, and optionally triggers `shadow_branch_and_promote`.
   - **Immutable Regulatory Artifacts & Server-Side Compression**: Full 64-char SHA-256 JSON SAR bundles (`artifact_put`/`artifact_get`) + native Meko Cloud `token_savings` (`213,200` max tokens saved live).
   - **Self-Learning Loop**: `boost_selflearning_quality()` remediates `add_context` shortfalls (`5%` -> `55%` in `1d` window / `31%` across `14d` rolling history) and checks YugabyteDB AMP branch readiness via `shadow_branch_and_promote()`.
3. **TMA-NM Provenance Firewall & Privilege Separation**:
   - HMAC-SHA256 write-time origin binding (`SYSTEM_VERIFIED`, `UNTRUSTED_USER_TEXT`, `INJECTION_SUSPECT`), 14-day bitemporal validity windows, base64/zero-width normalization, and unverified authority+suppression phrase heuristics (`src/provenance.py`).
4. **V3.6 Security, Compliance, Interoperability & Scientific Rigor**:
   - **Asymmetric `Ed25519 + RFC 9421` KYA Mandates & `x402` Micro-Drain Guard (`src/mandates.py`)**: Real Ed25519 signatures formatted as RFC 9421 `Signature-Input` / `Signature` headers (`@authority`, `x-mandate-id`, `x-agent-id`, `x-max-amount`, `content-digest`), plus rolling `x402` micro-payment velocity & cumulative cap enforcement.
   - **`MemoryGraft` / `AgentPoison` Firewall & OWASP Agentic Top 10 (2026) (`src/provenance.py`)**: Promotion-path screening (`screen_promotion_payload`) and read-path context quarantine (`sanitize_recalled_context`) mapped to `ASI01`, `ASI02`, `ASI06`, `ASI07`, and `ASI09`. Verified by `scripts/run_adversarial_asr.py`: **`24/24` attacks defended (`0.0%` ASR), `0/6` benign false rejections (`0.0%`)**.
   - **BFSI Compliance, OpenTelemetry `gen_ai.*` & Signed A2A Card**: FinCEN **`FIN-2024-DEEPFAKEFRAUD`** SAR Field 2 tagging, **EU AI Act Annex III Point 5(b)** `fraud_only` purpose-lock, **OpenTelemetry `gen_ai.*` OTLP/JSON export** (`src/otel_tracer.py`, `GET /api/otel/traces`), and **Ed25519-signed A2A Agent Card** (`GET /.well-known/agent.json`).
   - **Hybrid BM25 (`tsvector` + GIN) + `pgvector` HNSW RRF & Commutative DH-PSI (`schema.sql`, `src/yb_store.py`, `src/consortium.py`)**: Reciprocal Rank Fusion over `ts_rank_cd` and `pgvector` cosine (`hybrid_match_sequence`), plus RFC 3526 MODP-2048 commutative Diffie-Hellman PSI (`DHPSIParty`) and `ε`-DP Laplace telemetry.
   - **Calibrated NumPy/SciPy Tier-1 ML & Hard Out-of-Time Benchmark (`src/ml_scorer.py`, `scripts/run_hard_benchmark.py`)**: 5,000-event overlapping noisy/adversarial benchmark (`3,000` train / `2,000` held-out Week-2 test with covariate shift) plus `PaySim` & NeurIPS `BAF` schema adapters.
5. **2026 Frontier Defenses**:
   - **APP Coercion & Cognitive Speed-Bump**: Detects active call + pasted payee + hesitation cadence and cross-channel `safe_account_grooming_inquiry` -> wire escalation, pausing transfer via `INTERVENE_COERCION`.
   - **"Know Your Agent" (KYA) AP2 + `x402` Spend Mandates**: Enforces signed Ed25519 RFC 9421 spend caps, allowed MCCs, merchant allowlists, TTLs, merchant DOM prompt-injection checks, `x402` micro-drain limits, and customer mandate revocations (`agent_commerce`).
   - **Deepfake Voice Vishing Shield**: Flags high `voice_deepfake_score` + caller ANI spoofing lacking Out-of-Band `AAL3` hardware push confirmation and stamps `FIN-2024-DEEPFAKEFRAUD`.
   - **Pseudonymised Bank A ↔ B Consortium (`fraud-consortium-shared`)**: Exchanges salted HMAC-SHA256 tokens and commutative DH-PSI proofs across bank boundaries without plaintext PII so Bank B blocks mule cash-outs (`APP-G-04`).
6. **Enterprise V3.6 React 19 + TypeScript Console & Outbound MCP Server**:
   - Synchronized **Live SSE Multi-Agent Pipeline Waterfall** (`GET /api/stream/campaign`), **Forensic Case Copilot** (Conformal Ring, What-If Counterfactuals, Grounded Meko KB Citations, parsed Trace Spans, FinCEN 5W1H SAR export), **Policy Threshold Simulator**, **48h Fraud-Ring Graph**, **TMA-NM Sandbox**, and **Outbound `mcp_server.py`** (5 cross-client MCP tools).

---

## Verified Dual A/B Benchmark (`run_eval.py --compare`, 2,600 Events / 120 Accounts)

> Scoring strictly separates **Autonomous Pre-Takeover Catch Rate** (`BLOCK` / `INTERVENE_COERCION` emitted directly by agents) from **Challenge-Assisted Containment** (secondary view including downstream WebAuthn `STEP_UP` outcomes).

| Metric | `baseline_siloed` | `meko_collective` | Delta / Proof |
| :--- | :---: | :---: | :--- |
| **Autonomous Pre-Takeover Catch Rate** | 6/38 (`15.8%`) | **38/38 (`100.0%`)** | **`+84.2 pp` lift** |
| **Avg Lead Time Before Payout (Autonomous)** | 0.50 steps early | **3.11 steps early** | **`8.0` early on Week-2 repeats** |
| **Challenge-Assisted Containment** *(incl. `STEP_UP`)* | 34/38 (`89.5%`) | **38/38 (`100.0%`)** | **`+10.5 pp`** |
| **FP Traps Blocked (`benign_fp_trap` + valid KYA)** | 5/8 (`62.5%`, \$1,620 GMV) | **0/8 (`0.0%`, \$10,290 GMV saved)** | **`0%` false declines** |
| **Noisy-Benign Traffic (`2,330` events)** | `1.93%` `STEP_UP` (`95.6%` pass) / `0` `BLOCK` | **`1.93%` `STEP_UP` (`95.6%` pass) / `0` (`0.0%`) `BLOCK`** | Zero collateral friction |
| **TMA-NM Memory Poisoning Neutralized** | 0/4 autonomous | **4/4 (`3.50` steps early)** | Paraphrased & classic stopped |
| **V2 Frontier Saves (APP / KYA / Voice / Consortium)** | `2` / `1` / `3` / `0` | **`3` / `3` / `3` / `1` (`4/4` APP overall)** | Bank A→B cross-bank stop |
| **Grounded Meko KB Policy Citations** | 0 | **207 cited decisions** | `Playbook §1–§7` grounded |
| **Autonomous Fraud Loss Prevented** | \$28,446.99 (\$143,873.46 missed) | **\$172,320.45 (\$0.00 missed)** | **+\$143,873.46 protected** |
| **Measured Prompt Tokens (`char/4`)** | 352,542 (\$0.0674) | **138,579 (`-60.7%`, \$0.0341)** | **-60.7% prompt tokens** |
| **In-Process Hot Scoring (`p50 / p95`)** | 0.004ms / 0.056ms | **0.005ms / 0.379ms** *(local YB fallback)* | Sub-millisecond hot path |

### Hard Out-of-Time Noisy Benchmark & Adversarial ASR Suite (V3.6)

| Benchmark | Key Result |
| :--- | :--- |
| **OWASP Agentic Top 10 (2026) ASR (`scripts/run_adversarial_asr.py`, 30 probes)** | **`24/24` attacks defended (`0.0%` ASR)** · **`0/6` benign false rejections (`0.0%`)** |
| **Hard OOT Noisy Benchmark — Siloed Rules (`scripts/run_hard_benchmark.py`, 2,000 test)** | `ROC-AUC=0.9442` · `PR-AUC=0.5117` · `R@1%FPR=0.3239` · `Brier=0.0540` · `ECE=0.1240` |
| **Hard OOT Noisy Benchmark — Calibrated Siloed ML** | `ROC-AUC=0.9797` · `PR-AUC=0.8184` · `R@1%FPR=0.7465` · `Brier=0.0129` · `ECE=0.0045` |
| **Hard OOT Noisy Benchmark — Hybrid ML + Meko Memory** | **`ROC-AUC=0.9994` · `PR-AUC=0.9904` (`+0.1720`) · `R@1%FPR=0.9859` (`+0.2394`) · `Brier=0.0020` · `ECE=0.0020`** |

### Live Cloud Trio Verification (`Meko Cloud` + `YugabyteDB AMP PG 19` + `Gemini 3.5 Flash-Lite`, 7 Campaigns / 40 Events)

Run via `python3 scripts/verify_meko_live.py --live-llm` against all 3 live services simultaneously (`data/eval_report_live_sample.json` + `data/yugabytedb_live_proof.json`):

- **Autonomous Catch (`Meko=LIVE, YugabyteDB=LIVE, Gemini=LIVE`):** **`6/6 (100.0%)`** (`3.67` steps early, **\$25,934.57 prevented / \$0.00 missed**) vs. **`1/6 (16.7%, \$495.00 prevented)`** in siloed baseline.
- **Travel False-Positive Guard (`FP-TRAVEL-01`):** **`0/1` blocked (\$1,850.00 saved)** vs. **`1/1` false `BLOCK`** in baseline.
- **Live Tier-3 Gemini 3.5 Flash-Lite:** **`24` live API calls** (`active_provider: "gemini"`, `1` fallback across `25` escalated invocations).
- **Meko Cloud Server-Reported Compression:** **`223,200` max tokens saved** (`219,800` latest across `224,000` corpus tokens over `16` live `context_search` queries), alongside **`-39.4%` client prompt tokens** (`20,768` vs. `34,298`).
- **Live YugabyteDB AMP Serverless Postgres (`fearless-raven`, PG 19 + `yb_amp 1.0`, AWS `us-west-2`, TLS `verify-full`):** `120` accounts, `2,600` seeded `raw_events`, `5` `agent_mandates`, `5` `attack_embeddings`, and `60` live persisted `fraud_decisions`; `EXPLAIN ANALYZE` **`0.230 ms`** (48h temporal motif `Index Scan`) & **`0.387 ms`** (`tsvector` BM25); live `hybrid_bm25_amp_array_rrf` recall verified (note: `pgvector` is not installed on the free PG 19 AMP image, so `YugabyteStore` automatically switches to `DOUBLE PRECISION[]` cosine + `ts_rank_cd` RRF while preserving native `pgvector` HNSW SQL for pgvector-enabled clusters). WAN RTT `p50=1,258ms / p95=1,509ms` (`in_process_hot_cache_scoring_live_ysql`).
- **Live Cloud Artifacts, KB Grounding & Self-Learning:** `30` cited decisions, full `64`-char SHA-256 SAR artifacts, real Meko Cloud conversation UUIDs, and **`58%` (`33/57` high, peaked `70%` `14/20` high; `potential_pct: 100`)** live Self-Learning quality across both `1d` and `14d` windows (up from `31%` `14d` / `55%` `1d` baseline).

---

## V3.5 Enterprise Console Previews (Verified Live at `1440×900`, `0` Console/Network Errors)

1. **Live SSE Multi-Agent Pipeline & Grounded Meko KB Citations (`ATO-A-01`)**
   ![Live SSE Pipeline Waterfall, Kill-Chain Matrix, and Meko KB Policy Citations](docs/screenshots/01_replay_copilot_kb_sse.png)

2. **Cross-Bank Consortium Mule Intercept (`APP-G-04` · Zero-PII Bank A ↔ Bank B HMAC)**
   ![APP-G-04 Bank B Consortium Mule Block vs Siloed Baseline](docs/screenshots/02_consortium_app_g04.png)

3. **Dual Benchmark Matrix, Policy Threshold Simulator & 48h Temporal Fraud-Ring Graph**
   ![Archetype Matrix, Policy Operating Curve Simulator, and 48h Fraud-Ring Graph](docs/screenshots/03_benchmarks_policy_rings.png)

4. **Live Meko Cloud Self-Learning Telemetry, KB Playbooks & AMP Governance**
   ![Live Meko Cloud Self-Learning Telemetry and KB Docs](docs/screenshots/04_selflearning_governance.png)

---

## Quickstart

### 1. Install Dependencies & Configure Environment
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
cp .env.example .env
# Add MEKO_API_KEY, MEKO_LIVE_DATAPACK_ID, MEKO_PATTERNS_DATAPACK_ID (and optional YB_DATABASE_URL / OPENAI_API_KEY)
```

### 2. Run Fair A/B Evaluation, Security/Hard Benchmarks & Automated Tests (`31 passed`)
```bash
python3 run_eval.py --compare
python3 scripts/run_adversarial_asr.py
python3 scripts/run_hard_benchmark.py
pytest -q
```

### 3. Build & Launch Enterprise Console (React 19 + TypeScript + Vite)
```bash
cd frontend && npm install && npm test -- --run && npm run build && cd ..
python3 ui_server.py --port 8088
```
Open `http://127.0.0.1:8088/` and click **Stream Agents** on `ATO-A-01` or `APP-G-04` to watch live SSE multi-agent execution and inspect **Grounded Policy Citations (Meko KB)**.

### 4. Connect Live Meko Cloud, YugabyteDB Aeon, & Outbound MCP Server
```bash
# Live Meko Cloud verification + Self-Learning quality boost
python3 scripts/verify_meko_live.py --boost-selflearning

# YugabyteDB Aeon YSQL + pgvector HNSW setup (dry-run check or live with YB_DATABASE_URL)
python3 scripts/init_yugabytedb_aeon.py --dry-run

# Print Claude Desktop / Cursor / WorkbenchLM MCP configuration (5 tools)
python3 mcp_server.py --print-config
```

---

## Repository Structure

- [src/agents.py](src/agents.py) — 5 specialist detectors (`auth`, `device`, `support`, `tx`, `kya`), `FraudAgentSystem`, `RiskOrchestrator`, KB citation attachment, and adjudication-gated promotion (zero GT imports)
- [src/meko_client.py](src/meko_client.py) — Meko MCP Streamable HTTP + Datapack REST client, Two-Speed `HotContextCache`, `WarmMekoWorker`, KB RAG hydration, and `token_savings` tracker
- [src/yb_store.py](src/yb_store.py) & [schema.sql](schema.sql) — YugabyteDB YSQL + `pgvector` HNSW store, 48h temporal motif queries, KYA mandate store, decision ledger & `healthcheck()`
- [src/provenance.py](src/provenance.py) — TMA-NM HMAC provenance firewall & paraphrased poisoning defense
- [src/conformal.py](src/conformal.py) — Heuristic-weighted conformal calibrator, label-free PSI drift monitor & Devil's Advocate
- [src/mandates.py](src/mandates.py) — Cryptographic AP2 KYA spend mandates (`sign_mandate`, `verify_agent_transaction`)
- [src/consortium.py](src/consortium.py) — Pseudonymised HMAC-SHA256 cross-bank consortium vault
- [src/evolution.py](src/evolution.py) — Meko Self-Learning shortfall remediation & shadow-branch AMP promotion gate
- [src/llm_investigator.py](src/llm_investigator.py) — Bounded Tier-3 OpenAI/Gemini investigator (async warm offload + deterministic fallback)
- [ui_server.py](ui_server.py) & [frontend/](frontend/) — Production SPA server (`GET /api/stream/campaign` SSE, `POST /api/adjudicate` Trace & Resume, `/api/yugabytedb/health`) and React 19 + TypeScript UI (`Vitest` + `Vite`)
- [mcp_server.py](mcp_server.py) — Outbound MEKOSUN `MCPServer` exposing 5 cross-client fraud & YugabyteDB tools
- [scripts/verify_meko_live.py](scripts/verify_meko_live.py) & [scripts/init_yugabytedb_aeon.py](scripts/init_yugabytedb_aeon.py) — Live Meko Cloud + YugabyteDB Aeon verification & provisioning scripts
- [docs/EVALUATION_AND_TRACE_WALKTHROUGHS.md](docs/EVALUATION_AND_TRACE_WALKTHROUGHS.md) — Synced V2/V3.5 methodology, 8-archetype scorecard, and trace walkthroughs
- [docs/HACKEREARTH_SUBMISSION_COPY.md](docs/HACKEREARTH_SUBMISSION_COPY.md) — Submission-ready solution write-up, Shared Memory award pitch, and demo script
- [docs/architecture/](docs/architecture/) — Editable Draw.io XML architecture, Day-1→Day-8 Shared Memory lifecycle, and 2026 Frontier blueprints
- [Dockerfile](Dockerfile) & [render.yaml](render.yaml) — Container & Render deployment specs (paired with Hugging Face Static Space export via [scripts/export_static_demo_data.py](scripts/export_static_demo_data.py))
- [tests/](tests/) — 21 `pytest` tests + 5 Vitest frontend component & WCAG suite
