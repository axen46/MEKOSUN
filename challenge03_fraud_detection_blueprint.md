# ContextCon Challenge 03: Agentic Fraud Detection (*Remember the Attacker*) — Architecture & Implementation Blueprint

> **Hackathon:** [ContextCon: Remember Everything](https://www.hackerearth.com/lp/challenges/contextcon) (Presented by Yugabyte on HackerEarth · Submissions due Jan 17, 2027)
> **Target Track:** Challenge 03 — Agentic Fraud Detection (*Remember the Attacker*)
> **Judging Alignment:** Maximizes **Use of Meko (30%)** by exercising all six Meko primitives (conversations, memory, learnings, knowledge base, artifacts, decision traces) + **YugabyteDB (YSQL + `pgvector`)**, while targeting the **$1,000 Best Use of Shared Memory** special award.

---

## 1. System Architecture (Meko + YugabyteDB)

The core design principle is **separation of concerns**:
* **[YugabyteDB](https://www.yugabyte.com/blog/multi-agent-ai-with-yugabytedb-vector/) (`YSQL` + `pgvector`)** stores high-volume raw events (~2,000+ events), account baselines, entity-link joins (shared devices/beneficiaries), and behavioral sequence embeddings.
* **[Meko](https://docs.mekodata.ai/)** stores *only* distilled risk signals, fraud playbooks, cross-agent incident conversations, regulatory audit artifacts, and end-to-end decision traces—keeping LLM prompt sizes small and staying well within [Meko Free-tier quotas](https://mekodata.ai/pricing/) (1,000 conversations and 10,000 retrievals/month).

```mermaid
flowchart LR
    ES["Event Stream\n(Login · Device · Support · Tx)"] -->|Ingest| YB[("YugabyteDB\n(YSQL + pgvector HNSW)")]
    ES --> CA["4 Channel Agents\n(Auth · Device · Support · Tx)"]
    CA <-->|MCP: context_search / memory_add| MK[("Meko Context Engine\n(2 Governed Datapacks)")]
    CA -->|Risk Signals| RE["Risk Engine\n(Allow · Step-Up · Block)"]
    YB -->|Velocity & Vector Match| RE
    RE -->|Decisions + Artifacts| AR["Audit & Review UI\n(Traces + memory_promote)"]
    MK -->|Decision Traces| AR
```

### Agent Roles & Coordination Loop

| Agent | `agent_id` | Responsibilities | Meko & YugabyteDB Calls |
| :--- | :--- | :--- | :--- |
| **Login / Auth Agent** | `auth-detector` | Detects credential stuffing bursts, impossible travel, and anomalous ASN/VPN logins against account baselines. | Reads baseline from YugabyteDB (`accounts`); writes anomalous risk signals via `memory_add` to `fraud-live-signals`. |
| **Device / Session Agent** | `device-detector` | Flags new device fingerprints, headless/emulator indicators, and cross-account device sharing. | Runs YugabyteDB SQL join on `raw_events.device_hash`; queries `fraud-confirmed-patterns` via `context_search`. |
| **Support / Reset Agent** | `support-detector` | Monitors password resets, MFA disable requests, and urgent email/phone changes; also captures legitimate travel notices. | Calls `context_search` on `fraud-live-signals` to recall prior Auth/Device signals before approving resets. |
| **Transaction Agent** | `tx-detector` | Spots micro-test charges ($1–$5), sudden high-value transfers, and new mule beneficiaries. | Runs hybrid SQL + `pgvector` HNSW similarity lookup in YugabyteDB (`attack_embeddings`); checks Meko for travel notices or active ATO signals. |
| **Risk Engine (Orchestrator)** | `risk-orchestrator` | Triggered when any channel agent emits a risk score `>= 0.45`; synthesizes cross-agent evidence into `ALLOW`, `STEP_UP`, or `BLOCK`. | Calls `context_search` across both datapacks, logs reasoning turn via `conversation_add_message`, records tokens via `track_token_usage`, and saves a SAR/audit bundle via `artifact_put` ([Meko MCP Reference](https://mewcp.com/mcp/meko-mcp)). |

---

## 2. Meko Datapack Layout (2 Governed Workspaces)

Challenge 03 explicitly specifies separating raw risk signals from confirmed fraud patterns ([ContextCon](https://www.hackerearth.com/lp/challenges/contextcon)). Both datapacks are accessed over Meko's single remote MCP endpoint (`https://mcp.mekodata.ai/mcp`):

| Datapack | Purpose | Meko Primitives & Exact MCP Tools | Access & Governance |
| :--- | :--- | :--- | :--- |
| **`fraud-live-signals`** | Active per-account cross-channel risk signals and ongoing incident investigations. | • **Memory (`memory_add`, `memory_search`):** Distilled risk signals only (never benign events), tagged with `account_id`, `device_hash`, `asn`, and kill-chain stage.<br>• **Conversations (`conversation_create`, `conversation_add_message`):** One thread per incident (`inc:<account_id>:<day>`) linking all agent turns into a single trace.<br>• **Knowledge Base (`knowledgebase_upload_document`):** Fraud playbooks, PSD2/SCA rules, and step-up threshold policies.<br>• **Artifacts (`artifact_put`, `artifact_get`):** Structured JSON/Markdown SAR evidence bundles per blocked takeover.<br>• **Token Tracking (`track_token_usage`):** Per-turn token accounting for A/B efficiency metrics. | Read/Write for all 4 channel agents + Risk Engine. |
| **`fraud-confirmed-patterns`** | Verified attacker TTPs, fraud-ring signatures, and validated false-positive rules shared across accounts. | • **Promoted Learnings (`memory_promote`):** One-way analyst promotion of confirmed attack patterns from private/incident memory into shared institutional knowledge ([Meko Memory Docs](https://docs.mekodata.ai/concepts/memory/)).<br>• **Knowledge Base:** Historical incident post-mortems and confirmed ATO playbooks.<br>• **Hybrid Retrieval (`context_search`):** Semantic + keyword + entity-boosted recall when a new account exhibits a previously seen attack chain. | Read-only for channel agents; Maintainer/Analyst role required for `memory_promote`. |

> **SQL Integration Note:** Because Meko's published MCP surface does not expose raw SQL execution directly to agents ([Meko MCP Reference](https://agentman.ai/agentskills/connections/mcp-server/meko)), expose YugabyteDB queries through 3 lightweight local Python/MCP tools alongside Meko MCP:
> 1. `yb_get_account_baseline(account_id)`
> 2. `yb_find_shared_entities(device_hash, beneficiary_id)`
> 3. `yb_vector_match_sequence(embedding, limit=5)`

---

## 3. YugabyteDB Schema (`YSQL` + `pgvector`)

Deploy locally via Docker (`yugabyted`) or on [YugabyteDB Aeon](https://docs.yugabyte.com/stable/yugabyte-cloud/) (free tier up to 2 vCPU). This schema combines distributed relational OLTP with distributed `pgvector` HNSW indexing ([YugabyteDB pgvector Docs](https://docs.yugabyte.com/stable/additional-features/pg-extensions/extension-pgvector/)).

```sql
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Account behavioral baselines
CREATE TABLE accounts (
    account_id      TEXT PRIMARY KEY,
    home_country    TEXT NOT NULL,
    home_asn        TEXT NOT NULL,
    avg_tx_amount   NUMERIC(12,2) NOT NULL,
    trusted_devices TEXT[] NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT now()
);

-- 2. Full ~2,000-event multi-channel stream (kept in YugabyteDB, NOT stuffed into Meko)
CREATE TABLE raw_events (
    event_id        BIGSERIAL PRIMARY KEY,
    event_ts        TIMESTAMPTZ NOT NULL,
    account_id      TEXT NOT NULL REFERENCES accounts(account_id),
    channel         TEXT NOT NULL CHECK (channel IN ('login','device','support','transaction')),
    device_hash     TEXT,
    ip_asn          TEXT,
    geo_country     TEXT,
    amount          NUMERIC(12,2),
    beneficiary_id  TEXT,
    payload         JSONB NOT NULL,
    is_attack_gt    BOOLEAN DEFAULT FALSE,   -- ground-truth label for evaluation only
    campaign_id     TEXT                      -- ground-truth campaign ID for evaluation only
);
CREATE INDEX idx_raw_events_acct_ts ON raw_events (account_id, event_ts DESC);
CREATE INDEX idx_raw_events_device  ON raw_events (device_hash);
CREATE INDEX idx_raw_events_benef   ON raw_events (beneficiary_id);

-- 3. Behavioral sequence embeddings for hybrid SQL + pgvector matching
CREATE TABLE attack_embeddings (
    pattern_id      TEXT PRIMARY KEY,
    summary         TEXT NOT NULL,
    attack_type     TEXT NOT NULL,
    confirmed       BOOLEAN DEFAULT FALSE,
    embedding       VECTOR(384),             -- e.g., all-MiniLM-L6-v2 or OpenAI small
    created_at      TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX idx_attack_emb_hnsw ON attack_embeddings
    USING hnsw (embedding vector_cosine_ops);

-- 4. Decision ledger linked directly to Meko traces & artifacts
CREATE TABLE fraud_decisions (
    decision_id           BIGSERIAL PRIMARY KEY,
    account_id            TEXT NOT NULL,
    trigger_event_id      BIGINT REFERENCES raw_events(event_id),
    action                TEXT NOT NULL CHECK (action IN ('ALLOW','STEP_UP','BLOCK')),
    risk_score            NUMERIC(4,3) NOT NULL,
    meko_conversation_id  TEXT,
    meko_artifact_hash    TEXT,
    reasoning_summary     TEXT,
    decided_at            TIMESTAMPTZ DEFAULT now()
);
```

---

## 4. Synthetic Dataset Plan (~2,000 Events)

Generate a deterministic, seed-reproducible **2,000-event JSONL/CSV stream** across **120 synthetic accounts** spanning **14 simulated days**. Keep benign background traffic in YugabyteDB and write only risk signals (~150–180 memories total) into Meko.

| Cohort | Event Count | Structure & Purpose | Expected Agent + Meko Behavior |
| :--- | :--- | :--- | :--- |
| **Benign Background Traffic** | ~1,800 events (90%) | Normal logins from `home_asn`, trusted devices, routine purchases near `avg_tx_amount`, and standard billing support tickets. | Fast-path `ALLOW` via YugabyteDB baseline check; **0 memories written** to Meko (proves noise filtering). |
| **Archetype A: Slow-Burn ATO** *(6 campaigns)* | ~60 events (10/campaign) | 1) Credential stuffing burst → 2) 4h delay → 3) New ASN/device login → 4) Support ticket requesting MFA reset → 5) $1.50 test charge → 6) $4,500 wire transfer. | Siloed agents miss Steps 1–4. With Meko, `support-detector` recalls `auth-detector` + `device-detector` signals and triggers `BLOCK` at **Step 4** (2 steps before payout). |
| **Archetype B: Repeat Attacker** *(5 campaigns, Days 8–14)* | ~45 events | Reuses the same attacker TTP (headless browser + ASN-4134 + urgent email change + micro-test) on **brand-new accounts** after Archetype A is promoted to `fraud-confirmed-patterns`. | Agents query `fraud-confirmed-patterns` via `context_search` and trigger `STEP_UP` / `BLOCK` at **Step 2–3**—proving collective learning across incidents. |
| **Archetype C: Cross-Account Fraud Ring** *(4 rings, 3–4 accounts each)* | ~55 events | Separate accounts with normal-looking individual logins that share a single `device_hash` or mule `beneficiary_id` across 48 hours. | YugabyteDB `idx_raw_events_device` / `idx_raw_events_benef` surfaces the link; Meko shares the ring alert across all linked accounts immediately. |
| **Archetype D: Benign False-Positive Traps** *(6 scenarios)* | ~40 events | Legitimate user opens a support ticket noting upcoming travel to Japan, then logs in from Tokyo on a new phone and buys a $1,800 hotel stay. | `tx-detector` checks Meko memory, finds the verified travel notice from `support-detector`, and issues `ALLOW` (or low-friction `STEP_UP`) instead of a false `BLOCK`. |

---

## 5. Evaluation & Demo Checklist (Aligned to Judging Rubric)

Run the exact same 2,000-event stream in two modes and report the A/B comparison in your README and under-5-minute demo video:

1. **Run 1 — Siloed Baseline:** Same 4 channel agents and YugabyteDB queries, but Meko shared memory disabled (each agent only sees its own channel).
2. **Run 2 — Meko Collective Memory:** Full 2-datapack architecture with `memory_promote` executed between Days 1–7 and Days 8–14.

### Metrics to Report
* **Pre-takeover catch rate:** Percentage of planted ATOs stopped *before* the final transfer step.
* **Average steps early:** How many steps prior to the final payout each takeover was caught (Meko vs. Siloed Baseline).
* **False positive rate:** Number of Archetype D legitimate travel/edge-case scenarios incorrectly blocked.
* **Token cost per incident:** Measured directly via Meko's `track_token_usage`.

### Required Trace Walkthroughs (3+)
1. **Slow-Burn ATO Block (Archetype A):** Show `auth-detector`, `device-detector`, and `support-detector` signals converging in `fraud-live-signals` to stop the takeover before the wire transfer.
2. **Repeat-Attacker Early Catch (Archetype B):** Show `memory_promote` moving an Archetype A pattern into `fraud-confirmed-patterns`, and a Day 9 agent citing that promoted learning to catch a brand-new account takeover 1–2 steps earlier.
3. **False-Positive Avoided (Archetype D):** Show `tx-detector` recalling a travel notice saved by `support-detector` to allow a legitimate overseas hotel charge.
