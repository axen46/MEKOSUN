"""
YugabyteDB (YSQL + pgvector) data access layer for ContextCon Challenge 03.

Supports both:
  1. Live YugabyteDB via psycopg (YB_DATABASE_URL)
  2. Local JSONL/JSON fallback (--mock) for instant offline evaluation

Includes 48-hour temporal motif entity-link queries and 384-d sequence embeddings
matching `attack_embeddings` (`VECTOR(384)` + cosine similarity).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9_:-]+")


def _parse_ts(ts_str: str) -> datetime:
    normalized = ts_str.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def compute_sequence_embedding(text: str, dim: int = 384) -> list[float]:
    """Compute a deterministic L2-normalized 384-d signed feature-hash vector."""
    vec = [0.0] * dim
    tokens = _TOKEN_RE.findall((text or "").lower())
    features = list(tokens) + [f"{tokens[i]}+{tokens[i + 1]}" for i in range(len(tokens) - 1)]
    if not features:
        return vec
    for feat in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        vec = [v / norm for v in vec]
    return vec


def _cosine_dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _classify_motif(shared_dev: list[str], shared_ben: list[str]) -> str:
    if shared_dev and shared_ben:
        return "triadic_ring_closure"
    if shared_dev:
        return "burner_device_fanout"
    if shared_ben:
        return "mule_beneficiary_fanin"
    return "none"


class YugabyteStore:
    """Provides relational baseline, 48h temporal motif joins, pgvector matching, and decision ledger."""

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

        self._accounts: dict[str, dict[str, Any]] = {}
        self._device_to_accounts: dict[str, set[str]] = defaultdict(set)
        self._benef_to_accounts: dict[str, set[str]] = defaultdict(set)
        self._device_events: dict[str, list[tuple[datetime, str, int]]] = defaultdict(list)
        self._benef_events: dict[str, list[tuple[datetime, str, int]]] = defaultdict(list)
        self._failed_logins: dict[str, int] = defaultdict(int)
        self._attack_embeddings: dict[str, dict[str, Any]] = {}
        self._decisions: list[dict[str, Any]] = []

        if self.mock:
            accounts_list = json.loads((self.data_dir / "accounts.json").read_text(encoding="utf-8"))
            self._accounts = {a["account_id"]: a for a in accounts_list}
        else:
            import psycopg  # type: ignore

            self._conn = psycopg.connect(self.database_url, autocommit=True)

    def ingest_event_for_index(self, ev: dict[str, Any]) -> None:
        """Update local entity-link, temporal motif, and velocity indexes (mock mode)."""
        if not self.mock:
            return
        acct = ev["account_id"]
        ev_id = int(ev["event_id"])
        ts = _parse_ts(ev["event_ts"])
        if ev.get("device_hash"):
            dev = ev["device_hash"]
            self._device_to_accounts[dev].add(acct)
            self._device_events[dev].append((ts, acct, ev_id))
        if ev.get("beneficiary_id"):
            ben = ev["beneficiary_id"]
            self._benef_to_accounts[ben].add(acct)
            self._benef_events[ben].append((ts, acct, ev_id))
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
        """SQL entity-link check across all prior events."""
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

    def find_temporal_motifs(
        self,
        account_id: str,
        device_hash: str | None,
        beneficiary_id: str | None,
        event_ts: str,
        up_to_event_id: int,
        window_hours: int = 48,
    ) -> dict[str, Any]:
        """Time-windowed entity-link check detecting burner-device fanout & mule fanin motifs."""
        if self.mock:
            cur_ts = _parse_ts(event_ts)
            cutoff = cur_ts - timedelta(hours=window_hours)
            shared_dev = sorted(
                {
                    acct
                    for ts, acct, ev_id in self._device_events.get(device_hash or "", [])
                    if acct != account_id and ev_id <= up_to_event_id and cutoff <= ts <= cur_ts
                }
            )
            shared_ben = sorted(
                {
                    acct
                    for ts, acct, ev_id in self._benef_events.get(beneficiary_id or "", [])
                    if acct != account_id and ev_id <= up_to_event_id and cutoff <= ts <= cur_ts
                }
            )
            return {
                "shared_device_accounts": shared_dev,
                "shared_beneficiary_accounts": shared_ben,
                "motif_type": _classify_motif(shared_dev, shared_ben),
                "window_hours": window_hours,
            }

        assert self._conn is not None
        shared_dev: list[str] = []
        shared_ben: list[str] = []
        with self._conn.cursor() as cur:
            if device_hash:
                cur.execute(
                    "SELECT DISTINCT account_id FROM raw_events "
                    "WHERE device_hash = %s AND account_id <> %s AND event_id <= %s "
                    "AND event_ts >= (%s::timestamptz - (%s || ' hours')::interval) "
                    "AND event_ts <= %s::timestamptz",
                    (device_hash, account_id, up_to_event_id, event_ts, str(window_hours), event_ts),
                )
                shared_dev = sorted(r[0] for r in cur.fetchall())
            if beneficiary_id:
                cur.execute(
                    "SELECT DISTINCT account_id FROM raw_events "
                    "WHERE beneficiary_id = %s AND account_id <> %s AND event_id <= %s "
                    "AND event_ts >= (%s::timestamptz - (%s || ' hours')::interval) "
                    "AND event_ts <= %s::timestamptz",
                    (beneficiary_id, account_id, up_to_event_id, event_ts, str(window_hours), event_ts),
                )
                shared_ben = sorted(r[0] for r in cur.fetchall())
        return {
            "shared_device_accounts": shared_dev,
            "shared_beneficiary_accounts": shared_ben,
            "motif_type": _classify_motif(shared_dev, shared_ben),
            "window_hours": window_hours,
        }

    def upsert_attack_embedding(
        self,
        pattern_id: str,
        summary: str,
        attack_type: str,
        confirmed: bool = True,
    ) -> list[float]:
        """Store a 384-d behavioral kill-chain embedding in `attack_embeddings`."""
        vec = compute_sequence_embedding(summary, dim=384)
        if self.mock:
            self._attack_embeddings[pattern_id] = {
                "pattern_id": pattern_id,
                "summary": summary,
                "attack_type": attack_type,
                "confirmed": confirmed,
                "embedding": vec,
            }
            return vec

        assert self._conn is not None
        vec_literal = "[" + ",".join(f"{x:.6f}" for x in vec) + "]"
        with self._conn.cursor() as cur:
            cur.execute(
                "INSERT INTO attack_embeddings (pattern_id, summary, attack_type, confirmed, embedding) "
                "VALUES (%s, %s, %s, %s, %s::vector) "
                "ON CONFLICT (pattern_id) DO UPDATE SET summary = EXCLUDED.summary, "
                "attack_type = EXCLUDED.attack_type, confirmed = EXCLUDED.confirmed, embedding = EXCLUDED.embedding",
                (pattern_id, summary, attack_type, confirmed, vec_literal),
            )
        return vec

    def vector_match_sequence(
        self,
        query_text: str,
        limit: int = 3,
        min_similarity: float = 0.55,
    ) -> list[dict[str, Any]]:
        """Match an active kill-chain narrative against confirmed `attack_embeddings`."""
        qvec = compute_sequence_embedding(query_text, dim=384)
        if self.mock:
            scored: list[dict[str, Any]] = []
            for rec in self._attack_embeddings.values():
                if not rec["confirmed"]:
                    continue
                sim = _cosine_dot(qvec, rec["embedding"])
                if sim >= min_similarity:
                    scored.append(
                        {
                            "pattern_id": rec["pattern_id"],
                            "summary": rec["summary"],
                            "attack_type": rec["attack_type"],
                            "similarity": round(sim, 3),
                        }
                    )
            scored.sort(key=lambda item: item["similarity"], reverse=True)
            return scored[:limit]

        assert self._conn is not None
        vec_literal = "[" + ",".join(f"{x:.6f}" for x in qvec) + "]"
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT pattern_id, summary, attack_type, 1 - (embedding <=> %s::vector) AS similarity "
                "FROM attack_embeddings WHERE confirmed = TRUE "
                "ORDER BY embedding <=> %s::vector LIMIT %s",
                (vec_literal, vec_literal, limit),
            )
            rows = cur.fetchall()
        return [
            {
                "pattern_id": r[0],
                "summary": r[1],
                "attack_type": r[2],
                "similarity": round(float(r[3]), 3),
            }
            for r in rows
            if float(r[3]) >= min_similarity
        ]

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
        conformal_p_value: float | None = None,
    ) -> None:
        record = {
            "account_id": account_id,
            "trigger_event_id": trigger_event_id,
            "run_mode": run_mode,
            "action": action,
            "risk_score": round(risk_score, 3),
            "conformal_p_value": round(conformal_p_value, 4) if conformal_p_value is not None else None,
            "meko_conversation_id": meko_conversation_id,
            "meko_artifact_hash": meko_artifact_hash,
            "reasoning_summary": reasoning_summary,
        }
        self._decisions.append(record)
        if not self.mock and self._conn is not None:
            with self._conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO fraud_decisions "
                    "(account_id, trigger_event_id, run_mode, action, risk_score, conformal_p_value, "
                    "meko_conversation_id, meko_artifact_hash, reasoning_summary) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        account_id,
                        trigger_event_id,
                        run_mode,
                        action,
                        round(risk_score, 3),
                        round(conformal_p_value, 4) if conformal_p_value is not None else None,
                        meko_conversation_id,
                        meko_artifact_hash,
                        reasoning_summary,
                    ),
                )
