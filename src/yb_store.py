"""
YugabyteDB (YSQL + pgvector) data access layer for ContextCon Challenge 03.

Supports both:
  1. Live YugabyteDB via psycopg (YB_DATABASE_URL)
  2. Local JSONL/JSON fallback (--mock) for instant offline evaluation
"""

from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any


class YugabyteStore:
    """Provides relational baseline, fraud-ring entity joins, and decision persistence."""

    def __init__(
        self,
        data_dir: Path,
        database_url: str | None = None,
        mock: bool = True,
    ) -> None:
        self.data_dir = data_dir
        self.database_url = database_url or os.getenv("YB_DATABASE_URL", "")
        self.mock = mock or not bool(self.database_url)
        self._conn = None

        # Local fallback indexes populated from data/accounts.json and streaming events
        self._accounts: dict[str, dict[str, Any]] = {}
        self._device_to_accounts: dict[str, set[str]] = defaultdict(set)
        self._benef_to_accounts: dict[str, set[str]] = defaultdict(set)
        self._failed_logins: dict[str, int] = defaultdict(int)
        self._decisions: list[dict[str, Any]] = []

        if self.mock:
            accounts_list = json.loads((self.data_dir / "accounts.json").read_text(encoding="utf-8"))
            self._accounts = {a["account_id"]: a for a in accounts_list}
        else:
            import psycopg  # type: ignore

            self._conn = psycopg.connect(self.database_url, autocommit=True)

    def ingest_event_for_index(self, ev: dict[str, Any]) -> None:
        """Update local entity-link and velocity indexes as events stream in (mock mode)."""
        if not self.mock:
            return
        acct = ev["account_id"]
        if ev.get("device_hash"):
            self._device_to_accounts[ev["device_hash"]].add(acct)
        if ev.get("beneficiary_id"):
            self._benef_to_accounts[ev["beneficiary_id"]].add(acct)
        if ev["channel"] == "login" and ev["payload"].get("status") == "failed":
            self._failed_logins[acct] += 1

    def get_account_baseline(self, account_id: str) -> dict[str, Any]:
        if self.mock:
            return self._accounts[account_id]
        assert self._conn is not None
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT account_id, home_country, home_asn, avg_tx_amount, trusted_devices "
                "FROM accounts WHERE account_id = %s",
                (account_id,),
            )
            row = cur.fetchone()
            if not row:
                raise KeyError(f"Account not found in YugabyteDB: {account_id}")
            return {
                "account_id": row[0],
                "home_country": row[1],
                "home_asn": row[2],
                "avg_tx_amount": float(row[3]),
                "trusted_devices": list(row[4]),
            }

    def get_recent_failed_logins(self, account_id: str, up_to_event_id: int) -> int:
        if self.mock:
            return self._failed_logins[account_id]
        assert self._conn is not None
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM raw_events "
                "WHERE account_id = %s AND channel = 'login' "
                "AND payload->>'status' = 'failed' AND event_id <= %s",
                (account_id, up_to_event_id),
            )
            return int(cur.fetchone()[0])

    def find_shared_entities(
        self,
        account_id: str,
        device_hash: str | None,
        beneficiary_id: str | None,
        up_to_event_id: int,
    ) -> dict[str, list[str]]:
        """SQL entity-link check: detects fraud rings sharing a device or mule beneficiary."""
        if self.mock:
            shared_dev = sorted(
                a for a in self._device_to_accounts.get(device_hash or "", set()) if a != account_id
            )
            shared_ben = sorted(
                a for a in self._benef_to_accounts.get(beneficiary_id or "", set()) if a != account_id
            )
            return {"shared_device_accounts": shared_dev, "shared_beneficiary_accounts": shared_ben}

        assert self._conn is not None
        shared_dev: list[str] = []
        shared_ben: list[str] = []
        with self._conn.cursor() as cur:
            if device_hash:
                cur.execute(
                    "SELECT DISTINCT account_id FROM raw_events "
                    "WHERE device_hash = %s AND account_id <> %s AND event_id <= %s",
                    (device_hash, account_id, up_to_event_id),
                )
                shared_dev = sorted(r[0] for r in cur.fetchall())
            if beneficiary_id:
                cur.execute(
                    "SELECT DISTINCT account_id FROM raw_events "
                    "WHERE beneficiary_id = %s AND account_id <> %s AND event_id <= %s",
                    (beneficiary_id, account_id, up_to_event_id),
                )
                shared_ben = sorted(r[0] for r in cur.fetchall())
        return {"shared_device_accounts": shared_dev, "shared_beneficiary_accounts": shared_ben}

    def record_decision(
        self,
        account_id: str,
        trigger_event_id: int,
        run_mode: str,
        action: str,
        risk_score: float,
        meko_conversation_id: str | None,
        meko_artifact_hash: str | None,
        reasoning_summary: str,
    ) -> None:
        record = {
            "account_id": account_id,
            "trigger_event_id": trigger_event_id,
            "run_mode": run_mode,
            "action": action,
            "risk_score": round(risk_score, 3),
            "meko_conversation_id": meko_conversation_id,
            "meko_artifact_hash": meko_artifact_hash,
            "reasoning_summary": reasoning_summary,
        }
        self._decisions.append(record)
        if not self.mock and self._conn is not None:
            with self._conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO fraud_decisions "
                    "(account_id, trigger_event_id, run_mode, action, risk_score, "
                    "meko_conversation_id, meko_artifact_hash, reasoning_summary) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        account_id,
                        trigger_event_id,
                        run_mode,
                        action,
                        round(risk_score, 3),
                        meko_conversation_id,
                        meko_artifact_hash,
                        reasoning_summary,
                    ),
                )
