"""
YugabyteDB (YSQL + pgvector) data access layer for ContextCon Challenge 03 (MEKOSUN V2).

Supports both:
  1. Live YugabyteDB via psycopg (YB_DATABASE_URL)
  2. Local JSONL/JSON fallback (--mock) for instant offline evaluation

Includes 48-hour temporal motif entity-link queries, 384-d sequence embeddings
matching `attack_embeddings` (`VECTOR(384)` + cosine similarity), KYA spend
mandate persistence (`agent_mandates`), and adjudicated decision ledgers.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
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
    """Provides relational baselines, 48h motifs, pgvector matching, KYA mandates, and ledger."""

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
        self._mandates: dict[tuple[str, str], dict[str, Any]] = {}
        self._device_to_accounts: dict[str, set[str]] = defaultdict(set)
        self._benef_to_accounts: dict[str, set[str]] = defaultdict(set)
        self._device_events: dict[str, list[tuple[datetime, str, int]]] = defaultdict(list)
        self._benef_events: dict[str, list[tuple[datetime, str, int]]] = defaultdict(list)
        self._recent_events_by_acct: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self._failed_logins: dict[str, int] = defaultdict(int)
        self._attack_embeddings: dict[str, dict[str, Any]] = {}
        self._decisions: list[dict[str, Any]] = []

        self._has_pgvector: bool = True
        self._is_yb_amp: bool = False
        if self.mock:
            accounts_list = json.loads((self.data_dir / "accounts.json").read_text(encoding="utf-8"))
            self._accounts = {a["account_id"]: a for a in accounts_list}
            mandates_path = self.data_dir / "mandates.json"
            if mandates_path.exists():
                mandates_list = json.loads(mandates_path.read_text(encoding="utf-8"))
                for m in mandates_list:
                    self._mandates[(str(m["account_id"]), str(m["agent_id"]))] = dict(m)
        else:
            import psycopg  # type: ignore

            self._conn = psycopg.connect(self.database_url, autocommit=True)
            with self._conn.cursor() as cur:
                cur.execute("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
                row = cur.fetchone()
                if row is not None and isinstance(row[0], bool):
                    self._has_pgvector = bool(row[0])
                cur.execute("SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'yb_amp')")
                row_amp = cur.fetchone()
                if row_amp is not None and isinstance(row_amp[0], bool):
                    self._is_yb_amp = bool(row_amp[0])

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def __enter__(self) -> "YugabyteStore":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def healthcheck(self) -> dict[str, Any]:
        """Inspect relational tables and pgvector readiness in mock or live YugabyteDB YSQL mode."""
        if self.mock or self._conn is None:
            return {
                "connected": False,
                "mode": "local_jsonl_fallback",
                "pgvector_enabled": False,
                "accounts": len(self._accounts),
                "mandates": len(self._mandates),
                "attack_embeddings": len(self._attack_embeddings),
                "decisions_in_session": len(self._decisions),
            }

        counts: dict[str, int] = {}
        ext_ver: str | None = None
        server_ver = ""
        with self._conn.cursor() as cur:
            cur.execute("SELECT version()")
            row_ver = cur.fetchone()
            server_ver = str(row_ver[0]) if row_ver else ""
            cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            row_ext = cur.fetchone()
            ext_ver = str(row_ext[0]) if row_ext else None
            for tbl in ("accounts", "raw_events", "agent_mandates", "attack_embeddings", "fraud_decisions"):
                cur.execute(f"SELECT COUNT(*) FROM {tbl}")
                counts[tbl] = int(cur.fetchone()[0])

        t0 = time.perf_counter()
        probe_hits = self.vector_match_sequence("credential stuffing ASN-4134", limit=2, min_similarity=0.1)
        probe_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        t1 = time.perf_counter()
        hybrid_hits = self.hybrid_match_sequence("credential stuffing ASN-4134", limit=2, min_similarity=0.1)
        hybrid_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        return {
            "connected": True,
            "mode": "yugabytedb_amp_ysql_live" if self._is_yb_amp else "yugabytedb_ysql_live",
            "yb_amp_enabled": self._is_yb_amp,
            "pgvector_enabled": bool(ext_ver),
            "pgvector_version": ext_ver,
            "accounts": counts.get("accounts", 0),
            "counts": counts,
            "vector_probe_hits": len(probe_hits),
            "vector_probe_ms": probe_ms,
            "hybrid_probe_hits": len(hybrid_hits),
            "hybrid_probe_ms": hybrid_ms,
            "server_version": server_ver,
        }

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
        self._recent_events_by_acct[acct].append(
            {
                "event_id": ev_id,
                "ts": ev.get("event_ts"),
                "ch": ev.get("channel"),
                "dev": ev.get("device_hash"),
                "asn": ev.get("ip_asn"),
                "geo": ev.get("geo_country"),
                "amt": ev.get("amount"),
                "ben": ev.get("beneficiary_id"),
                "payload": ev.get("payload"),
            }
        )
        if len(self._recent_events_by_acct[acct]) > 30:
            self._recent_events_by_acct[acct] = self._recent_events_by_acct[acct][-30:]
        if ev["channel"] == "login" and ev["payload"].get("status") == "failed":
            self._failed_logins[acct] += 1

    def estimate_raw_history_tokens(
        self,
        account_id: str,
        up_to_event_id: int,
        window: int = 20,
    ) -> int:
        """Estimate serialized raw event history + policy prompt tokens (char/4 heuristic)."""
        policy_header_tokens = 600  # Baseline rubric + SLA prompt template (no Meko retrieval)
        if self.mock or self._conn is None:
            hist = [
                e for e in self._recent_events_by_acct.get(account_id, [])
                if e["event_id"] <= up_to_event_id
            ][-window:]
            if not hist:
                return policy_header_tokens + 120
            chars = len(json.dumps(hist, separators=(",", ":")))
            return policy_header_tokens + max(80, math.ceil(chars / 4.0))

        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT event_ts, channel, device_hash, ip_asn, geo_country, amount, beneficiary_id, payload "
                "FROM raw_events WHERE account_id = %s AND event_id <= %s "
                "ORDER BY event_id DESC LIMIT %s",
                (account_id, up_to_event_id, window),
            )
            rows = cur.fetchall()
        chars = len(json.dumps([list(r) for r in rows], default=str, separators=(",", ":")))
        return policy_header_tokens + max(80, math.ceil(chars / 4.0))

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

    def upsert_mandate(self, mandate: dict[str, Any]) -> None:
        """Persist a cryptographically signed KYA agent spend mandate."""
        key = (str(mandate["account_id"]), str(mandate["agent_id"]))
        self._mandates[key] = dict(mandate)
        if not self.mock and self._conn is not None:
            with self._conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO agent_mandates "
                    "(mandate_id, account_id, agent_id, max_amount, allowed_mccs, merchant_allowlist, "
                    "expires_at, spent_amount, hmac_user_sig) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s::timestamptz, %s, %s) "
                    "ON CONFLICT (mandate_id) DO UPDATE SET max_amount = EXCLUDED.max_amount, "
                    "allowed_mccs = EXCLUDED.allowed_mccs, merchant_allowlist = EXCLUDED.merchant_allowlist, "
                    "expires_at = EXCLUDED.expires_at, spent_amount = EXCLUDED.spent_amount, "
                    "hmac_user_sig = EXCLUDED.hmac_user_sig",
                    (
                        mandate["mandate_id"],
                        mandate["account_id"],
                        mandate["agent_id"],
                        float(mandate["max_amount"]),
                        list(mandate.get("allowed_mccs") or []),
                        list(mandate.get("merchant_allowlist") or []),
                        mandate["expires_at"],
                        float(mandate.get("spent_amount") or 0.0),
                        mandate["hmac_user_sig"],
                    ),
                )

    def get_active_mandate(self, account_id: str, agent_id: str) -> dict[str, Any] | None:
        """Look up active KYA spend mandate for `(account_id, agent_id)`."""
        cached = self._mandates.get((account_id, agent_id))
        if self.mock or cached is not None or self._conn is None:
            return cached
        with self._conn.cursor() as cur:
            cur.execute(
                "SELECT mandate_id, account_id, agent_id, max_amount, allowed_mccs, "
                "merchant_allowlist, expires_at::text, spent_amount, hmac_user_sig "
                "FROM agent_mandates WHERE account_id = %s AND agent_id = %s "
                "ORDER BY created_at DESC LIMIT 1",
                (account_id, agent_id),
            )
            row = cur.fetchone()
            if not row:
                return None
            rec = {
                "mandate_id": row[0],
                "account_id": row[1],
                "agent_id": row[2],
                "max_amount": float(row[3]),
                "allowed_mccs": list(row[4]),
                "merchant_allowlist": list(row[5]),
                "expires_at": row[6],
                "spent_amount": float(row[7]),
                "hmac_user_sig": row[8],
            }
            self._mandates[(account_id, agent_id)] = rec
            return rec

    def record_mandate_spend(self, account_id: str, agent_id: str, delta_amount: float) -> None:
        """Increment cumulative spent_amount on an approved KYA agent transaction."""
        mandate = self._mandates.get((account_id, agent_id))
        if mandate is not None:
            mandate["spent_amount"] = round(float(mandate.get("spent_amount") or 0.0) + float(delta_amount), 2)
        if not self.mock and self._conn is not None and mandate is not None:
            with self._conn.cursor() as cur:
                cur.execute(
                    "UPDATE agent_mandates SET spent_amount = spent_amount + %s WHERE mandate_id = %s",
                    (float(delta_amount), mandate["mandate_id"]),
                )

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
        if not self._has_pgvector:
            with self._conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO attack_embeddings (pattern_id, summary, attack_type, confirmed, embedding) "
                    "VALUES (%s, %s, %s, %s, %s::double precision[]) "
                    "ON CONFLICT (pattern_id) DO UPDATE SET summary = EXCLUDED.summary, "
                    "attack_type = EXCLUDED.attack_type, confirmed = EXCLUDED.confirmed, embedding = EXCLUDED.embedding",
                    (pattern_id, summary, attack_type, confirmed, vec),
                )
            return vec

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
        if not self._has_pgvector:
            with self._conn.cursor() as cur:
                cur.execute(
                    "SELECT pattern_id, summary, attack_type, embedding "
                    "FROM attack_embeddings WHERE confirmed = TRUE AND embedding IS NOT NULL"
                )
                rows = cur.fetchall()
            scored_amp: list[dict[str, Any]] = []
            for r in rows:
                sim = _cosine_dot(qvec, [float(x) for x in r[3]])
                if sim >= min_similarity:
                    scored_amp.append(
                        {
                            "pattern_id": r[0],
                            "summary": r[1],
                            "attack_type": r[2],
                            "similarity": round(float(sim), 3),
                        }
                    )
            scored_amp.sort(key=lambda item: item["similarity"], reverse=True)
            return scored_amp[:limit]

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

    def hybrid_match_sequence(
        self,
        query_text: str,
        limit: int = 3,
        min_similarity: float = 0.35,
        rrf_k: int = 60,
    ) -> list[dict[str, Any]]:
        """Hybrid BM25 (tsvector/TF-IDF) + dense `pgvector` cosine search fused via RRF."""
        qvec = compute_sequence_embedding(query_text, dim=384)
        q_tokens = _TOKEN_RE.findall((query_text or "").lower())
        q_token_set = set(q_tokens)

        if self.mock:
            confirmed = [rec for rec in self._attack_embeddings.values() if rec["confirmed"]]
            if not confirmed:
                return []

            n_docs = len(confirmed)
            df: dict[str, int] = defaultdict(int)
            doc_tokens_map: dict[str, list[str]] = {}
            for rec in confirmed:
                toks = _TOKEN_RE.findall(str(rec["summary"]).lower())
                doc_tokens_map[rec["pattern_id"]] = toks
                for t in set(toks):
                    df[t] += 1
            avg_dl = sum(len(toks) for toks in doc_tokens_map.values()) / max(1, n_docs)

            vec_scores: dict[str, float] = {}
            bm25_scores: dict[str, float] = {}
            k1, b = 1.2, 0.75
            for rec in confirmed:
                pid = rec["pattern_id"]
                vec_scores[pid] = _cosine_dot(qvec, rec["embedding"])
                toks = doc_tokens_map[pid]
                dl = len(toks)
                bm25 = 0.0
                if dl > 0 and q_token_set:
                    tf_map: dict[str, int] = defaultdict(int)
                    for t in toks:
                        tf_map[t] += 1
                    for qt in q_token_set:
                        tf = tf_map.get(qt, 0)
                        if tf == 0:
                            continue
                        idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
                        bm25 += idf * (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / max(1.0, avg_dl)))
                bm25_scores[pid] = bm25

            vec_ranked = sorted(vec_scores.items(), key=lambda kv: kv[1], reverse=True)
            bm25_ranked = sorted(bm25_scores.items(), key=lambda kv: kv[1], reverse=True)
            vec_rank_map = {pid: idx + 1 for idx, (pid, _) in enumerate(vec_ranked)}
            bm25_rank_map = {pid: idx + 1 for idx, (pid, _) in enumerate(bm25_ranked)}

            fused: list[dict[str, Any]] = []
            for rec in confirmed:
                pid = rec["pattern_id"]
                v_sim = vec_scores[pid]
                b_sc = bm25_scores[pid]
                if v_sim < min_similarity and b_sc <= 0.0:
                    continue
                rrf = (1.0 / (rrf_k + vec_rank_map[pid])) + (
                    (1.0 / (rrf_k + bm25_rank_map[pid])) if b_sc > 0.0 else 0.0
                )
                fused.append(
                    {
                        "pattern_id": pid,
                        "summary": rec["summary"],
                        "attack_type": rec["attack_type"],
                        "vector_similarity": round(float(v_sim), 4),
                        "bm25_score": round(float(b_sc), 4),
                        "rrf_score": round(float(rrf), 6),
                        "similarity": round(float(v_sim), 3),
                        "retrieval_mode": "hybrid_bm25_pgvector_rrf",
                    }
                )
            fused.sort(key=lambda item: item["rrf_score"], reverse=True)
            return fused[:limit]

        assert self._conn is not None
        if not self._has_pgvector:
            with self._conn.cursor() as cur:
                cur.execute(
                    "SELECT pattern_id, summary, attack_type, embedding, "
                    "       COALESCE(ts_rank_cd(summary_tsv, plainto_tsquery('english', %s)), 0.0) AS bm25_score "
                    "FROM attack_embeddings WHERE confirmed = TRUE AND embedding IS NOT NULL",
                    (query_text,),
                )
                rows = cur.fetchall()
            if not rows:
                return []
            vec_scores_amp: dict[str, float] = {}
            bm25_scores_amp: dict[str, float] = {}
            row_map: dict[str, Any] = {}
            for r in rows:
                pid = str(r[0])
                row_map[pid] = r
                vec_scores_amp[pid] = _cosine_dot(qvec, [float(x) for x in r[3]])
                bm25_scores_amp[pid] = float(r[4])
            vec_ranked_amp = sorted(vec_scores_amp.items(), key=lambda kv: kv[1], reverse=True)
            bm25_ranked_amp = sorted(bm25_scores_amp.items(), key=lambda kv: kv[1], reverse=True)
            vec_rank_amp = {pid: idx + 1 for idx, (pid, _) in enumerate(vec_ranked_amp)}
            bm25_rank_amp = {pid: idx + 1 for idx, (pid, _) in enumerate(bm25_ranked_amp)}
            fused_amp: list[dict[str, Any]] = []
            for pid, r in row_map.items():
                v_sim = vec_scores_amp[pid]
                b_sc = bm25_scores_amp[pid]
                if v_sim < min_similarity and b_sc <= 0.0:
                    continue
                rrf = (1.0 / (rrf_k + vec_rank_amp[pid])) + (
                    (1.0 / (rrf_k + bm25_rank_amp[pid])) if b_sc > 0.0 else 0.0
                )
                fused_amp.append(
                    {
                        "pattern_id": pid,
                        "summary": r[1],
                        "attack_type": r[2],
                        "vector_similarity": round(float(v_sim), 4),
                        "bm25_score": round(float(b_sc), 4),
                        "rrf_score": round(float(rrf), 6),
                        "similarity": round(float(v_sim), 3),
                        "retrieval_mode": "hybrid_bm25_amp_array_rrf",
                    }
                )
            fused_amp.sort(key=lambda item: item["rrf_score"], reverse=True)
            return fused_amp[:limit]

        vec_literal = "[" + ",".join(f"{x:.6f}" for x in qvec) + "]"
        with self._conn.cursor() as cur:
            cur.execute(
                "WITH vec AS ("
                "  SELECT pattern_id, summary, attack_type, 1 - (embedding <=> %s::vector) AS vec_sim, "
                "         ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS vec_rank "
                "  FROM attack_embeddings WHERE confirmed = TRUE "
                "  ORDER BY embedding <=> %s::vector LIMIT %s"
                "), lex AS ("
                "  SELECT pattern_id, ts_rank_cd(summary_tsv, plainto_tsquery('english', %s)) AS bm25_score, "
                "         ROW_NUMBER() OVER (ORDER BY ts_rank_cd(summary_tsv, plainto_tsquery('english', %s)) DESC) AS lex_rank "
                "  FROM attack_embeddings "
                "  WHERE confirmed = TRUE AND summary_tsv @@ plainto_tsquery('english', %s) "
                "  LIMIT %s"
                ") "
                "SELECT v.pattern_id, v.summary, v.attack_type, v.vec_sim, COALESCE(l.bm25_score, 0.0), "
                "       (1.0 / (%s + v.vec_rank)) + COALESCE(1.0 / (%s + l.lex_rank), 0.0) AS rrf_score "
                "FROM vec v LEFT JOIN lex l ON v.pattern_id = l.pattern_id "
                "ORDER BY rrf_score DESC LIMIT %s",
                (
                    vec_literal,
                    vec_literal,
                    vec_literal,
                    max(limit * 4, 20),
                    query_text,
                    query_text,
                    query_text,
                    max(limit * 4, 20),
                    rrf_k,
                    rrf_k,
                    limit,
                ),
            )
            rows = cur.fetchall()
        return [
            {
                "pattern_id": r[0],
                "summary": r[1],
                "attack_type": r[2],
                "vector_similarity": round(float(r[3]), 4),
                "bm25_score": round(float(r[4]), 4),
                "rrf_score": round(float(r[5]), 6),
                "similarity": round(float(r[3]), 3),
                "retrieval_mode": "hybrid_bm25_pgvector_rrf",
            }
            for r in rows
            if float(r[3]) >= min_similarity or float(r[4]) > 0.0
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
        adjudication_status: str = "PENDING",
        adjudication_source: str | None = None,
    ) -> None:
        record = {
            "account_id": account_id,
            "trigger_event_id": trigger_event_id,
            "run_mode": run_mode,
            "action": action,
            "risk_score": round(risk_score, 3),
            "conformal_p_value": round(conformal_p_value, 4) if conformal_p_value is not None else None,
            "adjudication_status": adjudication_status,
            "adjudication_source": adjudication_source,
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
                    "adjudication_status, adjudication_source, meko_conversation_id, meko_artifact_hash, reasoning_summary) "
                    "VALUES (%s, (SELECT event_id FROM raw_events WHERE event_id = %s), %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        account_id,
                        trigger_event_id,
                        run_mode,
                        action,
                        round(risk_score, 3),
                        round(conformal_p_value, 4) if conformal_p_value is not None else None,
                        adjudication_status,
                        adjudication_source,
                        meko_conversation_id,
                        meko_artifact_hash,
                        reasoning_summary,
                    ),
                )

    def update_decision_adjudication(self, event_id: int, status: str, source: str) -> None:
        """Update delayed adjudication outcome (`CONFIRMED_FRAUD` or `FALSE_POSITIVE`)."""
        for rec in self._decisions:
            if rec.get("trigger_event_id") == event_id:
                rec["adjudication_status"] = status
                rec["adjudication_source"] = source
        if not self.mock and self._conn is not None:
            with self._conn.cursor() as cur:
                cur.execute(
                    "UPDATE fraud_decisions SET adjudication_status = %s, adjudication_source = %s "
                    "WHERE trigger_event_id = %s",
                    (status, source, event_id),
                )
