# Innovation Strategy, USP & MVP Roadmap — ContextCon Challenge 03

> **Project:** *Remember the Attacker* — Multi-Agent Fraud Detection on [Meko](https://mekodata.ai/) + [YugabyteDB](https://www.yugabyte.com/yugabytedb/)
> **Hackathon:** [ContextCon: Remember Everything](https://www.hackerearth.com/lp/challenges/contextcon) (Submissions due Jan 17, 2027)
> **Strategic Goal:** Maximize **Use of Meko (30%)**, **Impact & Usefulness (25%)**, **Technical Execution (20%)**, and **Innovation (15%)**, while directly targeting the **$1,000 Best Use of Shared Memory** special award.

---

## 1. Unique Selling Proposition (USP)

> **One-Line USP:** *The first **neuro-symbolic immune system for financial fraud**—combining YugabyteDB's distributed SQL + `pgvector` precision with Meko's two-tier collective memory to catch repeat attackers on Step 1, cut token costs in half, and drop legitimate traveler false positives to zero.*

### Why This Stands Out Against Typical Hackathon Submissions

| Approach | Fatal Flaw | How Our Meko + YugabyteDB Design Solves It |
| :--- | :--- | :--- |
| **Pure LLM / RAG Fraud Demos** | Stuff raw event logs into prompts (hitting the Retrieval Quality Paradox), burn tokens, and fail at exact cross-account SQL joins. | **92% noise filtering** in YugabyteDB (`raw_events` stays in Postgres; only 160 distilled signals enter Meko), cutting tokens by **49.8%**. |
| **Traditional Rules / SQL Engines** | Cannot read unstructured support tickets (e.g., a customer announcing Tokyo travel) or produce human-readable multi-agent reasoning traces. | **Symmetric memory** lets `support-detector` save verified customer intent once so `tx-detector` recalls it automatically (`0%` travel false positives vs. `83.3%` baseline). |
| **Single-Datapack Agent Memory** | Mixes unverified alerts with confirmed threat intelligence, risking memory poisoning and runaway false blocks. | **Two-tier governed datapacks** separate live signals (`fraud-live-signals`) from human-promoted TTPs (`fraud-confirmed-patterns` via one-way `memory_promote`). |

---

## 2. Six Core Innovations

### Innovation 1: Biological Immune-System Memory (Innate vs. Adaptive Context)
Rather than treating memory as a flat dump, our architecture mirrors an immune system across two governed Meko datapacks:
* **Innate Layer (`fraud-live-signals`):** Fast cross-channel correlation within an active incident. When `auth-detector` and `device-detector` independently see weak anomalies on `ACCT-1001`, Meko links them at Step 6 (`ATO-A-01`)—stopping the takeover **4 steps before** the $5,377.70 wire.
* **Adaptive Layer (`fraud-confirmed-patterns`):** Human-gated `memory_promote` converts confirmed Week-1 attacks into institutional immunity. On Day 8 (`ATO-B-01`), a brand-new account (`ACCT-1007`) is protected on **Step 1 (8 steps before payout)** because `risk-orchestrator` immediately recognizes the promoted `ASN-4134` + `headless_chrome_linux` TTP.

### Innovation 2: Symmetric Memory (Remembering Benign Intent, Not Just Attackers)
Almost every fraud system only tracks negative indicators. In retail banking, **false declines on high-value customers** (such as blocking a card at an overseas hotel) often cost more in churn than fraud losses.
* By having `support-detector` persist verified travel notices into `fraud-live-signals` and having `tx-detector` recall them (`travel_exemption=True`), we prove collective memory improves **both** security (**0% → 85.7%** pre-takeover catch rate) and customer experience (**83.3% → 0.0%** travel false positives).

### Innovation 3: Neuro-Symbolic Hybrid Context (Postgres Inside the Context)
Directly satisfies the **30% Use of Meko** rubric (*"Blending the use of data infrastructure, Postgres inside the context"*):
* **Symbolic / Structured Layer (YugabyteDB `YSQL` + `pgvector` HNSW):** Deterministic account baselines, sub-millisecond cross-account fraud-ring joins (`idx_raw_events_device`, `idx_raw_events_benef`), and distributed vector similarity over behavioral kill-chains (`attack_embeddings`).
* **Neural / Semantic Layer (Meko MCP):** Natural-language cross-agent memory, hybrid retrieval (`context_search`), fraud playbook RAG, conversation traces, and SAR artifacts.

### Innovation 4: Zero-Trust Single-Channel Guardrail (`SINGLE_CHANNEL_CAP = 0.62`)
No single channel agent is permitted to unilaterally auto-block an account on ambiguous non-payout signals (`0.62 < 0.72` block threshold). Every pre-payout `BLOCK` requires **corroborated evidence**—either 2+ distinct agents in `fraud-live-signals`, a promoted TTP hit in `fraud-confirmed-patterns`, or a confirmed YugabyteDB fraud-ring overlap. This turns multi-agent collaboration from a buzzword into a mathematical safety invariant.

### Innovation 5: Regulatory-Grade SAR Artifacts & 2-Minute Auditability
Every `BLOCK` decision atomically persists:
1. A structured **Suspicious Activity Report (SAR) evidence bundle** via Meko `artifact_put` (containing all recalled live signals, matched promoted TTPs, and exact risk math).
2. A linked audit row in YugabyteDB (`fraud_decisions`) storing both `meko_conversation_id` and `meko_artifact_hash`.
Any compliance analyst or hackathon judge can trace a block from input event to final rationale in under 2 minutes—aligning directly with EU AI Act and FinCEN explainability mandates.

### Innovation 6: Self-Learning Playbook Gap Loop (V1.5 Differentiator)
Leverages Meko's native 5-step self-learning loop (*Search → Score → Explain → Ask → Ingest*): whenever `context_search` returns low relevance (`< 0.45`) on an unfamiliar attack pattern (e.g., SIM-swap or crypto on-ramp drain), the Risk Engine emits a **Playbook Gap Alert**, prompting an analyst to ingest a new rule into the Knowledge Base so subsequent agents catch that vector automatically.

---

## 3. Scoped MVP vs. High-Impact Polish & V2 Roadmap

### Tier 1: Core MVP (Complete & Verified Today)
Everything required to satisfy 100% of Challenge 03 deliverables and prove the quantitative A/B lift:
* **Synthetic 2,000-Event Benchmark (`generate_synthetic_dataset.py`):** Deterministic 14-day stream across 120 accounts covering Slow-Burn ATOs, Repeat Attackers, Cross-Account Fraud Rings, and Benign Travel Traps, plus `seed_yugabytedb.sql`.
* **YugabyteDB Stack (`schema.sql` + `docker-compose.yml`):** Local YugabyteDB with `pgvector` HNSW and automatic `yugabytedb-init` seeding.
* **4 Specialist Agents + Risk Orchestrator (`src/agents.py`, `src/meko_client.py`, `src/yb_store.py`):** Full Meko MCP tool coverage (`memory_add`, `context_search`, `memory_promote`, `conversation_create`, `conversation_add_message`, `artifact_put`, `track_token_usage`) with both live and deterministic offline mock backends.
* **Verified A/B Evaluation (`run_eval.py` → `data/eval_report.json`):** Reproducible scorecard and 3 complete trace walkthroughs (`ATO-A-01`, `ATO-B-01`, `FP-TRAVEL-01`).

### Tier 2: High-Impact V1.5 Polish (Recommended Before Jan 17, 2027 Submission)
Focused upgrades that dramatically boost **Presentation (10%)**, **Execution (20%)**, and **Innovation (15%)** without risking scope creep:
1. **Live Meko Cloud + Local YugabyteDB Proof Run:** Execute `--compare --live` against your Meko Cloud account and capture real Meko Portal trace screenshots (`fraud-live-signals`, `fraud-confirmed-patterns`, and per-turn token costs).
2. **Interactive Analyst & Audit Replay UI (Single-File Streamlit or FastAPI Web App):**
   * **Split-Screen Live Replay:** Watch Baseline vs. Meko side-by-side on `ATO-A-01`, `ATO-B-01`, and `FP-TRAVEL-01` as events arrive.
   * **One-Click Analyst Promotion:** Inspect a blocked Week-1 incident and click **"Promote TTP to Institutional Memory"** (calling `memory_promote`), then immediately replay Day 8 (`ATO-B-01`) to watch Step-1 blocking live.
   * **2-Minute SAR Audit Drawer:** Click any blocked account to view the Meko artifact JSON, recalled memories, and YugabyteDB SQL ring links.
3. **Live `pgvector` Behavioral Embeddings:** Populate `attack_embeddings` in YugabyteDB with 384-dimensional embeddings of confirmed Week-1 attack narratives and execute real hybrid `SQL + vector_cosine_ops` queries from `tx-detector`.
4. **Knowledge Base Playbook Seeding:** Upload a concise `fraud_playbooks.md` (PSD2 SCA rules, ATO kill-chain policy, travel exemption rules) to `fraud-live-signals` via `knowledgebase_upload_document` so every Meko primitive—including RAG Knowledge Base—is visibly active.

### Tier 3: V2 Post-Hackathon Vision (Mention in Closing Slide)
* **Multi-Bank SaaS Isolation with [YugabyteDB AMP](https://www.yugabyte.com/amp/):** Scale-to-zero isolated PostgreSQL database per bank/tenant alongside per-tenant Meko datapacks.
* **Human-in-the-Loop Trace & Resume:** Pause high-value wire transfers mid-trace for analyst verification and resume the exact agent state upon approval.
* **Cross-Institution Federated Threat Sharing:** Anonymized, promoted TTP datapacks shared across consortium banks with role-based access control.
