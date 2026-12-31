"""
OpenTelemetry GenAI (`gen_ai.*`) OTLP-Compatible JSON Trace Exporter (V3.6).

Uses the installed `opentelemetry.trace` API alongside a bounded in-memory OTLP JSON
span buffer so every multi-agent scoring decision emits vendor-neutral telemetry
importable directly into Langfuse, Arize Phoenix, or any OTel Collector — with zero
network dependency during offline evaluation.
"""

from __future__ import annotations

import json
import secrets
import time
from collections import deque
from pathlib import Path
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import StatusCode


class GenAIOtelExporter:
    """Records `invoke_agent` & `execute_tool` spans using OTel GenAI semantic conventions."""

    def __init__(self, service_name: str = "mekosun-fraud-defense", max_spans: int = 2000) -> None:
        self.service_name = service_name
        self._tracer = trace.get_tracer(service_name, "3.6.0")
        self._spans: deque[dict[str, Any]] = deque(maxlen=max_spans)
        self._total_spans: int = 0

    def _record(
        self,
        name: str,
        operation_name: str,
        attributes: dict[str, Any],
        *,
        duration_ms: float = 0.0,
        status: str = "OK",
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        # Emit through the real OpenTelemetry Tracer API as well (no-op unless SDK exporter attached)
        with self._tracer.start_as_current_span(name) as span:
            for k, v in attributes.items():
                if v is not None:
                    span.set_attribute(k, v if isinstance(v, (bool, int, float, str)) else str(v))
            if status != "OK":
                span.set_status(StatusCode.ERROR, description=status)

        now_ns = time.time_ns()
        dur_ns = max(1_000, int(max(0.0, duration_ms) * 1_000_000))
        start_ns = now_ns - dur_ns
        tid = trace_id or secrets.token_hex(16)
        sid = secrets.token_hex(8)

        clean_attrs = {
            "gen_ai.operation.name": operation_name,
            **{k: v for k, v in attributes.items() if v is not None},
        }
        otlp_span = {
            "traceId": tid,
            "spanId": sid,
            "name": name,
            "kind": "SPAN_KIND_INTERNAL",
            "startTimeUnixNano": str(start_ns),
            "endTimeUnixNano": str(now_ns),
            "durationMs": round(float(duration_ms), 4),
            "status": {"code": "STATUS_CODE_OK" if status == "OK" else "STATUS_CODE_ERROR", "message": status},
            "attributes": [
                {"key": k, "value": _to_otlp_value(v)}
                for k, v in clean_attrs.items()
            ],
            "attributeMap": clean_attrs,
        }
        self._spans.append(otlp_span)
        self._total_spans += 1
        return otlp_span

    def record_agent_invocation(
        self,
        agent_name: str,
        *,
        account_id: str,
        action: str,
        risk_score: float,
        duration_ms: float,
        input_tokens: int = 0,
        output_tokens: int = 0,
        provider: str = "mekosun",
        owasp_codes: list[str] | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        return self._record(
            name=f"invoke_agent {agent_name}",
            operation_name="invoke_agent",
            duration_ms=duration_ms,
            trace_id=trace_id,
            attributes={
                "gen_ai.agent.name": agent_name,
                "gen_ai.provider.name": provider,
                "gen_ai.usage.input_tokens": int(input_tokens),
                "gen_ai.usage.output_tokens": int(output_tokens),
                "mekosun.account_id": account_id,
                "mekosun.decision.action": action,
                "mekosun.risk_score": round(float(risk_score), 4),
                "mekosun.owasp_codes": ",".join(owasp_codes or []),
            },
        )

    def record_tool_call(
        self,
        tool_name: str,
        *,
        account_id: str,
        duration_ms: float = 0.0,
        result_count: int = 0,
        status: str = "OK",
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        return self._record(
            name=f"execute_tool {tool_name}",
            operation_name="execute_tool",
            duration_ms=duration_ms,
            status=status,
            trace_id=trace_id,
            attributes={
                "gen_ai.tool.name": tool_name,
                "mekosun.account_id": account_id,
                "mekosun.result_count": int(result_count),
            },
        )

    def to_otlp_json(self, limit: int = 200) -> dict[str, Any]:
        """Serialize buffered spans as an OTLP/JSON `resourceSpans` document."""
        spans_list = list(self._spans)[-max(1, limit) :]
        return {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [
                            {"key": "service.name", "value": {"stringValue": self.service_name}},
                            {"key": "service.version", "value": {"stringValue": "3.6.0"}},
                            {"key": "telemetry.sdk.language", "value": {"stringValue": "python"}},
                            {"key": "gen_ai.semantic_conventions.version", "value": {"stringValue": "1.37"}},
                        ]
                    },
                    "scopeSpans": [
                        {
                            "scope": {"name": self.service_name, "version": "3.6.0"},
                            "spans": spans_list,
                        }
                    ],
                }
            ],
            "summary": {
                "total_recorded_spans": self._total_spans,
                "exported_spans": len(spans_list),
                "export_format": "otlp_json_gen_ai",
            },
        }

    def export_file(self, path: Path, limit: int = 200) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_otlp_json(limit=limit), indent=2), encoding="utf-8")
        return path


def _to_otlp_value(v: Any) -> dict[str, Any]:
    if isinstance(v, bool):
        return {"boolValue": v}
    if isinstance(v, int):
        return {"intValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    return {"stringValue": str(v)}
