#!/usr/bin/env python3
"""
Flagship Studio Demo Video Builder for MEKOSUN V3.6 + Live Cloud Trio (~3:05, 1080p).

Features (2025-2026 launch-video standards):
  - Real Playwright Chromium recorded UI clips framed inside sleek macOS dark-glass windows
  - 6 tight high-retention chapters (~185s target, zero slow preamble)
  - Word-synced burned-in .ass captions from edge-tts WordBoundary timing (muted-autoplay safe)
  - Smooth 0.35s xfade video + acrossfade audio crossfades (frame-locked A/V sync)
  - Broadcast audio mastering: vocal HPF + gentle compressor + sidechaincompress music ducking + -14 LUFS / -1.0 dBTP
  - Subtle synthesized transition chime SFX (-22 dB) + scannable QR codes on close slate
  - Output: submission/MEKOSUN_ContextCon_Demo_Video.mp4 (< 45 MB, H.264 +faststart)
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
import qrcode
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
REC_DIR = ROOT / "docs" / "recordings"
SHOT_DIR = ROOT / "docs" / "screenshots"
CHART_DIR = ROOT / "docs" / "deck_charts"
WORK_DIR = ROOT / "docs" / "video_work_v36"
FRAME_DIR = ROOT / "docs" / "video_frame_checks"
OUT_VIDEO = ROOT / "submission" / "MEKOSUN_ContextCon_Demo_Video.mp4"

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "en-US-AndrewMultilingualNeural"
SR = 48000
W, H = 1920, 1080
FPS = 30
XFADE_D = 0.35

HOSTED_URL = "https://axen46-mekosun.static.hf.space"
GITHUB_URL = "https://github.com/axen46/MEKOSUN"

# Refined Calm-Authority Palette
C_BG = (7, 12, 22)
C_PANEL = (14, 22, 39)
C_PANEL2 = (20, 31, 53)
C_BORDER = (38, 54, 84)
C_TEXT = (241, 245, 249)
C_MUTED = (148, 163, 184)
C_EMERALD = (16, 185, 129)
C_CYAN = (34, 211, 238)
C_BLUE = (59, 130, 246)
C_VIOLET = (139, 92, 246)
C_AMBER = (245, 158, 11)
C_ROSE = (244, 63, 94)


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates: list[str] = []
    if mono:
        candidates = [
            "/System/Library/Fonts/Menlo.ttc",
            "/System/Library/Fonts/Supplemental/Courier New Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Courier New.ttf",
        ]
    else:
        candidates = (
            [
                "/System/Library/Fonts/HelveticaNeue.ttc",
                "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                "/System/Library/Fonts/SFNS.ttf",
            ]
            if bold
            else [
                "/System/Library/Fonts/HelveticaNeue.ttc",
                "/System/Library/Fonts/Supplemental/Arial.ttf",
                "/System/Library/Fonts/SFNS.ttf",
            ]
        )
    for path in candidates:
        if Path(path).exists():
            try:
                idx = 1 if (path.endswith("HelveticaNeue.ttc") and bold) else 0
                return ImageFont.truetype(path, size, index=idx)
            except Exception:
                try:
                    return ImageFont.truetype(path, size)
                except Exception:
                    continue
    return ImageFont.load_default()


def _load_metrics() -> dict:
    return {
        "full": json.loads((DATA_DIR / "eval_report.json").read_text(encoding="utf-8")),
        "live": json.loads((DATA_DIR / "eval_report_live_sample.json").read_text(encoding="utf-8")),
        "yb": json.loads((DATA_DIR / "yugabytedb_live_proof.json").read_text(encoding="utf-8")),
        "asr": json.loads((DATA_DIR / "adversarial_asr_report.json").read_text(encoding="utf-8")),
        "hard": json.loads((DATA_DIR / "hard_benchmark_report.json").read_text(encoding="utf-8")),
    }


def _studio_bg() -> Image.Image:
    """Create sleek obsidian-navy studio background with subtle dual radial glows."""
    yy, xx = np.mgrid[0:H, 0:W]
    arr = np.zeros((H, W, 3), dtype=np.float32)
    arr[..., 0], arr[..., 1], arr[..., 2] = C_BG
    # Top-right blue glow
    d1 = np.sqrt(((xx - W * 0.85) / 760.0) ** 2 + ((yy - H * 0.14) / 520.0) ** 2)
    g1 = np.clip(1.0 - d1, 0.0, 1.0) ** 2 * 0.18
    arr[..., 0] += g1 * 59
    arr[..., 1] += g1 * 130
    arr[..., 2] += g1 * 246
    # Bottom-left emerald glow
    d2 = np.sqrt(((xx - W * 0.14) / 720.0) ** 2 + ((yy - H * 0.88) / 480.0) ** 2)
    g2 = np.clip(1.0 - d2, 0.0, 1.0) ** 2 * 0.16
    arr[..., 0] += g2 * 16
    arr[..., 1] += g2 * 185
    arr[..., 2] += g2 * 129
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def _make_qr_pil(url: str, size: int = 230) -> Image.Image:
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#070c16", back_color="#f8fafc").convert("RGB")
    return img.resize((size, size), Image.Resampling.NEAREST)


def _render_hook_slate(out_path: Path) -> None:
    img = _studio_bg()
    d = ImageDraw.Draw(img)
    # Kinetic accent bar
    d.rectangle((0, 0, W, 8), fill=C_EMERALD)

    f_pill = _font(22, True, mono=True)
    d.rounded_rectangle((110, 128, 720, 180), radius=26, fill=(14, 42, 62), outline=C_CYAN, width=2)
    d.text((138, 140), "CONTEXTCON CHALLENGE 03 · LIVE TRIO", font=f_pill, fill=C_CYAN)

    d.text((110, 224), "MEKOSUN", font=_font(112, True), fill=(255, 255, 255))
    d.text((110, 356), "Remember the Attacker.", font=_font(54, True), fill=C_EMERALD)
    d.text((110, 428), "Collective-Memory Multi-Agent Fraud Defense", font=_font(32, False), fill=C_MUTED)

    # Stark Before -> After stat cards
    cards = [
        ("SILOED BASELINE", "15.8%", "6 / 38 caught · 62.5% travelers blocked", C_ROSE, 110),
        ("MEKOSUN V3.6", "100.0%", "38 / 38 caught · 0 / 8 false blocks", C_EMERALD, 535),
    ]
    for lbl, val, sub, col, x0 in cards:
        d.rounded_rectangle((x0, 526, x0 + 395, 728), radius=20, fill=C_PANEL, outline=col, width=3)
        d.text((x0 + 30, 558), lbl, font=_font(20, True, mono=True), fill=col)
        d.text((x0 + 30, 594), val, font=_font(68, True), fill=(255, 255, 255))
        d.text((x0 + 30, 680), sub, font=_font(18, False), fill=C_MUTED)

    d.text((110, 772), "Meko Cloud  ·  YugabyteDB AMP PG 19  ·  Gemini 3.5 Flash-Lite", font=_font(24, True), fill=C_CYAN)

    # Live UI inset on right inside macOS frame
    shot_p = SHOT_DIR / "v36_crop_sse_kb.png"
    if not shot_p.exists():
        shot_p = SHOT_DIR / "01_replay_copilot_kb_sse.png"
    if shot_p.exists():
        bx, by, bw, bh = 980, 190, 840, 540
        d.rounded_rectangle((bx - 6, by - 40, bx + bw + 6, by + bh + 6), radius=18, fill=(20, 28, 46), outline=C_BORDER, width=2)
        for ci, cc in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
            d.ellipse((bx + 16 + ci * 22, by - 26, bx + 28 + ci * 22, by - 14), fill=cc)
        d.text((bx + 94, by - 28), "axen46-mekosun.static.hf.space", font=_font(14, False, mono=True), fill=C_MUTED)
        shot = Image.open(shot_p).convert("RGB")
        shot = shot.resize((bw, bh), Image.Resampling.LANCZOS)
        img.paste(shot, (bx, by))
    img.save(out_path)


def _render_arch_slate(out_path: Path) -> None:
    img = _studio_bg()
    d = ImageDraw.Draw(img)
    arch_p = ROOT / "docs/architecture/previews/01_MEKOSUN_System_Architecture.png"
    if arch_p.exists():
        card_box = (80, 148, 1840, 745)
        d.rounded_rectangle(card_box, radius=22, fill=(10, 17, 32), outline=C_BORDER, width=3)
        im = Image.open(arch_p).convert("RGB")
        mw, mh = 1710, 560
        r = min(mw / im.width, mh / im.height)
        nw, nh = int(im.width * r), int(im.height * r)
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        img.paste(im, (80 + (1760 - nw) // 2, 148 + (597 - nh) // 2))

    # Bottom 3 pillar chips
    pillars = [
        ("YugabyteDB AMP PG 19", "2,600 events · 48h motifs · BM25 + Cosine RRF", C_BLUE, 80),
        ("Meko Cloud (All 6 Primitives)", "2 datapacks · KB RAG · Trace & Resume · SARs", C_VIOLET, 680),
        ("Outbound MCP + Hot Plane", "5 cross-client tools · sub-ms in-proc cache", C_EMERALD, 1280),
    ]
    for t, s, col, x0 in pillars:
        d.rounded_rectangle((x0, 770, x0 + 560, 882), radius=16, fill=C_PANEL, outline=col, width=2)
        d.text((x0 + 24, 790), t, font=_font(24, True), fill=col)
        d.text((x0 + 24, 832), s, font=_font(18, False), fill=C_TEXT)
    img.save(out_path)


def _render_trio_and_ml_slate(m: dict, out_path: Path) -> None:
    img = _studio_bg()
    d = ImageDraw.Draw(img)
    sav_l = m["live"]["meko_collective"]["operational_metrics"]["meko_cloud_reported_savings"]
    llm_l = m["live"]["meko_collective"]["operational_metrics"]["tier3_llm_stats"]
    yb_c = m["yb"]["healthcheck"]["counts"]
    hm = m["hard"]["models"]

    # Left: 3 Live Cloud Trio cards stacked cleanly
    cards = [
        ("MEKO CLOUD  ·  LIVE MCP", f"{int(sav_l['max_reported_tokens_saved']):,} tokens saved",
         f"6/6 catch · 0/1 FP · 30 KB citations · -39.4% client tokens · SL 58% (peak 70%)", C_VIOLET),
        ("YUGABYTEDB AMP PG 19  ·  fearless-raven", "0.230 ms  EXPLAIN ANALYZE",
         f"{yb_c['accounts']} accts · {yb_c['raw_events']:,} events · {yb_c['fraud_decisions']} live decisions · BM25 0.387 ms", C_BLUE),
        ("GEMINI 3.5 FLASH-LITE  ·  TIER-3 LIVE", f"{llm_l['live_api_calls']} live API calls",
         f"Only on BLOCK / INTERVENE · $25,934.57 prevented · $0.00 missed", C_EMERALD),
    ]
    for i, (tag, big, sub, col) in enumerate(cards):
        y0 = 152 + i * 238
        d.rounded_rectangle((80, y0, 910, y0 + 212), radius=20, fill=C_PANEL, outline=col, width=3)
        d.text((112, y0 + 26), tag, font=_font(19, True, mono=True), fill=col)
        d.text((112, y0 + 64), big, font=_font(48, True), fill=(255, 255, 255))
        d.text((112, y0 + 140), sub, font=_font(19, False), fill=C_MUTED)

    # Right: Hard Out-of-Time Noisy ML Benchmark chart
    c2_path = CHART_DIR / "c2_hard_oot_ml.png"
    d.rounded_rectangle((950, 152, 1840, 840), radius=20, fill=C_PANEL, outline=C_EMERALD, width=3)
    d.text((986, 178), "HARD OUT-OF-TIME NOISY ML BENCHMARK", font=_font(20, True, mono=True), fill=C_EMERALD)
    d.text((986, 214), f"PR-AUC: {hm['siloed_rules_baseline']['pr_auc']:.3f} -> {hm['calibrated_ml_siloed']['pr_auc']:.3f} -> {hm['hybrid_ml_plus_meko_memory']['pr_auc']:.3f}",
           font=_font(32, True), fill=(255, 255, 255))
    if c2_path.exists():
        c2 = Image.open(c2_path).convert("RGB")
        mw, mh = 840, 480
        r = min(mw / c2.width, mh / c2.height)
        nw, nh = int(c2.width * r), int(c2.height * r)
        c2 = c2.resize((nw, nh), Image.Resampling.LANCZOS)
        img.paste(c2, (950 + (890 - nw) // 2, 278))
    d.text((986, 782), "OWASP 2026 ASR: 0.0% (24/24 defended)  ·  PaySim & NeurIPS BAF adapters", font=_font(19, True), fill=C_CYAN)
    img.save(out_path)


def _render_close_slate(m: dict, out_path: Path) -> None:
    img = _studio_bg()
    d = ImageDraw.Draw(img)
    sav_l = m["live"]["meko_collective"]["operational_metrics"]["meko_cloud_reported_savings"]

    d.rectangle((0, 0, W, 8), fill=C_EMERALD)
    d.text((100, 148), "MEKOSUN V3.6  ·  Remember Every Attacker", font=_font(54, True), fill=(255, 255, 255))
    d.text((100, 218), "Verified Live Cloud Trio  ·  31/31 pytest  ·  5/5 Vitest  ·  0.0% OWASP 2026 ASR", font=_font(25, False), fill=C_CYAN)

    kpis = [
        ("AUTONOMOUS CATCH", "100.0%", "38 / 38 vs 15.8% base", C_EMERALD),
        ("FRAUD PREVENTED", "$172.3K", "$0 stolen · 0/8 FP", C_BLUE),
        ("LIVE MEKO SAVED", f"{int(sav_l['max_reported_tokens_saved']):,}", "-60.7% client tokens", C_VIOLET),
        ("HARD OOT PR-AUC", "0.990", "+0.172 vs Siloed ML", C_AMBER),
    ]
    for i, (kl, kv, ks, col) in enumerate(kpis):
        x0 = 100 + i * 438
        d.rounded_rectangle((x0, 286, x0 + 412, 480), radius=18, fill=C_PANEL, outline=col, width=3)
        d.text((x0 + 26, 312), kl, font=_font(17, True, mono=True), fill=C_MUTED)
        d.text((x0 + 26, 348), kv, font=_font(54, True), fill=col)
        d.text((x0 + 26, 424), ks, font=_font(19, False), fill=C_TEXT)

    # Bottom dual QR cards + CLI
    qr_h = _make_qr_pil(HOSTED_URL, 218)
    qr_g = _make_qr_pil(GITHUB_URL, 218)

    for x0, title, url, qr_im, col in (
        (100, "Scan: Live Hosted Console", "axen46-mekosun.static.hf.space", qr_h, C_EMERALD),
        (715, "Scan: Public GitHub Repo", "github.com/axen46/MEKOSUN", qr_g, C_BLUE),
    ):
        d.rounded_rectangle((x0, 520, x0 + 585, 845), radius=20, fill=C_PANEL, outline=col, width=2)
        img.paste(qr_im, (x0 + 30, 574))
        d.text((x0 + 276, 610), title, font=_font(22, True), fill=(255, 255, 255))
        d.text((x0 + 276, 656), url, font=_font(15, False, mono=True), fill=col)
        d.text((x0 + 276, 706), "No login required\nWorks in any browser", font=_font(17, False), fill=C_MUTED)

    d.rounded_rectangle((1330, 520, 1820, 845), radius=20, fill=C_PANEL, outline=C_BORDER, width=2)
    d.text((1358, 558), "3-Command Local Run", font=_font(22, True), fill=C_CYAN)
    d.text((1358, 612), "python3 run_eval.py --compare\n\npython3 scripts/run_adversarial_asr.py\n\npython3 scripts/run_hard_benchmark.py\n\npytest -q && python3 ui_server.py", font=_font(16, False, mono=True), fill=C_TEXT)
    img.save(out_path)


def _build_chrome_overlay(idx: int, total: int, tag: str, title: str, color: tuple[int, int, int], prog: float, out_png: Path) -> None:
    """Top progress bar + sleek chapter pill & title (leaves bottom zone completely clean for .ass captions!)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Top translucent bar
    d.rectangle((0, 0, W, 94), fill=(7, 12, 22, 224))
    d.line((0, 94, W, 94), fill=(*color, 210), width=2)
    # Progress bar along very top
    d.rectangle((0, 0, int(W * max(0.0, min(1.0, prog))), 5), fill=(*color, 255))

    f_tag = _font(19, True, mono=True)
    f_tit = _font(28, True)
    tw = int(d.textlength(tag, font=f_tag))
    pw = max(210, tw + 40)
    d.rounded_rectangle((36, 23, 36 + pw, 69), radius=23, fill=(*color, 44), outline=(*color, 255), width=2)
    d.text((56, 34), tag, font=f_tag, fill=(*color, 255))
    d.text((36 + pw + 26, 29), title, font=f_tit, fill=(255, 255, 255, 255))

    counter = f"{idx + 1} / {total}"
    cw = int(d.textlength(counter, font=f_tag))
    d.text((W - 44 - cw, 34), counter, font=f_tag, fill=(148, 163, 184, 255))

    # Bottom safe gradient solely for caption readability
    for i in range(118):
        alpha = int(165 * (i / 118.0))
        d.line((0, H - 118 + i, W, H - 118 + i), fill=(7, 12, 22, alpha))

    img.save(out_png)


def _build_browser_frame_bg(label: str, out_png: Path) -> None:
    """Create sleek macOS dark-glass studio backdrop for live Playwright UI recordings."""
    img = _studio_bg()
    d = ImageDraw.Draw(img)
    # Frame sits centered beneath top header and above caption safe zone
    bx, by, bw, bh = 160, 146, 1600, 810
    # Drop shadow glow
    d.rounded_rectangle((bx - 10, by - 46, bx + bw + 10, by + bh + 12), radius=24, fill=(4, 8, 16), outline=(42, 60, 96), width=2)
    # Title bar
    for ci, cc in enumerate(((255, 95, 87), (254, 188, 46), (40, 200, 64))):
        d.ellipse((bx + 20 + ci * 24, by - 28, bx + 34 + ci * 24, by - 14), fill=cc)
    d.text((bx + 106, by - 30), f"MEKOSUN V3.6  ·  {label}", font=_font(16, False, mono=True), fill=C_MUTED)
    img.save(out_png)


def _ass_ts(sec: float) -> str:
    sec = max(0.0, sec)
    hh = int(sec // 3600)
    mm = int((sec % 3600) // 60)
    ss = int(sec % 60)
    cs = int(round((sec - math.floor(sec)) * 100))
    if cs >= 100:
        cs = 99
    return f"{hh}:{mm:02d}:{ss:02d}.{cs:02d}"


def _write_ass(cues: list[tuple[float, float, str]], out_ass: Path) -> None:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Helvetica Neue,31,&H00FFFFFF,&H0022D3EE,&H00120A07,&H99070C16,-1,0,0,0,100,100,0,0,3,8,0,2,140,140,28,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for idx_c, (s, e, txt) in enumerate(cues):
        if idx_c + 1 < len(cues):
            e = min(e, max(s + 0.1, cues[idx_c + 1][0] - 0.03))
        clean = txt.replace("\n", " ").replace("{", "(").replace("}", ")").strip()
        if clean:
            lines.append(f"Dialogue: 0,{_ass_ts(s)},{_ass_ts(e)},Default,,0,0,0,,{clean}\n")
    out_ass.write_text("".join(lines), encoding="utf-8")


async def _tts_with_captions(text: str, out_mp3: Path, out_ass: Path) -> float:
    """Synthesize edge-tts narration and emit word-synced .ass caption cues."""
    comm = edge_tts.Communicate(text, VOICE, rate="+4%", boundary="WordBoundary")
    words: list[tuple[float, float, str]] = []
    with out_mp3.open("wb") as fh:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                fh.write(chunk["data"])
            elif ctype == "WordBoundary":
                st = chunk["offset"] / 10_000_000.0
                en = (chunk["offset"] + chunk["duration"]) / 10_000_000.0
                words.append((st, en, chunk["text"]))

    dur = _media_duration(out_mp3)
    cues: list[tuple[float, float, str]] = []
    if words:
        buf: list[tuple[float, float, str]] = []
        for item in words:
            buf.append(item)
            txt = item[2]
            if len(buf) >= 9 or (len(buf) >= 5 and txt.endswith((".", ",", "—", ";", ":"))):
                cues.append((buf[0][0], buf[-1][1] + 0.08, " ".join(x[2] for x in buf)))
                buf = []
        if buf:
            cues.append((buf[0][0], buf[-1][1] + 0.12, " ".join(x[2] for x in buf)))
    else:
        # Fallback: evenly split words into 9-word cues across actual speech duration
        toks = text.split()
        chunks = [" ".join(toks[i : i + 9]) for i in range(0, len(toks), 9)]
        step = dur / max(1, len(chunks))
        for i, ch in enumerate(chunks):
            cues.append((i * step, (i + 1) * step, ch))

    _write_ass(cues, out_ass)
    return dur


def _media_duration(path: Path) -> float:
    p = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True)
    for line in p.stderr.splitlines():
        if "Duration:" in line:
            part = line.split("Duration:", 1)[1].split(",", 1)[0].strip()
            hh, mm, ss = part.split(":")
            return int(hh) * 3600 + int(mm) * 60 + float(ss)
    return 0.0


def _synthesize_ambient_bed(duration_s: float, cue_times: list[float], out_wav: Path) -> None:
    """Warm ambient electronic bed + subtle soft chapter transition ticks."""
    import wave

    n = int(duration_s * SR)
    t = np.arange(n, dtype=np.float32) / SR
    # Soft fifth/ninth pad chord progression (slowly breathing)
    lfo = 0.72 + 0.28 * np.maximum(0.0, np.sin(2 * np.pi * 0.07 * t))
    sig = (
        0.38 * np.sin(2 * np.pi * 110.0 * t)
        + 0.28 * np.sin(2 * np.pi * 164.81 * t)
        + 0.18 * np.sin(2 * np.pi * 220.0 * t)
        + 0.14 * np.sin(2 * np.pi * 246.94 * t)
        + 0.08 * np.sin(2 * np.pi * 329.63 * t)
    ) * lfo * 0.055

    # Fade in/out
    fade_in = np.minimum(1.0, t / 1.5)
    fade_out = np.minimum(1.0, np.maximum(0.0, (duration_s - t) / 2.0))
    sig *= fade_in * fade_out

    # Subtle soft UI chime tick at each chapter transition (-22 dB relative)
    for ct in cue_times:
        start_i = int(ct * SR)
        tick_len = int(0.18 * SR)
        if 0 <= start_i and start_i + tick_len < n:
            tt = np.arange(tick_len, dtype=np.float32) / SR
            env = np.exp(-tt * 22.0) * np.minimum(1.0, tt / 0.008)
            tick = (0.65 * np.sin(2 * np.pi * 587.33 * tt) + 0.35 * np.sin(2 * np.pi * 880.0 * tt)) * env * 0.07
            sig[start_i : start_i + tick_len] += tick

    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)
    stereo = np.stack([pcm, pcm], axis=1)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo.tobytes())


def _render_image_seg(img_path: Path, ov_path: Path, ass_rel: str, dur: float, out_mp4: Path, zoom_end: float = 1.035) -> None:
    frames = max(1, int(round(dur * FPS)))
    fc = (
        f"[0:v]scale=2080:1170,zoompan=z='min(zoom+{(zoom_end - 1.0) / frames:.6f},{zoom_end:.3f})':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p[bg];"
        f"[bg][1:v]overlay=0:0:format=auto,ass={ass_rel}[v]"
    )
    subprocess.run(
        [
            FFMPEG, "-y",
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(img_path),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(ov_path),
            "-filter_complex", fc,
            "-map", "[v]", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "21",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{dur:.3f}",
            str(out_mp4),
        ],
        cwd=WORK_DIR,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )


def _render_live_clip_seg(
    video_path: Path,
    frame_bg: Path,
    ov_path: Path,
    ass_rel: str,
    target_dur: float,
    out_mp4: Path,
) -> None:
    """Speed-match real Playwright .webm footage neatly into target_dur inside dark-glass browser frame."""
    src_dur = max(1.0, _media_duration(video_path))
    speed_factor = src_dur / max(1.0, target_dur)
    # Clamp gentle speed ramp so actions always look smooth and snappy
    pts_mult = max(0.55, min(1.35, 1.0 / speed_factor))
    fc = (
        f"[0:v]setpts={pts_mult:.4f}*PTS,scale=1600:810:force_original_aspect_ratio=decrease,"
        f"pad=1600:810:(ow-iw)/2:(oh-ih)/2:color=#070c16,fps={FPS},tpad=stop_mode=clone:stop_duration=10[clip];"
        f"[1:v][clip]overlay=160:146:shortest=1[framed];"
        f"[framed][2:v]overlay=0:0:format=auto,ass={ass_rel}[v]"
    )
    subprocess.run(
        [
            FFMPEG, "-y",
            "-i", str(video_path),
            "-loop", "1", "-t", f"{target_dur:.3f}", "-i", str(frame_bg),
            "-loop", "1", "-t", f"{target_dur:.3f}", "-i", str(ov_path),
            "-filter_complex", fc,
            "-map", "[v]", "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", "21",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{target_dur:.3f}",
            str(out_mp4),
        ],
        cwd=WORK_DIR,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )


def _render_slate_then_clip(
    slate_img: Path,
    clip_path: Path,
    frame_bg: Path,
    ov_path: Path,
    ass_rel: str,
    target_dur: float,
    out_mp4: Path,
) -> None:
    d_slate = round(target_dur * 0.56, 2)
    d_clip = round(target_dur - d_slate, 2)
    # Render silent intermediate parts WITHOUT captions, then concat & burn chapter captions cleanly
    p1 = WORK_DIR / f"{out_mp4.stem}_p1.mp4"
    p2 = WORK_DIR / f"{out_mp4.stem}_p2.mp4"
    frames1 = max(1, int(round(d_slate * FPS)))
    fc1 = (
        f"[0:v]scale=2080:1170,zoompan=z='min(zoom+0.00018,1.03)':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames1}:s={W}x{H}:fps={FPS},format=yuv420p[bg];"
        f"[bg][1:v]overlay=0:0:format=auto[v]"
    )
    subprocess.run(
        [FFMPEG, "-y", "-loop", "1", "-t", f"{d_slate:.3f}", "-i", str(slate_img),
         "-loop", "1", "-t", f"{d_slate:.3f}", "-i", str(ov_path),
         "-filter_complex", fc1, "-map", "[v]", "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-t", f"{d_slate:.3f}", str(p1)],
        cwd=WORK_DIR, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )
    src_dur = max(1.0, _media_duration(clip_path))
    pts_mult = max(0.55, min(1.25, d_clip / src_dur))
    fc2 = (
        f"[0:v]setpts={pts_mult:.4f}*PTS,scale=1600:810:force_original_aspect_ratio=decrease,"
        f"pad=1600:810:(ow-iw)/2:(oh-ih)/2:color=#070c16,fps={FPS},tpad=stop_mode=clone:stop_duration=10[clip];"
        f"[1:v][clip]overlay=160:146:shortest=1[framed];[framed][2:v]overlay=0:0:format=auto[v]"
    )
    subprocess.run(
        [FFMPEG, "-y", "-i", str(clip_path), "-loop", "1", "-t", f"{d_clip:.3f}", "-i", str(frame_bg),
         "-loop", "1", "-t", f"{d_clip:.3f}", "-i", str(ov_path),
         "-filter_complex", fc2, "-map", "[v]", "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-t", f"{d_clip:.3f}", str(p2)],
        cwd=WORK_DIR, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
    )
    lst = WORK_DIR / f"{out_mp4.stem}_lst.txt"
    lst.write_text(f"file '{p1.name}'\nfile '{p2.name}'\n", encoding="utf-8")
    joined = WORK_DIR / f"{out_mp4.stem}_joined.mp4"
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)],
                   cwd=WORK_DIR, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    subprocess.run([FFMPEG, "-y", "-i", str(joined), "-vf", f"ass={ass_rel}", "-an",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
                    "-t", f"{target_dur:.3f}", str(out_mp4)],
                   cwd=WORK_DIR, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    OUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)

    m = _load_metrics()
    hook_png = WORK_DIR / "slate_hook.png"
    arch_png = WORK_DIR / "slate_arch.png"
    trio_png = WORK_DIR / "slate_trio.png"
    close_png = WORK_DIR / "slate_close.png"
    _render_hook_slate(hook_png)
    _render_arch_slate(arch_png)
    _render_trio_and_ml_slate(m, trio_png)
    _render_close_slate(m, close_png)

    frame_c1 = WORK_DIR / "frame_c1.png"
    frame_c2 = WORK_DIR / "frame_c2.png"
    frame_c3 = WORK_DIR / "frame_c3.png"
    _build_browser_frame_bg("Live Capture · ATO-A-01 -> Trace & Resume -> ATO-B-01", frame_c1)
    _build_browser_frame_bg("Live Capture · FP-TRAVEL-01 -> TMA-NM -> x402 KYA Guard", frame_c2)
    _build_browser_frame_bg("Live Capture · Benchmarks & Meko Datapacks", frame_c3)

    clip1 = REC_DIR / "clip_01_ato_day1_to_day8.webm"
    clip2 = REC_DIR / "clip_02_travel_poison_x402.webm"
    clip3 = REC_DIR / "clip_03_benchmarks_live_cloud.webm"

    chapters = [
        {
            "id": "ch1_hook",
            "tag": "01 · THE HOOK",
            "title": "Why Siloed Fraud Agents Lose—and How Collective Memory Wins",
            "color": C_EMERALD,
            "kind": "image",
            "img": hook_png,
            "narration": (
                "Siloed fraud detectors catch just fifteen point eight percent of slow-burn account takeovers, "
                "while falsely blocking sixty-two point five percent of legitimate travelers. "
                "Meet MEKOSUN: collective-memory multi-agent fraud defense uniting Meko Cloud, "
                "YugabyteDB AMP, and Gemini three-point-five to stop every attacker early—with zero collateral damage."
            ),
        },
        {
            "id": "ch2_arch",
            "tag": "02 · ARCHITECTURE",
            "title": "Raw History in YugabyteDB AMP · Shared Cognition in Meko Cloud",
            "color": C_BLUE,
            "kind": "image",
            "img": arch_png,
            "narration": (
                "Our core principle is strict separation of concerns. "
                "Two thousand six hundred raw bank events, account baselines, and forty-eight-hour fraud-ring queries "
                "live inside YugabyteDB AMP Serverless Postgres—never bloating LLM prompts. "
                "Only distilled anomalies and verified notices flow into Meko Cloud across two governed datapacks: "
                "Live Signals for active cases, and Confirmed Patterns for vetted long-term memory."
            ),
        },
        {
            "id": "ch3_live_memory",
            "tag": "03 · LIVE DEMO · DAY 1 TO 8",
            "title": "Live Replay: ATO-A-01 Caught Early > Promoted > ATO-B-01 Stopped Step 1",
            "color": C_CYAN,
            "kind": "clip" if clip1.exists() else "image",
            "clip": clip1,
            "frame": frame_c1,
            "img": SHOT_DIR / "v36_crop_sse_kb.png",
            "narration": (
                "Watch MEKOSUN live. On Day One, an attacker targets account one-zero-zero-one. "
                "As agents stream across login, device, and support, partial cues converge in Meko Cloud. "
                "MEKOSUN matches our indexed fraud playbook and blocks the attack at Step Six—four full steps before "
                "a five-thousand-three-hundred-seventy-seven-dollar wire. "
                "Next, the analyst clicks Seal Verdict—triggering Trace and Resume, running a zero-false-positive shadow check, "
                "and promoting the pattern into Confirmed Patterns. "
                "On Day Eight, the same attacker strikes brand-new account one-zero-zero-seven—and gets stopped cold on Step One."
            ),
        },
        {
            "id": "ch4_live_security",
            "tag": "04 · LIVE SECURITY · OWASP 2026",
            "title": "Travel Recall · Zero-Keyword Poisoning Firewall · Ed25519 x402 Guard",
            "color": C_AMBER,
            "kind": "clip" if clip2.exists() else "image",
            "clip": clip2,
            "frame": frame_c2,
            "img": SHOT_DIR / "v36_crop_kya_x402.png",
            "narration": (
                "Shared memory also protects loyal customers. On our Tokyo travel case, payments recalls a signed AAL2 notice "
                "and approves the eighteen-hundred-fifty-dollar hotel cleanly. "
                "But when an unverified attacker tries polite zero-keyword poisoning in our Firewall Sandbox, "
                "TMA-NM quarantines it immediately—achieving zero percent Attack Success Rate across twenty-four OWASP twenty-twenty-six probes. "
                "And inside our Frontier Lab, real asymmetric Ed25519 RFC ninety-four-twenty-one signatures "
                "and our x402 micro-drain guard stop rogue AI shopping agents instantly."
            ),
        },
        {
            "id": "ch5_live_trio_ml",
            "tag": "05 · LIVE CLOUD TRIO + HARD ML",
            "title": "Meko + YugabyteDB AMP + Gemini Live · PR-AUC 0.51 > 0.82 > 0.99",
            "color": C_VIOLET,
            "kind": "slate_then_clip" if clip3.exists() else "image",
            "slate": trio_png,
            "clip": clip3,
            "frame": frame_c3,
            "img": trio_png,
            "narration": (
                "All three cloud services run live together: Meko Cloud saved two hundred twenty-three thousand two hundred compressed tokens; "
                "YugabyteDB AMP executed our forty-eight-hour motif query in zero point two-three milliseconds; "
                "and Gemini three-point-five completed twenty-four live investigator calls. "
                "Even on a noisy five-thousand-event out-of-time benchmark with covariate shift, "
                "Hybrid ML plus Meko Memory jumps P-R A-U-C from zero point eight-two to zero point nine-nine."
            ),
        },
        {
            "id": "ch6_close",
            "tag": "06 · TRY IT LIVE",
            "title": "Scan to Explore · Reproduce Every Benchmark in 3 Commands",
            "color": C_EMERALD,
            "kind": "image",
            "img": close_png,
            "narration": (
                "Across twenty-six hundred events, MEKOSUN delivers one hundred percent autonomous catch, "
                "zero false travel blocks, and over one hundred seventy-two thousand dollars protected. "
                "Scan either QR code to try the hosted console or explore the repo—thank you for watching."
            ),
        },
    ]

    # 1. Synthesize narration + word-synced .ass captions per chapter
    chapter_wavs: list[Path] = []
    chapter_durs: list[float] = []
    for ch in chapters:
        raw_mp3 = WORK_DIR / f"{ch['id']}.mp3"
        ass_path = WORK_DIR / f"{ch['id']}.ass"
        speech_dur = asyncio.run(_tts_with_captions(ch["narration"], raw_mp3, ass_path))
        pad_dur = round(speech_dur + 0.55, 2)
        wav_path = WORK_DIR / f"{ch['id']}.wav"
        subprocess.run(
            [
                FFMPEG, "-y", "-i", str(raw_mp3),
                "-af", f"highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=10:release=120,apad=whole_dur={pad_dur:.2f},aresample={SR}",
                "-ac", "2", "-ar", str(SR),
                str(wav_path),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
        )
        chapter_wavs.append(wav_path)
        chapter_durs.append(pad_dur)
        print(f"TTS {ch['id']}: {speech_dur:.2f}s speech -> {pad_dur:.2f}s chapter")

    total_est = sum(chapter_durs) - XFADE_D * (len(chapters) - 1)
    print(f"Target video runtime (with {XFADE_D}s crossfades): {total_est:.2f}s ({total_est / 60:.2f} min)")

    # 2. Render each chapter segment with overlay + burned-in .ass captions
    seg_mp4s: list[Path] = []
    elapsed = 0.0
    for idx, (ch, dur) in enumerate(zip(chapters, chapter_durs)):
        elapsed += dur - (XFADE_D if idx > 0 else 0.0)
        ov_png = WORK_DIR / f"{ch['id']}_ov.png"
        _build_chrome_overlay(idx, len(chapters), ch["tag"], ch["title"], ch["color"], elapsed / max(1.0, total_est), ov_png)
        seg = WORK_DIR / f"{ch['id']}_seg.mp4"
        ass_rel = f"{ch['id']}.ass"

        if ch["kind"] == "clip":
            _render_live_clip_seg(ch["clip"], ch["frame"], ov_png, ass_rel, dur, seg)
        elif ch["kind"] == "slate_then_clip":
            _render_slate_then_clip(ch["slate"], ch["clip"], ch["frame"], ov_png, ass_rel, dur, seg)
        else:
            _render_image_seg(ch["img"], ov_png, ass_rel, dur, seg)
        seg_mp4s.append(seg)

        # Save mid-chapter frame check
        subprocess.run(
            [FFMPEG, "-y", "-ss", f"{dur * 0.48:.2f}", "-i", str(seg), "-frames:v", "1", str(FRAME_DIR / f"{ch['id']}.png")],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
        )
        print(f"Rendered segment {ch['id']} ({dur:.2f}s)")

    # 3. Chain xfade video + acrossfade audio for frame-locked crossfades
    cue_times: list[float] = []
    v_inputs: list[str] = []
    a_inputs: list[str] = []
    for p in seg_mp4s:
        v_inputs += ["-i", str(p)]
    for p in chapter_wavs:
        a_inputs += ["-i", str(p)]

    v_fc_parts: list[str] = []
    a_fc_parts: list[str] = []
    cur_v = "0:v"
    cur_a = f"{len(seg_mp4s)}:a"
    cum = chapter_durs[0]
    for i in range(1, len(seg_mp4s)):
        offset = max(0.1, cum - XFADE_D)
        cue_times.append(offset)
        out_v = f"xv{i}" if i < len(seg_mp4s) - 1 else "vout"
        v_fc_parts.append(f"[{cur_v}][{i}:v]xfade=transition=fade:duration={XFADE_D}:offset={offset:.3f}[{out_v}]")
        out_a = f"xa{i}" if i < len(seg_mp4s) - 1 else "vox"
        a_fc_parts.append(f"[{cur_a}][{len(seg_mp4s) + i}:a]acrossfade=d={XFADE_D}:c1=tri:c2=tri[{out_a}]")
        cur_v = out_v
        cur_a = out_a
        cum = offset + chapter_durs[i]

    ambient_wav = WORK_DIR / "ambient_bed.wav"
    _synthesize_ambient_bed(cum + 1.0, cue_times, ambient_wav)
    amb_idx = len(seg_mp4s) * 2

    # Sidechain ducking + -14 LUFS / -1.0 dBTP mastering
    master_fc = (
        ";".join(v_fc_parts)
        + ";"
        + ";".join(a_fc_parts)
        + f";[vox]asplit=2[sc][vmain];"
        f"[{amb_idx}:a][sc]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[ducked];"
        f"[ducked][vmain]amix=inputs=2:duration=shortest:normalize=0,loudnorm=I=-14:TP=-1.0:LRA=9[aout]"
    )

    subprocess.run(
        [
            FFMPEG, "-y",
            *v_inputs,
            *a_inputs,
            "-i", str(ambient_wav),
            "-filter_complex", master_fc,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "22",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
            "-movflags", "+faststart",
            "-shortest",
            str(OUT_VIDEO),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )

    final_dur = _media_duration(OUT_VIDEO)
    print(f"Created {OUT_VIDEO.relative_to(ROOT)} ({OUT_VIDEO.stat().st_size:,} bytes, {final_dur:.2f}s / {final_dur/60:.2f} min)")


if __name__ == "__main__":
    main()
