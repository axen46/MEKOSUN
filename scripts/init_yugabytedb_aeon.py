#!/usr/bin/env python3
"""Initialize and verify YugabyteDB Aeon (YSQL + pgvector) for MEKOSUN Challenge 03."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.yb_store import YugabyteStore, compute_sequence_embedding  # noqa: E402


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
    parser = argparse.ArgumentParser(description="Apply schema.sql + seed_yugabytedb.sql and benchmark HNSW pgvector.")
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

    with psycopg.connect(dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
            cur.execute("SELECT COUNT(*) FROM raw_events")
            existing_events = int(cur.fetchone()[0])
            if existing_events < 2600:
                print(f"Applying {len(seed_stmts)} SQL seed statements idempotently...")
                for stmt in seed_stmts:
                    cur.execute(stmt)
            else:
                print(f"Skipping bulk raw_events seed: already {existing_events} rows present.")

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
        vec = compute_sequence_embedding("ASN-4134 headless_chrome_linux credential_stuffing", dim=384)
        vec_literal = "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
        with yb._conn.cursor() as cur:
            cur.execute(
                "EXPLAIN ANALYZE SELECT pattern_id, 1 - (embedding <=> %s::vector) AS similarity "
                "FROM attack_embeddings WHERE confirmed = TRUE ORDER BY embedding <=> %s::vector LIMIT 3",
                (vec_literal, vec_literal),
            )
            explain_lines = [str(r[0]) for r in cur.fetchall()]

        health = yb.healthcheck()

    print("=== pgvector HNSW EXPLAIN ANALYZE ===")
    for line in explain_lines:
        print(" ", line)
    print("=== YugabyteStore.healthcheck() ===")
    print(json.dumps(health, indent=2))


if __name__ == "__main__":
    main()
