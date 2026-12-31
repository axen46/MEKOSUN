# MEKOSUN — Complete ContextCon Challenge 03 Submission Pack

Copy-paste every section directly into your hackathon submission portal.

---

## 1. Title
**MEKOSUN — Collective-Memory Multi-Agent Fraud Defense (Meko Cloud + YugabyteDB)**

*(Alternative short title if character-limited)*:
**MEKOSUN: Remember the Attacker with Collective Memory**

---

## 2. Theme / Challenge Selected
**ContextCon: Remember Everything — Challenge 03 (*Agentic Fraud Detection: Remember the Attacker*)**

Also aligned for the **Best Use of Shared Memory** special track and **People's Choice** award.

---

## 3. Hosted Demo Link & Public Repository Link
- **Hosted Live Interactive Console (Free Hugging Face Static Space):** https://axen46-mekosun.static.hf.space *(Space page: https://huggingface.co/spaces/axen46/mekosun)*
- **Public GitHub Repository:** https://github.com/axen46/MEKOSUN
- **One-Click Full-Stack Docker Deployment:** Includes root `Dockerfile` + `render.yaml` for Render / Cloud Run / Railway (`python3 ui_server.py --host 0.0.0.0 --port ${PORT:-7860}`).

---

## 4. Formatted Project Description (Copy-Paste Ready)

```markdown
### MEKOSUN: Collective-Memory Multi-Agent Fraud Defense

**Live Interactive Demo:** https://axen46-mekosun.static.hf.space  
**Public GitHub Repository:** https://github.com/axen46/MEKOSUN  
**Track:** ContextCon Challenge 03 — *Agentic Fraud Detection: Remember the Attacker*

**Tagline:** Collective-memory multi-agent fraud defense pairing **Meko Cloud** (all 6 primitives + Trace & Resume) with **YugabyteDB** (YSQL + `pgvector`) and a **TMA-NM cryptographic provenance firewall**—catching slow-burn and repeat takeovers up to 8 steps early while cutting false travel blocks to `0%` and prompt tokens by `60%`.

---

### The Problem
Enterprise fraud teams operate disconnected detectors across login, device intelligence, contact-center support, and wire payments. That institutional amnesia creates three costly failures:
1. **Slow-Burn & Repeat Attacker Blindness:** Siloed detectors miss slow-burn multi-channel account takeovers (`15.8%` autonomous catch) and re-learn identical TTPs from scratch when attackers strike fresh accounts in Week 2.
2. **Collateral False Declines & Prompt Bloat:** Uncorroborated heuristics false-block **`62.5%`** of legitimate travelers (`$1,850` Tokyo hotel stay), while stuffing 20+ raw chronological events per account into prompts wastes **`352,542` tokens**.
3. **Shared-Memory Poisoning Risk:** Sharing context across agents introduces a new attack vector—unverified attackers can submit polite, zero-keyword support tickets attempting to inject fake travel exemptions or suppress MFA (`POISON-E-03`).

---

### Three-Pillar Architecture: YugabyteDB + Meko Cloud + TMA-NM Provenance
We decouple high-volume operational state from distributed agent memory across a **Two-Speed Hot / Warm Plane**:

- **YugabyteDB (`YSQL` + `pgvector` HNSW + Outbound MCP Server):** Keeps `2,600` raw multi-channel events (`raw_events`), `120` account baselines (`accounts`), 48-hour temporal fraud-ring entity-link queries, `384`-d `attack_embeddings`, and the `fraud_decisions` ledger cleanly out of LLM prompts (`schema.sql`). Our **Outbound MCP Server (`mcp_server.py`)** exposes **5 cross-client tools** (`yb_get_account_baseline`, `yb_find_temporal_motifs`, `yb_vector_match_sequence`, `kya_verify_mandate`, `score_fraud_event`) to Claude Desktop, Cursor, and WorkbenchLM.
- **Meko Cloud (All 6 Primitives Active End-to-End):**
  - **Two Governed Datapacks (`memory_add`, `context_search`, `memory_promote`):** Specialist detectors write distilled, TMA-NM-signed cues into `fraud-live-signals`; confirmed Week-1 patterns graduate via `memory_promote` into `fraud-confirmed-patterns` **only** after delayed human adjudication and `0`-FP shadow regression gating (`11` active patterns).
  - **Grounded Knowledge Base RAG (`meko_cloud_kb`):** Indexed Fraud Ops playbooks attach explicit policy clauses during scoring (`207` full citations; `30` live citations) surfaced inside every verdict, Case Copilot card, and FinCEN SAR JSON.
  - **Human-in-the-Loop Trace & Resume (`conversation_add_message`):** Sealing a verdict in the React console (`POST /api/adjudicate`) appends a live `human-analyst` disposition turn directly into the Meko Cloud incident thread.
  - **Immutable 64-Char SHA-256 SAR Artifacts & Native Token Compression (`artifact_put` / `track_token_usage`):** Verifiable regulatory evidence bundles paired with **`213,200` max server-reported compressed tokens saved** on live Meko Cloud runs.
- **TMA-NM Provenance Firewall (`src/provenance.py`):** Binds every memory write with an HMAC-SHA256 origin tag, assurance level (`AAL2` vs. `AAL1`), taint label (`SYSTEM_VERIFIED` vs. `INJECTION_SUSPECT`), and 14-day bitemporal validity window. Structural privilege separation ensures untrusted user text can *never* lower risk scores or grant travel exemptions—neutralizing `4/4` classic and paraphrased poisoning attacks.

---

### Deterministic A/B Scenario Benchmark (`run_eval.py --compare`, 2,600 Events / 120 Accounts / 40 Campaigns)

| Metric | Siloed Baseline | MEKOSUN Collective | Delta / Proof |
| :--- | :---: | :---: | :---: |
| **Autonomous Pre-Takeover Catch** (`BLOCK` / `INTERVENE`) | `6/38` (`15.8%`) | **`38/38` (`100.0%`)** | **`+84.2 pp`** |
| **Challenge-Assisted Containment** *(incl. WebAuthn `STEP_UP`)* | `34/38` (`89.5%`) | **`38/38` (`100.0%`)** | **`+10.5 pp`** |
| **Avg Lead Time Before Payout** | `0.50` steps | **`3.11` steps** (`8.0` Week-2) | **`+2.61` steps early** |
| **Travel & Edge-Case False Positives** | `5/8` (`62.5%`) | **`0/8` (`0.0%`, `$10,290` saved)** | **Zero collateral damage** |
| **Noisy-Benign False BLOCKs (`2,330` events)** | `0` (`0.0%`) | **`0` (`0.0%`)** | Zero friction |
| **TMA-NM Zero-Keyword Memory Poisoning** | `0/4` autonomous | **`4/4` (`3.50` steps early)** | Paraphrased & classic stopped |
| **Fraud Loss Prevented** | `$28,446.99` | **`$172,320.45` (`$0` missed)** | **`+$143,873.46`** |
| **Client Prompt Tokens (`char/4`)** | `352,542` (`$0.0674`) | **`138,579` (`$0.0341`)** | **`-60.7%` tokens** |
| **In-Process Hot Cache Scoring (`p50 / p95`, local YB fallback)** | `0.004ms / 0.056ms` | **`0.005ms / 0.379ms`** | Sub-ms hot path |
| **OWASP Agentic Top 10 (2026) ASR (`30` probes)** | N/A | **`0.0%` ASR (`24/24` defended, `0/6` benign FP)** | Ed25519+`x402`+`MemoryGraft` |
| **Hard OOT Noisy Benchmark (`2,000` test, PR-AUC)** | `0.5117` (Rules) / `0.8184` (ML) | **`0.9904` (Hybrid ML + Memory, `R@1%FPR=0.9859`)** | **`+0.1720` PR-AUC vs ML** |

*(Live Cloud Trio verification `scripts/verify_meko_live.py --live-llm` -> `data/eval_report_live_sample.json` + `data/yugabytedb_live_proof.json`: **Meko Cloud + YugabyteDB AMP PG 19 `fearless-raven` + Gemini 3.5 Flash-Lite** — **`6/6` (`100.0%`)** catch, `$25,934.57` prevented, `0/1` travel FP saving `$1,850.00`, **`24` live Gemini API calls**, **`223,200` max / `219,800` latest** Meko Cloud compressed tokens saved across `224,000` corpus tokens, **`-39.4%` client prompt tokens**, and **`120` accounts / `2,600` `raw_events` / `60` live `fraud_decisions` / `5` `attack_embeddings`** persisted live on YugabyteDB AMP with `0.230ms` motif & `0.387ms` BM25 `EXPLAIN ANALYZE` execution times.)*

---

### Enterprise Console, V3.6 Security & Compliance
- **Enterprise Forensic Console (`ui_server.py` stdlib `ThreadingHTTPServer` + React 19 + TS):** Live SSE Multi-Agent Pipeline Waterfall, Grounded Meko KB Citations, What-If Counterfactuals, TMA-NM Firewall Sandbox, Trace & Resume adjudication, **`GET /.well-known/agent.json`** (Ed25519-signed A2A Agent Card), **`GET /api/otel/traces`** (OpenTelemetry `gen_ai.*` OTLP/JSON export), and **`31` passing `pytest` + `5` passing `Vitest` tests**.
- **V3.6 Cryptographic & Regulatory Rigor:** Asymmetric **Ed25519 + RFC 9421** (`Signature-Input`/`Signature`) KYA mandates with **`x402` micro-drain velocity guard**, **`MemoryGraft` / `AgentPoison`** promotion & read-path firewalls (`OWASP ASI01/02/06/07/09`, `0.0%` ASR), **FinCEN `FIN-2024-DEEPFAKEFRAUD`** SAR Field 2 tagging, **EU AI Act Annex III Point 5(b)** `fraud_only` purpose-lock, **Hybrid BM25 (`tsvector` + GIN) + `pgvector` HNSW RRF**, **RFC 3526 MODP-2048 Commutative DH-PSI** & `ε`-DP Laplace telemetry, and **Calibrated NumPy/SciPy Tier-1 ML** with `PaySim` & NeurIPS `BAF` schema adapters.
- **Extensible Frontier Modules in Repo:** Beyond core ATO, fraud rings, travel FP, and memory poisoning, the repository includes modular detectors for APP scam coercion speed-bumps (`APP-G-03`), zero-PII HMAC/DH-PSI Bank A ↔ B consortium relays (`APP-G-04`), AP2+`x402` KYA shopping agent mandates (`KYA-H-01`), and deepfake voice vishing gates (`VISH-I-01`).

---

### Shared Memory Track Highlight
On Day 1 (`ATO-A-01`), Login, Device, and Support agents write isolated risk fragments into `fraud-live-signals`. `RiskOrchestrator` synthesizes those cross-channel cues to stop payout at **Step 6 (`4` steps early)**. Clicking **Seal & Approve Verdict** fires **Trace & Resume**, runs `0/8`-FP shadow regression, and promotes the generalized attack signature into `fraud-confirmed-patterns`—stopping the attacker autonomously on **Step 1 (`8.0` steps early)** when striking brand-new account `ACCT-1007` in Week 2 (`ATO-B-01`).
```

---

## 5. Instructions to Run (Copy-Paste Ready)

```bash
# 1. Clone & set up Python environment
git clone https://github.com/axen46/MEKOSUN.git
cd MEKOSUN
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
cp .env.example .env

# 2. Run verified 2,600-event Dual A/B Benchmark, ASR Suite, Hard OOT Benchmark & Tests (31 passed)
python3 run_eval.py --compare
python3 scripts/run_adversarial_asr.py
python3 scripts/run_hard_benchmark.py
pytest -q

# 3. Build & Launch Enterprise V3.6 Console (React 19 + TypeScript + Python stdlib ThreadingHTTPServer)
cd frontend && npm install && npm test -- --run && npm run build && cd ..
python3 ui_server.py --port 8088
# Open http://127.0.0.1:8088/ (A2A card: /.well-known/agent.json · OTel: /api/otel/traces)

# 4. (Optional) Live Meko Cloud + YugabyteDB Aeon + Outbound MCP
python3 scripts/verify_meko_live.py
python3 scripts/init_yugabytedb_aeon.py --dry-run
python3 mcp_server.py --print-config

# 5. (Optional) Single-Container Docker Run
docker build -t mekosun-v35 .
docker run -p 7860:7860 mekosun-v35
```

---

## 6. Attached Submission Files Inventory

| Required Slot | File Path |
| :--- | :--- |
| **Pitch Deck (`.pptx`)** | `submission/MEKOSUN_ContextCon_Pitch_Deck.pptx` |
| **Pitch Deck (`.pdf`)** | `submission/MEKOSUN_ContextCon_Pitch_Deck.pdf` |
| **Demo Video (1080p `.mp4`)** | `submission/MEKOSUN_ContextCon_Demo_Video.mp4` |
| **Source Code Archive** | `submission/MEKOSUN_Source_Code.zip` |
| **Additional Files (Draw.io Architecture Zip)** | `submission/MEKOSUN_Architecture_Diagrams_drawio.zip` |

---

## 7. G2 Review Submission Guide & Draft (`https://www.g2.com/products/meko/reviews?source=search`)

> **Important Note:** G2 reviews require your own personal LinkedIn / work-email authentication and anti-bot verification, so submit the review directly from your logged-in browser at:
> https://www.g2.com/products/meko/reviews?source=search
> Once published, G2 provides a confirmation / published review URL that you paste into the hackathon form.

### Suggested Honest Draft (Edit freely to reflect your personal experience)
- **Title:** *Practical multi-datapack shared memory & traceability for multi-agent workflows*
- **What do you like best about Meko?**
  > Meko cleanly separates short-lived cross-agent signals (`fraud-live-signals`) from vetted long-term patterns (`fraud-confirmed-patterns`) while pairing context retrieval directly with Knowledge Base documents, traceable agent conversations (`conversation_add_message` / Trace & Resume), and token-compression telemetry (`track_token_usage`). The MCP HTTP interface made it straightforward to keep raw high-volume SQL rows in YugabyteDB while sharing distilled cross-agent context without flooding LLM prompts.
- **What do you dislike / what could be improved?**
  > In high-throughput real-time scoring loops, synchronous MCP HTTP round-trips can add tail latency, so production architectures benefit from pairing Meko with a fast local in-memory cache (`HotContextCache`) and asynchronous background sync. Clearer local mock/sandbox fixtures would also make iterative testing even smoother.
- **What problem are you solving with Meko?**
  > Building MEKOSUN, a multi-agent fraud defense system uniting Meko Cloud and YugabyteDB (`YSQL` + `pgvector`) to remember attackers across login, device, support, and payment channels while securing shared memory with cryptographic provenance.
