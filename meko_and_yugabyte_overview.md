# Meko & Yugabyte: Company & Product Research

> **Note on `cloud.mekodata.ai/onboarding`:** The [Meko Cloud](https://cloud.mekodata.ai/) onboarding endpoint (`https://cloud.mekodata.ai/onboarding`) is gated behind user authentication (Google/LinkedIn/email sign-in). This report synthesizes all publicly available information from [Meko](https://mekodata.ai/), [Meko Docs](https://docs.mekodata.ai/), the [yugabyte/meko GitHub repository](https://github.com/yugabyte/meko), and [Yugabyte](https://www.yugabyte.com/about/).

---

## 1. Yugabyte (Company Overview)

[Yugabyte](https://www.yugabyte.com/about/) is a Sunnyvale, California–based distributed database company founded in February 2016 by three former Facebook engineers—**Kannan Muthukkaruppan** (Co-Founder & Co-CEO), **Karthik Ranganathan** (Co-Founder & Co-CEO), and **Mikhail Bautin**—who previously built and operated [Apache Cassandra](https://en.wikipedia.org/wiki/YugabyteDB) and [Apache HBase](https://en.wikipedia.org/wiki/YugabyteDB) at Facebook for workloads such as Facebook Messenger and Facebook's Operational Data Store.

* **Name Origin:** Combines the Sanskrit word *"yuga"* (meaning "era") with *"byte"* (data), symbolizing data that endures without limits ([About Yugabyte](https://www.yugabyte.com/about/)).
* **Open-Source Commitment:** In July 2019, Yugabyte open-sourced its previously commercial database features under the **Apache 2.0 license** ([About Yugabyte](https://www.yugabyte.com/about/)).
* **Funding & Valuation:** Yugabyte has raised over **$290M+ in total funding**, including a [$188M Series C in 2021](https://www.yugabyte.com/blog/yugabyte-raises-188-million-series-c-to-make-distributed-sql-ubiquitous/) at a valuation exceeding **$1.3B**, backed by investors including Lightspeed Venture Partners, Sapphire Ventures, Dell Technologies Capital, 8VC, Alkeon Capital Management, Meritech Capital, Wells Fargo, and Wipro Ventures ([About Yugabyte](https://www.yugabyte.com/about/)).
* **Enterprise Adoption:** Deployed in 100+ countries with 10.7k+ GitHub stars and 11,000+ community members, serving customers such as Fiserv, Kroger, GM, Rakuten, Admiral, Netskope, Scout24, Temenos, Narvar, Tokopedia, and Mindgate ([About Yugabyte](https://www.yugabyte.com/about/), [YugabyteDB](https://www.yugabyte.com/yugabytedb/)).

---

## 2. Yugabyte Product Portfolio

### 2.1 Core Database & Deployment Options

| Product | Description | Management & Location | License / Pricing | Source |
| :--- | :--- | :--- | :--- | :--- |
| **YugabyteDB (OSS)** | Distributed, PostgreSQL-compatible SQL database with Raft consensus, ACID transactions, horizontal scaling, and multi-API support (`YSQL` for PostgreSQL, `YCQL` for Cassandra-inspired workloads). | Self-managed & orchestrated in your data center, VMs, containers, Kubernetes, or cloud. | Free, 100% open source (Apache 2.0). | [YugabyteDB](https://www.yugabyte.com/yugabytedb/), [Compare Products](https://www.yugabyte.com/compare-products/) |
| **YugabyteDB Aeon** | Fully managed Database-as-a-Service (DBaaS), formerly *YugabyteDB Managed*, running across AWS, Azure, and GCP (65+ global regions) with 99.99% SLA; also available as **Aeon BYOC** (Bring Your Own Cloud). | Managed by Yugabyte (or shared responsibility in BYOC). | Free tier up to 2 vCPU; Standard from $125/vCPU/mo; Professional from $167/vCPU/mo; Enterprise custom. | [YugabyteDB Aeon Docs](https://docs.yugabyte.com/stable/yugabyte-cloud/), [Pricing](https://www.yugabyte.com/pricing/) |
| **YugabyteDB Anywhere** | Self-managed private DBaaS orchestration control plane for deploying and operating YugabyteDB clusters ("universes") across on-prem VMs/bare metal, public clouds (AWS, Azure, GCP, OCI), and Kubernetes, with xCluster DR and rolling upgrades. | Managed by you with Yugabyte orchestration software. | Commercial subscription. | [YugabyteDB Anywhere Docs](https://docs.yugabyte.com/stable/yugabyte-platform/yba-overview/), [Compare Products](https://www.yugabyte.com/compare-products/) |

#### Key YugabyteDB Technical Capabilities
* **Architecture:** Reuses the upper half of PostgreSQL for wire compatibility (`YSQL`) atop a distributed, Raft-replicated transactional storage layer ([YugabyteDB](https://www.yugabyte.com/yugabytedb/)).
* **Resilience & Geo-Distribution:** Automatic ~3-second failover (RTO) and zero RPO via Raft consensus, active-active multi-region/multi-cloud clusters, xCluster asynchronous replication, and row-level geo-partitioning for GDPR/data sovereignty ([User Types](https://www.yugabyte.com/user-types/), [Compare Products](https://www.yugabyte.com/compare-products/)).
* **Built-in Connection Manager:** Server-side connection pooling that multiplexes thousands of bursty client/agent connections onto a small backend pool without external PgBouncer ([YugabyteDB](https://www.yugabyte.com/yugabytedb/), [YugabyteDB 2026.1 Blog](https://www.yugabyte.com/blog/a-postgresql-database-for-every-agent/)).
* **AI & Vector Search (`pgvector` + HNSW + USearch):** Distributes vector indexes across cluster nodes using a Vector LSM abstraction and USearch; benchmarked on 1 billion 96-dimensional vectors (Deep1B) with 96.56% recall and sub-second query latency, supporting hybrid SQL + vector similarity queries ([Semantic AI Search](https://www.yugabyte.com/blog/semantic-ai-search-with-vector-databases/), [pgvector Docs](https://docs.yugabyte.com/stable/additional-features/pg-extensions/extension-pgvector/)).

---

### 2.2 Ecosystem & Agentic Infrastructure Products

* **[YugabyteDB Voyager](https://www.yugabyte.com/blog/simplify-database-migration-voyager/):** Free, 100% open-source end-to-end database migration engine supporting schema assessment, schema conversion, and live data migration (with fall-forward/fall-back) from Oracle, PostgreSQL, MySQL, SQL Server, Amazon Aurora, and Azure Database for PostgreSQL to any YugabyteDB deployment.
* **[YugabyteDB AMP (Agentic Multitenant Postgres)](https://www.yugabyte.com/amp/):** Introduced alongside YugabyteDB 2026.1, AMP is a serverless, scale-to-zero multitenant PostgreSQL tier designed for fleets of AI agents ([AMP Blog](https://www.yugabyte.com/blog/a-postgresql-database-for-every-agent/)).
  * **True Per-Agent Isolation:** Uses Enhanced Colocation to pack hundreds of isolated PostgreSQL databases (each with its own WAL, pages, and generation-fenced single writer) onto shared distributed infrastructure at fractional-core cost, with zero-copy thin cloning/branching and Resource Governance quotas ([YugabyteDB AMP](https://www.yugabyte.com/amp/)).
  * **Four Built-in Operational Agents:** **YugabyteDB Architect** (setup/provisioning), **YugabyteDB Voyager** (migrations), **YugabyteDB Perf Advisor** (troubleshooting & performance tuning), and **YugabyteDB Nexus** (external connectors, event streams, and BI tools), all logging actions via Meko decision traces ([YugabyteDB AMP](https://www.yugabyte.com/amp/), [AMP Blog](https://www.yugabyte.com/blog/a-postgresql-database-for-every-agent/)).
  * **No-Migration Upgrade Path:** Workloads can graduate seamlessly from serverless AMP to dedicated [YugabyteDB YSQL](https://www.yugabyte.com/latest-release/) without application rewrites.
* **[Meko (YugabyteDB Meko)](https://mekodata.ai/):** Yugabyte's agent-native context engine and data layer for multi-agent applications (detailed in Section 3).

---

## 3. Meko by YugabyteDB (Deep Dive)

Launched in May 2026 by Yugabyte ([Discover Meko Blog](https://www.yugabyte.com/blog/meko-data-infrastructure-for-agents-that-work-and-learn-together/)) and open-sourced under the **Apache 2.0 license** ([GitHub: yugabyte/meko](https://github.com/yugabyte/meko)), **Meko** is *"The Context Engine for Agentic Applications"*—a vendor-neutral, MCP-native data layer that replaces stitched-together databases, vector stores, RAG pipelines, memory layers, and conversation stores.

### 3.1 Core Problem Solved
1. **Retrieval Quality Paradox:** Too little context forces LLMs to guess; too much dilutes accuracy while inflating token costs ([Meko](https://mekodata.ai/)).
2. **Context Silos:** Memory built into Claude, ChatGPT, or Gemini is locked inside a single vendor or agent session ([Meko Docs](https://docs.mekodata.ai/)).
3. **Agent Handoff Failure:** When work passes between agents (or back to a human), raw reasoning, assumptions, and intermediate decisions are lost ([Discover Meko Blog](https://www.yugabyte.com/blog/meko-data-infrastructure-for-agents-that-work-and-learn-together/)).

### 3.2 Architecture: The Datapack & Four Core Stores
A **Datapack** is Meko's unit of isolation and sharing, backed by [YugabyteDB](https://www.yugabyte.com/blog/meko-data-infrastructure-for-agents-that-work-and-learn-together/) (supporting relational, vector, full-text, document, and graph queries in one PostgreSQL-compatible database) and exposed via a single remote MCP endpoint (`https://mcp.mekodata.ai/mcp`), REST API, and SQL ([Meko](https://mekodata.ai/), [Meko Docs](https://docs.mekodata.ai/)).

| Datapack Component | Purpose & Behavior | Source |
| :--- | :--- | :--- |
| **Memory** | Covers five agent memory types: working, episodic, semantic, procedural, and shared. Ships with `mem0` by default (pluggable) and runs entity extraction/graph updates inside the data layer. Private memories can be one-way promoted (`memory_promote` or Learnings tab) into team-wide shared knowledge. | [Discover Meko](https://www.yugabyte.com/blog/meko-data-infrastructure-for-agents-that-work-and-learn-together/), [Jev Code Review Blog](https://www.yugabyte.com/blog/how-jev-uses-meko-to-make-code-review-feedback-stick/) |
| **Knowledge** | Automated RAG pipeline over uploaded documents (PDF, Markdown, text, JSON, CSV, XML, HTML) and SQL/live feeds, using hybrid search (semantic + keyword) with cross-encoder reranking. | [GitHub: yugabyte/meko](https://github.com/yugabyte/meko), [Discover Meko](https://www.yugabyte.com/blog/meko-data-infrastructure-for-agents-that-work-and-learn-together/) |
| **Conversations** | Full verbatim interaction history with automatic 3-tier storage: hot in YugabyteDB (ms latency) → warm in S3 object storage → long-lived queryable summaries. | [Discover Meko](https://www.yugabyte.com/blog/meko-data-infrastructure-for-agents-that-work-and-learn-together/) |
| **Decision Traces** | End-to-end chain of thought behind every reply: prompt, plan, tool calls, reasoning, token cost, and resulting memory/knowledge updates—built for debugging, resumability, and EU AI Act auditability. | [Discover Meko](https://www.yugabyte.com/blog/meko-data-infrastructure-for-agents-that-work-and-learn-together/), [Meko Docs](https://docs.mekodata.ai/) |
| **Artifacts** | Content-addressed files stored and returned whole across agent handoffs without pasting contents back into prompts. | [Meko Docs](https://docs.mekodata.ai/), [GitHub: yugabyte/meko](https://github.com/yugabyte/meko) |

### 3.3 The 5-Step Self-Learning Loop
Meko measures retrieval quality on every query ([Meko](https://mekodata.ai/)):
1. **Search:** Agents or users query the datapack (`context_search`).
2. **Score:** Each result receives a `0` to `1` relevance score.
3. **Explain:** Low-scoring searches are analyzed for what fell short.
4. **Ask:** Gaps surface as a concrete list of missing information in the Self-learning tab.
5. **Ingest:** Missing facts/docs are added once; subsequent searches start smarter.

### 3.4 Product Surfaces, Tools & Extensions
* **Meko Cloud (`cloud.mekodata.ai`):** Managed multi-tenant service with remote MCP endpoint (`https://mcp.mekodata.ai/mcp`), OAuth / Bearer API key auth, **WorkbenchLM** (in-portal chat with Meko tool use), and **Labs** (interactive browser demos) ([Meko Docs](https://docs.mekodata.ai/), [Meko Pricing](https://mekodata.ai/pricing/)).
* **Meko Local (`meko` / `meko-cli`):** Single binary for Apple Silicon macOS (14+) and Linux (x64/arm64), storing data under `~/.meko`, serving local MCP, REST API (`127.0.0.1:7777`), and a no-login Web UI (`meko ui`) with local embedding and cross-encoder reranking—with optional `meko cloud-link` to bridge to Meko Cloud ([GitHub: yugabyte/meko](https://github.com/yugabyte/meko)).
* **Kode (Extension, formerly AgentK):** Agentic coder built on Meko (`meko extension install kode`) that orchestrates parallel Claude Code, OpenCode, and Kiro CLI sessions from a browser or phone, taking tasks from design to merged PR while persisting project learnings in a datapack ([GitHub: yugabyte/meko](https://github.com/yugabyte/meko)).
* **Meko Skills (`yugabyte/meko-skills`):** Open-source agent skill packages and 23–25 MCP tool guides teaching clients (Claude Code, Claude Desktop, Cursor, Codex, etc.) when to recall vs. record context ([GitHub: yugabyte/meko-skills](https://github.com/yugabyte/meko-skills)).
* **Supported Connectors:** Claude (Code & Desktop), Cursor, Codex, ChatGPT, VS Code, OpenCode, Kiro, LangChain, CrewAI, Pydantic AI, AWS Bedrock AgentCore, Strands Agents, Aspire, and Lyzr ([Meko](https://mekodata.ai/), [Meko Docs](https://docs.mekodata.ai/)).

### 3.5 Benchmarks & Use Cases
* **LoCoMo Benchmark (1,540 questions across 10 long conversations):** Up to **90% input token savings**, **97.9% session recall** (top 50), and **85.4% overall judge accuracy** (91.8% single-hop) using the standard Mem0 2025 paper grader on `gpt-5.6` / `gpt-4.1` ([Meko](https://mekodata.ai/)).
* **ADLC (Agentic Development Lifecycle):** Internal YugabyteDB benchmarking (Oct 2026) reported **4 months → 5 weeks** time-to-market, **7x lower cost per PR** vs. Claude Code Reviews, and **98.9% fewer input tokens** ([Meko for ADLC](https://mekodata.ai/adlc/)).
* **Other Primary Use Cases:** Agentic customer support, agentic marketing, solutions blueprints, and fraud detection ([Meko](https://mekodata.ai/)).

### 3.6 Meko Pricing
| Plan | Price | Limits & Key Features | Source |
| :--- | :--- | :--- | :--- |
| **Free** | $0 (no credit card) | 10 datapacks, 1,000 conversations/mo, 10,000 retrievals/mo, 10M Workbench tokens, 100 MB knowledge storage (5 MB max file), community Discord support. | [Meko Pricing](https://mekodata.ai/pricing/) |
| **Standard** | $25/month | 50 datapacks, 5 GB knowledge storage, 50 MB max file size, email support. | [Meko](https://mekodata.ai/), [Meko FAQ](https://mekodata.ai/faq/) |
| **Pro** | Custom | Unlimited datapacks, custom storage/quotas, team sharing with RBAC (viewer/contributor/maintainer), admin audit view, SSO, custom integrations, priority support. | [Meko Pricing](https://mekodata.ai/pricing/) |
