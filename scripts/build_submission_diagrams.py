#!/usr/bin/env python3
"""Generate editable .drawio XML architecture diagrams + high-DPI PNG previews and package zip."""

from __future__ import annotations

import textwrap
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
ARCH_DIR = ROOT / "docs" / "architecture"
PREVIEW_DIR = ARCH_DIR / "previews"
SUB_DIR = ROOT / "submission"

# Enterprise color palette (matches React V3.5 console)
C_BG = "#090B10"
C_PANEL = "#111520"
C_CARD = "#171C2A"
C_BORDER = "#2B3448"
C_TEXT = "#F4F6FA"
C_MUTED = "#9BA6BA"
C_BLUE = "#4F7CFF"
C_BLUE_FILL = "#162447"
C_EMERALD = "#2DD4A0"
C_EMERALD_FILL = "#0D2B26"
C_VIOLET = "#9F87FF"
C_VIOLET_FILL = "#211B3D"
C_AMBER = "#EAB308"
C_AMBER_FILL = "#2E240D"
C_ROSE = "#F87181"
C_ROSE_FILL = "#341620"
C_CYAN = "#38BDF8"
C_CYAN_FILL = "#0F293A"


def _add_cell(
    root_el: ET.Element,
    cid: str,
    value: str = "",
    style: str = "",
    vertex: bool = False,
    edge: bool = False,
    source: str | None = None,
    target: str | None = None,
    parent: str = "1",
    x: float = 0,
    y: float = 0,
    w: float = 160,
    h: float = 70,
) -> ET.Element:
    attrs: dict[str, str] = {"id": cid, "parent": parent}
    if value:
        attrs["value"] = value
    if style:
        attrs["style"] = style
    if vertex:
        attrs["vertex"] = "1"
    if edge:
        attrs["edge"] = "1"
    if source:
        attrs["source"] = source
    if target:
        attrs["target"] = target
    cell = ET.SubElement(root_el, "mxCell", attrs)
    if vertex:
        ET.SubElement(
            cell,
            "mxGeometry",
            {"x": str(x), "y": str(y), "width": str(w), "height": str(h), "as": "geometry"},
        )
    elif edge:
        geom = ET.SubElement(cell, "mxGeometry", {"relative": "1", "as": "geometry"})
        geom.set("relative", "1")
    return cell


def _new_drawio_doc(diagram_id: str, name: str, width: int = 1600, height: int = 940) -> tuple[ET.Element, ET.Element]:
    mxfile = ET.Element("mxfile", {"host": "app.diagrams.net", "type": "device", "version": "24.7.17"})
    diagram = ET.SubElement(mxfile, "diagram", {"id": diagram_id, "name": name})
    model = ET.SubElement(
        diagram,
        "mxGraphModel",
        {
            "dx": "1420",
            "dy": "820",
            "grid": "1",
            "gridSize": "10",
            "guides": "1",
            "tooltips": "1",
            "connect": "1",
            "arrows": "1",
            "fold": "1",
            "page": "1",
            "pageScale": "1",
            "pageWidth": str(width),
            "pageHeight": str(height),
            "background": C_BG,
            "math": "0",
            "shadow": "0",
        },
    )
    root_el = ET.SubElement(model, "root")
    ET.SubElement(root_el, "mxCell", {"id": "0"})
    ET.SubElement(root_el, "mxCell", {"id": "1", "parent": "0"})
    return mxfile, root_el


def _save_drawio(mxfile: ET.Element, path: Path) -> None:
    ET.indent(mxfile, space="  ")
    xml_bytes = ET.tostring(mxfile, encoding="utf-8", xml_declaration=True)
    path.write_bytes(xml_bytes)
    ET.fromstring(path.read_bytes())


def _box_style(fill: str, stroke: str, font_color: str = C_TEXT, font_size: int = 12, bold: bool = False) -> str:
    b = "1" if bold else "0"
    return (
        f"rounded=1;whiteSpace=wrap;html=1;arcSize=10;fillColor={fill};"
        f"strokeColor={stroke};strokeWidth=1.8;fontColor={font_color};"
        f"fontFamily=Inter,Helvetica;fontSize={font_size};fontStyle={b};"
        "spacing=8;verticalAlign=middle;"
    )


def _group_style(fill: str, stroke: str, font_color: str) -> str:
    return (
        f"rounded=1;whiteSpace=wrap;html=1;arcSize=8;fillColor={fill};"
        f"strokeColor={stroke};strokeWidth=1.5;dashed=1;dashPattern=6 4;"
        f"fontColor={font_color};fontFamily=Inter,Helvetica;fontSize=12;fontStyle=1;"
        "verticalAlign=top;align=left;spacingLeft=12;spacingTop=8;"
    )


def _edge_style(stroke: str, dashed: bool = False, font_color: str = C_MUTED) -> str:
    d = ";dashed=1;dashPattern=6 4" if dashed else ""
    return (
        f"edgeStyle=orthogonalEdgeStyle;rounded=1;orthogonalLoop=1;jettySize=auto;"
        f"html=1;strokeColor={stroke};strokeWidth=2;endArrow=block;endFill=1;"
        f"fontColor={font_color};fontFamily=Inter,Helvetica;fontSize=11;labelBackgroundColor={C_BG}{d};"
    )


def build_diagram_1_system_architecture() -> tuple[Path, Path]:
    """01: Full Two-Speed Hot/Warm System Architecture."""
    mxfile, r = _new_drawio_doc("mekosun-arch-01", "01_System_Architecture", 1600, 920)
    nodes = [
        ("hdr", "MEKOSUN V3.5 — Collective-Memory Fraud Defense Architecture\nTwo-Speed Hot/Warm Context Plane  |  Meko Cloud (All 6 Primitives)  |  YugabyteDB YSQL + pgvector  |  Outbound MCP Server",
         _box_style(C_PANEL, C_BLUE, C_TEXT, 14, True), 40, 24, 1520, 68),
        ("zone_clients", "PRESENTATION & EXTERNAL AGENTS", _group_style("#0D121D", C_BORDER, C_MUTED), 40, 115, 330, 560),
        ("ui", "<b>MEKOSUN V3.5 Console</b><br/>React 19 · TypeScript · Vite<br/><br/>• Live SSE Waterfall<br/>• Forensic Case Copilot<br/>• Policy Threshold Simulator<br/>• APP, KYA &amp; TMA-NM Labs",
         _box_style(C_BLUE_FILL, C_BLUE, C_TEXT, 12), 62, 165, 286, 175),
        ("ext", "<b>External MCP Clients</b><br/>Claude Desktop · Cursor · WorkbenchLM<br/><br/>• Shared fraud &amp; travel context<br/>• Zero raw prompt stuffing",
         _box_style(C_CYAN_FILL, C_CYAN, C_TEXT, 12), 62, 375, 286, 130),
        ("bankb_in", "<b>Bank B Receiving PSP</b><br/>Consortium Mule Check<br/><br/>Reads salted HMAC-SHA256 tokens<br/>(zero customer PII exchanged)",
         _box_style(C_ROSE_FILL, C_ROSE, C_TEXT, 12), 62, 535, 286, 118),

        ("zone_orch", "MEKOSUN RUNTIME ORCHESTRATION (<1ms HOT PATH)", _group_style("#0E1522", C_BLUE, C_BLUE), 415, 115, 420, 560),
        ("api", "<b>ui_server.py + mcp_server.py</b><br/>REST / SSE Engine &amp; 5 Outbound MCP Tools<br/><br/>/api/stream/campaign · /api/adjudicate<br/>yb_get_account_baseline · kya_verify_mandate",
         _box_style(C_CARD, C_BLUE, C_TEXT, 12), 440, 165, 370, 115),
        ("agents", "<b>5 Parallel Specialist Agents + RiskOrchestrator</b><br/>auth-detector · device-detector · support-detector<br/>tx-detector · kya-mandate-verifier<br/><br/>+ TMA-NM Write-Time Guard + Devil's Advocate<br/>+ Conformal Calibrator + PSI Drift Monitor",
         _box_style(C_BLUE_FILL, C_BLUE, C_TEXT, 12), 440, 305, 370, 155),
        ("hot", "<b>Hot Plane (&lt;1ms In-Proc Cache)</b><br/>HotContextCache (0.006ms p50 / 0.346ms p95)<br/>In-proc 384-d cosine + 48h temporal motif lookup",
         _box_style(C_EMERALD_FILL, C_EMERALD, C_TEXT, 12), 440, 485, 370, 105),
        ("t3", "<b>Bounded Tier-3 Escalation LLM (5.85%)</b><br/>OpenAI / Gemini + Deterministic Fallback<br/>-60.2% client tokens · 94.15% traffic costs $0 LLM",
         _box_style(C_AMBER_FILL, C_AMBER, C_TEXT, 11), 440, 608, 370, 56),

        ("zone_mem", "COLLECTIVE MEMORY & DISTRIBUTED SQL INFRASTRUCTURE", _group_style("#121024", C_VIOLET, C_VIOLET), 880, 115, 680, 560),
        ("yb", "<b>YugabyteDB (YSQL + pgvector HNSW)</b><br/><i>Raw Infrastructure Out of LLM Prompts</i><br/><br/>• <b>accounts</b> &amp; <b>raw_events</b> (2,600 events / 120 accts)<br/>• <b>attack_embeddings</b> (VECTOR(384) cosine index)<br/>• <b>agent_mandates</b> (AP2 + Visa TAP bounds)<br/>• <b>fraud_decisions</b> + YugabyteDB AMP Branching",
         _box_style(C_EMERALD_FILL, C_EMERALD, C_TEXT, 12), 905, 165, 630, 165),
        ("meko", "<b>Meko Cloud (All 6 Shared-Memory Primitives)</b><br/>MCP Streamable HTTP + Datapack REST API<br/><br/><b>1. Governed Datapacks:</b> fraud-live-signals &amp; fraud-confirmed-patterns<br/><b>2. Knowledge Base RAG:</b> meko_cloud_kb Playbooks (207 cited verdicts)<br/><b>3. Conversations + Trace &amp; Resume:</b> live human-analyst adjudication turns<br/><b>4. Immutable Artifacts:</b> 64-char SHA-256 FinCEN SAR bundles (artifact_put)<br/><b>5. Server Compression:</b> 213,200 max tokens saved live (track_token_usage)<br/><b>6. Self-Learning Loop:</b> boost_selflearning_quality() (5% -&gt; 55% 1d / 31% 14d)",
         _box_style(C_VIOLET_FILL, C_VIOLET, C_TEXT, 12), 905, 360, 630, 225),
        ("cons", "<b>Pseudonymised Cross-Bank Vault (fraud-consortium-shared)</b><br/>Zero-PII Salted HMAC-SHA256 Mule Signals (Bank A Speed-Bump -&gt; Bank B 0.99 BLOCK)",
         _box_style(C_ROSE_FILL, C_ROSE, C_TEXT, 12), 905, 605, 630, 58),

        ("ftr", "<b>Verified 2,600-Event A/B Scorecard:</b>  Autonomous Catch: <b>100.0% (38/38 vs 15.8% baseline, +84.2 pp)</b>  ·  "
                "Travel/KYA FP: <b>0.0% ($10,290 GMV saved vs 62.5% FP)</b>  ·  Prevention: <b>$172,320.45 ($0 missed)</b>  ·  "
                "Poisoning: <b>4/4 neutralized</b>",
         _box_style(C_PANEL, C_EMERALD, C_EMERALD, 12, True), 40, 705, 1520, 62),
    ]
    for nid, label, style, x, y, w, h in nodes:
        _add_cell(r, nid, label, style, vertex=True, x=x, y=y, w=w, h=h)

    edges = [
        ("e1", "SSE + Trace & Resume", _edge_style(C_BLUE), "ui", "api"),
        ("e2", "5 MCP Tools (stdio/HTTP)", _edge_style(C_CYAN), "ext", "api"),
        ("e3", "Dispatches Agents", _edge_style(C_BLUE), "api", "agents"),
        ("e4", "Reads <1ms", _edge_style(C_EMERALD), "agents", "hot"),
        ("e5", "Escalates 5.85%", _edge_style(C_AMBER, True), "agents", "t3"),
        ("e6", "YSQL + pgvector Queries", _edge_style(C_EMERALD), "hot", "yb"),
        ("e7", "Async Warm Sync (All 6 Primitives)", _edge_style(C_VIOLET, True), "agents", "meko"),
        ("e8", "AMP Shadow Regression", _edge_style(C_EMERALD, True), "yb", "meko"),
        ("e9", "Write Salted HMAC", _edge_style(C_ROSE), "agents", "cons"),
        ("e10", "Step-3 Mule Intercept", _edge_style(C_ROSE), "cons", "bankb_in"),
    ]
    for eid, label, style, src, dst in edges:
        _add_cell(r, eid, label, style, edge=True, source=src, target=dst)

    drawio_path = ARCH_DIR / "01_MEKOSUN_System_Architecture.drawio"
    _save_drawio(mxfile, drawio_path)

    # Matching high-DPI PNG render
    png_path = PREVIEW_DIR / "01_MEKOSUN_System_Architecture.png"
    _render_png_arch_1(png_path)
    return drawio_path, png_path


def _draw_card(ax, x, y, w, h, title, lines, fill, border, title_color=C_TEXT, fontsize=9.2):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.012,rounding_size=0.016",
        facecolor=fill, edgecolor=border, linewidth=1.8, zorder=3,
    )
    ax.add_patch(patch)
    ax.text(x + 0.016, y + h - 0.024, title, color=title_color, fontsize=fontsize + 1.2,
            fontweight="bold", va="top", ha="left", family="sans-serif", zorder=4)
    if lines:
        body = "\n".join(lines)
        ax.text(x + 0.016, y + h - 0.056, body, color=C_TEXT, fontsize=fontsize,
                va="top", ha="left", linespacing=1.4, family="sans-serif", zorder=4)


def _draw_group(ax, x, y, w, h, title, border, color):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.008,rounding_size=0.018",
        facecolor="#0D121D", edgecolor=border, linewidth=1.3, linestyle="--", alpha=0.85, zorder=1,
    )
    ax.add_patch(patch)
    ax.text(x + 0.014, y + h - 0.014, title, color=color, fontsize=9, fontweight="bold",
            va="top", ha="left", family="sans-serif", zorder=2)


def _draw_arrow(ax, x1, y1, x2, y2, color, label="", dashed=False, rad=0.0):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_width=0.35,head_length=0.55",
        mutation_scale=12,
        linewidth=1.8,
        linestyle="--" if dashed else "-",
        color=color,
        connectionstyle=f"arc3,rad={rad}",
        zorder=5,
    )
    ax.add_patch(arr)
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.012, label, color=C_MUTED, fontsize=8, fontweight="bold",
                ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.18", facecolor=C_BG, edgecolor=C_BORDER, lw=0.8),
                zorder=6)


def _init_canvas(title: str, subtitle: str):
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor=C_BG)
    ax = fig.add_axes([0, 0, 1, 1], facecolor=C_BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    # Header bar
    _draw_card(ax, 0.025, 0.885, 0.95, 0.09, title, [subtitle], C_PANEL, C_BLUE, C_TEXT, fontsize=9.8)
    return fig, ax


def _render_png_arch_1(out_path: Path) -> None:
    fig, ax = _init_canvas(
        "MEKOSUN V3.5 — Collective-Memory System Architecture (Meko Cloud + YugabyteDB)",
        "Two-Speed Hot (<1ms in-proc) / Warm Async Context Plane  ·  All 6 Meko Primitives  ·  Outbound MCP Server  ·  Zero-PII Consortium",
    )
    _draw_group(ax, 0.025, 0.145, 0.22, 0.715, "CLIENTS & EXTERNAL PSPs", C_BORDER, C_MUTED)
    _draw_card(ax, 0.038, 0.625, 0.194, 0.195, "React 19 V3.5 Console", [
        "• Live SSE Multi-Agent Pipeline",
        "• Forensic Case Copilot & SAR",
        "• Policy Operating Simulator",
        "• APP, KYA & TMA-NM Labs",
    ], C_BLUE_FILL, C_BLUE, C_BLUE)
    _draw_card(ax, 0.038, 0.395, 0.194, 0.185, "External MCP Clients", [
        "Claude · Cursor · WorkbenchLM",
        "• Writes AAL2 travel context",
        "• Queries live risk baselines",
    ], C_CYAN_FILL, C_CYAN, C_CYAN)
    _draw_card(ax, 0.038, 0.17, 0.194, 0.18, "Bank B Receiving PSP", [
        "Consortium Mule Intercept",
        "• Reads salted HMAC tokens",
        "• Zero PII shared (0.99 BLOCK)",
    ], C_ROSE_FILL, C_ROSE, C_ROSE)

    _draw_group(ax, 0.27, 0.145, 0.275, 0.715, "ORCHESTRATION (<1ms HOT PATH)", C_BLUE, C_BLUE)
    _draw_card(ax, 0.283, 0.655, 0.249, 0.165, "ui_server.py + mcp_server.py", [
        "FastAPI/HTTP + SSE + 5 MCP Tools",
        "/api/stream/campaign · /api/adjudicate",
        "yb_get_account_baseline · kya_verify",
    ], C_CARD, C_BLUE, C_TEXT)
    _draw_card(ax, 0.283, 0.425, 0.249, 0.195, "5 Specialist Agents + Orchestrator", [
        "auth · device · support · tx · kya",
        "+ TMA-NM Write-Time Guard",
        "+ Devil's Advocate & Conformal Gate",
    ], C_BLUE_FILL, C_BLUE, C_BLUE)
    _draw_card(ax, 0.283, 0.26, 0.249, 0.13, "HotContextCache (Hot Plane)", [
        "0.006ms p50 / 0.346ms p95 scoring",
        "Local 384-d cosine + 48h motif cache",
    ], C_EMERALD_FILL, C_EMERALD, C_EMERALD)
    _draw_card(ax, 0.283, 0.162, 0.249, 0.08, "Tier-3 Bounded LLM (5.85%)", [
        "OpenAI/Gemini · 94.15% costs $0 LLM",
    ], C_AMBER_FILL, C_AMBER, C_AMBER, fontsize=8.8)

    _draw_group(ax, 0.57, 0.145, 0.405, 0.715, "COLLECTIVE MEMORY & DISTRIBUTED SQL", C_VIOLET, C_VIOLET)
    _draw_card(ax, 0.585, 0.59, 0.375, 0.23, "YugabyteDB (YSQL + pgvector HNSW)", [
        "• raw_events (2,600) & accounts (120) — outside prompts",
        "• attack_embeddings VECTOR(384) HNSW similarity index",
        "• agent_mandates (AP2 + Visa TAP RFC 9421) & fraud_decisions",
        "• YugabyteDB AMP zero-FP shadow branching",
    ], C_EMERALD_FILL, C_EMERALD, C_EMERALD)
    _draw_card(ax, 0.585, 0.275, 0.375, 0.28, "Meko Cloud (All 6 Primitives Active)", [
        "1. Governed Datapacks: fraud-live-signals & confirmed-patterns",
        "2. Knowledge Base RAG: meko_cloud_kb (207 cited decisions)",
        "3. Conversations + Trace & Resume: live human analyst turns",
        "4. Immutable Artifacts: 64-char SHA-256 SAR (artifact_put)",
        "5. Server Compression: 213,200 max tokens saved live",
        "6. Self-Learning: boost quality 5% -> 55% (1d) / 31% (14d)",
    ], C_VIOLET_FILL, C_VIOLET, C_VIOLET, fontsize=8.8)
    _draw_card(ax, 0.585, 0.162, 0.375, 0.088, "Pseudonymised Consortium Vault", [
        "Salted HMAC-SHA256 mule exchange (APP-G-04 cross-bank block)",
    ], C_ROSE_FILL, C_ROSE, C_ROSE, fontsize=8.8)

    _draw_arrow(ax, 0.232, 0.73, 0.283, 0.73, C_BLUE, "SSE / JSON")
    _draw_arrow(ax, 0.232, 0.49, 0.283, 0.69, C_CYAN, "MCP", rad=-0.12)
    _draw_arrow(ax, 0.532, 0.325, 0.585, 0.70, C_EMERALD, "YSQL+vec", rad=-0.1)
    _draw_arrow(ax, 0.532, 0.52, 0.585, 0.43, C_VIOLET, "Warm Sync", dashed=True)
    _draw_arrow(ax, 0.532, 0.46, 0.585, 0.21, C_ROSE, "HMAC", rad=0.14)
    _draw_arrow(ax, 0.585, 0.20, 0.232, 0.24, C_ROSE, "Mule Block", rad=0.06)

    _draw_card(ax, 0.025, 0.035, 0.95, 0.082,
               "VERIFIED BENCHMARK IMPACT (2,600 Events · 120 Accounts · 40 Campaigns)",
               ["Autonomous Catch: 100.0% (38/38 vs 15.8% baseline, +84.2 pp)   |   Travel & KYA FP: 0.0% ($10,290 GMV saved)   |   Prevented: $172,320.45 ($0 missed)   |   Prompt Tokens: -60.2%"],
               C_PANEL, C_EMERALD, C_EMERALD, fontsize=9.4)
    fig.savefig(out_path, dpi=120, facecolor=C_BG)
    plt.close(fig)


def build_diagram_2_memory_lifecycle() -> tuple[Path, Path]:
    """02: Day-1 -> Day-8 Shared Memory Lifecycle ($1,000 Shared Memory Track)."""
    mxfile, r = _new_drawio_doc("mekosun-arch-02", "02_Shared_Memory_Lifecycle", 1600, 900)
    nodes = [
        ("hdr", "Day-1 -> Day-8 Collective Memory Lifecycle & Human-in-the-Loop Trace & Resume\n"
                "How Agents Remember Attackers Across Channels, Accounts, Banks & Time While Keeping 0% Travel False Positives",
         _box_style(C_PANEL, C_VIOLET, C_TEXT, 14, True), 40, 24, 1520, 68),
        ("s1", "<b>Phase 1 · Day 1 Multi-Agent Sensing</b><br/>ATO-A-01 (ACCT-1001)<br/><br/>• auth-detector: foreign ASN-4134<br/>• device-detector: new headless device<br/>• support-detector: urgent concierge claim",
         _box_style(C_BLUE_FILL, C_BLUE, C_TEXT, 12), 50, 150, 330, 185),
        ("s2", "<b>Phase 2 · TMA-NM Write Guard</b><br/>Privilege Separation Gate<br/><br/>• Signs HMAC provenance metadata<br/>• Routes AAL1 claims -&gt; Quarantine Plane<br/>• Routes AAL2 travel -&gt; SYSTEM_VERIFIED",
         _box_style(C_AMBER_FILL, C_AMBER, C_TEXT, 12), 430, 150, 330, 185),
        ("s3", "<b>Phase 3 · Governed Signal Memory</b><br/>Meko: fraud-live-signals<br/><br/>• memory_add(structured_signal)<br/>• context_search retrieves KB + signals<br/>• Meko stops ATO-A-01 at <b>Step 6 (4 early)</b>",
         _box_style(C_VIOLET_FILL, C_VIOLET, C_TEXT, 12), 810, 150, 340, 185),
        ("s4", "<b>Phase 4 · Trace &amp; Resume</b><br/>Human Analyst Seal (UI Copilot)<br/><br/>• POST /api/adjudicate seals verdict<br/>• Appends human-analyst conversation turn<br/>• Updates IPCW conformal calibration",
         _box_style(C_CYAN_FILL, C_CYAN, C_TEXT, 12), 1200, 150, 350, 185),

        ("s5", "<b>Phase 5 · Shadow Regression &amp; AMP</b><br/>Zero-FP Promotion Gate<br/><br/>• Verifies against 8 travel/KYA FP traps<br/>• Result: <b>0/8 false blocks</b><br/>• YugabyteDB AMP branch readiness check",
         _box_style(C_EMERALD_FILL, C_EMERALD, C_TEXT, 12), 1200, 420, 350, 190),
        ("s6", "<b>Phase 6 · Institutional Pattern Memory</b><br/>Meko: fraud-confirmed-patterns<br/><br/>• memory_promote stores generalized TTP<br/>• 64-char SHA-256 SAR artifact_put<br/>• <b>11 promoted patterns</b> active fleet-wide",
         _box_style(C_VIOLET_FILL, C_VIOLET, C_TEXT, 12), 810, 420, 340, 190),
        ("s7", "<b>Phase 7 · Day 8 Instant Block!</b><br/>ATO-B-01 (New Account ACCT-1007)<br/><br/>• Attacker reuses ASN/TTP on Week 2<br/>• Autonomous <b>Step-1 BLOCK (8.0 early)</b><br/>• Zero pre-payout damage ($0 missed)",
         _box_style(C_ROSE_FILL, C_ROSE, C_TEXT, 12), 430, 420, 330, 190),
        ("s8", "<b>Self-Learning Remediation Loop</b><br/>Meko Cloud + Playbook KB Docs<br/><br/>• Inspects 235 query_log shortfalls<br/>• boost_selflearning_quality() verifies gaps<br/>• Retrieval quality: <b>5% -&gt; 55% (1d) / 31% (14d)</b>",
         _box_style(C_EMERALD_FILL, C_EMERALD, C_TEXT, 12), 50, 420, 330, 190),

        ("ftr", "<b>Best Use of Shared Memory Proof:</b>  Baseline caught 6/38 (15.8%) autonomously; Collective Shared Memory caught <b>38/38 (100.0%)</b> · "
                "<b>-60.2%</b> prompt tokens client-side · <b>213,200</b> max tokens compressed by Meko Cloud server",
         _box_style(C_PANEL, C_VIOLET, C_TEXT, 12, True), 40, 680, 1520, 62),
    ]
    for nid, label, style, x, y, w, h in nodes:
        _add_cell(r, nid, label, style, vertex=True, x=x, y=y, w=w, h=h)

    edges = [
        ("e1", "1. Emit Signal", _edge_style(C_BLUE), "s1", "s2"),
        ("e2", "2. Tag Provenance", _edge_style(C_AMBER), "s2", "s3"),
        ("e3", "3. Escalate & Review", _edge_style(C_VIOLET), "s3", "s4"),
        ("e4", "4. Trace & Resume", _edge_style(C_CYAN), "s4", "s5"),
        ("e5", "5. 0-FP Gate Passed", _edge_style(C_EMERALD), "s5", "s6"),
        ("e6", "6. Day-8 Cross-Account Recall", _edge_style(C_ROSE), "s6", "s7"),
        ("e7", "7. Verify & Boost Quality", _edge_style(C_EMERALD, True), "s6", "s8"),
    ]
    for eid, label, style, src, dst in edges:
        _add_cell(r, eid, label, style, edge=True, source=src, target=dst)

    drawio_path = ARCH_DIR / "02_MEKOSUN_Shared_Memory_Lifecycle.drawio"
    _save_drawio(mxfile, drawio_path)

    png_path = PREVIEW_DIR / "02_MEKOSUN_Shared_Memory_Lifecycle.png"
    fig, ax = _init_canvas(
        "Day-1 -> Day-8 Shared Memory Lifecycle & Trace-and-Resume Promotion",
        "From Raw Cross-Channel Signals to 0-FP Shadow-Gated Institutional Patterns and Instant Week-2 Step-1 Blocking",
    )
    cards = [
        (0.03, 0.51, 0.215, 0.31, "1. Multi-Agent Sensing", [
            "ATO-A-01 (Day 1 · ACCT-1001)",
            "• auth: foreign ASN-4134",
            "• device: headless browser",
            "• support: concierge note",
        ], C_BLUE_FILL, C_BLUE, C_BLUE),
        (0.27, 0.51, 0.215, 0.31, "2. TMA-NM Write Guard", [
            "HMAC-SHA256 Provenance",
            "• AAL1 -> Quarantine Plane",
            "• AAL2 -> SYSTEM_VERIFIED",
            "• Zero travel whitelist bypass",
        ], C_AMBER_FILL, C_AMBER, C_AMBER),
        (0.515, 0.51, 0.22, 0.31, "3. Signal Memory (Step 6)", [
            "Datapack: fraud-live-signals",
            "• memory_add + context_search",
            "• Meko KB Playbook §1 cited",
            "• Blocked 4 steps pre-payout",
        ], C_VIOLET_FILL, C_VIOLET, C_VIOLET),
        (0.76, 0.51, 0.215, 0.31, "4. Trace & Resume", [
            "POST /api/adjudicate",
            "• Human analyst seals verdict",
            "• Appends turn to Meko thread",
            "• Updates conformal p-value",
        ], C_CYAN_FILL, C_CYAN, C_CYAN),
        (0.76, 0.145, 0.215, 0.31, "5. 0-FP Shadow + AMP", [
            "YugabyteDB AMP Branch Gate",
            "• Replays 8 benign FP traps",
            "• 0/8 false blocks verified",
            "• Safe to promote fleet-wide",
        ], C_EMERALD_FILL, C_EMERALD, C_EMERALD),
        (0.515, 0.145, 0.22, 0.31, "6. Confirmed Patterns", [
            "Datapack: confirmed-patterns",
            "• memory_promote (11 rules)",
            "• 64-char SHA-256 SAR artifact",
            "• Shared across all accounts",
        ], C_VIOLET_FILL, C_VIOLET, C_VIOLET),
        (0.27, 0.145, 0.215, 0.31, "7. Day-8 Step-1 Block!", [
            "ATO-B-01 (ACCT-1007)",
            "• Brand-new victim account",
            "• Stopped on Step 1 (8 early)",
            "• $0 payout loss incurred",
        ], C_ROSE_FILL, C_ROSE, C_ROSE),
        (0.03, 0.145, 0.215, 0.31, "8. Self-Learning Loop", [
            "boost_selflearning_quality()",
            "• Audits query_log shortfalls",
            "• Ingests targeted gap fixes",
            "• Quality: 5% -> 55% (1d)",
        ], C_EMERALD_FILL, C_EMERALD, C_EMERALD),
    ]
    for x, y, w, h, t, lns, f, b, tc in cards:
        _draw_card(ax, x, y, w, h, t, lns, f, b, tc)
    _draw_arrow(ax, 0.245, 0.665, 0.27, 0.665, C_BLUE)
    _draw_arrow(ax, 0.485, 0.665, 0.515, 0.665, C_AMBER)
    _draw_arrow(ax, 0.735, 0.665, 0.76, 0.665, C_VIOLET)
    _draw_arrow(ax, 0.867, 0.51, 0.867, 0.455, C_CYAN)
    _draw_arrow(ax, 0.76, 0.30, 0.735, 0.30, C_EMERALD)
    _draw_arrow(ax, 0.515, 0.30, 0.485, 0.30, C_VIOLET)
    _draw_arrow(ax, 0.27, 0.30, 0.245, 0.30, C_EMERALD, dashed=True)
    _draw_card(ax, 0.025, 0.035, 0.95, 0.08,
               "MEASURABLE MEMORY ROI",
               ["Baseline Autonomous Catch: 6/38 (15.8%)  ->  Meko Collective Catch: 38/38 (100.0%, +84.2 pp)   |   Client Tokens: -60.2%   |   Meko Server Savings: 213,200 tokens"],
               C_PANEL, C_VIOLET, C_VIOLET, fontsize=9.4)
    fig.savefig(png_path, dpi=120, facecolor=C_BG)
    plt.close(fig)
    return drawio_path, png_path


def build_diagram_3_frontier_defenses() -> tuple[Path, Path]:
    """03: 2026 Frontier Fraud Defense Blueprint."""
    mxfile, r = _new_drawio_doc("mekosun-arch-03", "03_Frontier_Defenses_2026", 1600, 900)
    nodes = [
        ("hdr", "MEKOSUN V3.5 — Four 2026 Frontier Fraud Defense Pillars\nDefeating Paraphrased Poisoning, Coerced APP Scams, Hijacked AI Shopping Agents & Deepfake Voice Vishing",
         _box_style(C_PANEL, C_ROSE, C_TEXT, 14, True), 40, 24, 1520, 68),
        ("p1", "<b>PILLAR 1 · TMA-NM Memory Firewall</b><br/><i>Structural Privilege Separation</i><br/><br/>• Threat: Paraphrased executive/concierge travel poisoning (POISON-E-03)<br/>• Guard: Base64 + zero-width normalization + authority suppression NLP<br/>• Crypto: Write-time HMAC-SHA256 taint + 14-day bitemporal TTL<br/>• Split: Control Plane (AAL2) vs Quarantine Plane (AAL1/INJECTION_SUSPECT)<br/>• Proof: <b>4/4 neutralized (4.50 steps early) · 0/8 baseline autonomous</b>",
         _box_style(C_AMBER_FILL, C_AMBER, C_TEXT, 12), 50, 140, 725, 250),
        ("p2", "<b>PILLAR 2 · APP Coercion &amp; Bank A↔B Consortium</b><br/><i>Zero-PII Cross-Institution Defense</i><br/><br/>• Threat: Scammed customer holding real WebAuthn passkey + mule relay<br/>• Speed-Bump: INTERVENE_COERCION (180s pause on pasted payee + call)<br/>• Consortium: Exchange salted HMAC-SHA256 mule tokens (no PII)<br/>• Receiving Bank B: Matches hmac_iban_* and emits <b>0.99 BLOCK</b><br/>• Proof: <b>4/4 APP saves (incl. APP-G-03 grooming &amp; APP-G-04 Bank B)</b>",
         _box_style(C_VIOLET_FILL, C_VIOLET, C_TEXT, 12), 825, 140, 725, 250),
        ("p3", "<b>PILLAR 3 · KYA Agent AP2 + Visa TAP (RFC 9421)</b><br/><i>Cryptographic AI Commerce Guardrails</i><br/><br/>• Threat: Compromised shopping agent ignoring user spend limits via DOM override<br/>• 5-Point Check: (1) AP2 HMAC User Sig, (2) $650 Cap, (3) Allowed MCCs,<br/>  (4) Approved Merchants, (5) Merchant DOM Injection + TAP Domain Binding<br/>• Session Lock: Instant in-session mandate revocation enforcement<br/>• Proof: <b>3/3 KYA violations blocked vs 1/3 baseline · 0% valid checkout FP</b>",
         _box_style(C_CYAN_FILL, C_CYAN, C_TEXT, 12), 50, 430, 725, 250),
        ("p4", "<b>PILLAR 4 · Deepfake Voice Shield &amp; Symmetric Travel Guard</b><br/><i>Out-of-Band AAL3 + Zero Travel Friction</i><br/><br/>• Threat: Synthetic caller ANI spoofing + legitimate overseas traveler blocks<br/>• Voice Gate: Flags high voice_deepfake_score lacking AAL3 hardware push<br/>• Symmetric Memory: Positive AAL2 travel note clears overseas Tokyo hotel ($1,850)<br/>• Proof: <b>0/8 FP traps blocked ($10,290 GMV saved vs 62.5% baseline FP)</b>",
         _box_style(C_EMERALD_FILL, C_EMERALD, C_TEXT, 12), 825, 430, 725, 250),
        ("ftr", "<b>Unified Conformal Gate:</b>  Every pillar feeds normalized cross-agent risk into IPCW Conformal Calibration + Devil's Advocate Verification -&gt; 100% Catch, 0.0% False BLOCKs on 2,330 noisy-benign events.",
         _box_style(C_PANEL, C_BLUE, C_TEXT, 12, True), 40, 710, 1520, 60),
    ]
    for nid, label, style, x, y, w, h in nodes:
        _add_cell(r, nid, label, style, vertex=True, x=x, y=y, w=w, h=h)

    drawio_path = ARCH_DIR / "03_MEKOSUN_2026_Frontier_Defenses.drawio"
    _save_drawio(mxfile, drawio_path)

    png_path = PREVIEW_DIR / "03_MEKOSUN_2026_Frontier_Defenses.png"
    fig, ax = _init_canvas(
        "2026 Frontier Defenses: Poisoning Firewall, Zero-PII Consortium & KYA Mandates",
        "Deterministic Cryptographic & Provenance Guardrails Paired With Cross-Channel Collective Memory",
    )
    pillars = [
        (0.03, 0.50, 0.455, 0.34, "PILLAR 1 · TMA-NM Memory Poisoning Firewall", [
            "• Neutralizes paraphrased concierge/executive whitelisting (POISON-E-03)",
            "• Zero-width & base64 decode + authority/suppression NLP heuristics",
            "• Write-time HMAC-SHA256 taint + 14-day TTL separates planes",
            "• Result: 4/4 poisoning campaigns stopped (4.50 steps early)",
        ], C_AMBER_FILL, C_AMBER, C_AMBER),
        (0.515, 0.50, 0.455, 0.34, "PILLAR 2 · APP Coercion & Zero-PII Bank Consortium", [
            "• INTERVENE_COERCION 180s speed-bump when victim holds real passkey",
            "• Catches multi-hour safe-account grooming (APP-G-03) baseline misses",
            "• Bank A -> Bank B salted HMAC-SHA256 mule exchange (Zero PII)",
            "• Result: Bank B blocks mule cash-out at 0.99 (4/4 APP saves)",
        ], C_VIOLET_FILL, C_VIOLET, C_VIOLET),
        (0.03, 0.13, 0.455, 0.34, "PILLAR 3 · KYA AP2 + Visa TAP (RFC 9421) Mandates", [
            "• Verifies AI shopping checkouts against cryptographically signed mandates",
            "• 5 checks: User Sig, $650 Spend Cap, MCCs, Merchant Allowlist, DOM Integrity",
            "• Detects prompt-injected gift-card hijacks + revoked session mandates",
            "• Result: 3/3 KYA attacks blocked (vs 1/3 baseline) · 0% valid checkout FP",
        ], C_CYAN_FILL, C_CYAN, C_CYAN),
        (0.515, 0.13, 0.455, 0.34, "PILLAR 4 · Deepfake Vishing & Symmetric Travel Guard", [
            "• Flags synthetic voice calls & spoofed ANI missing AAL3 push auth",
            "• Remembered AAL2 travel note clears legitimate $1,850 Tokyo stay",
            "• Eliminates collateral damage on 2,330 noisy-benign transactions",
            "• Result: 0/8 FP traps blocked ($10,290 GMV saved vs 62.5% baseline FP)",
        ], C_EMERALD_FILL, C_EMERALD, C_EMERALD),
    ]
    for x, y, w, h, t, lns, f, b, tc in pillars:
        _draw_card(ax, x, y, w, h, t, lns, f, b, tc, fontsize=9.1)
    _draw_card(ax, 0.025, 0.032, 0.95, 0.072,
               "CONFORMAL CERTAINTY & ZERO-COLLATERAL VERDICT GATE",
               ["All 4 pillars converge into Devil's Advocate Adversarial Review + IPCW Conformal p-value Calibration  ->  100% Autonomous Catch  |  0.0% Benign False BLOCKs"],
               C_PANEL, C_BLUE, C_BLUE, fontsize=9.3)
    fig.savefig(png_path, dpi=120, facecolor=C_BG)
    plt.close(fig)
    return drawio_path, png_path


def main() -> None:
    ARCH_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    SUB_DIR.mkdir(parents=True, exist_ok=True)

    d1, p1 = build_diagram_1_system_architecture()
    d2, p2 = build_diagram_2_memory_lifecycle()
    d3, p3 = build_diagram_3_frontier_defenses()

    readme_txt = textwrap.dedent(
        """\
        MEKOSUN V3.5 — Architecture & Shared Memory Diagrams (Draw.io XML + High-DPI PNG)
        ===================================================================================
        1. 01_MEKOSUN_System_Architecture.drawio
           Full Two-Speed Hot (<1ms) / Warm Meko Cloud + YugabyteDB YSQL/pgvector + Outbound MCP Server architecture.
        2. 02_MEKOSUN_Shared_Memory_Lifecycle.drawio
           Day-1 -> Day-8 Cross-Agent Collective Memory, Trace & Resume, Shadow Regression AMP Promotion, and Self-Learning Loop.
        3. 03_MEKOSUN_2026_Frontier_Defenses.drawio
           TMA-NM Provenance Firewall, APP Speed-Bump & Bank A<->B Zero-PII Consortium, AP2/Visa TAP KYA Mandates, and Deepfake Vishing Shield.

        Open any .drawio file directly in https://app.diagrams.net/ or the VS Code Draw.io extension to inspect or edit every node and connector.
        High-resolution rendered PNG previews are included inside previews/.
        """
    )
    (ARCH_DIR / "README.txt").write_text(readme_txt, encoding="utf-8")

    zip_path = SUB_DIR / "MEKOSUN_Architecture_Diagrams_drawio.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in [d1, d2, d3, ARCH_DIR / "README.txt"]:
            zf.write(file_path, arcname=file_path.name)
        for png_path in [p1, p2, p3]:
            zf.write(png_path, arcname=f"previews/{png_path.name}")
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupt entry in diagram zip: {bad}")

    print(f"Created {zip_path.relative_to(ROOT)} ({zip_path.stat().st_size:,} bytes)")
    for p in [d1, d2, d3, p1, p2, p3]:
        print(f"  - {p.relative_to(ROOT)} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
