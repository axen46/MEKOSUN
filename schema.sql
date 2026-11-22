-- YugabyteDB (YSQL + pgvector) Schema for ContextCon Challenge 03: Agentic Fraud Detection
-- Compatible with YugabyteDB local Docker (yugabyted) and YugabyteDB Aeon.

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Account behavioral baselines
CREATE TABLE IF NOT EXISTS accounts (
    account_id      TEXT PRIMARY KEY,
    home_country    TEXT NOT NULL,
    home_asn        TEXT NOT NULL,
    avg_tx_amount   NUMERIC(12, 2) NOT NULL,
    trusted_devices TEXT[] NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT now()
);

-- 2. Full multi-channel event stream (~2,000 synthetic events kept in YugabyteDB, not stuffed into Meko)
CREATE TABLE IF NOT EXISTS raw_events (
    event_id        BIGINT PRIMARY KEY,
    event_ts        TIMESTAMPTZ NOT NULL,
    account_id      TEXT NOT NULL REFERENCES accounts(account_id),
    channel         TEXT NOT NULL CHECK (channel IN ('login', 'device', 'support', 'transaction')),
    device_hash     TEXT,
    ip_asn          TEXT,
    geo_country     TEXT,
    amount          NUMERIC(12, 2),
    beneficiary_id  TEXT,
    payload         JSONB NOT NULL,
    is_attack_gt    BOOLEAN NOT NULL DEFAULT FALSE,  -- ground-truth label for evaluation only
    archetype_gt    TEXT NOT NULL DEFAULT 'benign',  -- benign | slow_burn_ato | repeat_attacker | fraud_ring | benign_fp_trap | memory_poisoning | novel_zero_day_ato
    campaign_id     TEXT,                            -- ground-truth campaign/scenario ID
    campaign_step   INT                              -- 1-indexed step within an attack/trap sequence
);

CREATE INDEX IF NOT EXISTS idx_raw_events_acct_ts  ON raw_events (account_id, event_ts DESC);
CREATE INDEX IF NOT EXISTS idx_raw_events_device   ON raw_events (device_hash) WHERE device_hash IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_raw_events_benef    ON raw_events (beneficiary_id) WHERE beneficiary_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_raw_events_campaign ON raw_events (campaign_id) WHERE campaign_id IS NOT NULL;

-- 3. Behavioral sequence embeddings for hybrid SQL + pgvector matching
CREATE TABLE IF NOT EXISTS attack_embeddings (
    pattern_id      TEXT PRIMARY KEY,
    summary         TEXT NOT NULL,
    attack_type     TEXT NOT NULL,
    confirmed       BOOLEAN NOT NULL DEFAULT FALSE,
    embedding       VECTOR(384),
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_attack_emb_hnsw
    ON attack_embeddings
    USING hnsw (embedding vector_cosine_ops);

-- 4. Decision ledger linked directly to Meko conversation traces & SAR artifacts
CREATE TABLE IF NOT EXISTS fraud_decisions (
    decision_id           BIGSERIAL PRIMARY KEY,
    account_id            TEXT NOT NULL REFERENCES accounts(account_id),
    trigger_event_id      BIGINT REFERENCES raw_events(event_id),
    run_mode              TEXT NOT NULL CHECK (run_mode IN ('baseline_siloed', 'meko_collective')),
    action                TEXT NOT NULL CHECK (action IN ('ALLOW', 'STEP_UP', 'BLOCK')),
    risk_score            NUMERIC(4, 3) NOT NULL,
    conformal_p_value     NUMERIC(5, 4),
    meko_conversation_id  TEXT,
    meko_artifact_hash    TEXT,
    reasoning_summary     TEXT,
    decided_at            TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fraud_decisions_acct ON fraud_decisions (account_id, decided_at DESC);
