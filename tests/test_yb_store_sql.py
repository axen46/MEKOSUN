from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from src.yb_store import YugabyteStore

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def test_schema_contains_v2_tables_and_columns() -> None:
    sql_text = (ROOT / "schema.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS agent_mandates" in sql_text
    assert "'agent_commerce'" in sql_text
    assert "'INTERVENE_COERCION'" in sql_text
    assert "adjudication_status" in sql_text


def test_yb_store_live_ysql_queries_parameterized(monkeypatch) -> None:
    executed: list[tuple[str, tuple]] = []

    class FakeCursor:
        def __init__(self) -> None:
            self._last_sql = ""

        def __enter__(self) -> "FakeCursor":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def execute(self, sql: str, params: tuple = ()) -> None:
            self._last_sql = sql
            executed.append((sql, params))

        def fetchone(self):
            if "FROM accounts" in self._last_sql:
                return ("ACCT-1001", "US", "ASN-7922", 120.5, ["dev_1"])
            if "FROM agent_mandates" in self._last_sql:
                return ("MND-1", "ACCT-1001", "shopper-01", 500.0, ["5411"], ["Target"], "2026-11-30Z", 0.0, "sig")
            return (2,)

        def fetchall(self):
            if "FROM attack_embeddings" in self._last_sql:
                return [("ttp_01", "summary", "ato", 0.91)]
            return [("ACCT-1002",)]

    fake_conn = MagicMock()
    fake_conn.cursor.return_value = FakeCursor()
    fake_psycopg = SimpleNamespace(connect=MagicMock(return_value=fake_conn))
    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)

    store = YugabyteStore(DATA_DIR, database_url="postgresql://yugabyte:yugabyte@127.0.0.1:5433/yugabyte", mock=False)
    acct = store.get_account_baseline("ACCT-1001")
    assert acct["home_country"] == "US"
    motifs = store.find_temporal_motifs("ACCT-1001", "dev_ring_01", "MULE-01", "2026-11-05T00:00:00Z", 50)
    assert motifs["motif_type"] == "triadic_ring_closure"
    vec = store.upsert_attack_embedding("ttp_01", "summary text", "ato")
    assert len(vec) == 384
    matches = store.vector_match_sequence("summary text")
    assert matches[0]["similarity"] == 0.91
    m = store.get_active_mandate("ACCT-1001", "shopper-01")
    assert m is not None and m["mandate_id"] == "MND-1"
    store.record_decision("ACCT-1001", 50, "meko_collective", "BLOCK", 0.9, "conv1", "hash1", "reason", 0.001)
    store.update_decision_adjudication(50, "CONFIRMED_FRAUD", "analyst")
    assert any("UPDATE fraud_decisions SET adjudication_status" in sql for sql, _ in executed)
