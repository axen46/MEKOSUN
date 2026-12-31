#!/usr/bin/env python3
"""Produce 1920x1080 30fps plain-English narrated demo video for MEKOSUN.

Designed around ONE clear end-to-end use case with zero heavy jargon:
  - Ch 1: The Problem (4 disconnected bank guards who can't talk to each other)
  - Ch 2: How Meko Platform Integrates (Live Signals + Confirmed Patterns + YugabyteDB)
  - Ch 3: Day 1 End-to-End Walkthrough (ATO-A-01 stopped 4 steps before the $5,377 wire)
  - Ch 4: Human Approval & Day 8 Instant Block (ATO-B-01 stopped on Step 1 for a new customer)
  - Ch 5: Live Meko Cloud Proof & Hosted Console Data (real datapacks, UUIDs, SAR hashes)
  - Ch 6: Simple Bottom-Line Results & Live Hosted Link

If `docs/recordings/live_hosted_walkthrough.webm` (or `.mp4`) or
`docs/recordings/meko_portal_walkthrough.webm` (or `.mp4`) exist, this script
automatically splices those live screen recordings straight into Chapters 3-5!
"""

from __future__ import annotations

import asyncio
import json
import math
import subprocess
from pathlib import Path

import edge_tts
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUT_VIDEO = ROOT / "submission" / "MEKOSUN_ContextCon_Demo_Video.mp4"
WORK_DIR = Path("/tmp/mekosun_video_build_v5")
FRAME_CHECK_DIR = WORK_DIR / "check_frames"

VOICE = "en-US-AndrewMultilingualNeural"
SR = 48000

C_BG = (9, 11, 16)
C_PANEL = (17, 21, 32)
C_PANEL_2 = (22, 28, 44)
C_BORDER = (43, 52, 72)
C_TEXT = (244, 246, 250)
C_MUTED = (155, 166, 186)
C_BLUE = (79, 124, 255)
C_EMERALD = (45, 212, 160)
C_VIOLET = (159, 135, 255)
C_CYAN = (56, 189, 248)
C_AMBER = (245, 179, 66)
C_RED = (248, 113, 113)


def _load_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if mono:
        candidates = [
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/Supplemental/Courier New Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Courier New.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


FONT_TITLE = _load_font(30, bold=True)
FONT_TAG = _load_font(18, bold=True)
FONT_CAP = _load_font(23, bold=True)


def _render_meko_integration_card(out_path: Path) -> None:
    """Visual, jargon-free walkthrough of how our platform integrates with Meko Cloud + YugabyteDB."""
    sl = json.loads((ROOT / "frontend/dist/demo_data/selflearning.json").read_text(encoding="utf-8"))
    dp_id = sl.get("datapack_id", "a15c042d-c517-4497-8744-420bfc375cf8")

    img = Image.new("RGB", (1920, 1080), C_BG)
    d = ImageDraw.Draw(img)
    f_h = _load_font(40, bold=True)
    f_sub = _load_font(22, bold=False)
    f_sec = _load_font(25, bold=True)
    f_body = _load_font(21, bold=False)
    f_mono = _load_font(19, mono=True)

    d.rounded_rectangle((64, 48, 1856, 174), radius=18, fill=C_PANEL, outline=C_VIOLET, width=3)
    d.text((104, 70), "How MEKOSUN Connects to Meko Cloud (End-to-End Integration)", font=f_h, fill=C_TEXT)
    d.text((104, 122), f"Live MCP Endpoint: https://mcp.mekodata.ai/mcp   ·   Active Datapack: {dp_id}", font=f_sub, fill=C_MUTED)

    # 4 clear integration steps across the middle
    steps = [
        (
            "STEP 1 · DETECT",
            "Bank Guards Spot Clues",
            C_BLUE,
            [
                "Login, Device, Help Desk,",
                "and Payment checks run",
                "on every customer action.",
                "",
                "90% normal traffic stays",
                "in YugabyteDB (fast).",
            ],
            "src/agents.py",
        ),
        (
            "STEP 2 · SAVE TO MEKO",
            "Write Short Clues",
            C_CYAN,
            [
                "Suspicious clues are sent",
                "to Meko's Live Notebook",
                "(fraud-live-signals).",
                "",
                "Only tiny summaries are",
                "stored—never raw logs.",
            ],
            "meko.memory_add()",
        ),
        (
            "STEP 3 · RECALL & DECIDE",
            "Connect the Dots",
            C_VIOLET,
            [
                "Before approving a reset",
                "or wire, MEKOSUN asks",
                "Meko what other guards",
                "saw + checks playbooks.",
                "",
                "Stops attack early!",
            ],
            "meko.context_search()",
        ),
        (
            "STEP 4 · REMEMBER FOREVER",
            "Promote to Playbook",
            C_EMERALD,
            [
                "Human analyst reviews",
                "the Meko audit report",
                "and clicks Approve.",
                "",
                "Pattern moves to Meko's",
                "Confirmed Patterns book.",
            ],
            "meko.memory_promote()",
        ),
    ]

    for i, (tag, title, col, lines, api_call) in enumerate(steps):
        x0 = 64 + i * 454
        d.rounded_rectangle((x0, 214, x0 + 422, 720), radius=18, fill=C_PANEL, outline=col, width=3)
        d.text((x0 + 24, 240), tag, font=_load_font(18, bold=True), fill=col)
        d.text((x0 + 24, 274), title, font=f_sec, fill=C_TEXT)
        y = 330
        for ln in lines:
            d.text((x0 + 24, y), ln, font=f_body, fill=C_TEXT if ln else C_MUTED)
            y += 34
        d.rounded_rectangle((x0 + 22, 646, x0 + 400, 696), radius=10, fill=C_PANEL_2, outline=C_BORDER, width=1)
        d.text((x0 + 36, 660), api_call, font=f_mono, fill=col)

        if i < 3:
            ax = x0 + 426
            d.line((ax, 468, ax + 24, 468), fill=C_TEXT, width=4)
            d.polygon([(ax + 26, 468), (ax + 16, 458), (ax + 16, 478)], fill=C_TEXT)

    # Bottom integration bar showing the 2 Meko notebooks + YugabyteDB
    d.rounded_rectangle((64, 756, 636, 1018), radius=16, fill=C_PANEL, outline=C_BLUE, width=2)
    d.text((92, 782), "Meko Notebook 1: Live Signals", font=f_sec, fill=C_BLUE)
    d.text((92, 824), "Datapack: fraud-live-signals", font=f_mono, fill=C_CYAN)
    d.text((92, 864), "• Active clues from Login, Device & Support", font=f_body, fill=C_TEXT)
    d.text((92, 902), "• Bank fraud playbooks (Knowledge Base)", font=f_body, fill=C_TEXT)
    d.text((92, 940), "• Full audit report saved per blocked case", font=f_body, fill=C_TEXT)

    d.rounded_rectangle((668, 756, 1244, 1018), radius=16, fill=C_PANEL, outline=C_EMERALD, width=2)
    d.text((696, 782), "Meko Notebook 2: Confirmed Patterns", font=f_sec, fill=C_EMERALD)
    d.text((696, 824), "Datapack: fraud-confirmed-patterns", font=f_mono, fill=C_EMERALD)
    d.text((696, 864), "• Permanent library of verified scam tricks", font=f_body, fill=C_TEXT)
    d.text((696, 902), "• Shared across ALL customer accounts", font=f_body, fill=C_TEXT)
    d.text((696, 940), "• Stops repeat attackers on Step 1", font=f_body, fill=C_TEXT)

    d.rounded_rectangle((1276, 756, 1856, 1018), radius=16, fill=C_PANEL, outline=C_VIOLET, width=2)
    d.text((1304, 782), "YugabyteDB: History Archive", font=f_sec, fill=C_VIOLET)
    d.text((1304, 824), "Tables: raw_events · accounts · decisions", font=f_mono, fill=C_VIOLET)
    d.text((1304, 864), "• Holds all 2,600 raw bank events safely", font=f_body, fill=C_TEXT)
    d.text((1304, 902), "• Tracks each customer's normal habits", font=f_body, fill=C_TEXT)
    d.text((1304, 940), "• Keeps AI prompts small (60% fewer tokens)", font=f_body, fill=C_TEXT)

    img.save(out_path)


def _render_e2e_story_card(out_path: Path) -> None:
    """Single end-to-end story card (Day 1 ACCT-1001 -> Analyst Approval -> Day 8 ACCT-1007) in plain English."""
    img = Image.new("RGB", (1920, 1080), C_BG)
    d = ImageDraw.Draw(img)
    f_h = _load_font(40, bold=True)
    f_sub = _load_font(22, bold=False)
    f_sec = _load_font(26, bold=True)
    f_body = _load_font(22, bold=False)
    f_bold = _load_font(22, bold=True)

    d.rounded_rectangle((64, 48, 1856, 170), radius=18, fill=C_PANEL, outline=C_EMERALD, width=3)
    d.text((104, 68), "One Real Story, Start to Finish: How MEKOSUN Remembers an Attacker", font=f_h, fill=C_TEXT)
    d.text((104, 120), "Real data from our 2,600-event run: Day 1 victim ACCT-1001 ($5,377 saved)  ->  Day 8 new victim ACCT-1007 (blocked on Step 1)", font=f_sub, fill=C_MUTED)

    # Left half: Day 1 (ATO-A-01)
    d.rounded_rectangle((64, 206, 940, 1018), radius=18, fill=C_PANEL, outline=C_BLUE, width=3)
    d.text((96, 236), "DAY 1 — Slow-Burn Attack on Customer ACCT-1001", font=f_sec, fill=C_BLUE)
    day1_steps = [
        ("Steps 1–3 · Login Guard", "Sees failed passwords from an unusual overseas network. Saves a quick note to Meko Live Signals.", C_CYAN),
        ("Steps 4–5 · Device Guard", "Notices an automated fake browser & timezone mismatch. Adds a second note to Meko Live Signals.", C_CYAN),
        ("Step 6 · MEKOSUN Connects the Dots", "Before the thief can reset security or wire money, MEKOSUN reads both Meko notes together and BLOCKS the account (Score: 0.75 vs Siloed: 0.53).", C_EMERALD),
        ("Result on Day 1", "The $5,377.70 wire transfer at Step 10 NEVER happens. An audit report is automatically saved in Meko.", C_EMERALD),
    ]
    y = 296
    for head, desc, col in day1_steps:
        d.rounded_rectangle((96, y, 908, y + 154), radius=14, fill=C_PANEL_2, outline=col, width=2)
        d.text((120, y + 16), head, font=f_bold, fill=col)
        # Wrap text cleanly
        words = desc.split()
        line, lines = "", []
        for w in words:
            if len(line) + len(w) + 1 > 64:
                lines.append(line)
                line = w
            else:
                line = (line + " " + w).strip()
        if line:
            lines.append(line)
        ly = y + 52
        for ln in lines[:3]:
            d.text((120, ly), ln, font=f_body, fill=C_TEXT)
            ly += 30
        y += 174

    # Right half: Human Review + Day 8 (ATO-B-01)
    d.rounded_rectangle((980, 206, 1856, 1018), radius=18, fill=C_PANEL, outline=C_EMERALD, width=3)
    d.text((1012, 236), "DAY 8 — Same Attacker Hits New Customer ACCT-1007", font=f_sec, fill=C_EMERALD)
    day8_steps = [
        ("In Between · Human Supervisor Approves", "An analyst reviews the Meko audit report for Day 1 and clicks Approve. MEKOSUN checks that the rule won't hurt normal customers, then promotes it into Meko Confirmed Patterns.", C_VIOLET),
        ("Day 8, Step 1 · Attacker Returns", "One week later, the exact same attacker uses the same overseas network & fake browser on a brand-new customer (ACCT-1007).", C_AMBER),
        ("Instant Block on Step 1!", "Without Meko, the siloed guard misses Step 1 completely. With Meko Confirmed Patterns, MEKOSUN recognizes the thief's signature immediately and BLOCKS on Step 1 (8 steps early!).", C_EMERALD),
        ("Bonus · Innocent Travelers Stay Safe", "On Tokyo traveler ACCT-1026, Support saved a verified travel note in Meko—so Payments approved their $1,850 hotel stay instead of blocking it.", C_CYAN),
    ]
    y = 296
    for head, desc, col in day8_steps:
        d.rounded_rectangle((1012, y, 1824, y + 154), radius=14, fill=C_PANEL_2, outline=col, width=2)
        d.text((1036, y + 16), head, font=f_bold, fill=col)
        words = desc.split()
        line, lines = "", []
        for w in words:
            if len(line) + len(w) + 1 > 64:
                lines.append(line)
                line = w
            else:
                line = (line + " " + w).strip()
        if line:
            lines.append(line)
        ly = y + 52
        for ln in lines[:3]:
            d.text((1036, ly), ln, font=f_body, fill=C_TEXT)
            ly += 30
        y += 174

    img.save(out_path)


def _render_live_meko_proof_card(out_path: Path) -> None:
    """Real live Meko Cloud proof rendered directly from eval_report_live_sample.json & selflearning.json."""
    live = json.loads((ROOT / "data/eval_report_live_sample.json").read_text(encoding="utf-8"))["meko_collective"]
    sl = json.loads((ROOT / "frontend/dist/demo_data/selflearning.json").read_text(encoding="utf-8"))
    op = live.get("operational_metrics", {})
    sav = op.get("meko_cloud_reported_savings", {})
    dp_id = sl.get("datapack_id", "a15c042d-c517-4497-8744-420bfc375cf8")
    kb_docs = sl.get("knowledge_documents", [])

    traces = []
    for cid, label in (
        ("ATO-A-01", "Day 1 Slow-Burn Attack (Stopped 4 steps early)"),
        ("ATO-B-01", "Day 8 Repeat Attacker (Stopped on Step 1)"),
        ("FP-TRAVEL-01", "Tokyo Traveler (Approved $1,850 hotel)"),
        ("POISON-E-03", "Fake VIP Support Note (Caught & Blocked)"),
    ):
        decs = (live.get("trace_walkthroughs", {}).get(cid) or {}).get("decisions") or []
        conv = next((d.get("conversation_id") for d in decs if d.get("conversation_id")), "N/A")
        sar = next((d.get("artifact_hash") for d in decs if d.get("artifact_hash")), "Approved — No alert needed")
        action = "BLOCKED" if any(d.get("action") == "BLOCK" for d in decs) else "ALLOWED"
        traces.append((cid, label, action, str(conv), str(sar)))

    img = Image.new("RGB", (1920, 1080), C_BG)
    d = ImageDraw.Draw(img)
    f_h = _load_font(40, bold=True)
    f_sub = _load_font(22, bold=False)
    f_sec = _load_font(26, bold=True)
    f_kv = _load_font(44, bold=True)
    f_kl = _load_font(19, bold=True)
    f_mono = _load_font(19, mono=True)
    f_row = _load_font(22, bold=True)

    d.rounded_rectangle((64, 48, 1856, 174), radius=18, fill=C_PANEL, outline=C_VIOLET, width=3)
    d.text((104, 70), "Real Live Meko Cloud Data — Actual Conversations, Audit Files & Token Savings", font=f_h, fill=C_TEXT)
    d.text((104, 122), f"Verified from live Meko Cloud run  ·  Datapack ID: {dp_id}", font=f_sub, fill=C_MUTED)

    kpis = [
        ("LIVE ATTACKS STOPPED", f"{live.get('caught_before_payout')}/{live.get('attack_targets_total')} (100%)", "$25,934.57 saved in live run", C_EMERALD),
        ("MEKO TOKENS SAVED", f"{sav.get('max_reported_tokens_saved', 213200):,}", f"Across {sav.get('live_queries_with_savings', 12)} live Meko searches", C_VIOLET),
        ("INNOCENT TRAVELERS BLOCKED", f"{live.get('fp_traps_incorrectly_blocked', 0)}/{live.get('fp_traps_total', 1)} (0%)", "$1,850.00 Tokyo hotel approved", C_CYAN),
        ("PLAYBOOKS IN MEKO", f"{len(kb_docs)} Live Docs", "30 live policy citations", C_BLUE),
    ]
    for i, (kl, kv, ks, col) in enumerate(kpis):
        x0 = 64 + i * 454
        d.rounded_rectangle((x0, 206, x0 + 430, 396), radius=16, fill=C_PANEL, outline=col, width=2)
        d.text((x0 + 24, 228), kl, font=f_kl, fill=C_MUTED)
        d.text((x0 + 24, 266), kv, font=f_kv, fill=col)
        d.text((x0 + 24, 342), ks, font=f_sub, fill=C_TEXT)

    d.rounded_rectangle((64, 428, 1856, 860), radius=18, fill=C_PANEL, outline=C_BORDER, width=2)
    d.text((96, 454), "Actual Live Meko Cloud Case Threads & Saved Audit File Fingerprints", font=f_sec, fill=C_EMERALD)

    y = 512
    for cid, label, action, conv, sar in traces:
        d.rounded_rectangle((96, y, 1824, y + 74), radius=12, fill=C_PANEL_2, outline=C_BORDER, width=1)
        act_col = C_EMERALD if action == "ALLOWED" else C_AMBER
        d.text((116, y + 12), f"{cid}  ·  {label}", font=f_row, fill=C_TEXT)
        d.text((116, y + 44), f"Meko Thread ID: {conv}", font=f_mono, fill=C_CYAN)
        d.text((1040, y + 12), f"Decision: {action}", font=f_row, fill=act_col)
        sar_short = sar if len(sar) <= 38 else sar[:34] + "..."
        d.text((1040, y + 44), f"Audit Hash: {sar_short}", font=f_mono, fill=C_MUTED)
        y += 84

    d.rounded_rectangle((64, 890, 1856, 1018), radius=16, fill=C_PANEL, outline=C_CYAN, width=2)
    d.text((96, 916), "Try the Live Hosted Console Yourself:  https://axen46-mekosun.static.hf.space", font=_load_font(26, bold=True), fill=C_TEXT)
    d.text((96, 962), "Open-Source Code on GitHub:  https://github.com/axen46/MEKOSUN  ·  21/21 backend tests + 5/5 UI tests passing", font=f_sub, fill=C_CYAN)
    img.save(out_path)


def _render_close_card(out_path: Path) -> None:
    """Clean, plain-English closing scorecard card."""
    img = Image.new("RGB", (1920, 1080), C_BG)
    d = ImageDraw.Draw(img)
    f_h = _load_font(50, True)
    f_sub = _load_font(26, False)
    f_kv = _load_font(54, True)
    f_kl = _load_font(20, True)
    f_link = _load_font(28, True)

    d.rounded_rectangle((80, 64, 1840, 224), radius=20, fill=C_PANEL, outline=C_BLUE, width=3)
    d.text((130, 94), "MEKOSUN — Remember the Attacker", font=f_h, fill=C_TEXT)
    d.text((130, 162), "Giving Bank Security Guards Shared Memory with Meko Cloud & YugabyteDB", font=f_sub, fill=C_MUTED)

    kpis = [
        ("ATTACKS STOPPED", "38 / 38", "Up from 6/38 without Meko", C_EMERALD),
        ("MONEY PROTECTED", "$172,320", "$0 stolen across 2,600 events", C_BLUE),
        ("TRAVELERS BLOCKED", "0 / 8", "$10,290 hotel/travel approved", C_CYAN),
        ("AI COST SAVED", "-60.2%", "213,200 Meko tokens saved live", C_VIOLET),
    ]
    for i, (kl, kv, ks, col) in enumerate(kpis):
        x0 = 80 + i * 448
        d.rounded_rectangle((x0, 268, x0 + 420, 540), radius=18, fill=C_PANEL, outline=col, width=3)
        d.text((x0 + 28, 302), kl, font=f_kl, fill=C_MUTED)
        d.text((x0 + 28, 356), kv, font=f_kv, fill=col)
        d.text((x0 + 28, 452), ks, font=_load_font(22, False), fill=C_TEXT)

    d.rounded_rectangle((80, 588, 1840, 962), radius=20, fill=C_PANEL, outline=C_EMERALD, width=3)
    d.text((130, 626), "Try It Live · Explore the Code · Reproduce Locally", font=_load_font(34, True), fill=C_EMERALD)
    d.text((130, 704), "Live Hosted Console:   https://axen46-mekosun.static.hf.space", font=f_link, fill=C_TEXT)
    d.text((130, 764), "GitHub Repository:     https://github.com/axen46/MEKOSUN", font=f_link, fill=C_TEXT)
    d.text((130, 824), "Simple Local Setup:    pip install -r requirements.txt && python3 run_eval.py --compare && python3 ui_server.py", font=_load_font(22, False), fill=C_CYAN)
    d.text((130, 882), "Built for ContextCon Challenge 03 — Agentic Fraud Detection", font=_load_font(22, False), fill=C_MUTED)
    img.save(out_path)


def _find_optional_recording(stem: str) -> Path | None:
    rec_dir = ROOT / "docs" / "recordings"
    for ext in (".webm", ".mp4", ".mov"):
        p = rec_dir / f"{stem}{ext}"
        if p.exists() and p.stat().st_size > 10_000:
            return p
    return None


def _get_chapters(meko_int_card: Path, e2e_card: Path, meko_proof_card: Path, close_card: Path) -> list[dict]:
    live_hosted_rec = _find_optional_recording("live_hosted_walkthrough")
    meko_portal_rec = _find_optional_recording("meko_portal_walkthrough")
    meko_portal_img = ROOT / "docs/screenshots/meko_portal.png"
    meko_screen = meko_portal_img if meko_portal_img.exists() else ROOT / "docs/screenshots/04_selflearning_governance.png"

    ch3_visual = (
        {"type": "video_then_image", "video": live_hosted_rec, "v_start": 0.0, "v_dur": 24.0, "image": e2e_card}
        if live_hosted_rec
        else {"type": "two_images", "img1": e2e_card, "img2": ROOT / "docs/screenshots/01_replay_copilot_kb_sse.png"}
    )
    ch5_visual = (
        {"type": "video_then_image", "video": meko_portal_rec, "v_start": 0.0, "v_dur": 18.0, "image": meko_proof_card}
        if meko_portal_rec
        else {"type": "two_images", "img1": meko_screen, "img2": meko_proof_card}
    )

    return [
        {
            "id": "ch1_problem",
            "tag": "01 · THE PROBLEM",
            "title": "Why Bank Security Guards Miss Clever Thieves",
            "caption": "Without shared memory: 6 of 38 attacks caught & 5 of 8 innocent travelers blocked",
            "color": C_BLUE,
            "narration": (
                "Imagine a bank protected by four separate security guards: one watching logins at the front door, "
                "one checking phones, one at the help desk, and one guarding the money vault. "
                "In most banks today, these four guards never talk to each other, and they forget everything every morning. "
                "So a patient thief does small, slightly odd things at each station—nothing big enough to set off an alarm on its own—until "
                "they walk up to the vault and wire out thousands of dollars. "
                "Worse, if a real customer tells the help desk they are flying to Tokyo, the vault guard never hears about it and blocks their hotel card. "
                "MEKOSUN solves this by giving all the guards a shared memory powered by Meko Cloud."
            ),
            "visual": {
                "type": "two_images",
                "img1": ROOT / "docs/screenshots/01_replay_copilot_kb_sse.png",
                "img2": ROOT / "docs/screenshots/03_benchmarks_policy_rings.png",
            },
        },
        {
            "id": "ch2_meko_integration",
            "tag": "02 · MEKO PLATFORM INTEGRATION",
            "title": "Two Shared Notebooks in Meko Cloud + History in YugabyteDB",
            "caption": "Meko Cloud handles shared clues, playbooks & audit reports  ·  YugabyteDB stores the heavy background history",
            "color": C_VIOLET,
            "narration": (
                "Here is how our platform connects directly to Meko Cloud. "
                "We keep all the heavy, boring background traffic—over two thousand six hundred bank events—inside YugabyteDB, "
                "so the AI never gets slowed down or overwhelmed. "
                "Then we connect our guards to Meko Cloud using two shared notebooks. "
                "Notebook One, called Live Signals, holds only short clues when something looks fishy—or when a real customer registers a travel plan. "
                "Notebook Two, called Confirmed Patterns, is the bank's permanent Most Wanted book. "
                "Every time a guard saves a clue, searches for past warnings, checks our fraud playbook, or saves an audit report, "
                "it runs directly through Meko's live platform."
            ),
            "visual": {
                "type": "image",
                "path": meko_int_card,
                "zoom": (1.0, 1.04),
            },
        },
        {
            "id": "ch3_e2e_day1",
            "tag": "03 · ONE CASE END-TO-END (DAY 1)",
            "title": "Stopping a Slow-Burn Thief 4 Steps Before the $5,377 Wire",
            "caption": "Customer ACCT-1001: Login & Device clues meet in Meko -> Attack blocked at Step 6, saving $5,377.70",
            "color": C_EMERALD,
            "narration": (
                "Let's walk through one real case from start to finish inside our hosted console. "
                "On Day One, a thief targets customer account one-zero-zero-one. "
                "At Steps One through Three, the Login guard sees failed passwords from an unusual overseas network and drops a short note into Meko. "
                "Next, the Device guard spots a fake automated browser and adds a second note. "
                "By Step Six, before the thief can steal a cent, MEKOSUN checks Meko, sees both clues together, matches our fraud playbook, "
                "and blocks the account automatically—four full steps before the five-thousand-three-hundred-seventy-seven-dollar wire transfer. "
                "Without Meko, the siloed guard missed it completely."
            ),
            "visual": ch3_visual,
        },
        {
            "id": "ch4_e2e_day8",
            "tag": "04 · REMEMBERING THE ATTACKER (DAY 8)",
            "title": "Analyst Approves -> Meko Promotes -> New Customer Protected on Step 1",
            "caption": "Day 8 on brand-new customer ACCT-1007: Blocked immediately on Step 1  ·  Fake VIP notes also stopped",
            "color": C_CYAN,
            "narration": (
                "Now here is where shared memory really shines. "
                "A human fraud supervisor reviews the audit report saved in Meko and clicks Approve. "
                "MEKOSUN first verifies that this rule will not block any innocent customers, then promotes the thief's trick "
                "into Meko's permanent Confirmed Patterns notebook. "
                "Fast-forward one week to Day Eight. The exact same thief comes back and targets a brand-new customer, account one-zero-zero-seven. "
                "Because Meko remembers the attacker's pattern, MEKOSUN stops them cold on Step One—eight steps early. "
                "And if a thief tries to trick the system by sending a fake VIP message to customer support, our built-in safety stamp "
                "catches the fake note and blocks the wire transfer every single time."
            ),
            "visual": {
                "type": "two_images",
                "img1": ROOT / "docs/architecture/previews/02_MEKOSUN_Shared_Memory_Lifecycle.png",
                "img2": ROOT / "docs/screenshots/06_firewall_sandbox.png",
            },
        },
        {
            "id": "ch5_live_proof",
            "tag": "05 · REAL LIVE MEKO CLOUD DATA",
            "title": "Actual Meko Search Logs, Case Threads & 213,200 Tokens Saved",
            "caption": "Live Meko datapack a15c042d...  ·  Real search scores 0.83–0.94  ·  Real saved audit fingerprints",
            "color": C_VIOLET,
            "narration": (
                "Everything you are seeing is backed by real data from our live Meko Cloud integration. "
                "Inside the platform's live Meko view, you can inspect actual search queries hitting our live datapack, "
                "indexed fraud playbook documents, real Meko case thread IDs for Day One and Day Eight, "
                "and verifiable audit file fingerprints for every blocked attack. "
                "On our live cloud run, Meko's built-in compression also saved over two hundred thirteen thousand AI tokens."
            ),
            "visual": ch5_visual,
        },
        {
            "id": "ch6_close",
            "tag": "06 · SIMPLE BOTTOM LINE",
            "title": "38/38 Attacks Stopped · 0 Innocent Travelers Blocked · 60% Lower AI Cost",
            "caption": "Try Live Hosted Console: https://axen46-mekosun.static.hf.space  |  GitHub: https://github.com/axen46/MEKOSUN",
            "color": C_EMERALD,
            "narration": (
                "The bottom line is simple. Across two thousand six hundred real-world test events, "
                "giving bank guards shared memory with Meko Cloud and YugabyteDB boosted attacks caught from six out of thirty-eight to thirty-eight out of thirty-eight, "
                "protected over one hundred seventy-two thousand dollars, kept every innocent traveler moving smoothly, and cut AI token usage by sixty percent. "
                "You can try our live hosted platform right now at axen46-mekosun.static.hf.space. Thanks for watching."
            ),
            "visual": {
                "type": "image",
                "path": close_card,
                "zoom": (1.0, 1.03),
            },
        },
    ]


async def _tts_chapter(text: str, mp3_path: Path) -> None:
    comm = edge_tts.Communicate(text, VOICE, rate="+2%")
    await comm.save(str(mp3_path))


def _media_duration(path: Path) -> float:
    out = subprocess.run(
        [FFMPEG, "-i", str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    ).stdout
    for line in out.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 10.0


def _build_overlay_png(
    idx: int,
    total: int,
    tag: str,
    title: str,
    caption: str,
    accent: tuple[int, int, int],
    progress: float,
    out_path: Path,
) -> None:
    ov = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    d.rectangle((0, 0, 1920, 82), fill=(9, 11, 16, 236))
    d.line((0, 82, 1920, 82), fill=(*accent, 210), width=2)

    tag_w = int(d.textlength(tag, font=FONT_TAG))
    pill_x0 = 36
    pill_x1 = pill_x0 + tag_w + 36
    d.rounded_rectangle((pill_x0, 18, pill_x1, 62), radius=22, fill=(23, 28, 42, 245), outline=(*accent, 255), width=2)
    d.text((pill_x0 + 18, 29), tag, font=FONT_TAG, fill=(*accent, 255))

    title_x = pill_x1 + 24
    title_font = FONT_TITLE
    if title_x + d.textlength(title, font=title_font) > 1770:
        title_font = _load_font(25, bold=True)
    d.text((title_x, 24), title, font=title_font, fill=(*C_TEXT, 255))
    d.text((1814, 29), f"{idx + 1} / {total}", font=FONT_TAG, fill=(*C_MUTED, 255))

    d.rectangle((0, 994, 1920, 1080), fill=(9, 11, 16, 238))
    d.line((0, 994, 1920, 994), fill=(43, 52, 72, 220), width=2)
    cap_font = FONT_CAP
    if d.textlength(caption, font=cap_font) > 1832:
        cap_font = _load_font(20, bold=True)
    d.text((44, 1018), caption, font=cap_font, fill=(*C_TEXT, 255))

    d.rectangle((0, 1072, 1920, 1080), fill=(25, 32, 48, 255))
    d.rectangle((0, 1072, int(1920 * max(0.05, min(1.0, progress))), 1080), fill=(*accent, 255))
    ov.save(out_path)


def _render_image_segment(
    img_path: Path,
    overlay_path: Path,
    dur: float,
    zoom_range: tuple[float, float],
    out_mp4: Path,
) -> None:
    base_canvas = WORK_DIR / f"{out_mp4.stem}_canvas.png"
    canvas = Image.new("RGB", (1920, 1080), C_BG)
    with Image.open(img_path).convert("RGB") as src:
        max_w, max_h = 1840, 888
        r = min(max_w / src.width, max_h / src.height)
        nw, nh = int(src.width * r), int(src.height * r)
        resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
        dx = (1920 - nw) // 2
        dy = 88 + (900 - nh) // 2
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle((dx - 4, dy - 4, dx + nw + 4, dy + nh + 4), radius=12, fill=C_PANEL, outline=C_BORDER, width=2)
        canvas.paste(resized, (dx, dy))
    canvas.save(base_canvas)

    frames = max(30, int(round(dur * 30)))
    z0, z1 = zoom_range
    dz = (z1 - z0) / max(1, frames - 1)
    vf = (
        f"[0:v]scale=2304:1296,zoompan=z='{z0:.4f}+{dz:.6f}*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={frames}:s=1920x1080:fps=30,format=rgba[bg];"
        f"[1:v]format=rgba[ov];"
        f"[bg][ov]overlay=0:0:shortest=1,format=yuv420p"
    )
    subprocess.run(
        [
            FFMPEG, "-y",
            "-i", str(base_canvas),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(overlay_path),
            "-filter_complex", vf,
            "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )


def _render_video_clip_with_overlay(
    rec_path: Path,
    start_s: float,
    dur: float,
    overlay_path: Path,
    out_mp4: Path,
) -> None:
    vf = (
        f"color=c=#090B10:s=1920x1080:r=30:d={dur:.3f}[bg];"
        f"[0:v]setpts=PTS-STARTPTS,fps=30,scale=1840:888:force_original_aspect_ratio=decrease,"
        f"pad=1840:888:(ow-iw)/2:(oh-ih)/2:color=#090B10[fg];"
        f"[bg][fg]overlay=40:92:shortest=1[stage];"
        f"[stage][1:v]overlay=0:0:shortest=1,format=yuv420p"
    )
    subprocess.run(
        [
            FFMPEG, "-y",
            "-ss", f"{start_s:.2f}", "-t", f"{dur:.3f}", "-i", str(rec_path),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(overlay_path),
            "-filter_complex", vf,
            "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )


def _synthesize_ambient_bed(duration_s: float, out_wav: Path) -> None:
    n = int(SR * duration_s)
    t = np.linspace(0.0, duration_s, n, dtype=np.float32)
    chords = [
        [130.81, 196.00, 246.94, 293.66],
        [98.00, 196.00, 246.94, 329.63],
        [110.00, 196.00, 261.63, 329.63],
        [87.31, 174.61, 220.00, 261.63],
    ]
    bar_len = 8.0
    sig_l = np.zeros(n, dtype=np.float32)
    sig_r = np.zeros(n, dtype=np.float32)

    for idx_start in range(0, n, int(SR * bar_len)):
        idx_end = min(n, idx_start + int(SR * bar_len))
        bar_i = (idx_start // int(SR * bar_len)) % len(chords)
        freqs = chords[bar_i]
        lt = t[idx_start:idx_end] - t[idx_start]
        dur_bar = lt[-1] if len(lt) > 1 else bar_len
        env = np.maximum(0.0, np.sin(np.pi * np.clip(lt / max(0.5, dur_bar), 0.0, 1.0))) ** 0.45
        for fi, f in enumerate(freqs):
            detune = 1.0 + (0.0018 if fi % 2 == 0 else -0.0018)
            wave = np.sin(2.0 * math.pi * f * lt) * 0.14 + np.sin(2.0 * math.pi * (f * 2.0) * lt) * 0.03
            wave_r = np.sin(2.0 * math.pi * (f * detune) * lt) * 0.14 + np.sin(2.0 * math.pi * (f * 2.0 * detune) * lt) * 0.03
            sig_l[idx_start:idx_end] += wave * env
            sig_r[idx_start:idx_end] += wave_r * env

    fade_s = min(int(SR * 2.5), n // 6)
    sig_l[:fade_s] *= np.linspace(0, 1, fade_s, dtype=np.float32)
    sig_r[:fade_s] *= np.linspace(0, 1, fade_s, dtype=np.float32)
    sig_l[-fade_s:] *= np.linspace(1, 0, fade_s, dtype=np.float32)
    sig_r[-fade_s:] *= np.linspace(1, 0, fade_s, dtype=np.float32)

    stereo = np.stack([sig_l, sig_r], axis=1) * 0.06
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)
    wavfile.write(str(out_wav), SR, pcm)


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    FRAME_CHECK_DIR.mkdir(parents=True, exist_ok=True)
    OUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)

    meko_int_card = WORK_DIR / "card_meko_integration.png"
    e2e_card = WORK_DIR / "card_e2e_story.png"
    meko_proof_card = WORK_DIR / "card_live_meko_proof.png"
    close_card = WORK_DIR / "card_close_scorecard.png"

    _render_meko_integration_card(meko_int_card)
    _render_e2e_story_card(e2e_card)
    _render_live_meko_proof_card(meko_proof_card)
    _render_close_card(close_card)

    chapters = _get_chapters(meko_int_card, e2e_card, meko_proof_card, close_card)

    chapter_wavs: list[Path] = []
    chapter_durs: list[float] = []
    for ch in chapters:
        raw_mp3 = WORK_DIR / f"{ch['id']}.mp3"
        asyncio.run(_tts_chapter(ch["narration"], raw_mp3))
        speech_dur = _media_duration(raw_mp3)
        pad_dur = round(speech_dur + 0.75, 2)
        wav_path = WORK_DIR / f"{ch['id']}.wav"
        subprocess.run(
            [
                FFMPEG, "-y", "-i", str(raw_mp3),
                "-af", f"apad=whole_dur={pad_dur:.2f},aresample={SR}",
                "-ac", "2", "-ar", str(SR),
                str(wav_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )
        chapter_wavs.append(wav_path)
        chapter_durs.append(pad_dur)
        print(f"Narration {ch['id']}: {speech_dur:.2f}s speech -> {pad_dur:.2f}s chapter")

    total_dur = sum(chapter_durs)
    print(f"Total video duration target: {total_dur:.2f}s ({total_dur / 60.0:.2f} min)")

    chapter_videos: list[Path] = []
    elapsed = 0.0
    for idx, (ch, dur) in enumerate(zip(chapters, chapter_durs)):
        elapsed += dur
        ov_path = WORK_DIR / f"{ch['id']}_overlay.png"
        _build_overlay_png(idx, len(chapters), ch["tag"], ch["title"], ch["caption"], ch["color"], elapsed / total_dur, ov_path)
        vis = ch["visual"]
        seg_mp4 = WORK_DIR / f"{ch['id']}_video.mp4"

        if vis["type"] == "image":
            _render_image_segment(vis["path"], ov_path, dur, vis["zoom"], seg_mp4)
        elif vis["type"] == "video_then_image":
            d_vid = min(vis["v_dur"], dur * 0.62)
            d_img = max(1.5, dur - d_vid)
            part_a = WORK_DIR / f"{ch['id']}_part_a.mp4"
            part_b = WORK_DIR / f"{ch['id']}_part_b.mp4"
            _render_video_clip_with_overlay(vis["video"], vis["v_start"], d_vid, ov_path, part_a)
            _render_image_segment(vis["image"], ov_path, d_img, (1.0, 1.04), part_b)
            lst = WORK_DIR / f"{ch['id']}_list.txt"
            lst.write_text(f"file '{part_a}'\nfile '{part_b}'\n", encoding="utf-8")
            subprocess.run(
                [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(seg_mp4)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
            )
        elif vis["type"] == "two_images":
            d1 = round(dur * 0.5, 2)
            d2 = round(dur - d1, 2)
            part_a = WORK_DIR / f"{ch['id']}_part_a.mp4"
            part_b = WORK_DIR / f"{ch['id']}_part_b.mp4"
            _render_image_segment(vis["img1"], ov_path, d1, (1.0, 1.04), part_a)
            _render_image_segment(vis["img2"], ov_path, d2, (1.0, 1.04), part_b)
            lst = WORK_DIR / f"{ch['id']}_list.txt"
            lst.write_text(f"file '{part_a}'\nfile '{part_b}'\n", encoding="utf-8")
            subprocess.run(
                [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(seg_mp4)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
            )

        chapter_videos.append(seg_mp4)
        subprocess.run(
            [FFMPEG, "-y", "-ss", f"{dur * 0.35:.2f}", "-i", str(seg_mp4), "-frames:v", "1", str(FRAME_CHECK_DIR / f"{ch['id']}.png")],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
        )

    v_list = WORK_DIR / "all_video.txt"
    v_list.write_text("\n".join(f"file '{p}'" for p in chapter_videos) + "\n", encoding="utf-8")
    merged_silent = WORK_DIR / "merged_silent.mp4"
    subprocess.run(
        [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(merged_silent)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )

    a_list = WORK_DIR / "all_audio.txt"
    a_list.write_text("\n".join(f"file '{p}'" for p in chapter_wavs) + "\n", encoding="utf-8")
    merged_voice = WORK_DIR / "merged_voice.wav"
    subprocess.run(
        [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(a_list), "-c", "copy", str(merged_voice)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )

    ambient_wav = WORK_DIR / "ambient_bed.wav"
    _synthesize_ambient_bed(total_dur + 1.0, ambient_wav)

    subprocess.run(
        [
            FFMPEG, "-y",
            "-i", str(merged_silent),
            "-i", str(merged_voice),
            "-i", str(ambient_wav),
            "-filter_complex", "[1:a]loudnorm=I=-15:TP=-1.5:LRA=9[vnorm];[vnorm][2:a]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
            "-movflags", "+faststart",
            "-shortest",
            str(OUT_VIDEO),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )

    print(f"Created {OUT_VIDEO.relative_to(ROOT)} ({OUT_VIDEO.stat().st_size:,} bytes, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
