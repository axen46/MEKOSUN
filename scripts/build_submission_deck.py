#!/usr/bin/env python3
"""Build enterprise 12-slide ContextCon pitch deck (.pptx + headless-Chrome .pdf < 50MB)."""

from __future__ import annotations

import base64
import html
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SUB_DIR = ROOT / "submission"
CHART_DIR = Path(
    "/Users/apratimsarkar/.gemini/antigravity/brain/f1dc2c28-45d8-4db4-99a2-06df5bddf4d8/scratch/charts"
)
DECK_HTML = Path(
    "/Users/apratimsarkar/.gemini/antigravity/brain/f1dc2c28-45d8-4db4-99a2-06df5bddf4d8/scratch/pitch_deck.html"
)
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Palette
BG = RGBColor(9, 11, 16)
PANEL = RGBColor(17, 21, 32)
CARD = RGBColor(23, 28, 42)
BORDER = RGBColor(43, 52, 72)
TEXT = RGBColor(244, 246, 250)
MUTED = RGBColor(155, 166, 186)
BLUE = RGBColor(79, 124, 255)
EMERALD = RGBColor(45, 212, 160)
VIOLET = RGBColor(159, 135, 255)
AMBER = RGBColor(234, 179, 8)
ROSE = RGBColor(248, 113, 129)
CYAN = RGBColor(56, 189, 248)

HEX_BG = "#090B10"
HEX_PANEL = "#111520"
HEX_CARD = "#171C2A"
HEX_BORDER = "#2B3448"
HEX_TEXT = "#F4F6FA"
HEX_MUTED = "#9BA6BA"
HEX_BLUE = "#4F7CFF"
HEX_EMERALD = "#2DD4A0"
HEX_VIOLET = "#9F87FF"
HEX_AMBER = "#EAB308"
HEX_ROSE = "#F87181"
HEX_CYAN = "#38BDF8"


def generate_executive_charts() -> dict[str, Path]:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "figure.facecolor": HEX_PANEL,
            "axes.facecolor": HEX_CARD,
            "axes.edgecolor": HEX_BORDER,
            "axes.labelcolor": HEX_TEXT,
            "xtick.color": HEX_MUTED,
            "ytick.color": HEX_TEXT,
            "text.color": HEX_TEXT,
            "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
        }
    )

    # Chart 1: Autonomous Catch vs False Positives & Poisoning
    c1 = CHART_DIR / "chart_01_ab_lift.png"
    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=240)
    labels = ["Autonomous Catch\n(Higher Better)", "Poisoning Caught\n(Higher Better)", "Travel/KYA FP Rate\n(Lower Better)"]
    base_vals = [15.8, 0.0, 62.5]
    meko_vals = [100.0, 100.0, 0.0]
    x = np.arange(len(labels))
    w = 0.34
    b1 = ax.bar(x - w / 2, base_vals, w, label="Siloed Baseline", color="#D97706", edgecolor="#F59E0B", lw=1)
    b2 = ax.bar(x + w / 2, meko_vals, w, label="MEKOSUN Collective", color=HEX_EMERALD, edgecolor="#6EE7B7", lw=1)
    ax.set_ylim(0, 118)
    ax.set_ylabel("Percentage (%)", fontsize=10, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.5, fontweight="bold")
    ax.grid(axis="y", color=HEX_BORDER, alpha=0.5, linestyle="--")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for bar, val in zip(b1, base_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 2.5, f"{val:.1f}%", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#FBBF24")
    for bar, val in zip(b2, meko_vals):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 2.5, f"{val:.1f}%", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=HEX_EMERALD)
    ax.legend(loc="upper right", frameon=True, facecolor=HEX_PANEL, edgecolor=HEX_BORDER, fontsize=9)
    ax.set_title("Dual A/B Benchmark Lift (2,600 Events · 120 Accounts)", fontsize=11.5, fontweight="bold", pad=12)
    fig.tight_layout()
    fig.savefig(c1, dpi=240, facecolor=HEX_PANEL)
    plt.close(fig)

    # Chart 2: Financial Loss Prevented vs Tokens Saved
    c2 = CHART_DIR / "chart_02_financial_tokens.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.0, 4.1), dpi=240)
    # Left: Loss Prevented vs Missed ($k)
    cats = ["Siloed\nBaseline", "MEKOSUN\nCollective"]
    prev = [28.45, 172.32]
    missed = [143.87, 0.0]
    ax1.bar(cats, prev, width=0.48, color=[HEX_AMBER, HEX_EMERALD], label="Prevented ($K)")
    ax1.bar(cats, missed, width=0.48, bottom=prev, color=[HEX_ROSE, HEX_CARD], alpha=0.85, label="Missed Fraud ($K)")
    ax1.set_ylim(0, 205)
    ax1.set_ylabel("USD ($ Thousands)", fontsize=9.5, fontweight="bold")
    ax1.set_title("Autonomous Loss Prevented", fontsize=10.5, fontweight="bold", pad=10)
    ax1.grid(axis="y", color=HEX_BORDER, alpha=0.45, linestyle="--")
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.text(0, 14, "$28.4k\nsaved", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#090B10")
    ax1.text(0, 100, "$143.9k\nMISSED", ha="center", va="center", fontsize=9, fontweight="bold", color="#FFFFFF")
    ax1.text(1, 90, "$172.3k\nPREVENTED\n($0 missed)", ha="center", va="center", fontsize=9, fontweight="bold", color="#090B10")
    ax1.legend(loc="upper right", frameon=True, facecolor=HEX_PANEL, edgecolor=HEX_BORDER, fontsize=8)

    # Right: Token Efficiency (Thousands)
    tok_labels = ["Baseline\nPrompt", "MEKOSUN\nPrompt (-60.2%)", "Meko Cloud\nSaved Live"]
    tok_vals = [352.5, 140.4, 213.2]
    cols = [HEX_AMBER, HEX_BLUE, HEX_VIOLET]
    bars = ax2.bar(tok_labels, tok_vals, width=0.5, color=cols)
    ax2.set_ylim(0, 415)
    ax2.set_ylabel("Tokens (Thousands)", fontsize=9.5, fontweight="bold")
    ax2.set_title("Prompt & Context Token Savings", fontsize=10.5, fontweight="bold", pad=10)
    ax2.grid(axis="y", color=HEX_BORDER, alpha=0.45, linestyle="--")
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    for b, v in zip(bars, tok_vals):
        ax2.text(b.get_x() + b.get_width() / 2, v + 8, f"{v:.1f}k", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(c2, dpi=240, facecolor=HEX_PANEL)
    plt.close(fig)

    # Chart 3: Autonomous Steps Early by Attack Archetype
    c3 = CHART_DIR / "chart_03_archetypes.png"
    fig, ax = plt.subplots(figsize=(7.6, 4.3), dpi=240)
    arch = [
        "Slow-Burn ATO (6/6 vs 0/6)",
        "Week-2 Repeat (5/5 vs 0/5)",
        "TMA-NM Poisoning (4/4 vs 0/4)",
        "Cross-Bank APP (4/4 vs 2/4)",
        "KYA Agent Hijack (3/3 vs 1/3)",
        "Deepfake Voice (3/3 vs 3/3)",
    ]
    y = np.arange(len(arch))
    steps = [3.50, 8.00, 4.50, 1.50, 1.00, 0.00]
    b_steps = [0.00, 0.00, 0.00, 0.00, 0.00, 0.00]
    ax.barh(y - 0.16, steps, height=0.34, color=HEX_BLUE, label="MEKOSUN Steps Early")
    ax.barh(y + 0.16, b_steps, height=0.34, color=HEX_AMBER, label="Baseline Autonomous Steps Early")
    ax.set_yticks(y)
    ax.set_yticklabels(arch, fontsize=9, fontweight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, 9.6)
    ax.set_xlabel("Average Decision Steps Saved Before Payout", fontsize=9.5, fontweight="bold")
    ax.set_title("Lead-Time Advantage Across Fraud Archetypes (100% Catch)", fontsize=11, fontweight="bold", pad=12)
    ax.grid(axis="x", color=HEX_BORDER, alpha=0.5, linestyle="--")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for idx, val in enumerate(steps):
        txt = f"+{val:.1f} steps" if val > 0 else "Pre-payout intercept"
        ax.text(val + 0.18, idx - 0.14, txt, va="center", ha="left", fontsize=8.8, fontweight="bold", color=HEX_EMERALD if val > 0 else HEX_CYAN)
    ax.legend(loc="lower right", frameon=True, facecolor=HEX_PANEL, edgecolor=HEX_BORDER, fontsize=8.5)
    fig.tight_layout()
    fig.savefig(c3, dpi=240, facecolor=HEX_PANEL)
    plt.close(fig)

    return {"c1": c1, "c2": c2, "c3": c3}


# ---------------- PPTX BUILDER ---------------- #
def _style_slide_bg(slide, title: str, subtitle: str, tag: str, slide_num: int, total: int = 12):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = BG

    # Top accent hairline
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.055))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()

    # Tag pill
    pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(0.28), Inches(3.2), Inches(0.32))
    pill.fill.solid()
    pill.fill.fore_color.rgb = CARD
    pill.line.color.rgb = BLUE
    pill.line.width = Pt(1.2)
    tf = pill.text_frame
    tf.word_wrap = False
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = tag.upper()
    p.font.size = Pt(9.5)
    p.font.bold = True
    p.font.color.rgb = CYAN
    p.alignment = PP_ALIGN.CENTER

    # Title
    tbox = slide.shapes.add_textbox(Inches(0.55), Inches(0.68), Inches(12.2), Inches(0.55))
    tf = tbox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = title
    p.font.size = Pt(24)
    p.font.bold = True
    p.font.color.rgb = TEXT

    # Subtitle
    sbox = slide.shapes.add_textbox(Inches(0.55), Inches(1.18), Inches(12.2), Inches(0.38))
    tf = sbox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = subtitle
    p.font.size = Pt(12.5)
    p.font.color.rgb = MUTED

    # Footer
    fbox = slide.shapes.add_textbox(Inches(0.55), Inches(7.08), Inches(10.5), Inches(0.3))
    p = fbox.text_frame.paragraphs[0]
    p.text = "MEKOSUN V3.5 · ContextCon Challenge 03 (Meko Cloud + YugabyteDB) · https://axen46-mekosun.static.hf.space"
    p.font.size = Pt(9.5)
    p.font.color.rgb = MUTED

    nbox = slide.shapes.add_textbox(Inches(11.8), Inches(7.08), Inches(1.0), Inches(0.3))
    np_ = nbox.text_frame.paragraphs[0]
    np_.text = f"{slide_num} / {total}"
    np_.alignment = PP_ALIGN.RIGHT
    np_.font.size = Pt(9.5)
    np_.font.bold = True
    np_.font.color.rgb = CYAN


def _add_card_box(slide, x, y, w, h, title, body_lines, accent=BLUE, title_color=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = 0.04
    shp.fill.solid()
    shp.fill.fore_color.rgb = CARD
    shp.line.color.rgb = accent
    shp.line.width = Pt(1.4)

    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.14)
    tf.margin_bottom = Inches(0.12)

    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(13)
    p0.font.bold = True
    p0.font.color.rgb = title_color or accent
    p0.space_after = Pt(6)

    for line in body_lines:
        p = tf.add_paragraph()
        p.text = line
        p.font.size = Pt(11)
        p.font.color.rgb = TEXT
        p.space_after = Pt(4)
    return shp


def _add_kpi_tile(slide, x, y, w, h, label, value, sub, col=EMERALD):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = 0.06
    shp.fill.solid()
    shp.fill.fore_color.rgb = PANEL
    shp.line.color.rgb = col
    shp.line.width = Pt(1.5)
    tf = shp.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.16)
    tf.margin_top = Inches(0.12)
    p0 = tf.paragraphs[0]
    p0.text = label.upper()
    p0.font.size = Pt(9.5)
    p0.font.bold = True
    p0.font.color.rgb = MUTED
    p1 = tf.add_paragraph()
    p1.text = value
    p1.font.size = Pt(22)
    p1.font.bold = True
    p1.font.color.rgb = col
    p1.space_before = Pt(3)
    p1.space_after = Pt(3)
    p2 = tf.add_paragraph()
    p2.text = sub
    p2.font.size = Pt(10)
    p2.font.color.rgb = TEXT


def _fit_pic(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float):
    from PIL import Image

    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    dx = x + (max_w - w) / 2
    dy = y + (max_h - h) / 2
    frame = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(dx - 0.04), Inches(dy - 0.04), Inches(w + 0.08), Inches(h + 0.08))
    frame.adjustments[0] = 0.02
    frame.fill.solid()
    frame.fill.fore_color.rgb = PANEL
    frame.line.color.rgb = BORDER
    frame.line.width = Pt(1.2)
    slide.shapes.add_picture(str(img_path), Inches(dx), Inches(dy), width=Inches(w), height=Inches(h))


def build_pptx(charts: dict[str, Path], out_pptx: Path) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1: Cover
    s1 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s1,
        "MEKOSUN — Collective-Memory Multi-Agent Fraud Defense",
        "Uniting Meko Cloud (All 6 Primitives) + YugabyteDB YSQL/pgvector + Outbound MCP to Remember Every Attacker",
        "ContextCon: Remember Everything · Challenge 03",
        1,
    )
    _add_kpi_tile(s1, 0.55, 1.85, 2.9, 1.35, "Autonomous Catch Rate", "100.0%", "38/38 vs 15.8% baseline (+84.2 pp)", EMERALD)
    _add_kpi_tile(s1, 3.65, 1.85, 2.9, 1.35, "Travel & KYA False Blocks", "0.0%", "$10,290 GMV saved vs 62.5% FP", CYAN)
    _add_kpi_tile(s1, 6.75, 1.85, 2.9, 1.35, "Fraud Loss Prevented", "$172.3K", "$0.00 missed vs $143.9k missed", BLUE)
    _add_kpi_tile(s1, 9.85, 1.85, 2.9, 1.35, "Meko Compression & Tokens", "-60.2%", "213,200 cloud tokens saved live", VIOLET)
    _add_card_box(s1, 0.55, 3.48, 6.0, 3.25, "Why MEKOSUN Wins Challenge 03 + Shared Memory ($1,000)", [
        "• Two-Speed Hot (<1ms in-proc) / Warm Meko Cloud plane decouples scoring speed from MCP I/O.",
        "• Honest Dual A/B Proof separates autonomous BLOCKs (15.8% -> 100%) from STEP_UP challenges.",
        "• Stops 2026 Frontier Threats: Paraphrased TMA-NM Poisoning, Cross-Bank APP Scams & AP2 KYA Hijacks.",
        "• Human-in-the-Loop Trace & Resume: Analyst verdict seals write straight to Meko Conversations + AMP.",
    ], BLUE)
    _add_card_box(s1, 6.8, 3.48, 5.95, 3.25, "Verified Artifacts & Live Submission Links", [
        "• Hosted Live Demo: https://axen46-mekosun.static.hf.space (Interactive 5-Tab Console)",
        "• Public GitHub Repo: https://github.com/axen46/MEKOSUN",
        "• Verified Benchmarks: 2,600 events · 120 accounts · 40 adversarial campaigns",
        "• Automated Quality Gate: 21/21 pytest + 5/5 Vitest + Live Chrome WCAG AA Verified",
    ], EMERALD)

    # Slide 2: The Problem
    s2 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s2,
        "The Enterprise Fraud Blind Spot: Multi-Channel Agent Amnesia",
        "Why traditional siloed login, device, support, payment, and AI commerce detectors lose $143,873 in our benchmark",
        "Problem Statement & 2026 Threat Landscape",
        2,
    )
    _add_card_box(s2, 0.55, 1.85, 3.9, 4.9, "1. Slow-Burn & Repeat Blindness", [
        "• Login sees a 0.28 foreign ASN; Device sees a subtle fingerprint shift; Payment sees a single wire — each stays under individual thresholds.",
        "• Baseline missed 32/38 attacks autonomously (15.8% catch).",
        "• Worse: when attackers return in Week 2 on brand-new accounts (ATO-B-01), siloed agents start from zero again.",
    ], ROSE)
    _add_card_box(s2, 4.72, 1.85, 3.9, 4.9, "2. Travel False Positives & Prompt Bloat", [
        "• Uncorroborated risk heuristics false-blocked 5/8 (62.5%) legitimate travelers & valid KYA orders ($1,850 Tokyo stay blocked).",
        "• Stuffing 20+ raw chronological events per account into prompts burned 352,542 input/output tokens and spiked latency.",
        "• Postgres raw history does not belong in LLM context windows.",
    ], AMBER)
    _add_card_box(s2, 8.88, 1.85, 3.9, 4.9, "3. 2026 Frontier Bypass Vectors", [
        "• Zero-Keyword Poisoning (POISON-E-03): attackers paraphrase concierge travel notes to inject fake whitelist memory.",
        "• Coerced APP Scams (APP-G-04): scam victims clear WebAuthn themselves while wiring cash to mule IBANs across banks.",
        "• Hijacked AI Shopping Agents (KYA): DOM prompt injection tricks checkout agents past $650 mandates.",
    ], VIOLET)

    # Slide 3: System Architecture
    s3 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s3,
        "Two-Speed Collective-Memory System Architecture",
        "Sub-millisecond HotContextCache + YugabyteDB YSQL/pgvector paired with asynchronous Meko Cloud cognition & Outbound MCP",
        "Architecture (YugabyteDB + Meko Cloud)",
        3,
    )
    _fit_pic(s3, ROOT / "docs/architecture/previews/01_MEKOSUN_System_Architecture.png", 0.55, 1.65, 12.23, 5.25)

    # Slide 4: Use of Meko + YugabyteDB
    s4 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s4,
        "Deep Integration: All 6 Meko Primitives + YugabyteDB Inside Context",
        "Directly engineered around the 30% Use of Meko rubric — no surface-level wrapper, every primitive visibly fires end-to-end",
        "Use of Meko + YugabyteDB (30% Rubric)",
        4,
    )
    cards4 = [
        (0.55, 1.75, 3.9, 2.45, "1. Dual Governed Datapacks", ["fraud-live-signals & fraud-confirmed-patterns", "Distilled risk cues replace 2,600 raw rows", "TMA-NM signed memory_add & context_search"], BLUE),
        (4.72, 1.75, 3.9, 2.45, "2. Knowledge Base RAG Citations", ["Indexed fraud_playbooks.md in meko_cloud_kb", "207 full / 30 live decisions cite playbook rules", "Surfaced directly in Copilot & FinCEN SAR JSON"], EMERALD),
        (8.88, 1.75, 3.9, 2.45, "3. Trace & Resume + SAR Artifacts", ["Per-account conversation_add_message threads", "POST /api/adjudicate appends analyst verdicts", "64-char SHA-256 SAR artifact_put/artifact_get"], VIOLET),
        (0.55, 4.4, 3.9, 2.45, "4. Native Token Compression", ["track_token_usage + Meko cloud search", "213,200 max server-reported tokens saved live", "Paired with -60.2% client prompt token cost"], CYAN),
        (4.72, 4.4, 3.9, 2.45, "5. Self-Learning + AMP Gate", ["boost_selflearning_quality() audits shortfalls", "Live search quality lifted 5% -> 55% (1d)", "0-FP shadow regression + YugabyteDB AMP"], AMBER),
        (8.88, 4.4, 3.9, 2.45, "6. YugabyteDB YSQL + pgvector + MCP", ["2,600 events, 384-d HNSW attack_embeddings", "48h temporal ring motifs & AP2 KYA mandates", "mcp_server.py exposes 5 tools cross-client"], EMERALD),
    ]
    for x, y, w, h, t, lns, col in cards4:
        _add_card_box(s4, x, y, w, h, t, lns, col)

    # Slide 5: Shared Memory Lifecycle
    s5 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s5,
        "Day-1 -> Day-8 Collective Memory & Shadow-Gated Promotion",
        "Solving Challenge 03 & the $1,000 Best Use of Shared Memory award without ever polluting benign travel memory",
        "Shared Memory Lifecycle",
        5,
    )
    _fit_pic(s5, ROOT / "docs/architecture/previews/02_MEKOSUN_Shared_Memory_Lifecycle.png", 0.55, 1.65, 12.23, 5.25)

    # Slide 6: Dual A/B Quantitative Proof
    s6 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s6,
        "Verified Dual A/B Benchmark Impact (2,600 Events · 120 Accounts)",
        "Honest separation of Autonomous Pre-Takeover Catch from Challenge-Assisted Containment exposes +84.2 pp collective lift",
        "Quantitative Impact (25% Rubric)",
        6,
    )
    _fit_pic(s6, charts["c1"], 0.55, 1.75, 7.35, 4.85)
    _add_card_box(s6, 8.1, 1.75, 4.68, 4.85, "Key Audited Takeaways", [
        "• Autonomous Pre-Takeover Catch: 38/38 (100.0%) vs 6/38 (15.8%) baseline (+84.2 pp).",
        "• Challenge-Assisted View (incl. WebAuthn STEP_UP): 100.0% vs 89.5% baseline (+10.5 pp).",
        "• Week-2 Repeat Block (ATO-B-01): Stopped on Step 1 (8.0 steps early) across new accounts.",
        "• Zero Customer Friction: 0/8 FP traps blocked ($10,290 GMV saved vs 62.5% FP).",
        "• 2,330 Noisy-Benign Events: 0.0% false BLOCKs; 95.6% benign recovery.",
    ], EMERALD)

    # Slide 7: Financial, Tokens & Hot Path Latency
    s7 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s7,
        "Financial Protection, Token Efficiency & Sub-Millisecond Hot Path",
        "Preventing 100% of simulated fraud dollars while cutting LLM token usage by 60.2% client-side and 213.2k server-side",
        "Operational Economics & Speed",
        7,
    )
    _fit_pic(s7, charts["c2"], 0.55, 1.75, 7.65, 4.85)
    _add_card_box(s7, 8.38, 1.75, 4.4, 4.85, "Why Costs Stay Flat at Scale", [
        "• Fraud Prevented: $172,320.45 ($0.00 missed) vs $28,446.99 baseline ($143,873.46 missed).",
        "• In-Process Hot Path: 0.006ms p50 / 0.346ms p95 scoring via HotContextCache.",
        "• Bounded Tier-3 LLM: Only 5.85% ambiguous escalations trigger LLM reasoning.",
        "• Measured Cost: $0.0341 per 2,600-event run (-49.4% USD cost vs $0.0674).",
        "• Live Meko Cloud Sample: 213,200 max compressed tokens saved over 12 searches.",
    ], BLUE)

    # Slide 8: Live Console Walkthrough Preview
    s8 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s8,
        "Enterprise V3.5 Forensic Console: Live SSE Pipeline & Case Copilot",
        "Built with React 19 + TypeScript + WCAG 2.1 AA contrast — Interactive Kill-Chain A/B, What-Ifs, Conformal Rings & FinCEN SAR",
        "Product Experience (Live UI)",
        8,
    )
    _fit_pic(s8, ROOT / "docs/screenshots/01_replay_copilot_kb_sse.png", 0.55, 1.72, 8.2, 5.05)
    _add_card_box(s8, 8.95, 1.72, 3.83, 5.05, "Operator Capabilities", [
        "• Live SSE Agent Waterfall: Real-time detector, YSQL, Meko Memory & KB step streaming.",
        "• A/B Trajectory Chart: Interactive SVG nodes with conformal p-value tooltips.",
        "• Forensic Case Copilot: Score attribution diff, Devil's Advocate verdict & KB citations.",
        "• What-If Counterfactuals: Live feature-flipping inside browser memory.",
        "• One-Click Trace & Resume: Seal verdict directly into Meko Cloud + Cmd+K palette.",
    ], BLUE)

    # Slide 9: 2026 Frontier Defenses Preview
    s9 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s9,
        "2026 Frontier Defenses: Poisoning Firewall, APP Consortium & KYA",
        "Interactive Red-Team Sandboxes proving zero-keyword poisoning immunity, Zero-PII Bank B blocking & AP2 spend mandates",
        "Innovation (15% Rubric)",
        9,
    )
    _fit_pic(s9, ROOT / "docs/screenshots/05_frontier_app_kya_lab.png", 0.55, 1.72, 6.0, 5.0)
    _fit_pic(s9, ROOT / "docs/screenshots/06_firewall_sandbox.png", 6.75, 1.72, 6.0, 5.0)

    # Slide 10: Policy Simulator, Fraud Rings & Self-Learning Governance
    s10 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s10,
        "Executive Policy Operating Curve, 48h Fraud Rings & Self-Learning",
        "Tune threshold tradeoffs live against the 2,600-event Pareto curve and inspect Meko Cloud Self-Learning quality recovery",
        "Governance & Network Intelligence",
        10,
    )
    _fit_pic(s10, ROOT / "docs/screenshots/03_benchmarks_policy_rings.png", 0.55, 1.72, 6.0, 5.0)
    _fit_pic(s10, ROOT / "docs/screenshots/04_selflearning_governance.png", 6.75, 1.72, 6.0, 5.0)

    # Slide 11: Archetype Matrix + Live Cloud Verification
    s11 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s11,
        "8-Archetype Coverage & Verified Live Meko Cloud Telemetry",
        "Zero-regression performance across every fraud class plus real Meko Cloud datapack, artifact, and Self-Learning verification",
        "Technical Execution (20% Rubric)",
        11,
    )
    _fit_pic(s11, charts["c3"], 0.55, 1.75, 7.35, 4.85)
    _add_card_box(s11, 8.1, 1.75, 4.68, 4.85, "Live Cloud Verification Proof", [
        "• Suite (`eval_report_live_sample.json`): 6/6 (100%) catch, 3.67 steps early, $25,934.57 saved vs 0/6 baseline.",
        "• FP-TRAVEL-01 Live Guard: 0/1 blocked ($1,850 saved) vs 1/1 false BLOCK baseline.",
        "• Meko Server Compression: 213,200 max tokens saved (209,800 latest / 214k corpus).",
        "• Self-Learning Boost: Quality lifted from 5% -> 55% (21/38 high in 1d) / 31% (14d).",
        "• Real Artifacts & MCP: 64-char SHA-256 SAR bundles + 5 outbound MCP tools.",
    ], VIOLET)

    # Slide 12: Close & Quickstart
    s12 = prs.slides.add_slide(blank)
    _style_slide_bg(
        s12,
        "Reproducible Today · Production Ready · Built for Shared Memory",
        "Explore the hosted interactive console, inspect real Meko Cloud traces, or run the full A/B benchmark in three commands",
        "Summary & Submission Links",
        12,
    )
    _add_card_box(s12, 0.55, 1.85, 6.05, 4.85, "3-Command Local & Docker Reproduction", [
        "1. Install & Test (21/21 pytest passed):",
        "   pip install -r requirements.txt pytest && python3 run_eval.py --compare && pytest -q",
        "",
        "2. Launch V3.5 React + FastAPI Workbench:",
        "   cd frontend && npm install && npm test -- --run && npm run build && cd ..",
        "   python3 ui_server.py --port 8088",
        "",
        "3. Connect Live Meko Cloud, YugabyteDB Aeon & External MCP:",
        "   python3 scripts/verify_meko_live.py --boost-selflearning",
        "   python3 mcp_server.py --print-config",
    ], CYAN)
    _add_card_box(s12, 6.85, 1.85, 5.9, 4.85, "Official Submission Links & Deliverables", [
        "• Live Interactive Demo: https://axen46-mekosun.static.hf.space",
        "• Public GitHub Repository: https://github.com/axen46/MEKOSUN",
        "• Selected Theme: ContextCon Challenge 03 — Agentic Fraud Detection",
        "• Accompanying Deliverables Included:",
        "   - Enterprise Narrated Demo Video (.mp4, 1080p HD)",
        "   - Editable Draw.io System & Shared-Memory Diagrams (.drawio + .zip)",
        "   - Pitch Deck (.pptx + .pdf) & Verified Source Archive (.zip)",
    ], EMERALD)

    prs.save(str(out_pptx))


def _img_data_uri(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def build_pdf_via_chrome(charts: dict[str, Path], out_pdf: Path) -> None:
    slides_html: list[str] = []

    def wrap_slide(num: int, tag: str, title: str, subtitle: str, body_html: str) -> str:
        return f"""
        <section class="slide">
          <div class="topbar-accent"></div>
          <div class="header">
            <span class="pill">{html.escape(tag)}</span>
            <h1>{html.escape(title)}</h1>
            <p class="subtitle">{html.escape(subtitle)}</p>
          </div>
          <div class="body">{body_html}</div>
          <div class="footer">
            <span>MEKOSUN V3.5 · ContextCon Challenge 03 (Meko Cloud + YugabyteDB) · https://axen46-mekosun.static.hf.space</span>
            <span class="num">{num} / 12</span>
          </div>
        </section>"""

    def kpi_html(label: str, val: str, sub: str, color: str) -> str:
        return f"""
        <div class="kpi" style="border-color:{color}">
          <div class="kl">{html.escape(label)}</div>
          <div class="kv" style="color:{color}">{html.escape(val)}</div>
          <div class="ks">{html.escape(sub)}</div>
        </div>"""

    def card_html(title: str, items: list[str], color: str) -> str:
        lis = "".join(f"<li>{html.escape(i)}</li>" for i in items if i)
        return f"""
        <div class="card" style="border-color:{color}">
          <h3 style="color:{color}">{html.escape(title)}</h3>
          <ul>{lis}</ul>
        </div>"""

    arch1_uri = _img_data_uri(ROOT / "docs/architecture/previews/01_MEKOSUN_System_Architecture.png")
    arch2_uri = _img_data_uri(ROOT / "docs/architecture/previews/02_MEKOSUN_Shared_Memory_Lifecycle.png")
    s01_uri = _img_data_uri(ROOT / "docs/screenshots/01_replay_copilot_kb_sse.png")
    s03_uri = _img_data_uri(ROOT / "docs/screenshots/03_benchmarks_policy_rings.png")
    s04_uri = _img_data_uri(ROOT / "docs/screenshots/04_selflearning_governance.png")
    s05_uri = _img_data_uri(ROOT / "docs/screenshots/05_frontier_app_kya_lab.png")
    s06_uri = _img_data_uri(ROOT / "docs/screenshots/06_firewall_sandbox.png")
    c1_uri = _img_data_uri(charts["c1"])
    c2_uri = _img_data_uri(charts["c2"])
    c3_uri = _img_data_uri(charts["c3"])

    # 1
    slides_html.append(wrap_slide(
        1, "ContextCon: Remember Everything · Challenge 03",
        "MEKOSUN — Collective-Memory Multi-Agent Fraud Defense",
        "Uniting Meko Cloud (All 6 Primitives) + YugabyteDB YSQL/pgvector + Outbound MCP to Remember Every Attacker",
        f"""
        <div class="kpi-row">
          {kpi_html("Autonomous Catch", "100.0%", "38/38 vs 15.8% baseline (+84.2 pp)", HEX_EMERALD)}
          {kpi_html("Travel & KYA FP", "0.0%", "$10,290 GMV saved vs 62.5% FP", HEX_CYAN)}
          {kpi_html("Fraud Prevented", "$172.3K", "$0.00 missed vs $143.9k missed", HEX_BLUE)}
          {kpi_html("Tokens & Cloud", "-60.2%", "213,200 Meko tokens saved live", HEX_VIOLET)}
        </div>
        <div class="grid-2" style="margin-top:18px;">
          {card_html("Why MEKOSUN Wins Challenge 03 + Shared Memory ($1,000)", [
              "Two-Speed Hot (<1ms in-proc) / Warm Meko Cloud plane decouples scoring from HTTP MCP I/O.",
              "Honest Dual A/B Proof separates autonomous BLOCKs (15.8% -> 100%) from STEP_UP challenges.",
              "Stops 2026 Frontier Threats: Paraphrased TMA-NM Poisoning, Cross-Bank APP & AP2 KYA Hijacks.",
              "Human-in-the-Loop Trace & Resume writes sealed verdicts live into Meko Conversations + AMP.",
          ], HEX_BLUE)}
          {card_html("Verified Artifacts & Live Submission Links", [
              "Hosted Live Demo: https://axen46-mekosun.static.hf.space (Interactive 5-Tab Console)",
              "Public GitHub Repo: https://github.com/axen46/MEKOSUN",
              "Verified Benchmark: 2,600 events · 120 accounts · 40 adversarial campaigns",
              "Quality Gate: 21/21 pytest + 5/5 Vitest + Live Chrome WCAG 2.1 AA Verified",
          ], HEX_EMERALD)}
        </div>"""
    ))

    # 2
    slides_html.append(wrap_slide(
        2, "Problem Statement & 2026 Threat Landscape",
        "The Enterprise Fraud Blind Spot: Multi-Channel Agent Amnesia",
        "Why siloed login, device, support, payment, and AI commerce detectors miss $143,873 while hurting genuine travelers",
        f"""<div class="grid-3">
          {card_html("1. Slow-Burn & Repeat Blindness", [
              "Siloed detectors each stay below threshold as attackers probe login, device & wire slowly.",
              "Baseline catches only 6/38 (15.8%) autonomously pre-payout.",
              "When Week-2 attackers hit brand-new accounts (ATO-B-01), siloed agents reset to zero.",
          ], HEX_ROSE)}
          {card_html("2. False Positives & Prompt Bloat", [
              "Baseline false-blocked 5/8 (62.5%) legitimate travelers & valid KYA orders.",
              "Stuffing 20+ raw chronological events per account into LLM prompts burned 352,542 tokens.",
              "High-volume SQL history belongs in YugabyteDB, not inside prompts.",
          ], HEX_AMBER)}
          {card_html("3. 2026 Frontier Bypass Vectors", [
              "POISON-E-03: paraphrased concierge notes try to poison travel whitelists.",
              "APP-G-04: scam victims clear WebAuthn themselves while wiring mule IBANs across banks.",
              "KYA-H-01: merchant DOM prompt injection hijacks AI shopping agents past $650 mandates.",
          ], HEX_VIOLET)}
        </div>"""
    ))

    # 3
    slides_html.append(wrap_slide(
        3, "Architecture (Meko Cloud + YugabyteDB)",
        "Two-Speed Collective-Memory System Architecture",
        "HotContextCache (<1ms) + YugabyteDB YSQL/pgvector paired with asynchronous Meko Cloud cognition & Outbound MCP",
        f"""<div class="img-wrap"><img src="{arch1_uri}" /></div>"""
    ))

    # 4
    slides_html.append(wrap_slide(
        4, "Use of Meko + YugabyteDB (30% Rubric)",
        "All 6 Meko Primitives + YugabyteDB Inside the Context",
        "Engineered around ContextCon's 30% Use of Meko rubric — every primitive fires measurably across traces, SARs & self-learning",
        f"""<div class="grid-3-2">
          {card_html("1. Dual Governed Datapacks", ["fraud-live-signals & fraud-confirmed-patterns", "Distilled cues replace 2,600 raw rows", "TMA-NM signed memory_add & context_search"], HEX_BLUE)}
          {card_html("2. Knowledge Base RAG Citations", ["fraud_playbooks.md indexed in meko_cloud_kb", "207 full / 30 live verdicts cite exact rules", "Surfaced in Copilot & FinCEN 5W1H SARs"], HEX_EMERALD)}
          {card_html("3. Trace & Resume + SAR Artifacts", ["Per-account conversation_add_message threads", "POST /api/adjudicate appends analyst verdicts", "64-char SHA-256 SAR artifact_put/get"], HEX_VIOLET)}
          {card_html("4. Meko Native Compression", ["track_token_usage + context_search live", "213,200 max cloud tokens compressed", "Paired with -60.2% client prompt savings"], HEX_CYAN)}
          {card_html("5. Self-Learning + AMP Gate", ["boost_selflearning_quality() fixes shortfalls", "Live search quality lifted 5% -> 55% (1d)", "0-FP shadow regression + YugabyteDB AMP"], HEX_AMBER)}
          {card_html("6. YugabyteDB + pgvector + MCP", ["2,600 events, 384-d HNSW attack_embeddings", "48h temporal ring motifs & AP2 KYA mandates", "mcp_server.py exposes 5 outbound tools"], HEX_EMERALD)}
        </div>"""
    ))

    # 5
    slides_html.append(wrap_slide(
        5, "Shared Memory Lifecycle ($1,000 Track)",
        "Day-1 -> Day-8 Collective Memory & Trace-and-Resume Promotion",
        "Turning Step-6 detection + human Trace & Resume + 0-FP shadow gating into instant Step-1 Week-2 containment",
        f"""<div class="img-wrap"><img src="{arch2_uri}" /></div>"""
    ))

    # 6
    slides_html.append(wrap_slide(
        6, "Quantitative Impact (25% Rubric)",
        "Verified Dual A/B Benchmark Impact (2,600 Events)",
        "Autonomous catch jumps +84.2 pp while cutting Travel & KYA false declines from 62.5% to 0.0%",
        f"""<div class="grid-chart-side">
          <div class="img-wrap"><img src="{c1_uri}" /></div>
          {card_html("Key Audited Takeaways", [
              "Autonomous Catch: 38/38 (100.0%) vs 6/38 (15.8%) baseline (+84.2 pp).",
              "Challenge-Assisted View: 100.0% vs 89.5% baseline (+10.5 pp).",
              "Week-2 Repeat (ATO-B-01): Stopped on Step 1 (8.0 steps early) across new accounts.",
              "Zero Customer Friction: 0/8 FP traps blocked ($10,290 GMV saved).",
              "2,330 Noisy-Benign Events: 0.0% false BLOCKs · 95.6% STEP_UP pass.",
          ], HEX_EMERALD)}
        </div>"""
    ))

    # 7
    slides_html.append(wrap_slide(
        7, "Operational Economics & Speed",
        "Financial Loss Prevented, Token Savings & Sub-ms Hot Path",
        "$172,320.45 fraud stopped ($0 missed), -60.2% client tokens, 213.2k Meko Cloud compressed tokens",
        f"""<div class="grid-chart-side">
          <div class="img-wrap"><img src="{c2_uri}" /></div>
          {card_html("Why Costs Stay Flat at Scale", [
              "Prevented: $172,320.45 ($0 missed) vs $28,446.99 ($143.9k missed).",
              "Hot Path Latency: 0.006ms p50 / 0.346ms p95 via HotContextCache.",
              "Bounded Tier-3 LLM: Only 5.85% escalations call LLM reasoning.",
              "Prompt Cost: $0.0341 per 2,600-event sweep (-49.4% USD vs $0.0674).",
              "Live Server Compression: 213,200 max tokens saved in Meko Cloud.",
          ], HEX_BLUE)}
        </div>"""
    ))

    # 8
    slides_html.append(wrap_slide(
        8, "Live Product Experience",
        "MEKOSUN V3.5 Console: Live SSE Pipeline & Forensic Copilot",
        "React 19 + TypeScript enterprise workbench with live SSE agent waterfall, What-If counterfactuals & Meko KB citations",
        f"""<div class="grid-screen-side">
          <div class="img-wrap"><img src="{s01_uri}" /></div>
          {card_html("Operator Workbench Highlights", [
              "Live SSE Multi-Agent Pipeline: streams detectors, YSQL, Meko & KB stages live.",
              "Trajectory & Tooltip SVG: compare Meko vs Baseline risk + conformal p-value.",
              "What-If Counterfactuals: flip telemetry factors live in-browser.",
              "Trace & Resume + Cloud SAR: FinCEN 5W1H citations & 64-char SHA-256 export.",
          ], HEX_BLUE)}
        </div>"""
    ))

    # 9
    slides_html.append(wrap_slide(
        9, "Innovation (15% Rubric)",
        "2026 Frontier Defenses: TMA-NM Firewall, APP Consortium & AP2 KYA",
        "Live interactive sandboxes defeating paraphrased poisoning, Zero-PII Bank A->B mule relays & DOM-hijacked AI agents",
        f"""<div class="grid-2-img">
          <div class="img-wrap"><img src="{s05_uri}" /></div>
          <div class="img-wrap"><img src="{s06_uri}" /></div>
        </div>"""
    ))

    # 10
    slides_html.append(wrap_slide(
        10, "Governance & Network Intelligence",
        "Policy Operating Simulator, 48h Fraud Rings & Self-Learning",
        "Interactive Pareto threshold sliders paired with live Meko Self-Learning telemetry & YugabyteDB AMP status",
        f"""<div class="grid-2-img">
          <div class="img-wrap"><img src="{s03_uri}" /></div>
          <div class="img-wrap"><img src="{s04_uri}" /></div>
        </div>"""
    ))

    # 11
    slides_html.append(wrap_slide(
        11, "Technical Execution (20% Rubric)",
        "8-Archetype Coverage & Verified Live Meko Cloud Telemetry",
        "Up to +8.0 steps early lead time alongside verified live Meko Cloud datapack, artifact & Self-Learning execution",
        f"""<div class="grid-chart-side">
          <div class="img-wrap"><img src="{c3_uri}" /></div>
          {card_html("Live Cloud Verification Proof", [
              "Live Suite: 6/6 (100%) catch, 3.67 steps early, $25,934.57 saved vs 0/6 baseline.",
              "FP-TRAVEL-01: 0/1 blocked ($1,850 saved) vs 1/1 baseline false BLOCK.",
              "Server Compression: 213,200 max tokens saved across live queries.",
              "Self-Learning Boost: Quality lifted from 5% -> 55% (21/38 high 1d) / 31% (14d).",
              "Artifacts & Outbound MCP: 64-char SAR SHA-256 + 5 MCP tools tested.",
          ], HEX_VIOLET)}
        </div>"""
    ))

    # 12
    slides_html.append(wrap_slide(
        12, "Summary & Reproduction",
        "Reproducible Today · Hosted Live · Built for Shared Memory",
        "Run the full 2,600-event evaluation, pytest + Vitest suites, Docker container, or explore online now",
        f"""<div class="grid-2">
          {card_html("3-Command Quickstart", [
              "pip install -r requirements.txt pytest && python3 run_eval.py --compare && pytest -q",
              "cd frontend && npm install && npm test -- --run && npm run build && cd ..",
              "python3 ui_server.py --port 8088",
              "Live Cloud + Self-Learning: python3 scripts/verify_meko_live.py --boost-selflearning",
              "Outbound MCP Config: python3 mcp_server.py --print-config",
          ], HEX_CYAN)}
          {card_html("Official Submission Links & Package", [
              "Hosted Live Demo: https://axen46-mekosun.static.hf.space",
              "Public GitHub Repo: https://github.com/axen46/MEKOSUN",
              "Track Selected: ContextCon Challenge 03 — Agentic Fraud Detection",
              "Bundled Files: Narrated 1080p Demo (.mp4), Draw.io Diagrams (.zip), Source (.zip), Pitch Deck (.pptx & .pdf)",
          ], HEX_EMERALD)}
        </div>"""
    ))

    full_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>MEKOSUN ContextCon Challenge 03 Pitch Deck</title>
<style>
  @page {{ size: 13.333in 7.5in; margin: 0; }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: {HEX_BG}; color: {HEX_TEXT}; font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  .slide {{
    width: 13.333in;
    height: 7.5in;
    padding: 0.34in 0.55in 0.36in;
    background: {HEX_BG};
    display: flex;
    flex-direction: column;
    position: relative;
    page-break-after: always;
    break-after: page;
    overflow: hidden;
  }}
  .topbar-accent {{ position: absolute; top: 0; left: 0; right: 0; height: 5px; background: linear-gradient(90deg, {HEX_BLUE}, {HEX_EMERALD}, {HEX_VIOLET}); }}
  .header {{ margin-bottom: 14px; }}
  .pill {{
    display: inline-block; padding: 4px 12px; border-radius: 999px;
    background: {HEX_CARD}; border: 1.5px solid {HEX_BLUE}; color: {HEX_CYAN};
    font-size: 10px; font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase;
  }}
  h1 {{ margin: 8px 0 4px; font-size: 26px; font-weight: 800; letter-spacing: -0.02em; color: {HEX_TEXT}; }}
  .subtitle {{ margin: 0; font-size: 13.5px; color: {HEX_MUTED}; }}
  .body {{ flex: 1; display: flex; flex-direction: column; justify-content: center; min-height: 0; }}
  .kpi-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }}
  .kpi {{ background: {HEX_PANEL}; border: 1.5px solid {HEX_BORDER}; border-radius: 12px; padding: 16px 18px; }}
  .kl {{ font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: {HEX_MUTED}; }}
  .kv {{ font-size: 30px; font-weight: 800; margin: 6px 0; }}
  .ks {{ font-size: 11.5px; color: {HEX_TEXT}; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; flex: 1; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; flex: 1; }}
  .grid-3-2 {{ display: grid; grid-template-columns: repeat(3, 1fr); grid-template-rows: 1fr 1fr; gap: 16px; flex: 1; }}
  .grid-chart-side {{ display: grid; grid-template-columns: 1.55fr 1fr; gap: 18px; align-items: stretch; flex: 1; min-height: 0; }}
  .grid-screen-side {{ display: grid; grid-template-columns: 1.9fr 1fr; gap: 18px; align-items: stretch; flex: 1; min-height: 0; }}
  .grid-2-img {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: center; flex: 1; min-height: 0; }}
  .card {{
    background: {HEX_CARD}; border: 1.5px solid {HEX_BORDER}; border-radius: 12px; padding: 16px 20px;
    display: flex; flex-direction: column;
  }}
  .card h3 {{ margin: 0 0 10px; font-size: 15px; font-weight: 700; }}
  .card ul {{ margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 8px; font-size: 12.5px; line-height: 1.42; color: {HEX_TEXT}; }}
  .img-wrap {{
    background: {HEX_PANEL}; border: 1.2px solid {HEX_BORDER}; border-radius: 10px; padding: 8px;
    display: flex; align-items: center; justify-content: center; height: 100%; max-height: 5.25in; overflow: hidden;
  }}
  .img-wrap img {{ max-width: 100%; max-height: 100%; object-fit: contain; border-radius: 6px; }}
  .footer {{
    margin-top: 10px; display: flex; justify-content: space-between; align-items: center;
    font-size: 10px; color: {HEX_MUTED}; border-top: 1px solid {HEX_BORDER}; padding-top: 8px;
  }}
  .num {{ color: {HEX_CYAN}; font-weight: 700; }}
</style>
</head>
<body>
{''.join(slides_html)}
</body>
</html>
"""
    DECK_HTML.parent.mkdir(parents=True, exist_ok=True)
    DECK_HTML.write_text(full_html, encoding="utf-8")

    subprocess.run(
        [
            CHROME_BIN,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            f"--print-to-pdf={out_pdf}",
            DECK_HTML.as_uri(),
        ],
        check=True,
    )


def main() -> None:
    SUB_DIR.mkdir(parents=True, exist_ok=True)
    charts = generate_executive_charts()
    out_pptx = SUB_DIR / "MEKOSUN_ContextCon_Pitch_Deck.pptx"
    out_pdf = SUB_DIR / "MEKOSUN_ContextCon_Pitch_Deck.pdf"
    build_pptx(charts, out_pptx)
    build_pdf_via_chrome(charts, out_pdf)
    print(f"Created {out_pptx.relative_to(ROOT)} ({out_pptx.stat().st_size:,} bytes)")
    print(f"Created {out_pdf.relative_to(ROOT)} ({out_pdf.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
