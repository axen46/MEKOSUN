# MEKOSUN V2 — Context-Aware Multi-Agent Fraud Defense ("Remember the Attacker")

Built for **ContextCon: Remember Everything** (Challenge 03: *Agentic Fraud Detection*).
Powered by **Meko Cloud (MCP + Datapack REST + Self-Learning + YugabyteDB AMP)** and **YugabyteDB (YSQL + pgvector)**.

---

## Architecture & Capabilities

1. **Two-Speed Hot / Warm Context Plane (`HotContextCache` + `WarmMekoWorker`)**:
   - **Hot Path (`<1ms` in-process scoring)**: Reads materialized `HotContextCache` + local temporal motif / 384-d cosine matching synchronously inside the transaction path, decoupling scoring latency from remote Meko MCP HTTP round-trips. *(Note: sub-millisecond benchmark timings measure in-process scoring over local/in-memory YugabyteDB fallback; external YugabyteDB YSQL LAN queries typically add ~2–8ms depending on deployment topology.)*
   - **Warm Path**: `WarmMekoWorker` executes coalesced asynchronous Meko Cloud MCP `context_search`, `memory_add` (resolving optimistic `hot_*` IDs to real UUIDs in-place), per-account incident conversations, full 64-char SHA-256 SAR `artifact_put` uploads, and batched `track_token_usage` telemetry.
2. **TMA-NM Provenance Firewall & Privilege Separation**:
   - HMAC-SHA256 write-time origin binding (`SYSTEM_VERIFIED`, `UNTRUSTED_USER_TEXT`, `INJECTION_SUSPECT`), 14-day bitemporal validity windows, base64/zero-width normalization, and unverified authority+suppression phrase heuristics (`src/provenance.py`). Verified AAL2/AAL3 customers remain unaffected by concierge phrasing unless explicit directive patterns match.
3. **Authorized Push Payment (APP) Coercion & Cognitive Speed-Bump**:
   - Evaluates single-event coercion signals (`active_call_during_tx`, `pasted_beneficiary_account`, hesitation cadence) identically in baseline and collective modes, while Meko collective memory uniquely catches **multi-hour cross-channel safe-account grooming** (`safe_account_grooming_inquiry` -> wire) with `INTERVENE_COERCION` cooling-off warnings.
4. **"Know Your Agent" (KYA) Cryptographic AP2 Spend Mandates**:
   - Both baseline and collective modes enforce signed spend mandates (`max_amount`, `allowed_mccs`, `merchant_allowlist`, TTL, HMAC integrity) on `agent_commerce`; Meko collective memory additionally catches **cross-step merchant DOM context tainting** and **in-session customer mandate revocations**.
5. **Deepfake Voice & Contact-Center Vishing Shield**:
   - Correlates `voice_deepfake_score` and ANI spoofing in support tickets, blocking high-risk wire/MFA resets lacking Out-of-Band `AAL3` hardware push confirmation.
6. **Pseudonymised Multi-Bank Consortium Sharing (`fraud-consortium-shared`)**:
   - Exchanges shared-pepper HMAC-SHA256 tokens (`hmac_iban_*`, `hmac_dev_*`) inside a virtual namespace on `fraud-confirmed-patterns` so Bank B intercepts mule transfers flagged by Bank A without sharing plaintext PII. *(Under GDPR, keyed HMAC hashes remain pseudonymised data; production multi-bank consortiums require bilateral PSI/MPC or HSM-enclaved key agreements.)*
7. **Adjudication-Gated Promotion & Heuristic Conformal Drift Monitor**:
   - Separates online scoring (`src/agents.py`, zero ground-truth labels) from the evaluation challenge/chargeback simulator (`src/eval_harness.py`), promotes only `CONFIRMED_FRAUD` incidents, applies fixed inverse-propensity heuristic weights on adjudicated benign challenges, and tracks label-free score stability via **PSI**.

---

## Verified Fair V2 Benchmark (`run_eval.py --compare`, 2,600 Events / 120 Accounts)

| Metric | `baseline_siloed` | `meko_collective` (V2) |
| :--- | :---: | :---: |
| **Pre-takeover Attack Catch Rate** | 34/38 (`89.5%`) | **38/38 (`100.0%`)** |
| **FP Traps Blocked (`benign_fp_trap` + valid KYA)** | 5/8 (`62.5%`) | **0/8 (`0.0%`, \$10,290 GMV saved)** |
| **Noisy-Benign `STEP_UP` / False `BLOCK`** | `1.93%` / `0` | **`1.93%` (`95.6%` passkey recovery) / `0` (`0.0%`)** |
| **APP Coercion / KYA Agent Hijack** | `2/4` APP, `1/3` KYA | **`4/4` APP, `3/3` KYA (`1` Bank-B Consortium Intercept)** |
| **Fraud Loss Prevented** | \$163,297.30 (\$9,023.15 missed) | **\$172,320.45 (\$0.00 missed)** |
| **Measured Prompt Tokens (`char/4`)** | 352,542 tokens | **154,466 tokens (`56.2%` reduction)** |
| **Tier-3 LLM Escalation Rate** | `1.88%` (`deterministic_fallback`) | **`5.85%` (`deterministic_fallback`, async in live mode)** |
| **In-Process Hot-Cache Scoring (p50 / p95)** | 0.004ms / 0.044ms | **0.005ms / 0.482ms** *(local YugabyteDB fallback)* |

---

## Quickstart

### 1. Install Dependencies & Configure Secrets
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest
cp .env.example .env
# Generate unique MEKO_PROVENANCE_SECRET, MEKO_MANDATE_SECRET, MEKO_CONSORTIUM_PEPPER for live use
```

### 2. Generate Dataset, Run Fair A/B Benchmark & Tests
```bash
python3 generate_synthetic_dataset.py
python3 run_eval.py --compare
pytest -q
```

### 3. Live Meko Cloud Verification (Scoped Campaign Sample)
Configure `MEKO_API_KEY`, `MEKO_LIVE_DATAPACK_ID`, and `MEKO_PATTERNS_DATAPACK_ID` in `.env`, then run:
```bash
python3 scripts/verify_meko_live.py
```

### 4. Build & Launch Operator Console (React 19 + TypeScript + Vite)
```bash
# Build production frontend bundle into frontend/dist/
cd frontend && npm install && npm run build && cd ..

# Serve production SPA + API on port 8088
python3 ui_server.py --port 8088
```
Open `http://127.0.0.1:8088/`. For hot-reload frontend development (`http://127.0.0.1:5173` proxying `/api` to `:8088`), run `cd frontend && npm run dev`.

---

## Repository Structure

- [src/agents.py](src/agents.py) — 5 specialist detectors, `FraudAgentSystem`, `RiskOrchestrator`, and adjudication-gated promotion (zero GT label dependencies)
- [src/eval_harness.py](src/eval_harness.py) — Closed-loop WebAuthn / Cognitive Speed-Bump & Week-1 chargeback simulation harness
- [src/meko_client.py](src/meko_client.py) — Meko MCP Streamable HTTP + Datapack REST client + Two-Speed `HotContextCache` & `WarmMekoWorker`
- [src/provenance.py](src/provenance.py) — TMA-NM HMAC provenance firewall & phrase-frame poisoning heuristics
- [src/conformal.py](src/conformal.py) — Heuristic-weighted conformal calibrator, label-free PSI drift monitor & Devil's Advocate
- [src/mandates.py](src/mandates.py) — Cryptographic AP2 KYA spend mandates (`sign_mandate`, `verify_agent_transaction`)
- [src/consortium.py](src/consortium.py) — Pseudonymised HMAC-SHA256 consortium IOC vault
- [src/llm_investigator.py](src/llm_investigator.py) — Bounded Tier-3 OpenAI/Gemini investigator (async warm offload + deterministic fallback)
- [src/yb_store.py](src/yb_store.py) & [schema.sql](schema.sql) — YugabyteDB YSQL + `pgvector` temporal motif, mandate, and token estimator store
- [src/evolution.py](src/evolution.py) — Meko Self-Learning quality loop & shadow-branch regression gate
- [tests/](tests/) — Automated unit & integration test suite (`pytest`)
