"""
Meko MCP client wrapper for ContextCon Challenge 03.

Supports two backends behind the exact same interface:
  1. Live Meko Cloud MCP server (Streamable HTTP JSON-RPC at https://mcp.mekodata.ai/mcp)
  2. Local in-memory simulator (--mock) so the full 2,000-event A/B evaluation
     can be tested deterministically without burning cloud quotas.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import urllib.request
from dataclasses import dataclass, field
from typing import Any


@dataclass
class MemoryRecord:
    memory_id: str
    datapack_id: str
    agent_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    promoted: bool = False


class MekoClient:
    """Client for Meko MCP tools across `fraud-live-signals` and `fraud-confirmed-patterns`."""

    def __init__(
        self,
        live_datapack_id: str,
        patterns_datapack_id: str,
        mcp_url: str | None = None,
        api_key: str | None = None,
        mock: bool = True,
    ) -> None:
        self.live_datapack_id = live_datapack_id
        self.patterns_datapack_id = patterns_datapack_id
        self.mcp_url = mcp_url or os.getenv("MEKO_MCP_URL", "https://mcp.mekodata.ai/mcp")
        self.api_key = api_key or os.getenv("MEKO_API_KEY", "")
        self.mock = mock or not bool(self.api_key)

        # In-memory state for deterministic local simulation & trace export
        self._rpc_id = 0
        self._memories: dict[str, list[MemoryRecord]] = {
            live_datapack_id: [],
            patterns_datapack_id: [],
        }
        self._conversations: dict[str, list[dict[str, Any]]] = {}
        self._artifacts: dict[str, dict[str, Any]] = {}
        self._token_usage: list[dict[str, Any]] = []

    def _call_mcp_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Invoke a remote Meko MCP tool over Streamable HTTP JSON-RPC."""
        self._rpc_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._rpc_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }
        req = urllib.request.Request(
            self.mcp_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "Authorization": f"Bearer {self.api_key}",
                "User-Agent": "contextcon-fraud-harness/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        if "error" in body:
            raise RuntimeError(f"Meko MCP error in {tool_name}: {body['error']}")
        return body.get("result", {})

    def memory_add(
        self,
        datapack_id: str,
        agent_id: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        meta = metadata or {}
        if not self.mock:
            return self._call_mcp_tool(
                "memory_add",
                {
                    "datapack_id": datapack_id,
                    "agent_id": agent_id,
                    "content": text,
                    "metadata": meta,
                },
            )
        mem_id = f"mem_{hashlib.sha256(f'{datapack_id}:{len(self._memories[datapack_id])}:{text}'.encode()).hexdigest()[:10]}"
        rec = MemoryRecord(
            memory_id=mem_id,
            datapack_id=datapack_id,
            agent_id=agent_id,
            text=text,
            metadata=meta,
        )
        self._memories.setdefault(datapack_id, []).append(rec)
        return {"memory_id": mem_id, "datapack_id": datapack_id}

    def context_search(
        self,
        datapack_id: str,
        agent_id: str,
        query: str,
        limit: int = 8,
    ) -> dict[str, Any]:
        """Hybrid search across memory, knowledge, and past conversations."""
        if not self.mock:
            return self._call_mcp_tool(
                "context_search",
                {
                    "datapack_id": datapack_id,
                    "agent_id": agent_id,
                    "query": query,
                    "limit": limit,
                },
            )
        tokens = {t.lower().strip(".,:;[]()\"'") for t in query.split() if len(t) >= 3}
        scored: list[tuple[float, MemoryRecord]] = []
        for rec in self._memories.get(datapack_id, []):
            haystack = (rec.text + " " + json.dumps(rec.metadata)).lower()
            hits = sum(1 for tok in tokens if tok in haystack)
            if hits > 0:
                score = min(0.99, 0.35 + 0.15 * hits)
                scored.append((score, rec))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        top = scored[:limit]
        return {
            "datapack_id": datapack_id,
            "memories": [
                {
                    "memory_id": r.memory_id,
                    "agent_id": r.agent_id,
                    "text": r.text,
                    "metadata": r.metadata,
                    "score": round(s, 3),
                    "promoted": r.promoted,
                }
                for s, r in top
            ],
        }

    def memory_promote(
        self,
        source_datapack_id: str,
        target_datapack_id: str,
        memory_id: str,
        summary_text: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """One-way promotion of a confirmed attack pattern into institutional knowledge."""
        if not self.mock:
            self._call_mcp_tool(
                "memory_promote",
                {"datapack_id": source_datapack_id, "memory_ids": [memory_id]},
            )
            return self.memory_add(
                datapack_id=target_datapack_id,
                agent_id="analyst-promoter",
                text=summary_text,
                metadata={**(metadata or {}), "promoted_from": memory_id},
            )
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

    def conversation_create(self, datapack_id: str, title: str) -> str:
        if not self.mock:
            res = self._call_mcp_tool(
                "conversation_create", {"datapack_id": datapack_id, "title": title}
            )
            return str(res.get("conversation_id", title))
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
    ) -> dict[str, Any]:
        if not self.mock:
            return self._call_mcp_tool(
                "conversation_add_message",
                {
                    "datapack_id": datapack_id,
                    "conversation_id": conversation_id,
                    "agent_id": agent_id,
                    "user_message": user_prompt,
                    "assistant_message": assistant_response,
                },
            )
        turn = {
            "agent_id": agent_id,
            "prompt": user_prompt,
            "response": assistant_response,
        }
        self._conversations.setdefault(conversation_id, []).append(turn)
        return {"conversation_id": conversation_id, "turn_index": len(self._conversations[conversation_id])}

    def artifact_put(
        self, datapack_id: str, filename: str, content_obj: dict[str, Any]
    ) -> str:
        raw_bytes = json.dumps(content_obj, indent=2).encode("utf-8")
        content_hash = hashlib.sha256(raw_bytes).hexdigest()[:16]
        if not self.mock:
            self._call_mcp_tool(
                "artifact_put",
                {
                    "datapack_id": datapack_id,
                    "filename": filename,
                    "content_base64": base64.b64encode(raw_bytes).decode("ascii"),
                },
            )
            return content_hash
        self._artifacts[content_hash] = {"filename": filename, "content": content_obj}
        return content_hash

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
        if not self.mock:
            self._call_mcp_tool("track_token_usage", entry)

    def get_trace(self, conversation_id: str) -> list[dict[str, Any]]:
        return self._conversations.get(conversation_id, [])

    def get_token_totals(self) -> dict[str, int]:
        inp = sum(t["input_tokens"] for t in self._token_usage)
        out = sum(t["output_tokens"] for t in self._token_usage)
        return {"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out}

    def get_memory_counts(self) -> dict[str, int]:
        return {dp: len(recs) for dp, recs in self._memories.items()}
