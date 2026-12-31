#!/usr/bin/env python3
"""Initialize and verify YugabyteDB Aeon / AMP (YSQL + pgvector or PG 19 AMP array+GIN) for MEKOSUN."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.yb_store import YugabyteStore, compute_sequence_embedding  # noqa: E402

AMP_SCHEMA_SQL = """
-- YugabyteDB AMP Serverless Postgres (PG 19) schema fallback when pgvector is absent
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE IF NOT EXISTS accounts (
    account_id      TEXT PRIMARY KEY,
    home_country    TEXT NOT NULL,
    home_asn        TEXT NOT NULL,
    avg_tx_amount   NUMERIC(12, 2) NOT NULL,
    trusted_devices TEXT[] NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS agent_mandates (
    mandate_id         TEXT PRIMARY KEY,
    account_id         TEXT NOT NULL REFERENCES accounts(account_id),
    agent_id           TEXT NOT NULL,
    max_amount         NUMERIC(12, 2) NOT NULL,
    allowed_mccs       TEXT[] NOT NULL,
    merchant_allowlist TEXT[] NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    spent_amount       NUMERIC(12, 2) NOT NULL DEFAULT 0,
    hmac_user_sig      TEXT NOT NULL,
    created_at         TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_agent_mandates_acct_agent ON agent_mandates (account_id, agent_id);

CREATE TABLE IF NOT EXISTS raw_events (
    event_id        BIGINT PRIMARY KEY,
    event_ts        TIMESTAMPTZ NOT NULL,
    account_id      TEXT NOT NULL REFERENCES accounts(account_id),
    channel         TEXT NOT NULL CHECK (channel IN ('login', 'device', 'support', 'transaction', 'agent_commerce')),
    device_hash     TEXT,
    ip_asn          TEXT,
    geo_country     TEXT,
    amount          NUMERIC(12, 2),
    beneficiary_id  TEXT,
    payload         JSONB NOT NULL,
    is_attack_gt    BOOLEAN NOT NULL DEFAULT FALSE,
    archetype_gt    TEXT NOT NULL DEFAULT 'benign',
    campaign_id     TEXT,
    campaign_step   INT
);

CREATE INDEX IF NOT EXISTS idx_raw_events_acct_ts  ON raw_events (account_id, event_ts DESC);
CREATE INDEX IF NOT EXISTS idx_raw_events_device   ON raw_events (device_hash) WHERE device_hash IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_raw_events_benef    ON raw_events (beneficiary_id) WHERE beneficiary_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_raw_events_campaign ON raw_events (campaign_id) WHERE campaign_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS attack_embeddings (
    pattern_id      TEXT PRIMARY KEY,
    summary         TEXT NOT NULL,
    summary_tsv     TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', summary)) STORED,
    attack_type     TEXT NOT NULL,
    confirmed       BOOLEAN NOT NULL DEFAULT FALSE,
    embedding       DOUBLE PRECISION[],
    created_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_attack_emb_tsv  ON attack_embeddings USING GIN (summary_tsv);
CREATE INDEX IF NOT EXISTS idx_attack_emb_trgm ON attack_embeddings USING GIN (summary gin_trgm_ops);

CREATE TABLE IF NOT EXISTS fraud_decisions (
    decision_id           BIGSERIAL PRIMARY KEY,
    account_id            TEXT NOT NULL REFERENCES accounts(account_id),
    trigger_event_id      BIGINT REFERENCES raw_events(event_id),
    run_mode              TEXT NOT NULL CHECK (run_mode IN ('baseline_siloed', 'meko_collective')),
    action                TEXT NOT NULL CHECK (action IN ('ALLOW', 'STEP_UP', 'INTERVENE_COERCION', 'BLOCK')),
    risk_score            NUMERIC(4, 3) NOT NULL,
    conformal_p_value     NUMERIC(5, 4),
    adjudication_status   TEXT NOT NULL DEFAULT 'PENDING',
    adjudication_source   TEXT,
    meko_conversation_id  TEXT,
    meko_artifact_hash    TEXT,
    reasoning_summary     TEXT,
    decided_at            TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fraud_decisions_acct ON fraud_decisions (account_id, decided_at DESC);
"""


def _seed_statements(sql_text: str) -> list[str]:
    stmts: list[str] = []
    cur: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        cur.append(line)
        if stripped.endswith(";"):
            stmts.append("\n".join(cur))
            cur = []
    if cur:
        tail = "\n".join(cur).strip()
        if tail:
            stmts.append(tail)
    return stmts


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply schema + seed_yugabytedb.sql and benchmark live YSQL.")
    parser.add_argument("--dsn", default=None, help="PostgreSQL/YSQL DSN (defaults to YB_DATABASE_URL from .env).")
    parser.add_argument("--dry-run", action="store_true", help="Validate schema.sql and seed_yugabytedb.sql locally without connecting.")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    schema_path = ROOT / "schema.sql"
    seed_path = ROOT / "data" / "seed_yugabytedb.sql"

    if not schema_path.is_file():
        raise SystemExit(f"Missing schema file: {schema_path}")
    if not seed_path.is_file():
        raise SystemExit(f"Missing seed file: {seed_path}")

    schema_sql = schema_path.read_text(encoding="utf-8")
    seed_sql = seed_path.read_text(encoding="utf-8")
    seed_stmts = _seed_statements(seed_sql)

    if args.dry_run:
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "schema_path": str(schema_path),
                    "schema_bytes": len(schema_sql.encode("utf-8")),
                    "seed_path": str(seed_path),
                    "seed_statement_count": len(seed_stmts),
                    "dsn_configured": bool((args.dsn or os.getenv("YB_DATABASE_URL", "")).strip()),
                },
                indent=2,
            )
        )
        return

    dsn = (args.dsn or os.getenv("YB_DATABASE_URL", "")).strip()
    if not dsn:
        print(
            "YB_DATABASE_URL is not configured in .env.\n"
            "3-step YugabyteDB Aeon Free Tier setup:\n"
            "  1. Provision a free cluster at https://cloud.yugabyte.com (Sandbox tier, <=2 vCPU).\n"
            "  2. Download your CA cert / copy the YSQL connection URI and add YB_DATABASE_URL=... to .env.\n"
            "  3. Re-run: python3 scripts/init_yugabytedb_aeon.py"
        )
        return

    import psycopg  # type: ignore

    has_pgvector = False
    schema_mode = "pgvector_hnsw"
    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector')")
            has_pgvector = bool(cur.fetchone()[0])
            if has_pgvector:
                cur.execute(schema_sql)
            else:
                schema_mode = "yb_amp_pg19_array_gin"
                print("pgvector not available on this image; applying YugabyteDB AMP PG 19 schema (DOUBLE PRECISION[] + tsvector GIN + pg_trgm GIN)...")
                cur.execute(AMP_SCHEMA_SQL)

            cur.execute("SELECT COUNT(*) FROM raw_events")
            existing_events = int(cur.fetchone()[0])
            if existing_events < 2600:
                print(f"Applying {len(seed_stmts)} SQL seed statements in fast COPY/batched mode...")
                # Fast idempotent seed for accounts + mandates via batched simple statements
                acct_mnd = [s for s in seed_stmts if not s.lstrip().upper().startswith("INSERT INTO RAW_EVENTS")]
                for i in range(0, len(acct_mnd), 50):
                    cur.execute("\n".join(acct_mnd[i : i + 50]))
                # Ultra-fast idempotent COPY into raw_events via temp staging table (1 round-trip!)
                events_path = ROOT / "data" / "events.jsonl"
                cur.execute("CREATE TEMP TABLE _raw_events_stage (LIKE raw_events)")
                with cur.copy(
                    "COPY _raw_events_stage (event_id, event_ts, account_id, channel, device_hash, "
                    "ip_asn, geo_country, amount, beneficiary_id, payload, is_attack_gt, archetype_gt, "
                    "campaign_id, campaign_step) FROM STDIN"
                ) as copy:
                    with events_path.open("r", encoding="utf-8") as fh:
                        for line in fh:
                            if not line.strip():
                                continue
                            ev = json.loads(line)
                            copy.write_row(
                                (
                                    int(ev["event_id"]),
                                    ev["event_ts"],
                                    ev["account_id"],
                                    ev["channel"],
                                    ev.get("device_hash"),
                                    ev.get("ip_asn"),
                                    ev.get("geo_country"),
                                    ev.get("amount"),
                                    ev.get("beneficiary_id"),
                                    json.dumps(ev.get("payload") or {}),
                                    bool(ev.get("is_attack_gt", False)),
                                    str(ev.get("archetype_gt") or "benign"),
                                    ev.get("campaign_id"),
                                    ev.get("campaign_step"),
                                )
                            )
                cur.execute(
                    "INSERT INTO raw_events SELECT * FROM _raw_events_stage ON CONFLICT (event_id) DO NOTHING"
                )
                cur.execute("DROP TABLE IF EXISTS _raw_events_stage")
                cur.execute("SELECT COUNT(*) FROM raw_events")
                print(f"raw_events seeded count: {int(cur.fetchone()[0])}")
            else:
                print(f"Skipping bulk raw_events seed: already {existing_events} rows present.")

    explain_results: dict[str, list[str]] = {}
    hybrid_hits: list[dict[str, Any]] = []
    with YugabyteStore(ROOT / "data", database_url=dsn, mock=False) as yb:
        baseline_ttps = [
            (
                "ttp_seed_ato_slowburn",
                "Confirmed TTP [ASN-4134 ASN-9009] across channels [login, support, device, transaction] with indicators: credential_stuffing headless_chrome_linux mfa_reset_and_email_change card_probe",
                "slow_burn_ato",
            ),
            (
                "ttp_seed_sim_swap",
                "Confirmed TTP [ASN-398722] across channels [login, device, transaction] with indicators: sim_swap_sms sim_iccid_changed crypto_offramp",
                "novel_zero_day_ato",
            ),
            (
                "ttp_seed_ring_mule",
                "Confirmed TTP [ASN-14061] across channels [login, device, transaction] with indicators: shared_ring_device mule_beneficiary_fanin consortium_mule_hmac",
                "fraud_ring",
            ),
        ]
        for pid, summary, arch in baseline_ttps:
            yb.upsert_attack_embedding(pid, summary, arch, confirmed=True)

        assert yb._conn is not None
        with yb._conn.cursor() as cur:
            if has_pgvector:
                vec = compute_sequence_embedding("ASN-4134 headless_chrome_linux credential_stuffing", dim=384)
                vec_literal = "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
                cur.execute(
                    "EXPLAIN ANALYZE SELECT pattern_id, 1 - (embedding <=> %s::vector) AS similarity "
                    "FROM attack_embeddings WHERE confirmed = TRUE ORDER BY embedding <=> %s::vector LIMIT 3",
                    (vec_literal, vec_literal),
                )
                explain_results["pgvector_hnsw"] = [str(r[0]) for r in cur.fetchall()]
            else:
                cur.execute(
                    "EXPLAIN ANALYZE SELECT DISTINCT account_id FROM raw_events "
                    "WHERE beneficiary_id IS NOT NULL AND event_ts >= '2026-11-01T00:00:00Z'::timestamptz "
                    "AND event_ts <= '2026-11-10T00:00:00Z'::timestamptz LIMIT 10"
                )
                explain_results["temporal_motif_48h"] = [str(r[0]) for r in cur.fetchall()]
                cur.execute(
                    "EXPLAIN ANALYZE SELECT pattern_id, ts_rank_cd(summary_tsv, plainto_tsquery('english', %s)) AS bm25_score "
                    "FROM attack_embeddings WHERE confirmed = TRUE AND summary_tsv @@ plainto_tsquery('english', %s) "
                    "ORDER BY bm25_score DESC LIMIT 3",
                    ("ASN-4134 headless_chrome_linux credential_stuffing", "ASN-4134 headless_chrome_linux credential_stuffing"),
                )
                explain_results["tsvector_gin_bm25"] = [str(r[0]) for r in cur.fetchall()]

        hybrid_hits = yb.hybrid_match_sequence("ASN-4134 headless_chrome_linux credential_stuffing", limit=3)
        health = yb.healthcheck()

    proof = {
        "schema_mode": schema_mode,
        "has_pgvector": has_pgvector,
        "healthcheck": health,
        "explain_analyze": explain_results,
        "hybrid_match_sample": hybrid_hits,
    }
    proof_path = ROOT / "data" / "yugabytedb_live_proof.json"
    proof_path.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")

    for name, lines in explain_results.items():
        print(f"=== EXPLAIN ANALYZE ({name}) ===")
        for line in lines:
            print(" ", line)
    print("=== Hybrid BM25 + Cosine RRF Hits ===")
    print(json.dumps(hybrid_hits, indent=2))
    print("=== YugabyteStore.healthcheck() ===")
    print(json.dumps(health, indent=2))
    print(f"Saved live proof (zero secrets) to {proof_path}")


if __name__ == "__main__":
    main()
