"""
Meko Cloud client wrapper for ContextCon Challenge 03 (MEKOSUN).

Supports two backends behind a unified interface:
  1. Live Meko Cloud (MCP Streamable HTTP at https://mcp.mekodata.ai/mcp +
     Datapack REST API at https://api.mekodata.ai/api/v1)
  2. Local in-memory simulator (--mock) so the full 2,000-event A/B evaluation
     can be tested deterministically without consuming cloud quotas.
"""

from __future__ import annotations

import asyncio
import atexit
import base64
import hashlib
import json
import os
import re
import threading
import time
import urllib.parse
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import warnings

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from .provenance import warn_if_default_secrets_in_live_mode

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


@dataclass
class MemoryRecord:
    memory_id: str
    datapack_id: str
    agent_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    promoted: bool = False


class _MekoMCPTransport:
    """Runs a persistent Streamable HTTP MCP ClientSession on a background asyncio loop thread."""

    def __init__(self, mcp_url: str, api_key: str, timeout: float = 60.0) -> None:
        self.mcp_url = mcp_url
        self.api_key = api_key
        self.timeout = timeout
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._session: ClientSession | None = None
        self._stop_event: asyncio.Event | None = None
        self._ready_event: threading.Event | None = None
        self._startup_error: BaseException | None = None

    def _ensure_connected(self) -> None:
        with self._lock:
            if self._session is not None and self._loop is not None and self._thread is not None and self._thread.is_alive():
                return
            self._close_unlocked()
            self._startup_error = None
            self._ready_event = threading.Event()
            self._thread = threading.Thread(
                target=self._thread_main,
                name="meko-mcp-transport",
                daemon=True,
            )
            self._thread.start()
            ready = self._ready_event
        if not ready.wait(timeout=30.0):
            raise RuntimeError(f"Timed out connecting to Meko MCP at {self.mcp_url}")
        if self._startup_error is not None:
            err = self._startup_error
            self.close()
            raise RuntimeError(f"Failed to connect to Meko MCP at {self.mcp_url}: {err}") from err

    def _thread_main(self) -> None:
        try:
            asyncio.run(self._run_session())
        except BaseException as exc:
            self._startup_error = exc
            if self._ready_event is not None:
                self._ready_event.set()

    async def _run_session(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._stop_event = asyncio.Event()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": "meko-mcp-installer/1.0",
        }
        try:
            async with httpx.AsyncClient(
                headers=headers,
                timeout=httpx.Timeout(self.timeout, connect=15.0),
            ) as http_client:
                async with streamable_http_client(self.mcp_url, http_client=http_client) as (
                    read_stream,
                    write_stream,
                ):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        self._session = session
                        if self._ready_event is not None:
                            self._ready_event.set()
                        await self._stop_event.wait()
        finally:
            self._session = None
            self._loop = None
            self._stop_event = None
            if self._ready_event is not None:
                self._ready_event.set()

    @staticmethod
    def _unpack_result(tool_name: str, result: Any) -> dict[str, Any]:
        is_error = bool(getattr(result, "is_error", False))
        parsed_items: list[Any] = []
        raw_texts: list[str] = []
        for item in getattr(result, "content", None) or []:
            txt = getattr(item, "text", None)
            if txt is not None:
                raw_texts.append(txt)
                try:
                    parsed_items.append(json.loads(txt))
                except json.JSONDecodeError:
                    parsed_items.append(txt)
            else:
                parsed_items.append(item)

        if is_error:
            detail = " ".join(raw_texts) or str(parsed_items)
            raise RuntimeError(f"Meko MCP tool '{tool_name}' error: {detail}")

        if len(parsed_items) == 1 and isinstance(parsed_items[0], dict):
            payload = parsed_items[0]
            if "error" in payload and payload["error"]:
                raise RuntimeError(f"Meko MCP tool '{tool_name}' returned error: {payload}")
            return payload

        structured = getattr(result, "structured_content", None)
        if isinstance(structured, dict):
            if isinstance(structured.get("result"), str):
                try:
                    inner = json.loads(structured["result"])
                    if isinstance(inner, dict):
                        if "error" in inner and inner["error"]:
                            raise RuntimeError(f"Meko MCP tool '{tool_name}' returned error: {inner}")
                        return inner
                except json.JSONDecodeError:
                    pass
            return structured

        if parsed_items:
            return {"items": parsed_items}
        return {}

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                self._ensure_connected()
                assert self._loop is not None and self._session is not None
                fut: Future[Any] = asyncio.run_coroutine_threadsafe(
                    self._session.call_tool(tool_name, arguments),
                    self._loop,
                )
                result = fut.result(timeout=self.timeout)
                return self._unpack_result(tool_name, result)
            except (httpx.HTTPError, OSError, ConnectionError, RuntimeError) as exc:
                last_exc = exc
                # Retry once on transient transport/session failures, not on explicit tool errors
                if "Meko MCP tool '" in str(exc) or attempt == 1:
                    raise
                self.close()
        assert last_exc is not None
        raise last_exc

    def _close_unlocked(self) -> None:
        loop = self._loop
        stop_event = self._stop_event
        thread = self._thread
        if loop is not None and stop_event is not None and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(stop_event.set)
            except RuntimeError:
                pass
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=5.0)
        self._thread = None
        self._session = None
        self._loop = None
        self._stop_event = None

    def close(self) -> None:
        with self._lock:
            self._close_unlocked()


class MekoClient:
    """Client for Meko Cloud MCP + REST with V2 Two-Speed Hot/Warm Context Plane."""

    def __init__(
        self,
        live_datapack_id: str,
        patterns_datapack_id: str,
        mcp_url: str | None = None,
        api_key: str | None = None,
        api_url: str | None = None,
        mock: bool = True,
        consortium_datapack_id: str | None = None,
        async_warm_writes: bool = True,
    ) -> None:
        self.live_datapack_id = live_datapack_id
        self.patterns_datapack_id = patterns_datapack_id
        # Conserve Free-Tier datapack quota via virtual namespace in patterns datapack unless overridden
        self.consortium_datapack_id = (
            consortium_datapack_id
            or os.getenv("MEKO_CONSORTIUM_DATAPACK_ID")
            or patterns_datapack_id
        )
        self.mcp_url = mcp_url or os.getenv("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
        self.api_url = (api_url or os.getenv("MEKO_API_URL", "https://api.mekodata.ai/api/v1")).rstrip("/")
        self.api_key = api_key if api_key is not None else os.getenv("MEKO_API_KEY", "")
        self.mock = mock or not bool(self.api_key)
        self.async_warm_writes = async_warm_writes

        self._memories: dict[str, list[MemoryRecord]] = {
            live_datapack_id: [],
            patterns_datapack_id: [],
        }
        self._memories_by_account: dict[str, dict[str, list[MemoryRecord]]] = {
            live_datapack_id: {},
            patterns_datapack_id: {},
        }
        self._live_account_memories: dict[str, dict[str, list[dict[str, Any]]]] = {
            live_datapack_id: {},
            patterns_datapack_id: {},
        }
        self._live_memory_counts: dict[str, int] = {
            live_datapack_id: 0,
            patterns_datapack_id: 0,
        }
        # Two-Speed HotContextCache (read in <1ms on hot transaction path, refreshed asynchronously)
        self._hot_lock = threading.RLock()
        self._hot_account_memories: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self._hot_ring_memories: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self._hot_patterns: dict[str, list[dict[str, Any]]] = {}
        self._hot_kb_chunks: dict[str, list[dict[str, Any]]] = {}
        self._local_playbook_sections: list[dict[str, Any]] = self._load_local_playbook_sections()
        self._patterns_hydrated: bool = False
        self._warm_search_last_ts: dict[tuple[str, str], float] = {}
        self._account_conv_uuids: dict[tuple[str, str], str] = {}
        self._resolved_memory_ids: dict[str, str] = {}
        self._uploaded_artifact_hashes: set[str] = set()
        self._flushed_token_index: int = 0

        # Real Meko Cloud `token_savings` payload tracking (populated ONLY in live mode)
        self._cloud_token_savings: dict[str, Any] = {
            "live_queries_with_savings": 0,
            "latest_reported_total_tokens": None,
            "latest_reported_tokens_saved": None,
            "max_reported_tokens_saved": 0,
            "raw_samples": [],
        }

        self._conversations: dict[str, list[dict[str, Any]]] = {}
        self._conv_aliases: dict[str, str] = {}
        self._conversation_agents: dict[str, str] = {}
        self._session_conversations: dict[str, str] = {}
        self._artifacts: dict[str, dict[str, Any]] = {}
        self._token_usage: list[dict[str, Any]] = []
        self._memory_cache: dict[str, dict[str, Any]] = {}

        self._mcp: _MekoMCPTransport | None = None
        self._http: httpx.Client | None = None
        self._warm_executor: ThreadPoolExecutor | None = None
        self._warm_futures: list[Future[Any]] = []
        if not self.mock:
            warn_if_default_secrets_in_live_mode()
            self._mcp = _MekoMCPTransport(self.mcp_url, self.api_key)
            self._http = httpx.Client(
                base_url=self.api_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "User-Agent": "meko-mcp-installer/1.0",
                },
                timeout=30.0,
            )
            if self.async_warm_writes:
                self._warm_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="meko-warm")
            atexit.register(self.close)

    def __enter__(self) -> "MekoClient":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def close(self) -> None:
        with self._hot_lock:
            has_pending = bool(self._warm_futures) or (self._flushed_token_index < len(self._token_usage))
        if has_pending:
            self.flush_warm_queue(timeout=15.0)
        if self._warm_executor is not None:
            self._warm_executor.shutdown(wait=False, cancel_futures=True)
            self._warm_executor = None
        if self._mcp is not None:
            self._mcp.close()
        if self._http is not None:
            self._http.close()
            self._http = None

    def submit_warm_task(self, fn: Any, *args: Any, **kwargs: Any) -> None:
        """Schedule an out-of-band Meko Cloud MCP call on the warm background worker."""
        if self.mock or self._warm_executor is None:
            fn(*args, **kwargs)
            return
        with self._hot_lock:
            self._warm_futures = [f for f in self._warm_futures if not f.done()]
            self._warm_futures.append(self._warm_executor.submit(fn, *args, **kwargs))

    def flush_warm_queue(self, timeout: float = 25.0) -> dict[str, int]:
        """Drain queued async warm MCP tasks and flush aggregated token usage."""
        if not self.mock and self._flushed_token_index < len(self._token_usage):
            pending_toks = self._token_usage[self._flushed_token_index :]
            self._flushed_token_index = len(self._token_usage)
            sum_in = sum(int(t.get("input_tokens") or 0) for t in pending_toks)
            sum_out = sum(int(t.get("output_tokens") or 0) for t in pending_toks)
            if (sum_in + sum_out) > 0 and self._mcp is not None:
                def _flush_tokens() -> None:
                    conv_id = self._ensure_conversation_id(self.live_datapack_id, agent_id="risk-orchestrator")
                    self._mcp.call_tool(
                        "track_token_usage",
                        {
                            "datapack_id": self.live_datapack_id,
                            "conversation_id": conv_id,
                            "name": "Fraud Collective Batch (risk-orchestrator)",
                            "input_tokens": sum_in,
                            "output_tokens": sum_out,
                            "total_tokens": sum_in + sum_out,
                        },
                    )
                self.submit_warm_task(_flush_tokens)

        with self._hot_lock:
            pending = list(self._warm_futures)
        completed = 0
        errors = 0
        cancelled = 0
        deadline = time.monotonic() + timeout
        for fut in pending:
            rem = deadline - time.monotonic()
            if rem <= 0:
                if fut.cancel():
                    cancelled += 1
                continue
            try:
                fut.result(timeout=rem)
                completed += 1
            except Exception:
                errors += 1
        for fut in pending:
            if not fut.done() and fut.cancel():
                cancelled += 1
        with self._hot_lock:
            self._warm_futures = []
        if errors > 0 or cancelled > 0:
            warnings.warn(
                f"Warm Meko queue flush incomplete: completed={completed}, errors={errors}, cancelled={cancelled}",
                RuntimeWarning,
                stacklevel=2,
            )
        return {"completed": completed, "errors": errors, "cancelled": cancelled}

    def resolve_memory_id(self, mem_id: str) -> str:
        """Resolve an optimistic `hot_*` memory ID to its confirmed Meko Cloud UUID."""
        with self._hot_lock:
            return self._resolved_memory_ids.get(mem_id, mem_id)

    def resolve_account_conversation_id(self, datapack_id: str, account_id: str) -> str:
        """Return confirmed Meko Cloud per-account conversation UUID if available."""
        with self._hot_lock:
            return (
                self._account_conv_uuids.get((datapack_id, account_id))
                or self._session_conversations.get(datapack_id)
                or f"trace_{account_id}"
            )

    def _ensure_account_conversation_id(
        self, datapack_id: str, account_id: str, agent_id: str = "risk-orchestrator"
    ) -> str:
        """Create or return a real per-account Meko conversation UUID for incident traces & SARs."""
        key = (datapack_id, account_id)
        with self._hot_lock:
            existing = self._account_conv_uuids.get(key)
            if existing:
                return existing
        conv_id = self.conversation_create(
            datapack_id=datapack_id,
            title=f"fraud-incident-{account_id}",
            agent_id=agent_id,
        )
        with self._hot_lock:
            resolved = self._account_conv_uuids.setdefault(key, conv_id)
            self._conv_aliases[resolved] = f"trace_{account_id}"
            return resolved

    def hydrate_patterns_from_cloud(self, limit: int = 50) -> int:
        """Load pre-existing promoted TTP patterns from Meko Cloud into `_hot_patterns`."""
        with self._hot_lock:
            if self.mock or self._patterns_hydrated:
                return len(self._hot_patterns.get(self.patterns_datapack_id, []))
            self._patterns_hydrated = True
        try:
            raw = self.list_memories(self.patterns_datapack_id, promoted=False, page=1, page_size=limit)
            items = raw.get("memories") or raw.get("results") or []
            loaded = 0
            for item in items:
                if not isinstance(item, dict):
                    continue
                entry = {
                    "memory_id": str(item.get("id") or item.get("memory_id") or ""),
                    "agent_id": str(item.get("agent_id") or "analyst-promoter"),
                    "text": str(item.get("data") or item.get("memory") or item.get("text") or ""),
                    "metadata": item.get("metadata") if isinstance(item.get("metadata"), dict) else {},
                    "score": 0.90,
                    "promoted": True,
                }
                if entry["text"]:
                    self._update_hot_cache(self.patterns_datapack_id, entry)
                    loaded += 1
            return loaded
        except Exception as exc:
            warnings.warn(f"Cloud pattern cache hydration failed: {exc}", RuntimeWarning, stacklevel=2)
            return 0

    def _update_hot_cache(self, datapack_id: str, entry: dict[str, Any], replace_id: str | None = None) -> None:
        meta = entry.get("metadata") or {}
        acct_id = str(meta.get("account_id") or "")
        dev = str(meta.get("device_hash") or "")
        ben = str(meta.get("beneficiary_id") or "")
        with self._hot_lock:
            if acct_id:
                bucket = self._hot_account_memories.setdefault(datapack_id, {}).setdefault(acct_id, [])
                if replace_id:
                    replaced = False
                    for item in bucket:
                        if item.get("memory_id") == replace_id:
                            item.update(entry)
                            replaced = True
                            break
                    if not replaced:
                        bucket.append(entry)
                else:
                    mid = entry.get("memory_id")
                    if not mid or not any(x.get("memory_id") == mid and mid for x in bucket):
                        bucket.append(entry)
            if dev and meta.get("is_ring_alert"):
                self._hot_ring_memories.setdefault(datapack_id, {}).setdefault(f"dev:{dev}", []).append(entry)
            if ben and meta.get("is_ring_alert"):
                self._hot_ring_memories.setdefault(datapack_id, {}).setdefault(f"ben:{ben}", []).append(entry)
            if datapack_id == self.patterns_datapack_id or entry.get("promoted"):
                pat_bucket = self._hot_patterns.setdefault(self.patterns_datapack_id, [])
                mid = entry.get("memory_id")
                if not mid or not any(x.get("memory_id") == mid and mid for x in pat_bucket):
                    pat_bucket.append(entry)

    def _load_local_playbook_sections(self) -> list[dict[str, Any]]:
        """Parse `docs/fraud_playbooks.md` into section-level policy citations."""
        pb_path = Path(__file__).resolve().parents[1] / "docs" / "fraud_playbooks.md"
        if not pb_path.exists():
            return []
        text = pb_path.read_text(encoding="utf-8")
        sections: list[dict[str, Any]] = []
        blocks = re.split(r"(?m)^##\s+", text)
        for blk in blocks[1:]:
            lines = [ln.strip() for ln in blk.splitlines() if ln.strip() and ln.strip() != "---"]
            if not lines:
                continue
            heading = lines[0]
            m = re.match(r"^(\d+)\.\s*(.+)$", heading)
            num = m.group(1) if m else str(len(sections) + 1)
            title = m.group(2) if m else heading
            body_text = " ".join(
                re.sub(r"[`*|>]", "", ln) for ln in lines[1:]
            )
            body_text = re.sub(r"\s+", " ", body_text).strip()
            excerpt = body_text[:200] + ("…" if len(body_text) > 200 else "")
            low = (title + " " + body_text).lower()
            tags: set[str] = set()
            if any(k in low for k in ("tma-nm", "privilege separation", "poison", "travel exemption")):
                tags.update({"poisoning", "travel"})
            if any(k in low for k in ("coercion", "speed-bump", "app ", "authorized push payment")):
                tags.add("coercion")
            if any(k in low for k in ("kya", "ap2", "spend mandate", "agent_commerce")):
                tags.add("kya")
            if any(k in low for k in ("deepfake", "vishing", "voice", "aal3")):
                tags.add("voice")
            if any(k in low for k in ("consortium", "hmac", "mule")):
                tags.add("consortium")
            if any(k in low for k in ("adjudicat", "promote", "ipcw", "drift")):
                tags.add("governance")
            if any(k in low for k in ("threshold", "sla", "hot/warm", "step_up", "block")):
                tags.add("thresholds")
            keywords = {
                tok
                for tok in re.findall(r"[a-z0-9_-]{3,}", low)
                if tok not in {"and", "the", "for", "with", "into", "from", "that", "this", "only"}
            }
            sections.append(
                {
                    "policy_id": f"Playbook §{num}",
                    "section": title,
                    "excerpt": excerpt,
                    "source": "local_playbook_seed",
                    "rerank_score": None,
                    "document_id": None,
                    "tags": tags,
                    "keywords": keywords,
                }
            )
        return sections

    def _cache_kb_chunks(self, datapack_id: str, chunks: list[dict[str, Any]]) -> None:
        """Normalize and cache Meko Cloud `knowledge_base` RAG chunks for fast grounded citations."""
        if not chunks:
            return
        with self._hot_lock:
            bucket = self._hot_kb_chunks.setdefault(datapack_id, [])
            seen_ids = {c.get("chunk_id") for c in bucket if c.get("chunk_id")}
            for item in chunks:
                if not isinstance(item, dict):
                    continue
                chunk_id = str(item.get("id") or item.get("chunk_id") or "")
                raw_txt = str(item.get("chunk_text") or item.get("text") or "").strip()
                if not raw_txt:
                    continue
                policy_id = "Meko KB"
                section = "Fraud Playbook"
                body = raw_txt
                m_sec = re.match(r"^Section:\s*[^>]+>\s*(\d+)\.\s*([^\n]+)\s*(.*)$", raw_txt, re.DOTALL)
                if m_sec:
                    policy_id = f"Playbook §{m_sec.group(1)}"
                    section = m_sec.group(2).strip()
                    body = re.sub(r"\s+", " ", m_sec.group(3)).strip()
                else:
                    body = re.sub(r"\s+", " ", raw_txt).strip()
                excerpt = body[:200] + ("…" if len(body) > 200 else "")
                low = (section + " " + body).lower()
                tags: set[str] = set()
                if any(k in low for k in ("tma-nm", "privilege separation", "poison", "travel exemption")):
                    tags.update({"poisoning", "travel"})
                if any(k in low for k in ("coercion", "speed-bump", "app ", "authorized push payment")):
                    tags.add("coercion")
                if any(k in low for k in ("kya", "ap2", "spend mandate", "agent_commerce")):
                    tags.add("kya")
                if any(k in low for k in ("deepfake", "vishing", "voice", "aal3")):
                    tags.add("voice")
                if any(k in low for k in ("consortium", "hmac", "mule")):
                    tags.add("consortium")
                if any(k in low for k in ("adjudicat", "promote", "ipcw", "drift")):
                    tags.add("governance")
                if any(k in low for k in ("threshold", "sla", "hot/warm", "step_up", "block")):
                    tags.add("thresholds")
                keywords = {
                    tok
                    for tok in re.findall(r"[a-z0-9_-]{3,}", low)
                    if tok not in {"and", "the", "for", "with", "into", "from", "that", "this", "only"}
                }
                rec = {
                    "chunk_id": chunk_id,
                    "policy_id": policy_id,
                    "section": section,
                    "excerpt": excerpt,
                    "source": "meko_cloud_kb",
                    "rerank_score": round(float(item.get("rerank_score") or 0.0), 3)
                    if item.get("rerank_score") is not None
                    else None,
                    "document_id": item.get("document_id"),
                    "tags": tags,
                    "keywords": keywords,
                }
                if chunk_id and chunk_id in seen_ids:
                    for idx, existing in enumerate(bucket):
                        if existing.get("chunk_id") == chunk_id:
                            bucket[idx] = rec
                            break
                else:
                    bucket.append(rec)
                    if chunk_id:
                        seen_ids.add(chunk_id)

    def hydrate_kb_from_cloud(self, datapack_id: str | None = None) -> int:
        """Warm the local KB cache from Meko Cloud indexed playbook documents once per run."""
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return len(self._local_playbook_sections)
        queries = [
            "TMA-NM Structural Privilege Separation travel exemption AAL2 policy",
            "APP coercion Cognitive Speed-Bump consortium HMAC deepfake voice AAL3",
            "KYA AP2 spend mandate decision thresholds promoted patterns IPCW governance",
        ]
        for q in queries:
            try:
                self.context_search(
                    datapack_id=dp,
                    agent_id="risk-orchestrator",
                    query=q,
                    limit=4,
                    prompt="Hydrate Fraud Ops Playbook V2 policy rules from Meko Knowledge Base.",
                )
            except Exception:
                continue
        with self._hot_lock:
            return len(self._hot_kb_chunks.get(dp, []))

    def search_knowledge_base(
        self,
        datapack_id: str,
        query: str,
        tags: list[str] | None = None,
        limit: int = 2,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant Knowledge Base policy citations (preferring live Meko Cloud KB chunks)."""
        tag_set = set(tags or [])
        q_tokens = {
            tok
            for tok in re.findall(r"[a-z0-9_-]{3,}", query.lower())
            if tok not in {"and", "the", "for", "with", "into", "from", "that", "this", "none"}
        }
        with self._hot_lock:
            cloud_chunks = list(self._hot_kb_chunks.get(datapack_id, []))
        pool = cloud_chunks + [
            c
            for c in self._local_playbook_sections
            if not any(cc.get("policy_id") == c.get("policy_id") for cc in cloud_chunks)
        ]
        scored: list[tuple[float, dict[str, Any]]] = []
        for item in pool:
            tag_hits = len(tag_set & item.get("tags", set()))
            kw_hits = len(q_tokens & item.get("keywords", set()))
            cloud_bonus = 1.5 if item.get("source") == "meko_cloud_kb" else 0.0
            score = cloud_bonus + tag_hits * 3.0 + min(4, kw_hits) * 0.45
            if score > 0 or tag_hits > 0:
                scored.append((score, item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        chosen = [item for _, item in scored[:limit]]
        if not chosen and pool:
            chosen = pool[:limit]
        return [
            {
                "policy_id": c["policy_id"],
                "section": c["section"],
                "excerpt": c["excerpt"],
                "source": c["source"],
                "rerank_score": c.get("rerank_score"),
                "document_id": c.get("document_id"),
            }
            for c in chosen
        ]

    def hot_ring_cache_lookup(
        self,
        datapack_id: str,
        device_hash: str | None = None,
        beneficiary_id: str | None = None,
        limit: int = 4,
    ) -> list[dict[str, Any]]:
        """Lookup shared ring alerts in local hot cache/mock store without polluting cloud search logs."""
        if self.mock:
            hits: list[dict[str, Any]] = []
            for rec in self._memories.get(datapack_id, []):
                meta = rec.metadata or {}
                if not meta.get("is_ring_alert"):
                    continue
                if (device_hash and meta.get("device_hash") == device_hash) or (
                    beneficiary_id and meta.get("beneficiary_id") == beneficiary_id
                ):
                    hits.append(
                        {
                            "memory_id": rec.memory_id,
                            "agent_id": rec.agent_id,
                            "text": rec.text,
                            "metadata": meta,
                            "score": 0.90,
                            "promoted": rec.promoted,
                        }
                    )
            return hits[:limit]
        with self._hot_lock:
            ring_map = self._hot_ring_memories.get(datapack_id, {})
            cand: list[dict[str, Any]] = []
            if device_hash:
                cand.extend(ring_map.get(f"dev:{device_hash}", []))
            if beneficiary_id:
                cand.extend(ring_map.get(f"ben:{beneficiary_id}", []))
            return cand[:limit]

    def _record_cloud_token_savings(self, raw_payload: Any) -> dict[str, Any] | None:
        """Record actual Meko Cloud `token_savings` payload without inventing raw baseline counts."""
        if not isinstance(raw_payload, dict) or not raw_payload:
            return None
        with self._hot_lock:
            self._cloud_token_savings["live_queries_with_savings"] += 1
            if "total_tokens" in raw_payload:
                self._cloud_token_savings["latest_reported_total_tokens"] = raw_payload["total_tokens"]
            if "tokens_saved" in raw_payload and raw_payload["tokens_saved"] is not None:
                try:
                    saved_int = int(raw_payload["tokens_saved"])
                    self._cloud_token_savings["latest_reported_tokens_saved"] = saved_int
                    if saved_int > int(self._cloud_token_savings["max_reported_tokens_saved"] or 0):
                        self._cloud_token_savings["max_reported_tokens_saved"] = saved_int
                except (TypeError, ValueError):
                    pass
            if len(self._cloud_token_savings["raw_samples"]) < 10:
                self._cloud_token_savings["raw_samples"].append(dict(raw_payload))
        return dict(raw_payload)

    def get_cloud_token_savings(self) -> dict[str, Any]:
        with self._hot_lock:
            return {
                "live_queries_with_savings": self._cloud_token_savings["live_queries_with_savings"],
                "latest_reported_total_tokens": self._cloud_token_savings["latest_reported_total_tokens"],
                "latest_reported_tokens_saved": self._cloud_token_savings["latest_reported_tokens_saved"],
                "max_reported_tokens_saved": self._cloud_token_savings["max_reported_tokens_saved"],
                "raw_samples": list(self._cloud_token_savings["raw_samples"][:3]),
                "source": "meko_mcp_live"
                if self._cloud_token_savings["live_queries_with_savings"] > 0
                else "unavailable_in_mock",
            }

    def _rest_request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        assert self._http is not None
        resp = self._http.request(method, path, **kwargs)
        if resp.status_code >= 400:
            raise RuntimeError(f"Meko REST {method} {path} failed ({resp.status_code}): {resp.text}")
        if not resp.content:
            return {}
        payload = resp.json()
        if isinstance(payload, dict) and payload.get("error"):
            raise RuntimeError(f"Meko REST {method} {path} error: {payload['error']}")
        return payload.get("data", payload) if isinstance(payload, dict) else {"data": payload}

    def _ensure_conversation_id(self, datapack_id: str, agent_id: str = "risk-orchestrator") -> str:
        """Return an active Meko conversation UUID for trace nesting on tool calls (thread-safe)."""
        with self._hot_lock:
            existing = self._session_conversations.get(datapack_id)
            if existing:
                return existing
        conv_id = self.conversation_create(
            datapack_id=datapack_id,
            title=f"mekosun-session-{datapack_id[:8]}",
            agent_id=agent_id,
        )
        with self._hot_lock:
            return self._session_conversations.setdefault(datapack_id, conv_id)

    @staticmethod
    def _is_uuid(value: str) -> bool:
        return bool(value and _UUID_RE.match(value))

    def list_datapacks(self) -> list[dict[str, Any]]:
        if self.mock:
            return [
                {"datapack_id": self.live_datapack_id, "datapack_name": "fraud-live-signals"},
                {"datapack_id": self.patterns_datapack_id, "datapack_name": "fraud-confirmed-patterns"},
            ]
        data = self._rest_request("GET", "/datapacks")
        return data if isinstance(data, list) else []

    def get_datapack_info(self, datapack_id: str, include_status: bool = True) -> dict[str, Any]:
        if self.mock:
            return {
                "datapack_id": datapack_id,
                "memory_count": len(self._memories.get(datapack_id, [])),
            }
        assert self._mcp is not None
        conv_id = self._ensure_conversation_id(datapack_id)
        return self._mcp.call_tool(
            "datapack_describe",
            {
                "datapack_id": datapack_id,
                "include_status": include_status,
                "conversation_id": conv_id,
            },
        )

    def update_datapack(
        self,
        datapack_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if description is not None:
            body["description"] = description
        if self.mock:
            return {"datapack_id": datapack_id, **body}
        return self._rest_request("PATCH", f"/datapacks/{datapack_id}", json=body)

    def memory_add(
        self,
        datapack_id: str,
        agent_id: str,
        text: str,
        metadata: dict[str, Any] | None = None,
        conversation_id: str | None = None,
        _replace_optimistic_id: str | None = None,
    ) -> dict[str, Any]:
        meta = dict(metadata or {})
        if not self.mock:
            assert self._mcp is not None
            conv_id = conversation_id or self._ensure_conversation_id(datapack_id, agent_id="risk-orchestrator")
            res = self._mcp.call_tool(
                "memory_add",
                {
                    "datapack_id": datapack_id,
                    "conversation_id": conv_id,
                    "agent_id": agent_id,
                    "text": text,
                    "metadata": json.dumps(meta),
                },
            )
            results = res.get("results") if isinstance(res, dict) else None
            mem_id = ""
            if isinstance(results, list) and results:
                first = results[0]
                if isinstance(first, dict):
                    mem_id = str(first.get("id") or "")
            if mem_id:
                self._memory_cache[mem_id] = {"agent_id": agent_id, "metadata": meta, "text": text}
                if _replace_optimistic_id:
                    with self._hot_lock:
                        self._resolved_memory_ids[_replace_optimistic_id] = mem_id
            acct_id = str(meta.get("account_id") or "")
            hot_entry = {
                "memory_id": mem_id or _replace_optimistic_id or f"live_{self._live_memory_counts.get(datapack_id, 0)}",
                "agent_id": agent_id,
                "text": text,
                "metadata": meta,
                "score": 0.92,
                "promoted": datapack_id == self.patterns_datapack_id,
            }
            if acct_id:
                with self._hot_lock:
                    live_bucket = self._live_account_memories.setdefault(datapack_id, {}).setdefault(acct_id, [])
                    if _replace_optimistic_id:
                        updated = False
                        for item in live_bucket:
                            if item.get("memory_id") == _replace_optimistic_id:
                                item.update(hot_entry)
                                updated = True
                                break
                        if not updated:
                            live_bucket.append(hot_entry)
                    else:
                        live_bucket.append(hot_entry)
            self._update_hot_cache(datapack_id, hot_entry, replace_id=_replace_optimistic_id)
            self._live_memory_counts[datapack_id] = self._live_memory_counts.get(datapack_id, 0) + 1
            return {"memory_id": mem_id, "datapack_id": datapack_id, "raw": res}

        mem_id = f"mem_{hashlib.sha256(f'{datapack_id}:{len(self._memories.get(datapack_id, []))}:{text}'.encode()).hexdigest()[:10]}"
        rec = MemoryRecord(
            memory_id=mem_id,
            datapack_id=datapack_id,
            agent_id=agent_id,
            text=text,
            metadata=meta,
        )
        self._memories.setdefault(datapack_id, []).append(rec)
        acct_id = str(meta.get("account_id") or "")
        if acct_id:
            self._memories_by_account.setdefault(datapack_id, {}).setdefault(acct_id, []).append(rec)
        self._update_hot_cache(
            datapack_id,
            {
                "memory_id": mem_id,
                "agent_id": agent_id,
                "text": text,
                "metadata": meta,
                "score": 0.92,
                "promoted": datapack_id == self.patterns_datapack_id,
            },
        )
        return {"memory_id": mem_id, "datapack_id": datapack_id}

    def enqueue_warm_memory_add(
        self,
        datapack_id: str,
        agent_id: str,
        text: str,
        metadata: dict[str, Any] | None = None,
        conversation_id: str | None = None,
    ) -> str:
        """Immediately populate HotContextCache (<1ms) and resolve real Meko UUID asynchronously."""
        meta = dict(metadata or {})
        optimistic_id = f"hot_{hashlib.sha256(f'{datapack_id}:{agent_id}:{text}'.encode()).hexdigest()[:10]}"
        entry = {
            "memory_id": optimistic_id,
            "agent_id": agent_id,
            "text": text,
            "metadata": meta,
            "score": 0.92,
            "promoted": False,
        }
        if self.mock:
            res = self.memory_add(datapack_id, agent_id, text, meta, conversation_id=conversation_id)
            return str(res.get("memory_id") or optimistic_id)

        self._update_hot_cache(datapack_id, entry)
        acct_id = str(meta.get("account_id") or "")
        if acct_id:
            with self._hot_lock:
                self._live_account_memories.setdefault(datapack_id, {}).setdefault(acct_id, []).append(entry)
        self.submit_warm_task(
            self.memory_add,
            datapack_id,
            agent_id,
            text,
            meta,
            conversation_id,
            optimistic_id,
        )
        return optimistic_id

    def context_search(
        self,
        datapack_id: str,
        agent_id: str,
        query: str,
        limit: int = 8,
        conversation_id: str | None = None,
        account_id: str | None = None,
        prompt: str | None = None,
    ) -> dict[str, Any]:
        """Entity-scoped hybrid search across memory, knowledge, and past conversations."""
        if not self.mock:
            assert self._mcp is not None
            conv_id = conversation_id or self._ensure_conversation_id(datapack_id, agent_id="risk-orchestrator")
            fetch_limit = max(limit, 16) if account_id else limit
            tool_args: dict[str, Any] = {
                "datapack_id": datapack_id,
                "conversation_id": conv_id,
                "agent_id": agent_id,
                "query": query,
                "limit": fetch_limit,
            }
            if prompt:
                tool_args["prompt"] = prompt
            try:
                res = self._mcp.call_tool("context_search", tool_args)
            except RuntimeError:
                if "prompt" in tool_args:
                    tool_args.pop("prompt", None)
                    res = self._mcp.call_tool("context_search", tool_args)
                else:
                    raise
            results_obj = res.get("results", {}) if isinstance(res, dict) else {}
            raw_memories = results_obj.get("memory", []) if isinstance(results_obj, dict) else []
            normalized: list[dict[str, Any]] = []
            for item in raw_memories:
                if not isinstance(item, dict):
                    continue
                mem_id = str(item.get("id") or item.get("memory_id") or "")
                cached = self._memory_cache.get(mem_id, {})
                raw_meta = item.get("metadata")
                if isinstance(raw_meta, str):
                    try:
                        raw_meta = json.loads(raw_meta)
                    except json.JSONDecodeError:
                        raw_meta = {}
                meta = dict(cached.get("metadata") or {})
                if isinstance(raw_meta, dict):
                    meta.update(raw_meta)
                entry = {
                    "memory_id": mem_id,
                    "agent_id": str(item.get("agent_id") or cached.get("agent_id") or ""),
                    "text": str(item.get("memory") or item.get("text") or item.get("data") or ""),
                    "metadata": meta,
                    "score": round(float(item.get("score") or item.get("raw_similarity_score") or 0.0), 3),
                    "promoted": bool(item.get("promoted", False)),
                }
                if account_id:
                    is_mirror = entry["agent_id"] == "risk-orchestrator" and not meta.get("account_id")
                    if not is_mirror and (meta.get("account_id") == account_id or account_id in entry["text"]):
                        normalized.append(entry)
                else:
                    normalized.append(entry)

            if account_id:
                prioritized: list[dict[str, Any]] = []
                seen_keys: set[str] = set()
                # Prioritize current-session account memories (travel notices, poisoning alerts, fresh signals)
                for local_rec in reversed(self._live_account_memories.get(datapack_id, {}).get(account_id, [])):
                    key = local_rec["memory_id"] or local_rec["text"]
                    if key not in seen_keys:
                        prioritized.append(local_rec)
                        seen_keys.add(key)
                for remote_rec in normalized:
                    key = remote_rec["memory_id"] or remote_rec["text"]
                    if key not in seen_keys:
                        prioritized.append(remote_rec)
                        seen_keys.add(key)
                normalized = prioritized

            final_mems = normalized[:limit]
            for e in final_mems:
                self._update_hot_cache(datapack_id, e)
            kb_items = results_obj.get("knowledge_base", []) if isinstance(results_obj, dict) else []
            self._cache_kb_chunks(datapack_id, kb_items if isinstance(kb_items, list) else [])
            cloud_ts = self._record_cloud_token_savings(
                res.get("token_savings") if isinstance(res, dict) else None
            )
            return {
                "datapack_id": datapack_id,
                "memories": final_mems,
                "knowledge_base": kb_items,
                "conversation": results_obj.get("conversation", {}) if isinstance(results_obj, dict) else {},
                "match_quality": res.get("match_quality") if isinstance(res, dict) else None,
                "token_savings": cloud_ts,
            }

        stopwords = {
            "risk", "notice", "travel", "ring", "alert", "alerts", "signal", "signals",
            "from", "with", "home", "event", "foreign", "country", "untrusted", "device",
            "transaction", "login", "support", "account", "accounts", "amount", "baseline",
            "high", "value", "score", "prior", "fraud", "requests", "attempts", "verified",
            "customer", "notices", "for", "network", "unknown", "cross-account", "linking",
            "shared", "burner", "mule", "beneficiary", "across", "confirmed", "attacker",
            "ttps", "promoted", "patterns", "matching", "indicators", "summary", "behavior",
            "none", "and", "or", "reset", "poisoning",
        }
        tokens = {
            tok
            for raw in query.split()
            if len(tok := raw.lower().strip(".,:;[]()\"'")) >= 3 and tok not in stopwords
        }
        high_signal_prefixes = ("asn-", "dev_", "mule-", "acct-", "wallet-")
        high_signal_words = {
            "headless", "headless_chrome_linux", "sim_swap_sms", "sim_iccid_changed",
            "crypto_offramp", "crypto_limit_increase", "memory_poisoning", "injection",
            "credential", "stuffing", "mfa", "emulator", "shared_ring_device",
        }

        if account_id is not None:
            pool = self._memories_by_account.get(datapack_id, {}).get(account_id, [])
            scored_acct: list[tuple[float, int, MemoryRecord]] = []
            for idx, rec in enumerate(pool):
                haystack = (rec.text + " " + json.dumps(rec.metadata)).lower()
                hits = sum(1 for tok in tokens if tok in haystack)
                score = min(0.99, 0.55 + 0.12 * hits)
                scored_acct.append((score, idx, rec))
            scored_acct.sort(key=lambda item: (item[0], item[1]), reverse=True)
            top = [(s, r) for s, _, r in scored_acct[:limit]]
        else:
            scored_global: list[tuple[float, MemoryRecord]] = []
            for rec in self._memories.get(datapack_id, []):
                haystack = (rec.text + " " + json.dumps(rec.metadata)).lower()
                high_hits = 0
                reg_hits = 0
                for tok in tokens:
                    if tok in haystack:
                        if tok.startswith(high_signal_prefixes) or tok in high_signal_words:
                            high_hits += 1
                        else:
                            reg_hits += 1
                if high_hits >= 1 or reg_hits >= 2:
                    score = min(0.99, 0.42 + 0.25 * high_hits + 0.10 * reg_hits)
                    scored_global.append((score, rec))
            scored_global.sort(key=lambda pair: pair[0], reverse=True)
            top = scored_global[:limit]

        mock_memories = [
            {
                "memory_id": r.memory_id,
                "agent_id": r.agent_id,
                "text": r.text,
                "metadata": r.metadata,
                "score": round(s, 3),
                "promoted": r.promoted,
            }
            for s, r in top
        ]
        return {
            "datapack_id": datapack_id,
            "memories": mock_memories,
            "knowledge_base": self.search_knowledge_base(datapack_id, query, limit=2),
            "token_savings": None,
        }

    def hot_context_search(
        self,
        datapack_id: str,
        agent_id: str,
        query: str,
        limit: int = 8,
        account_id: str | None = None,
        device_hash: str | None = None,
        beneficiary_id: str | None = None,
        prompt: str | None = None,
    ) -> dict[str, Any]:
        """Two-speed hot-path recall (<15ms SLA) backed by async warm Meko Cloud sync."""
        if self.mock or not self.async_warm_writes:
            return self.context_search(
                datapack_id=datapack_id,
                agent_id=agent_id,
                query=query,
                limit=limit,
                account_id=account_id,
                prompt=prompt,
            )

        # Hot read path (<1ms): read materialized entity/ring/pattern cache synchronously
        hits: list[dict[str, Any]] = []
        with self._hot_lock:
            if account_id is not None:
                acct_mems = self._hot_account_memories.get(datapack_id, {}).get(account_id, [])
                hits = list(reversed(acct_mems))[:limit]
            elif datapack_id == self.patterns_datapack_id:
                tokens = {t.lower() for t in query.split() if len(t) >= 4}
                scored: list[tuple[float, dict[str, Any]]] = []
                for pat in self._hot_patterns.get(self.patterns_datapack_id, []):
                    hay = (pat.get("text", "") + " " + json.dumps(pat.get("metadata", {}))).lower()
                    overlap = sum(1 for tok in tokens if tok in hay)
                    if overlap >= 1:
                        score = min(0.99, 0.50 + 0.16 * overlap)
                        scored.append((score, {**pat, "score": round(score, 3)}))
                scored.sort(key=lambda item: item[0], reverse=True)
                hits = [item for _, item in scored[:limit]]
            else:
                ring_map = self._hot_ring_memories.get(datapack_id, {})
                cand: list[dict[str, Any]] = []
                if device_hash:
                    cand.extend(ring_map.get(f"dev:{device_hash}", []))
                if beneficiary_id:
                    cand.extend(ring_map.get(f"ben:{beneficiary_id}", []))
                hits = cand[:limit]

        # Warm background path: coalesce redundant context_search calls per entity (15s window)
        search_key = (datapack_id, account_id or "global")
        now_mono = time.monotonic()
        should_schedule = False
        with self._hot_lock:
            last_ts = self._warm_search_last_ts.get(search_key, 0.0)
            if (now_mono - last_ts) >= 15.0:
                self._warm_search_last_ts[search_key] = now_mono
                should_schedule = True

        if should_schedule:
            self.submit_warm_task(
                self.context_search,
                datapack_id,
                agent_id,
                query,
                limit,
                None,
                account_id,
                prompt,
            )
        return {
            "datapack_id": datapack_id,
            "memories": hits,
            "knowledge_base": self.search_knowledge_base(datapack_id, query, limit=2),
            "hot_cache": True,
            "token_savings": None,
        }

    def list_memories(
        self,
        datapack_id: str,
        promoted: bool = False,
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        if self.mock:
            recs = [
                {
                    "id": r.memory_id,
                    "data": r.text,
                    "agent_id": r.agent_id,
                    "metadata": r.metadata,
                    "promoted": r.promoted,
                }
                for r in self._memories.get(datapack_id, [])
                if (not promoted or r.promoted)
            ]
            return {"memories": recs, "total": len(recs)}
        assert self._mcp is not None
        conv_id = self._ensure_conversation_id(datapack_id)
        return self._mcp.call_tool(
            "memory_get_all",
            {
                "datapack_id": datapack_id,
                "conversation_id": conv_id,
                "promoted": promoted,
                "page": page,
                "page_size": page_size,
            },
        )

    def memory_promote(
        self,
        source_datapack_id: str,
        target_datapack_id: str,
        memory_id: str,
        summary_text: str,
        metadata: dict[str, Any] | None = None,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        """One-way promotion of a confirmed attack pattern into institutional knowledge."""
        if not self.mock:
            assert self._mcp is not None
            conv_id = conversation_id or self._ensure_conversation_id(source_datapack_id)
            promote_res: dict[str, Any] = {}
            if self._is_uuid(memory_id):
                try:
                    promote_res = self._mcp.call_tool(
                        "memory_promote",
                        {
                            "datapack_id": source_datapack_id,
                            "conversation_id": conv_id,
                            "agent_id": self._memory_cache.get(memory_id, {}).get("agent_id"),
                            "memory_ids": [memory_id],
                        },
                    )
                except RuntimeError:
                    # Fallback to REST promote if MCP rejects due to agent attribution or prior promotion
                    promote_res = self._rest_request(
                        "POST",
                        "/promote-memories",
                        json={"datapack_id": source_datapack_id, "memory_ids": [memory_id]},
                    )
            added = self.memory_add(
                datapack_id=target_datapack_id,
                agent_id="analyst-promoter",
                text=summary_text,
                metadata={**(metadata or {}), "promoted_from": memory_id},
            )
            return {**added, "promote_result": promote_res}

        for rec in self._memories.get(source_datapack_id, []):
            if rec.memory_id == memory_id:
                rec.promoted = True
                break
        res = self.memory_add(
            datapack_id=target_datapack_id,
            agent_id="analyst-promoter",
            text=summary_text,
            metadata={**(metadata or {}), "promoted_from": memory_id},
        )
        self._memories[target_datapack_id][-1].promoted = True
        return res

    def conversation_create(
        self,
        datapack_id: str,
        title: str,
        agent_id: str = "risk-orchestrator",
    ) -> str:
        if not self.mock:
            assert self._mcp is not None
            res = self._mcp.call_tool(
                "conversation_create",
                {
                    "datapack_id": datapack_id,
                    "agent_id": agent_id,
                    "title": title,
                },
            )
            conv_id = str(res.get("id") or res.get("conversation_id") or "")
            if not conv_id:
                raise RuntimeError(f"Unexpected conversation_create response: {res}")
            self._conversations.setdefault(conv_id, [])
            self._conversation_agents[conv_id] = agent_id
            return conv_id

        conv_id = f"conv_{hashlib.sha256(f'{datapack_id}:{title}'.encode()).hexdigest()[:10]}"
        self._conversations.setdefault(conv_id, [])
        return conv_id

    def conversation_add_message(
        self,
        datapack_id: str,
        conversation_id: str,
        agent_id: str,
        user_prompt: str,
        assistant_response: str,
        reasoning: str | None = None,
        plan: list[str] | None = None,
    ) -> dict[str, Any]:
        turn = {
            "agent_id": agent_id,
            "prompt": user_prompt,
            "response": assistant_response,
        }
        self._conversations.setdefault(conversation_id, []).append(turn)

        if not self.mock:
            assert self._mcp is not None
            conv_agent = self._conversation_agents.get(conversation_id, agent_id)
            args: dict[str, Any] = {
                "datapack_id": datapack_id,
                "conversation_id": conversation_id,
                "agent_id": conv_agent,
                "input": user_prompt,
                "output": assistant_response,
            }
            if reasoning:
                args["reasoning"] = reasoning
            if plan:
                args["plan"] = plan
            return self._mcp.call_tool("conversation_add_message", args)

        return {"conversation_id": conversation_id, "turn_index": len(self._conversations[conversation_id])}

    def artifact_put(
        self,
        datapack_id: str,
        filename: str,
        content_obj: dict[str, Any],
        conversation_id: str | None = None,
        agent_id: str = "risk-orchestrator",
        raw_bytes: bytes | None = None,
    ) -> str:
        payload_bytes = raw_bytes if raw_bytes is not None else json.dumps(content_obj, indent=2).encode("utf-8")
        content_b64 = base64.b64encode(payload_bytes).decode("ascii")
        if not self.mock:
            assert self._mcp is not None
            conv_id = conversation_id or self._ensure_conversation_id(datapack_id, agent_id=agent_id)
            res = self._mcp.call_tool(
                "artifact_put",
                {
                    "datapack_id": datapack_id,
                    "conversation_id": conv_id,
                    "agent_id": agent_id,
                    "filename": filename,
                    "content_type": "application/json",
                    "content_base64": content_b64,
                },
            )
            return str(res.get("content_hash") or hashlib.sha256(payload_bytes).hexdigest())

        content_hash = hashlib.sha256(payload_bytes).hexdigest()[:16]
        self._artifacts[content_hash] = {"filename": filename, "content": content_obj}
        return content_hash

    def artifact_get(
        self,
        datapack_id: str,
        content_hash: str,
        conversation_id: str | None = None,
        agent_id: str = "risk-orchestrator",
    ) -> dict[str, Any]:
        if self.mock:
            return self._artifacts.get(content_hash, {})
        assert self._mcp is not None
        conv_id = conversation_id or self._ensure_conversation_id(datapack_id, agent_id=agent_id)
        res = self._mcp.call_tool(
            "artifact_get",
            {
                "datapack_id": datapack_id,
                "conversation_id": conv_id,
                "agent_id": agent_id,
                "content_hash": content_hash,
            },
        )
        b64 = res.get("content_base64") or res.get("content_base64_large")
        if isinstance(b64, str) and b64:
            try:
                decoded = base64.b64decode(b64).decode("utf-8")
                res["decoded_json"] = json.loads(decoded)
            except Exception:
                pass
        return res

    def list_knowledge_documents(self, datapack_id: str) -> list[dict[str, Any]]:
        if self.mock:
            return []
        data = self._rest_request("GET", f"/datapacks/{datapack_id}/knowledge-bases/documents")
        if isinstance(data, dict):
            docs = data.get("documents") or data.get("items") or []
            return docs if isinstance(docs, list) else []
        return data if isinstance(data, list) else []

    def upload_knowledge_document(
        self,
        datapack_id: str,
        filename: str,
        content_bytes: bytes,
        content_type: str = "text/markdown",
        wait_for_index: bool = True,
        timeout_seconds: float = 45.0,
    ) -> dict[str, Any]:
        """Upload a knowledge document via Meko Datapack REST presigned URL and wait for indexing."""
        content_hash = hashlib.sha256(content_bytes).hexdigest()
        if self.mock:
            return {"key": f"mock/{filename}", "state": "completed", "already_uploaded": False}

        upload_info = self._rest_request(
            "POST",
            f"/datapacks/{datapack_id}/knowledge-bases/upload-url",
            json={
                "filename": filename,
                "size": len(content_bytes),
                "content_hash": content_hash,
            },
        )
        doc_key = str(upload_info["key"])
        already_uploaded = bool(upload_info.get("already_uploaded"))
        if not already_uploaded:
            fields = upload_info.get("fields") or {}
            form_data = {k: str(v) for k, v in fields.items()}
            with httpx.Client(timeout=30.0) as storage_client:
                up_resp = storage_client.post(
                    str(upload_info["url"]),
                    data=form_data,
                    files={"file": (filename, content_bytes, content_type)},
                )
            if up_resp.status_code not in (200, 201, 204):
                raise RuntimeError(f"S3 presigned upload failed ({up_resp.status_code}): {up_resp.text}")

        status_obj: dict[str, Any] = {"document_key": doc_key, "state": "awaiting_upload"}
        if wait_for_index:
            encoded_key = urllib.parse.quote(doc_key, safe="")
            deadline = time.monotonic() + timeout_seconds
            while time.monotonic() < deadline:
                status_obj = self._rest_request(
                    "GET",
                    f"/datapacks/{datapack_id}/knowledge-bases/document-status?document_key={encoded_key}",
                )
                state = status_obj.get("state")
                if state in ("completed", "failed", "abandoned", "oversized"):
                    break
                time.sleep(1.5)
        return {**status_obj, "already_uploaded": already_uploaded, "content_hash": content_hash}

    def track_token_usage(
        self,
        datapack_id: str,
        conversation_id: str,
        agent_id: str,
        input_tokens: int,
        output_tokens: int,
    ) -> None:
        entry = {
            "datapack_id": datapack_id,
            "conversation_id": conversation_id,
            "agent_id": agent_id,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        }
        self._token_usage.append(entry)
        if not self.mock and datapack_id in (self.live_datapack_id, self.patterns_datapack_id):
            assert self._mcp is not None
            self._mcp.call_tool(
                "track_token_usage",
                {
                    "datapack_id": datapack_id,
                    "conversation_id": conversation_id,
                    "name": f"Fraud Agent ({agent_id})",
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "total_tokens": input_tokens + output_tokens,
                },
            )

    def enqueue_warm_trace_bundle(
        self,
        datapack_id: str,
        account_id: str,
        agent_id: str,
        user_prompt: str,
        assistant_response: str,
        reasoning: str,
        plan: list[str],
        input_tokens: int,
        output_tokens: int,
        sar_payload: dict[str, Any] | None = None,
        sar_filename: str | None = None,
    ) -> dict[str, str]:
        """Persist trace, token telemetry, and full 64-char SHA-256 SAR artifact cleanly."""
        local_conv_id = f"trace_{account_id}"
        self._conversations.setdefault(local_conv_id, []).append(
            {"agent_id": agent_id, "prompt": user_prompt, "response": assistant_response}
        )
        raw_sar_bytes: bytes | None = None
        art_hash = ""
        if sar_payload is not None:
            raw_sar_bytes = json.dumps(sar_payload, indent=2).encode("utf-8")
            art_hash = hashlib.sha256(raw_sar_bytes).hexdigest()  # Full 64-char SHA-256 matching Meko Cloud
            self._artifacts[art_hash] = {"filename": sar_filename or "sar.json", "content": sar_payload}

        if self.mock:
            conv_id = self.conversation_create(datapack_id, title=f"fraud-incident-{account_id}")
            self.conversation_add_message(
                datapack_id=datapack_id,
                conversation_id=conv_id,
                agent_id=agent_id,
                user_prompt=user_prompt,
                assistant_response=assistant_response,
                reasoning=reasoning,
                plan=plan,
            )
            self.track_token_usage(
                datapack_id=datapack_id,
                conversation_id=conv_id,
                agent_id=agent_id,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
            )
            if sar_payload is not None and sar_filename:
                art_hash = self.artifact_put(
                    datapack_id=datapack_id,
                    filename=sar_filename,
                    content_obj=sar_payload,
                    conversation_id=conv_id,
                )
            return {"conversation_id": conv_id, "artifact_hash": art_hash}

        # Live Two-Speed Warm Path: accumulate token telemetry locally (flushed in batch)
        # and emit distinct SAR conversations+artifacts per account via Meko MCP
        self._token_usage.append(
            {
                "datapack_id": datapack_id,
                "conversation_id": local_conv_id,
                "agent_id": agent_id,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
            }
        )
        should_emit_remote_sar = False
        if sar_payload is not None and art_hash:
            with self._hot_lock:
                if art_hash not in self._uploaded_artifact_hashes:
                    self._uploaded_artifact_hashes.add(art_hash)
                    should_emit_remote_sar = True

        if should_emit_remote_sar:
            def _warm_flush() -> None:
                conv_id = self._ensure_account_conversation_id(datapack_id, account_id, agent_id="risk-orchestrator")
                self.conversation_add_message(
                    datapack_id=datapack_id,
                    conversation_id=conv_id,
                    agent_id=agent_id,
                    user_prompt=user_prompt,
                    assistant_response=assistant_response,
                    reasoning=reasoning,
                    plan=plan,
                )
                if sar_filename and sar_payload is not None and raw_sar_bytes is not None:
                    self.artifact_put(
                        datapack_id=datapack_id,
                        filename=sar_filename,
                        content_obj=sar_payload,
                        conversation_id=conv_id,
                        raw_bytes=raw_sar_bytes,
                    )

            if self.async_warm_writes:
                self.submit_warm_task(_warm_flush)
            else:
                _warm_flush()

        live_conv = self.resolve_account_conversation_id(datapack_id, account_id)
        return {"conversation_id": live_conv, "artifact_hash": art_hash}

    def selflearning_status(self, datapack_id: str | None = None, last: str = "14d") -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"datapack_id": dp, "status": "mock", "todos": [], "last": last}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "selflearning_status",
            {"datapack_id": dp, "last": last, "conversation_id": self._ensure_conversation_id(dp)},
        )

    def selflearning_query_log(
        self,
        datapack_id: str | None = None,
        band: str = "low,mid",
        page: int = 1,
        last: str = "7d",
    ) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"datapack_id": dp, "band": band, "rows": [], "page": page}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "selflearning_query_log",
            {
                "datapack_id": dp,
                "band": band,
                "page": page,
                "last": last,
                "conversation_id": self._ensure_conversation_id(dp),
            },
        )

    def selflearning_shortfalls(
        self,
        todo_id: str,
        datapack_id: str | None = None,
        page: int = 1,
        last: str = "14d",
    ) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"datapack_id": dp, "todo_id": todo_id, "shortfalls": []}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "selflearning_shortfalls",
            {
                "datapack_id": dp,
                "todo_id": todo_id,
                "page": page,
                "last": last,
                "conversation_id": self._ensure_conversation_id(dp),
            },
        )

    def selflearning_verify(self, log_id: str, datapack_id: str | None = None) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"datapack_id": dp, "log_id": log_id, "before_band": "low", "after_band": "high"}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "selflearning_verify",
            {"datapack_id": dp, "log_id": log_id, "conversation_id": self._ensure_conversation_id(dp)},
        )

    def amp_core_budget(self, datapack_id: str | None = None) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"datapack_id": dp, "status": "mock"}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "amp_core_budget",
            {"datapack_id": dp, "conversation_id": self._ensure_conversation_id(dp)},
        )

    def amp_cluster_list(self, datapack_id: str | None = None) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"datapack_id": dp, "clusters": []}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "amp_cluster_list",
            {"datapack_id": dp, "conversation_id": self._ensure_conversation_id(dp)},
        )

    def amp_cluster_create(
        self, name: str, datapack_id: str | None = None, with_writer: bool = False
    ) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"datapack_id": dp, "name": name, "cluster_id": f"mock-amp-{name}", "status": "mock"}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "amp_cluster_create",
            {
                "name": name,
                "datapack_id": dp,
                "with_writer": with_writer,
                "conversation_id": self._ensure_conversation_id(dp),
            },
        )

    def amp_branch_create(
        self, cluster_id: str, name: str, datapack_id: str | None = None
    ) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"cluster_id": cluster_id, "branch_name": name, "status": "mock"}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "amp_branch_create",
            {
                "cluster_id": cluster_id,
                "name": name,
                "datapack_id": dp,
                "conversation_id": self._ensure_conversation_id(dp),
            },
        )

    def amp_branch_list(self, cluster_id: str, datapack_id: str | None = None) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"cluster_id": cluster_id, "branches": []}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "amp_branch_list",
            {
                "cluster_id": cluster_id,
                "datapack_id": dp,
                "conversation_id": self._ensure_conversation_id(dp),
            },
        )

    def amp_branch_delete(
        self, cluster_id: str, branch_id: str, datapack_id: str | None = None
    ) -> dict[str, Any]:
        dp = datapack_id or self.live_datapack_id
        if self.mock:
            return {"cluster_id": cluster_id, "branch_id": branch_id, "deleted": True}
        assert self._mcp is not None
        return self._mcp.call_tool(
            "amp_branch_delete",
            {
                "cluster_id": cluster_id,
                "branch_id": branch_id,
                "datapack_id": dp,
                "conversation_id": self._ensure_conversation_id(dp),
            },
        )

    def get_trace(self, conversation_id: str) -> list[dict[str, Any]]:
        direct = self._conversations.get(conversation_id, [])
        alias = self._conv_aliases.get(conversation_id)
        if alias:
            aliased = self._conversations.get(alias, [])
            if len(aliased) >= len(direct):
                return aliased
        return direct

    def get_token_totals(self) -> dict[str, int]:
        inp = sum(t["input_tokens"] for t in self._token_usage)
        out = sum(t["output_tokens"] for t in self._token_usage)
        return {"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out}

    def get_memory_counts(self) -> dict[str, int]:
        if not self.mock:
            return dict(self._live_memory_counts)
        return {dp: len(recs) for dp, recs in self._memories.items()}
