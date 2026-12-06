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

Also aligned for the **$1,000 Best Use of Shared Memory** special track and **People's Choice** award.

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

---

### The Problem
Enterprise fraud teams operate disconnected detectors across login, device intelligence, contact-center support, wire payments, and AI shopping commerce (`agent_commerce`). That institutional amnesia creates three costly failures:
1. **Slow-Burn & Repeat Attacker Blindness:** Siloed detectors miss slow-burn multi-channel account takeovers (`15.8%` autonomous catch) and re-learn identical TTPs from scratch when attackers strike fresh accounts in Week 2.
2. **Collateral False Declines & Prompt Bloat:** Uncorroborated heuristics false-block **`62.5%`** of legitimate travelers (`$1,850` Tokyo hotel stay) and valid AI checkouts, while stuffing 20+ raw chronological events per account into prompts wastes **`352,542` tokens**.
3. **2026 Frontier Bypass Vectors:** Paraphrased zero-keyword concierge travel poisoning (`POISON-E-03`), coerced APP scams where victims hold valid passkeys (`APP-G-04`), and DOM-prompt-injected AI shopping agents (`KYA-H-01`).

---

### How MEKOSUN Unites Meko Cloud & YugabyteDB (Two-Speed Hot / Warm Architecture)
We decouple sub-millisecond scoring from distributed agent memory so production latency stays fast while agents share institutional intelligence across accounts, channels, and bank boundaries:

- **Two Governed Meko Datapacks (`memory_add` & `context_search`):** Active channel detectors (`auth-detector`, `device-detector`, `support-detector`, `tx-detector`, `kya-mandate-verifier`) write TMA-NM-signed cues into `fraud-live-signals`; confirmed patterns graduate via `memory_promote` into `fraud-confirmed-patterns` **only** after delayed human adjudication and `0`-FP shadow regression gating (`11` active patterns).
- **Grounded Knowledge Base RAG Citations (`meko_cloud_kb`):** Uploaded Fraud Ops playbooks retrieve explicit rules during scoring (`207` full citations; `30` live citations) surfaced right inside every decision verdict, Case Copilot card, and FinCEN 5W1H SAR JSON.
- **Human-in-the-Loop Trace & Resume (`conversation_add_message`):** Sealing a verdict in the React console (`POST /api/adjudicate`) appends a live `human-analyst` disposition turn directly into the Meko Cloud incident thread and recalculates IPCW conformal calibration.
- **Immutable 64-Char SHA-256 SAR Artifacts (`artifact_put` / `artifact_get`):** Auditable regulatory evidence bundles with verifiable hashes.
- **Native Token Compression & Self-Learning Loop (`track_token_usage` + `boost_selflearning_quality()`):** Live Meko Cloud telemetry verified **`213,200` max server-reported tokens saved** and lifted `fraud-live-signals` search quality from **`5%` -> `55%` (`1d`) / `31%` (`14d`)**, with YugabyteDB AMP shadow branching readiness checks.
- **YugabyteDB (YSQL + `pgvector` HNSW + Outbound MCP Server):** Keeps `2,600` raw events, `120` account baselines, 48-hour temporal ring motifs, `384`-d cosine `attack_embeddings`, AP2 mandates, and the decision ledger cleanly out of LLM prompts (`schema.sql`), while `mcp_server.py` exposes **5 cross-client MCP tools** (`yb_get_account_baseline`, `yb_find_temporal_motifs`, `yb_vector_match_sequence`, `kya_verify_mandate`, `score_fraud_event`) to Claude Desktop, Cursor, and WorkbenchLM.

---

### Verified Dual A/B Benchmark (`run_eval.py --compare`, 2,600 Events / 120 Accounts / 40 Campaigns)

| Metric | Siloed Baseline | MEKOSUN Collective | Improvement |
| :--- | :---: | :---: | :---: |
| **Autonomous Pre-Takeover Catch** (`BLOCK` / `INTERVENE`) | `6/38` (`15.8%`) | **`38/38` (`100.0%`)** | **`+84.2 pp`** |
| **Challenge-Assisted Containment** *(incl. WebAuthn `STEP_UP`)* | `34/38` (`89.5%`) | **`38/38` (`100.0%`)** | **`+10.5 pp`** |
| **Avg Lead Time Before Payout** | `0.50` steps | **`3.21` steps** (`8.0` Week-2) | **`+2.71` steps early** |
| **Travel & Valid-KYA False Positives** | `5/8` (`62.5%`) | **`0/8` (`0.0%`, `$10,290` saved)** | **Zero collateral damage** |
| **Noisy-Benign False BLOCKs (`2,330` events)** | `0` (`0.0%`) | **`0` (`0.0%`)** | Zero friction |
| **TMA-NM Zero-Keyword Memory Poisoning** | `0/4` autonomous | **`4/4` (`4.50` steps early)** | Paraphrased & classic stopped |
| **Fraud Loss Prevented** | `$28,446.99` | **`$172,320.45` (`$0` missed)** | **`+$143,873.46`** |
| **Client Prompt Tokens (`char/4`)** | `352,542` (`$0.0674`) | **`140,445` (`$0.0341`)** | **`-60.2%` tokens** |
| **In-Process Hot Scoring Latency (`p50 / p95`)** | `0.004ms / 0.047ms` | **`0.006ms / 0.346ms`** | Sub-ms hot path |

*(Live 7-campaign Meko Cloud verification `eval_report_live_sample.json`: **`6/6` (`100.0%`)** catch, `$25,934.57` prevented, `0/1` travel FP saving `$1,850.00`, and **`213,200`** max Meko Cloud compressed tokens saved.)*

---

### 2026 Frontier Defenses & Enterprise V3.5 Workbench
- **TMA-NM Provenance Firewall:** HMAC-SHA256 write-time origin tagging (`SYSTEM_VERIFIED` AAL2 Control Plane vs. `INJECTION_SUSPECT` AAL1 Quarantine Plane) defeats zero-keyword executive concierge framing.
- **APP Speed-Bump + Zero-PII Bank A <-> B Consortium:** Halts coerced victims holding real passkeys via 180s cognitive cooling-off (`APP-G-03`) and blocks cross-bank mule relays (`0.99 BLOCK`) using salted HMAC tokens without exposing customer PII (`APP-G-04`).
- **AP2 + Visa TAP (RFC 9421) KYA Mandates & Deepfake Voice Shield:** Cryptographic 5-point mandate enforcement against DOM prompt-injected AI shopping agents (`KYA-H-01`) plus Out-of-Band `AAL3` voice checks.
- **Enterprise Console (`ui_server.py` + React 19 + TS):** Live SSE Multi-Agent Pipeline Waterfall, SVG Risk Trajectory & 48h Fraud-Ring Tooltips, What-If Counterfactuals, Interactive Policy Threshold Simulator, WCAG 2.1 AA contrast, and 60s guided demo mode.

---

### Shared Memory Track Highlight ($1,000 Award)
On Day 1 (`ATO-A-01`), Login, Device, and Support agents write isolated risk fragments into `fraud-live-signals`. `RiskOrchestrator` synthesizes those cross-channel hints to stop payout at **Step 6 (`4` steps early)**. Clicking **Seal & Approve Verdict** fires **Trace & Resume**, runs `0/8`-FP shadow regression + YugabyteDB AMP validation, and promotes the generalized attack signature into `fraud-confirmed-patterns`—stopping the attacker autonomously on **Step 1 (`8.0` steps early)** when striking brand-new account `ACCT-1007` in Week 2 (`ATO-B-01`).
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

# 2. Run verified 2,600-event Dual A/B Benchmark & Backend Tests (21 passed)
python3 run_eval.py --compare
pytest -q

# 3. Build & Launch Enterprise V3.5 Console (React 19 + TypeScript + FastAPI)
cd frontend && npm install && npm test -- --run && npm run build && cd ..
python3 ui_server.py --port 8088
# Open http://127.0.0.1:8088/

# 4. (Optional) Live Meko Cloud + Self-Learning Boost + YugabyteDB Aeon + Outbound MCP
python3 scripts/verify_meko_live.py --boost-selflearning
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
- **Title:** *Practical multi-datapack shared memory & self-learning loop for multi-agent workflows*
- **What do you like best about Meko?**
  > Meko cleanly separates short-lived cross-agent signals (`fraud-live-signals`) from vetted long-term patterns (`fraud-confirmed-patterns`) while pairing context retrieval directly with Knowledge Base documents, traceable agent conversations (`conversation_add_message` / Trace & Resume), and token-compression telemetry (`track_token_usage`). The MCP HTTP interface and built-in Self-Learning verification API made it straightforward to measure and iteratively improve retrieval quality (we lifted live search quality from 5% to 55% in the 1-day window) without flooding LLM prompts with raw SQL rows.
- **What do you dislike / what could be improved?**
  > In high-throughput real-time scoring loops, synchronous MCP HTTP round-trips can add tail latency, so production architectures benefit from pairing Meko with a fast local in-memory cache (`HotContextCache`) and asynchronous background sync. Clearer local mock/sandbox fixtures and faster Self-Learning re-indexing latency would make iterative testing even smoother.
- **What problem are you solving with Meko?**
  > Building MEKOSUN, a multi-agent fraud defense system uniting Meko Cloud and YugabyteDB (`YSQL` + `pgvector`) to remember attackers across login, device, support, wire, and AI-commerce channels—achieving 100% autonomous pre-takeover catch on our 2,600-event evaluation with 0% false declines on legitimate travel notes.
