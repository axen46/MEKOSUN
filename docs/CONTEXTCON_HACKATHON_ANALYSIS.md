# ContextCon: Remember Everything — Hackathon Analysis & Track Selection

> **Official Page:** [ContextCon on HackerEarth](https://www.hackerearth.com/lp/challenges/contextcon)
> **Presenting Sponsor:** [Yugabyte](https://www.yugabyte.com/) (YugabyteDB · Meko · YugabyteDB AMP)
> **Format:** Online & global · Free to enter · Solo or teams of 1–4 (age 18+)
> **Core Requirement:** Every project must use **Meko** as its context layer (compatible with any LLM or MCP client).

---

## 1. Timeline & Submission Requirements

| Milestone | Date | Details |
| :--- | :--- | :--- |
| **Registration & Build Opens** | Nov 7, 2026 | Sign up on HackerEarth, form a team (1–4), spin up a free [Meko Cloud](https://cloud.mekodata.ai/) account. |
| **Submissions Due** | Jan 17, 2027 (11:59 PM PT) | Recorded demo video (under 5 minutes), public GitHub repo with setup instructions, optional docs/metrics. |
| **Judging Window** | Jan 18–24, 2027 | Reviewed by Yugabyte engineers and domain experts. |
| **Final Demo Day** | Date TBD | Selected finalists present live online demos to the judges. |
| **Winners Announced** | Feb 2027 | Results shared live online and on the ContextCon page. |

---

## 2. Prizes & Judging Rubric

### Prize Breakdown (Open Across All 8 Themes)
* **Grand Prize (Best Overall Build):** $4,000 — Best demonstration of collective memory in action (agents that learn, share, and improve over time).
* **2nd Place (Runner-Up):** $2,500
* **3rd Place (Second Runner-Up):** $1,500
* **Special Award — Best Use of Shared Memory:** $1,000 — Agents building on each other's learning with a clear decision-trace story.
* **Special Award — People's Choice:** $1,000 — Community-voted winner.

*(Note: The ContextCon landing page's top banner shows `$1,950` as a display typo, while the five individual awards listed directly beneath it total **$10,000**.)*

### Judging Weights
| Criterion | Weight | What Judges Look For |
| :--- | :--- | :--- |
| **Use of Meko** | **30%** | Using *all* context primitives (conversations, memory, learning, knowledge, artifacts, decision tracing), **blending Postgres/YugabyteDB data infrastructure inside the context**, and shared/collaborative context. |
| **Impact & Usefulness** | **25%** | Solving a real problem for real users. |
| **Technical Execution** | **20%** | Working demo, clean architecture, and code quality. |
| **Innovation** | **15%** | Fresh take on multi-agent memory and shared context. |
| **Presentation** | **10%** | Clear under-5-minute demo video and documentation. |

---

## 3. All 8 Challenges: Feasibility Matrix Against Meko + YugabyteDB

| # | Challenge | Core Meko + YugabyteDB Fit | Feasibility & Strategic Assessment |
| :--- | :--- | :--- | :--- |
| **03** | **Agentic Fraud Detection** (*Remember the Attacker*) | Collective memory across login/device/tx/support agents, 2 separate datapacks (raw signals vs. confirmed patterns), decision traces + [YugabyteDB SQL & `pgvector`](https://www.yugabyte.com/blog/multi-agent-ai-with-yugabytedb-vector/). | **Selected — Highest Strategic Fit.** Directly hits the 30% "Postgres + Meko" rubric and the $1,000 Best Use of Shared Memory award with hard A/B metrics. |
| **02** | **Agentic Support** (*Never Solve It Twice*) | `context_search`, `memory_add`, Knowledge Base, Conversations, human-approved Learnings (`memory_promote`), Traces + YugabyteDB ticket/SLA tables. | **Highest Build Speed.** Fast to prototype with 30+ synthetic tickets and clean before/after token/step reductions. |
| **01** | **Coding Agents & ADLC** (*One Memory, Every Coding Agent*) | `meko agent connect` across Claude Code, Cursor, Codex, OpenCode, or Kiro; ADRs/style guides in Knowledge Base; Traces ([Meko for ADLC](https://mekodata.ai/adlc/)). | **Very High Feasibility, Crowded Track.** Meko's flagship out-of-the-box story, so competition will be dense; harder to naturally showcase YugabyteDB SQL. |
| **07** | **Best Auditability** (*Show Your Work* — Open Domain) | End-to-end Decision Traces, Conversations, Trace & Resume, and non-technical 2-minute audit walkthroughs. | **High Feasibility & Differentiation.** Strong EU AI Act compliance angle. |
| **08** | **Token Efficiency** (*Do More With Fewer Tokens* — Open Domain) | `track_token_usage`, per-turn token costs, `context_search`, Collective Memory, indexed Knowledge Base across 3+ agents & 10+ runs. | **High Feasibility (Eval-Heavy).** Needs a compelling product workflow to score well on Impact (25%). |
| **06** | **Medical Record Management** (*Patient Context, Governed*) | Multi-datapack isolation (clinical, pharmacy, billing), Knowledge Base, shared allergies/conditions memory, audit traces (synthetic data only). | **Medium-High Feasibility.** Great showcase for access governance; requires realistic synthetic clinical data. |
| **05** | **Financial Planning** (*The Planner That Remembers*) | Long-term Memory across life events, Knowledge Base, Artifacts (plans/reports), Conversations, Traces. | **Medium Feasibility.** Explicitly exercises Artifacts, though metrics are less objective than Fraud or Support. |
| **04** | **Agentic Marketing** (*Campaigns That Know the Customer*) | Separate brand vs. customer datapacks, shared memory, Learnings across 2 campaign cycles, Traces. | **Medium Feasibility.** Simulated campaign performance is less objective than security or support metrics. |

---

## 4. Why We Selected Challenge 03 (Agentic Fraud Detection)

1. **Direct Yugabyte Flagship Alignment:** Yugabyte already highlights multi-agent BFSI fraud detection combining [YugabyteDB Vector + SQL](https://www.yugabyte.com/blog/multi-agent-ai-with-yugabytedb-vector/) with Meko's shared context.
2. **Natural Use of Every Meko Primitive:** Raw signals & verified travel notices (`memory_add`), cross-channel recall (`context_search`), analyst-approved Week-1 TTPs (`memory_promote`), incident threads (`conversation_add_message`), token accounting (`track_token_usage`), and regulatory SAR evidence bundles (`artifact_put`).
3. **Unambiguous Quantitative Proof:** A deterministic 2,000-event stream yields objective before/after metrics on pre-takeover catch rate, lead time (steps early), false-positive rate, and token savings.
