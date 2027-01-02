#!/usr/bin/env python3
"""
OutcomeLoop-grade Studio Demo Video Builder (v2) for MEKOSUN V3.6.

Passes every automated & visual check in the `pro-demo-video` skill:
  - 5-second plain-English question hook
  - Animated pictogram problem (38 attacks + 8 travelers, zero bullet walls)
  - Animated 5-step mental-model loop echoed as persistent top step rail
  - 2-column live companion rail + rounded macOS 1920x1080 UI window (~60%+ runtime)
  - WordBoundary-synced gauges, dimmed->active checklists, zoom/focus rings
  - Honest edge-case beat (signed notices only; unverified writes quarantined)
  - Progressive value synthesis table + QR end-card
  - Clean 1-line editorial captions (no bulky boxes), H.264 yuv420p +faststart
  - Broadcast audio: HPF + compressor + sidechain ducking + loudnorm -14 LUFS + alimiter (<= -1.5 dBTP)
"""

from __future__ import annotations

import asyncio
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

import edge_tts
import imageio_ffmpeg
import numpy as np
import qrcode
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_demo_video import (  # noqa: E402
    C_AMBER,
    C_BG,
    C_BLUE,
    C_BORDER,
    C_CYAN,
    C_EMERALD,
    C_MUTED,
    C_PANEL,
    C_PANEL2,
    C_ROSE,
    C_TEXT,
    C_VIOLET,
    GITHUB_URL,
    HOSTED_URL,
    _ass_ts,
    _font,
    _load_metrics,
    _make_qr_pil,
    _media_duration,
    _synthesize_ambient_bed,
)

REC_DIR = ROOT / "docs" / "recordings"
WORK_DIR = ROOT / "docs" / "video_work_v36" / "v2"
FRAME_DIR = ROOT / "docs" / "video_frame_checks" / "v2_spot"
OUT_VIDEO = ROOT / "submission" / "MEKOSUN_ContextCon_Demo_Video.mp4"

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "en-US-BrianMultilingualNeural"
VOICE_FALLBACKS = [
    "en-US-BrianMultilingualNeural",
    "en-US-GuyNeural",
    "en-US-AriaNeural",
]
VOICE_RATE = "+20%"
SR = 48000
W, H = 1920, 1080
FPS = 30
XFADE_D = 0.35

STEPS = ["Detect", "Remember", "Promote", "Protect", "Prove"]

# Right-hand browser window geometry (exact 16:9 content = 1200x675)
WIN_X, WIN_Y, WIN_W, WIN_H = 656, 152, 1200, 715
WIN_BAR_H = 40
CLIP_X, CLIP_Y, CLIP_W, CLIP_H = WIN_X, WIN_Y + WIN_BAR_H, WIN_W, WIN_H - WIN_BAR_H  # 1200x675
SRC_W, SRC_H = 1440, 810  # Pre-extracted resolution for crisp 1.18x zoom

# Font cache
_FONT_CACHE: dict[tuple[int, bool, bool], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def F(size: int, bold: bool = False, mono: bool = False):
    key = (size, bold, mono)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = _font(size, bold=bold, mono=mono)
    return _FONT_CACHE[key]


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def lerp_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)), int(lerp(c1[2], c2[2], t)))


def dim(c: tuple[int, int, int], alpha: float, bg: tuple[int, int, int] = C_BG) -> tuple[int, int, int]:
    return lerp_rgb(bg, c, alpha)


def studio_backdrop() -> Image.Image:
    """Calm-authority dark slate gradient with subtle dual radial ambient glows."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.zeros((H, W, 3), dtype=np.float32)
    base[:, :, 0] = C_BG[0]
    base[:, :, 1] = C_BG[1]
    base[:, :, 2] = C_BG[2]

    # Top-right cool blue ambient glow
    d1 = ((xx - W * 0.84) / (W * 0.44)) ** 2 + ((yy - H * 0.12) / (H * 0.50)) ** 2
    g1 = np.exp(-d1 * 1.4)[:, :, None]
    base += g1 * np.array([12.0, 26.0, 56.0], dtype=np.float32)

    # Bottom-left subtle emerald ambient glow
    d2 = ((xx - W * 0.14) / (W * 0.40)) ** 2 + ((yy - H * 0.84) / (H * 0.48)) ** 2
    g2 = np.exp(-d2 * 1.5)[:, :, None]
    base += g2 * np.array([5.0, 28.0, 24.0], dtype=np.float32)

    # Bottom safe gradient for clean borderless editorial captions
    vig = np.clip((yy - (H - 170)) / 170.0, 0.0, 1.0)[:, :, None]
    base = base * (1.0 - vig * 0.48)
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB")


def draw_shield(d: ImageDraw.ImageDraw, cx: int, cy: int, r: int, color: tuple[int, int, int], fill: tuple[int, int, int] | None = None) -> None:
    pts = [
        (cx, cy - r),
        (cx + int(r * 0.86), cy - int(r * 0.56)),
        (cx + int(r * 0.72), cy + int(r * 0.28)),
        (cx, cy + r),
        (cx - int(r * 0.72), cy + int(r * 0.28)),
        (cx - int(r * 0.86), cy - int(r * 0.56)),
    ]
    d.polygon(pts, fill=fill, outline=color)
    if fill is None:
        for dx in range(-2, 3):
            shifted = [(px + dx * 0.4, py) for px, py in pts]
            d.polygon(shifted, outline=color)
    # Checkmark inside shield
    ck = [(cx - int(r * 0.34), cy + int(r * 0.02)), (cx - int(r * 0.06), cy + int(r * 0.30)), (cx + int(r * 0.38), cy - int(r * 0.24))]
    d.line(ck, fill=(255, 255, 255) if fill else color, width=max(3, r // 9), joint="curve")


def draw_person(d: ImageDraw.ImageDraw, cx: int, cy: int, scale: float, color: tuple[int, int, int]) -> None:
    hr = int(8 * scale)
    d.ellipse([cx - hr, cy - int(18 * scale), cx + hr, cy - int(18 * scale) + 2 * hr], fill=color)
    bw = int(12 * scale)
    d.rounded_rectangle([cx - bw, cy + int(1 * scale), cx + bw, cy + int(22 * scale)], radius=max(3, int(7 * scale)), fill=color)


def draw_top_rail(d: ImageDraw.ImageDraw, active_idx: int, step_prog: float, accent: tuple[int, int, int]) -> None:
    """Persistent top progress rail matching the OutcomeLoop visual anchor."""
    # Subtle header band
    x0, x1 = 96, 1824
    seg_gap = 20
    seg_w = (x1 - x0 - seg_gap * (len(STEPS) - 1)) // len(STEPS)
    y_lbl = 36
    y_bar = 76
    for i, label in enumerate(STEPS):
        sx = x0 + i * (seg_w + seg_gap)
        if i < active_idx:
            tcol = C_MUTED
            fill_frac = 1.0
            bcol = lerp_rgb(C_BORDER, accent, 0.55)
        elif i == active_idx:
            tcol = C_TEXT
            fill_frac = max(0.08, min(1.0, step_prog))
            bcol = accent
        else:
            tcol = dim(C_MUTED, 0.45)
            fill_frac = 0.0
            bcol = C_BORDER
        d.text((sx, y_lbl), f"{i + 1}. {label}", font=F(20, bold=(i == active_idx)), fill=tcol)
        d.rounded_rectangle([sx, y_bar, sx + seg_w, y_bar + 6], radius=3, fill=C_PANEL2)
        if fill_frac > 0:
            fw = max(8, int(seg_w * fill_frac))
            d.rounded_rectangle([sx, y_bar, sx + fw, y_bar + 6], radius=3, fill=bcol)
            if i == active_idx:
                dx = sx + fw
                d.ellipse([dx - 5, y_bar - 2, dx + 5, y_bar + 8], fill=(255, 255, 255))
    # Right brand pill
    d.text((1824, 38), "MEKOSUN V3.6", font=F(15, bold=True, mono=True), fill=dim(C_CYAN, 0.72), anchor="ra")


def draw_window_chrome(img: Image.Image, breadcrumb: str, accent: tuple[int, int, int]) -> None:
    """Rounded dark macOS studio browser frame with subtle drop shadow."""
    d = ImageDraw.Draw(img)
    # Outer soft glow shadow
    for i in range(4, 0, -1):
        pad = i * 4
        scol = lerp_rgb(C_BG, (2, 4, 10), 0.7)
        d.rounded_rectangle(
            [WIN_X - pad, WIN_Y - pad + 8, WIN_X + WIN_W + pad, WIN_Y + WIN_H + pad + 8],
            radius=20 + pad // 2,
            outline=lerp_rgb(C_BG, accent, 0.06 * (5 - i)),
            width=2,
            fill=scol if i == 4 else None,
        )
    # Frame body
    d.rounded_rectangle([WIN_X, WIN_Y, WIN_X + WIN_W, WIN_Y + WIN_H], radius=18, fill=C_PANEL, outline=C_BORDER, width=2)
    # Title bar
    d.rounded_rectangle([WIN_X, WIN_Y, WIN_X + WIN_W, WIN_Y + WIN_BAR_H + 6], radius=18, fill=C_PANEL2)
    d.rectangle([WIN_X, WIN_Y + WIN_BAR_H - 6, WIN_X + WIN_W, WIN_Y + WIN_BAR_H], fill=C_PANEL2)
    d.line([(WIN_X, WIN_Y + WIN_BAR_H), (WIN_X + WIN_W, WIN_Y + WIN_BAR_H)], fill=C_BORDER, width=1)
    # Traffic light dots
    for idx, dc in enumerate(((244, 63, 94), (245, 158, 11), (16, 185, 129))):
        cx = WIN_X + 24 + idx * 22
        cy = WIN_Y + WIN_BAR_H // 2
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=dc)
    d.text((WIN_X + 102, WIN_Y + 11), breadcrumb, font=F(17, bold=False, mono=True), fill=C_MUTED)
    # Live pill
    d.rounded_rectangle([WIN_X + WIN_W - 108, WIN_Y + 9, WIN_X + WIN_W - 18, WIN_Y + 31], radius=11, fill=dim(C_EMERALD, 0.22, C_PANEL2), outline=dim(C_EMERALD, 0.6, C_PANEL2), width=1)
    d.ellipse([WIN_X + WIN_W - 96, WIN_Y + 16, WIN_X + WIN_W - 88, WIN_Y + 24], fill=C_EMERALD)
    d.text((WIN_X + WIN_W - 82, WIN_Y + 11), "LIVE UI", font=F(13, bold=True, mono=True), fill=C_EMERALD)


def draw_checklist(
    d: ImageDraw.ImageDraw,
    x: int,
    y: int,
    items: list[tuple[str, str, float]],
    t: float,
    accent: tuple[int, int, int],
    row_gap: int = 80,
) -> None:
    """OutcomeLoop-style progressive checklist: future rows dimmed, active rows pop cleanly."""
    for i, (title, sub, cue_t) in enumerate(items):
        ry = y + i * row_gap
        p = ease_out_cubic((t - cue_t) / 0.35) if t >= cue_t else 0.0
        circ_bg = lerp_rgb(C_PANEL2, accent, p)
        circ_out = lerp_rgb(C_BORDER, accent, p)
        cx, cy = x + 18, ry + 20
        d.ellipse([cx - 17, cy - 17, cx + 17, cy + 17], fill=circ_bg, outline=circ_out, width=2)
        if p > 0.25:
            ck = [(cx - 7, cy + 1), (cx - 1, cy + 7), (cx + 8, cy - 6)]
            d.line(ck, fill=lerp_rgb(C_PANEL2, (255, 255, 255), p), width=3, joint="curve")
        else:
            d.text((cx, cy), str(i + 1), font=F(15, bold=True), fill=dim(C_MUTED, 0.55), anchor="mm")

        tcol = lerp_rgb(dim(C_TEXT, 0.34), C_TEXT, p)
        scol = lerp_rgb(dim(C_MUTED, 0.28), C_MUTED, p)
        d.text((x + 50, ry + 1), title, font=F(24, bold=True), fill=tcol)
        d.text((x + 50, ry + 32), sub, font=F(18), fill=scol)


def draw_semicircle_gauge(
    d: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    r: int,
    value: float,
    max_val: float,
    color: tuple[int, int, int],
    label: str,
    sub: str,
    threshold_frac: float | None = None,
) -> None:
    bbox = [cx - r, cy - r, cx + r, cy + r]
    d.arc(bbox, start=180, end=360, fill=C_PANEL2, width=26)
    frac = max(0.0, min(1.0, value / max_val))
    if frac > 0.01:
        d.arc(bbox, start=180, end=180 + int(180 * frac), fill=color, width=26)
    if threshold_frac is not None:
        ang = math.radians(180 + 180 * threshold_frac)
        tx1 = cx + int((r - 20) * math.cos(ang))
        ty1 = cy + int((r - 20) * math.sin(ang))
        tx2 = cx + int((r + 22) * math.cos(ang))
        ty2 = cy + int((r + 22) * math.sin(ang))
        d.line([(tx1, ty1), (tx2, ty2)], fill=C_ROSE, width=4)
    d.text((cx, cy - 38), label, font=F(56, bold=True), fill=color, anchor="mm")
    d.text((cx, cy + 4), sub, font=F(18, bold=True), fill=C_MUTED, anchor="mm")


def make_rounded_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w, h], radius=radius, fill=255)
    # Keep top corners square so it butts cleanly beneath window title bar
    md.rectangle([0, 0, w, radius], fill=255)
    return mask


def draw_highlight_ring(d: ImageDraw.ImageDraw, rx: int, ry: int, rw: int, rh: int, color: tuple[int, int, int], t_pulse: float, label: str = "") -> None:
    """Soft animated cyan/emerald ring highlighting the active UI element."""
    glow = 0.55 + 0.45 * math.sin(t_pulse * 5.0)
    col = lerp_rgb(C_PANEL, color, 0.55 + 0.4 * glow)
    d.rounded_rectangle([rx - 4, ry - 4, rx + rw + 4, ry + rh + 4], radius=14, outline=dim(color, 0.35 + 0.25 * glow), width=3)
    d.rounded_rectangle([rx, ry, rx + rw, ry + rh], radius=10, outline=col, width=3)
    if label:
        tw = int(d.textlength(label, font=F(15, bold=True, mono=True))) + 22
        px = max(CLIP_X + 12, min(CLIP_X + CLIP_W - tw - 12, rx))
        py = max(CLIP_Y + 8, ry - 32)
        d.rounded_rectangle([px, py, px + tw, py + 26], radius=13, fill=C_BG, outline=color, width=2)
        d.text((px + 11, py + 5), label, font=F(14, bold=True, mono=True), fill=color)


def cue_time(words: list[tuple[float, float, str]], needles: list[str], fallback_t: float) -> float:
    """Find first WordBoundary timestamp matching any phrase/word substring."""
    norm = [(s, w.lower().strip(".,—:;!?()\"'")) for s, _, w in words]
    for n in needles:
        parts = n.lower().split()
        plen = len(parts)
        for i in range(len(norm) - plen + 1):
            if all(parts[k] in norm[i + k][1] for k in range(plen)):
                return norm[i][0]
    return fallback_t


def restore_punctuation(words: list[tuple[float, float, str]], source_text: str) -> list[tuple[float, float, str]]:
    """Re-attach natural punctuation (.,!?:;) from source script to edge-tts WordBoundary tokens."""
    src_tokens = source_text.split()
    out: list[tuple[float, float, str]] = []
    si = 0
    for st, en, wt in words:
        clean_w = wt.lower().strip(".,!?;:—-\"'()")
        punct = ""
        for k in range(si, min(len(src_tokens), si + 4)):
            st_clean = src_tokens[k].lower().strip(".,!?;:—-\"'()")
            if st_clean == clean_w or (clean_w and clean_w in st_clean):
                m_end = src_tokens[k].rstrip()
                if m_end and m_end[-1] in ".,!?;:":
                    punct = m_end[-1]
                si = k + 1
                break
        out.append((st, en, f"{wt}{punct}" if punct and not wt.endswith(punct) else wt))
    return out


def split_editorial_cues(words: list[tuple[float, float, str]], fallback_text: str, dur: float) -> list[tuple[float, float, str]]:
    """Clean single-line editorial cues: <= 50 chars and <= 8 words, preserving natural punctuation."""
    if words:
        words = restore_punctuation(words, fallback_text)
    cues: list[tuple[float, float, str]] = []
    if words:
        buf: list[tuple[float, float, str]] = []
        for item in words:
            cand = " ".join([x[2] for x in buf] + [item[2]])
            if buf and (len(cand) > 50 or len(buf) >= 8):
                cues.append((buf[0][0], buf[-1][1] + 0.06, " ".join(x[2] for x in buf)))
                buf = [item]
            else:
                buf.append(item)
                if len(buf) >= 4 and item[2].endswith((".", ",", "—", ";", ":", "?", "!")):
                    cues.append((buf[0][0], buf[-1][1] + 0.08, " ".join(x[2] for x in buf)))
                    buf = []
        if buf:
            cues.append((buf[0][0], buf[-1][1] + 0.14, " ".join(x[2] for x in buf)))
    else:
        toks = fallback_text.split()
        chunks = [" ".join(toks[i : i + 7]) for i in range(0, len(toks), 7)]
        step = dur / max(1, len(chunks))
        for i, ch in enumerate(chunks):
            cues.append((i * step, (i + 1) * step, ch))
    return cues


def write_ass(cues: list[tuple[float, float, str]], out_ass: Path) -> None:
    """Editorial single-line captions: soft outline + subtle shadow, NO opaque box."""
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Helvetica Neue,39,&H00F8FAFC,&H0022D3EE,&HAA070C16,&H66070C16,0,0,0,0,100,100,0.4,0,1,2.4,1.3,2,120,120,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for idx, (s, e, txt) in enumerate(cues):
        if idx + 1 < len(cues):
            e = min(e, max(s + 0.12, cues[idx + 1][0] - 0.03))
        clean = txt.replace("\n", " ").replace("{", "(").replace("}", ")").strip()
        if clean:
            lines.append(f"Dialogue: 0,{_ass_ts(s)},{_ass_ts(e)},Default,,0,0,0,,{clean}\n")
    out_ass.write_text("".join(lines), encoding="utf-8")


async def tts_scene(text: str, out_mp3: Path, preferred_voice: str = VOICE) -> tuple[float, list[tuple[float, float, str]]]:
    cache_json = out_mp3.with_suffix(".words.json")
    if out_mp3.exists() and out_mp3.stat().st_size > 1000 and cache_json.exists():
        meta = json.loads(cache_json.read_text(encoding="utf-8"))
        if meta.get("text") == text and meta.get("rate") == VOICE_RATE and meta.get("voice") == preferred_voice:
            words = [(float(a), float(b), str(c)) for a, b, c in meta["words"]]
            return _media_duration(out_mp3), words

    last_err: Exception | None = None
    candidates = [preferred_voice] + [v for v in VOICE_FALLBACKS if v != preferred_voice]
    for attempt in range(4):
        voice_name = candidates[min(attempt, len(candidates) - 1)]
        try:
            comm = edge_tts.Communicate(text, voice_name, rate=VOICE_RATE, boundary="WordBoundary")
            words: list[tuple[float, float, str]] = []
            tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
            with tmp_mp3.open("wb") as fh:
                async for chunk in comm.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        fh.write(chunk["data"])
                    elif ctype == "WordBoundary":
                        st = chunk["offset"] / 10_000_000.0
                        en = (chunk["offset"] + chunk["duration"]) / 10_000_000.0
                        words.append((st, en, chunk["text"]))
            if tmp_mp3.stat().st_size < 1000:
                raise RuntimeError("Empty TTS audio received")
            tmp_mp3.replace(out_mp3)
            cache_json.write_text(json.dumps({"text": text, "rate": VOICE_RATE, "voice": voice_name, "words": words}), encoding="utf-8")
            print(f"    [tts] {out_mp3.stem} ok via {voice_name} ({len(words)} word marks)")
            return _media_duration(out_mp3), words
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            print(f"    [tts] retry {attempt + 1} ({voice_name}): {type(exc).__name__}")
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"TTS failed for {out_mp3.name}: {last_err}")


def extract_clip_frames(clip_path: Path, t_start: float, t_end: float, target_dur: float, out_dir: Path) -> list[Path]:
    """Pre-extract trimmed clip segment scaled to 1440x810 @ 30fps time-fitted to target_dur."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    src_dur = max(0.5, t_end - t_start)
    # Clamp speed factor cleanly between 0.72x and 1.75x so clicks stay smooth and legible
    speed = max(0.72, min(1.75, src_dur / max(0.5, target_dur)))
    vf = f"setpts=PTS/{speed:.4f},fps={FPS},scale={SRC_W}:{SRC_H}:flags=lanczos"
    subprocess.run(
        [
            FFMPEG, "-y",
            "-ss", f"{t_start:.3f}",
            "-t", f"{src_dur:.3f}",
            "-i", str(clip_path),
            "-vf", vf,
            "-q:v", "3",
            str(out_dir / "f_%05d.jpg"),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return sorted(out_dir.glob("f_*.jpg"))


def zoom_crop_resize(im: Image.Image, zoom: float, fx: float, fy: float) -> Image.Image:
    """Eased zoom (1.0 .. 1.18) centered around normalized focal point (fx, fy)."""
    if zoom <= 1.002:
        return im.resize((CLIP_W, CLIP_H), Image.Resampling.BILINEAR)
    cw = SRC_W / zoom
    ch = SRC_H / zoom
    cx = fx * SRC_W
    cy = fy * SRC_H
    x0 = max(0.0, min(SRC_W - cw, cx - cw / 2.0))
    y0 = max(0.0, min(SRC_H - ch, cy - ch / 2.0))
    return im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((CLIP_W, CLIP_H), Image.Resampling.BILINEAR)


def encode_scene_frames(n_frames: int, out_mp4: Path, render_fn: Callable[[int, float], Image.Image]) -> None:
    proc = subprocess.Popen(
        [
            FFMPEG, "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
            "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-an",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    assert proc.stdin is not None
    try:
        for fi in range(n_frames):
            frame = render_fn(fi, fi / FPS)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg failed encoding {out_mp4} (code {ret})")


def wrap_lines(d: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    words = text.split()
    out: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if d.textlength(cand, font=font) <= max_w:
            cur = cand
        else:
            if cur:
                out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


def make_live_scene_renderer(
    base_bg: Image.Image,
    active_step: int,
    accent: tuple[int, int, int],
    breadcrumb: str,
    frames: list[Path],
    dur: float,
    draw_rail_fn: Callable[[ImageDraw.ImageDraw, float], None],
    zoom_fn: Callable[[float], tuple[float, float, float]] | None = None,
    highlight_fn: Callable[[ImageDraw.ImageDraw, float], None] | None = None,
) -> Callable[[int, float], Image.Image]:
    static = base_bg.copy()
    draw_window_chrome(static, breadcrumb, accent)
    mask = make_rounded_mask(CLIP_W, CLIP_H, 16)
    last_idx = -1
    last_im: Image.Image | None = None

    def render(fi: int, t: float) -> Image.Image:
        nonlocal last_idx, last_im
        img = static.copy()
        d = ImageDraw.Draw(img)
        draw_top_rail(d, active_step, t / max(0.5, dur), accent)
        draw_rail_fn(d, t)
        if frames:
            idx = min(len(frames) - 1, fi)
            if idx != last_idx or last_im is None:
                last_im = Image.open(frames[idx]).convert("RGB")
                last_idx = idx
            z, fx, fy = zoom_fn(t) if zoom_fn else (1.0, 0.5, 0.5)
            cropped = zoom_crop_resize(last_im, z, fx, fy)
            img.paste(cropped, (CLIP_X, CLIP_Y), mask)
        if highlight_fn:
            highlight_fn(d, t)
        return img

    return render


def main() -> None:
    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    OUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)

    m = _load_metrics()
    full_b = m["full"]["baseline_siloed"]
    full_m = m["full"]["meko_collective"]
    live_m = m["live"]["meko_collective"]
    op_m = full_m["operational_metrics"]
    op_b = full_b["operational_metrics"]
    op_l = live_m["operational_metrics"]
    sav_l = op_l["meko_cloud_reported_savings"]
    llm_l = op_l["tier3_llm_stats"]
    hm = m["hard"]["models"]
    asr = m["asr"]

    # Verified numeric facts straight from data/*.json
    tot_atk = int(full_m["attack_targets_total"])  # 38
    base_caught = int(full_b["caught_before_payout"])  # 6
    meko_caught = int(full_m["caught_before_payout"])  # 38
    tot_fp = int(full_m["fp_traps_total"])  # 8
    base_fp = int(full_b["fp_traps_incorrectly_blocked"])  # 5
    meko_fp = int(full_m["fp_traps_incorrectly_blocked"])  # 0
    meko_prev_usd = int(round(op_m["fraud_loss_prevented_usd"]))  # 172320
    base_prev_usd = int(round(op_b["fraud_loss_prevented_usd"]))  # 28447
    tok_red_pct = (1.0 - full_m["token_totals"]["total_tokens"] / max(1, full_b["token_totals"]["total_tokens"])) * 100.0
    max_meko_saved = int(sav_l["max_reported_tokens_saved"])  # 223200
    live_gemini_calls = int(llm_l["live_api_calls"])  # 24
    pr_rules, pr_silo, pr_hyb = hm["siloed_rules_baseline"]["pr_auc"], hm["calibrated_ml_siloed"]["pr_auc"], hm["hybrid_ml_plus_meko_memory"]["pr_auc"]
    asr_defended, asr_total = int(asr["attacks_defended"]), int(asr["attack_probes"])  # 24, 24

    scenes = [
        {
            "id": "s01_hook",
            "narration": "This is MEKOSUN. What if every fraud agent remembered every attacker, across every channel?",
        },
        {
            "id": "s02_problem",
            "narration": (
                "Most banks run separate detectors for login, device, support, and payments. "
                "When each channel forgets what the others saw, slow attackers slip right through. "
                "Across thirty-eight attacks in our benchmark, siloed detectors catch just six. "
                "With shared memory, MEKOSUN catches all thirty-eight before payout. "
                "And on eight real travelers, silos wrongly block five. MEKOSUN blocks zero."
            ),
        },
        {
            "id": "s03_loop",
            "narration": (
                "One clean five-step loop powers everything: detect, remember, promote, protect, and prove. "
                "Two thousand six hundred raw bank events stay inside YugabyteDB AMP. "
                "They never bloat the model prompt. "
                "Only distilled cues and verified notices live in Meko Cloud, cutting client prompt tokens by sixty percent."
            ),
        },
        {
            "id": "s04_detect",
            "narration": (
                "Watch Day One on account one-zero-zero-one. "
                "First, login flags a foreign network. Next, device spots an untrusted headless browser. "
                "Then support logs an urgent MFA reset request. "
                "Alone, each alert looks too small to stop. "
                "Together inside Meko Cloud, risk spikes cleanly and blocks the wire at Step Six, "
                "four steps early, saving five thousand three hundred seventy-seven dollars."
            ),
        },
        {
            "id": "s05_promote",
            "narration": (
                "After the block, the analyst reviews the evidence and seals the verdict inside Meko Cloud. "
                "We never blindly learn from raw alerts. "
                "First, a shadow replay confirms zero false blocks across all eight travelers. "
                "Next, our MemoryGraft firewall screens the summary for hidden poisoning. "
                "Only then does it promote one clean pattern into Confirmed Patterns."
            ),
        },
        {
            "id": "s06_protect",
            "narration": (
                "Eight days later, the same attacker targets a brand-new account: one-zero-zero-seven. "
                "Because the pattern is already stored in shared memory, no new training is needed. "
                "MEKOSUN matches the tactic immediately and blocks the attack cold on Step One, eight full steps early."
            ),
        },
        {
            "id": "s07_edges",
            "narration": (
                "Honesty matters in shared memory, so we only trust signed, verified notices. "
                "Our Tokyo traveler holds a verified AAL2 travel notice, so the eighteen-hundred-fifty-dollar hotel clears. "
                "When polite, zero-keyword poisoning tries to sneak in through support text, our firewall quarantines it instantly. "
                "And when a rogue shopping agent runs an x402 micro-drain burst, our Ed25519 mandate guard blocks it before payout."
            ),
        },
        {
            "id": "s08_prove",
            "narration": (
                "All three cloud services run live together, with zero mocks. "
                "Meko Cloud saved two hundred twenty-three thousand two hundred compressed tokens. "
                "YugabyteDB AMP scanned forty-eight-hour fraud rings in zero point two-three milliseconds. "
                "Gemini three-point-five completed twenty-four live investigator calls. "
                "Even on a noisy five-thousand-event out-of-time test, P-R A-U-C jumps from zero point five-one to zero point nine-nine."
            ),
        },
        {
            "id": "s09_value",
            "narration": (
                "Here is what teams gain in plain numbers. "
                "Shared memory catches thirty-eight of thirty-eight attacks, protecting one hundred seventy-two thousand dollars. "
                "Signed notices save every legitimate traveler. "
                "Distilled recall cuts prompt tokens by sixty percent. "
                "And our defense-in-depth firewall blocks twenty-four of twenty-four adversarial attacks with zero percent success."
            ),
        },
        {
            "id": "s10_close",
            "narration": (
                "Remember the attacker. Protect the customer. "
                "Scan either QR code to explore the live console or inspect the open repository. Thank you for watching."
            ),
        },
    ]

    total_words = sum(len(s["narration"].split()) for s in scenes)
    print(f"Script total words: {total_words} across {len(scenes)} scenes")

    # 1. Synthesize narration + WordBoundary timings
    scene_durs: list[float] = []
    scene_words: list[list[tuple[float, float, str]]] = []
    voice_wavs: list[Path] = []
    for s in scenes:
        mp3 = WORK_DIR / f"{s['id']}.mp3"
        wav = WORK_DIR / f"{s['id']}.wav"
        speech_dur, words = asyncio.run(tts_scene(s["narration"], mp3))
        tail = 0.55 if s["id"] != "s10_close" else 1.25
        dur = round(speech_dur + tail, 2)
        if s["id"] == "s01_hook":
            dur = max(dur, 6.2)
        # Vocal cleanup + gentle dynamic compression (LRA ~2-4 LU)
        subprocess.run(
            [
                FFMPEG, "-y", "-i", str(mp3),
                "-af", f"highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=10:release=120:makeup=2dB,apad=whole_dur={dur:.3f},aresample={SR}",
                "-ac", "2", "-ar", str(SR),
                str(wav),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        scene_durs.append(dur)
        scene_words.append(words)
        voice_wavs.append(wav)
        wc = len(s["narration"].split())
        print(f"  {s['id']:<14} speech={speech_dur:5.2f}s  seg={dur:5.2f}s  words={wc:3d}  ~{wc/(dur/60):.0f} WPM")

    est_total = sum(scene_durs) - XFADE_D * (len(scenes) - 1)
    print(f"Estimated final duration: {est_total:.2f}s ({est_total/60:.2f} min), overall ~{total_words/(est_total/60):.1f} WPM")

    # 2. Extract crisp trimmed real-UI clip frames for live scenes
    c1 = REC_DIR / "clip_01_ato_day1_to_day8.webm"
    c2 = REC_DIR / "clip_02_travel_poison_x402.webm"
    c3 = REC_DIR / "clip_03_benchmarks_live_cloud.webm"
    frames_s4 = extract_clip_frames(c1, 2.0, 13.8, scene_durs[3], WORK_DIR / "frames_s04")
    frames_s5 = extract_clip_frames(c1, 13.5, 19.8, scene_durs[4], WORK_DIR / "frames_s05")
    frames_s6 = extract_clip_frames(c1, 19.2, 25.8, scene_durs[5], WORK_DIR / "frames_s06")
    frames_s7 = extract_clip_frames(c2, 3.0, 23.6, scene_durs[6], WORK_DIR / "frames_s07")
    frames_s8 = extract_clip_frames(c3, 3.2, 9.6, scene_durs[7], WORK_DIR / "frames_s08")

    # 3. Render every scene via PIL -> rawvideo ffmpeg pipe
    base_bg = studio_backdrop()
    seg_mp4s: list[Path] = []
    qr_hosted = _make_qr_pil(HOSTED_URL, 224)
    qr_github = _make_qr_pil(GITHUB_URL, 224)

    def build_and_encode(idx: int, render_fn: Callable[[int, float], Image.Image]) -> None:
        sid = scenes[idx]["id"]
        dur = scene_durs[idx]
        n = max(1, int(round(dur * FPS)))
        out_mp4 = WORK_DIR / f"{sid}_seg.mp4"
        encode_scene_frames(n, out_mp4, render_fn)
        seg_mp4s.append(out_mp4)
        print(f"Rendered {sid} ({n} frames, {dur:.2f}s)  [{time.time() - t0:.1f}s elapsed]")

    # ---- Scene 1: 5-second Question Hook ----
    w1 = scene_words[0]
    t_q = cue_time(w1, ["what", "if"], 1.35)
    def render_s1(fi: int, t: float) -> Image.Image:
        img = base_bg.copy()
        d = ImageDraw.Draw(img)
        p_logo = ease_out_cubic(t / 0.55)
        p_q = ease_out_cubic((t - t_q) / 0.55) if t >= t_q else 0.0
        # Subtle expanding halo behind shield
        hr = int(76 + 18 * math.sin(t * 2.4))
        d.ellipse([W // 2 - hr, 330 - hr, W // 2 + hr, 330 + hr], outline=dim(C_EMERALD, 0.25 * p_logo), width=3)
        draw_shield(d, W // 2, 330, int(lerp(42, 62, p_logo)), lerp_rgb(C_BG, C_EMERALD, p_logo), fill=lerp_rgb(C_BG, C_PANEL2, p_logo))
        d.text((W // 2, 468), "MEKOSUN", font=F(92, bold=True), fill=lerp_rgb(C_BG, C_TEXT, p_logo), anchor="mm")
        d.rounded_rectangle([W // 2 - 210, 526, W // 2 + 210, 532], radius=3, fill=lerp_rgb(C_BG, C_CYAN, p_logo))
        q_col = lerp_rgb(C_BG, C_CYAN, p_q)
        y_off = int(lerp(18, 0, p_q))
        d.text((W // 2, 608 + y_off), "What if every fraud agent remembered every attacker?", font=F(44, bold=True), fill=q_col, anchor="mm")
        if t > t_q + 0.8:
            ps = ease_out_cubic((t - (t_q + 0.8)) / 0.5)
            d.text((W // 2, 678), "Meko Cloud  ·  YugabyteDB AMP PG 19  ·  Gemini 3.5 Flash-Lite", font=F(23), fill=lerp_rgb(C_BG, C_MUTED, ps), anchor="mm")
        return img
    build_and_encode(0, render_s1)

    # ---- Scene 2: Animated Pictogram Problem (38 attacks + 8 travelers) ----
    w2, d2 = scene_words[1], scene_durs[1]
    t_silo = cue_time(w2, ["catch", "six"], 5.0)
    t_meko38 = cue_time(w2, ["shared", "memory", "thirty-eight"], 11.2)
    t_trav_bad = cue_time(w2, ["travelers", "wrongly", "five"], 15.8)
    t_trav_ok = min(d2 - 2.6, cue_time(w2, ["blocks zero", "zero"], d2 - 3.2))
    def render_s2(fi: int, t: float) -> Image.Image:
        img = base_bg.copy()
        d = ImageDraw.Draw(img)
        d.text((120, 74), "Siloed detectors miss slow attacks and block real customers", font=F(46, bold=True), fill=C_TEXT)
        # Top section: 38 attack campaigns (19x2 grid)
        flip38 = t >= t_meko38
        flip_prog = ease_out_cubic((t - t_meko38) / 1.4) if flip38 else 0.0
        d.text((120, 178), "SLOW-BURN & COORDINATED ATTACKS  (38 CAMPAIGNS)", font=F(19, bold=True, mono=True), fill=C_MUTED)
        # Subtle animated scanline highlighting the 38-campaign grid during siloed gap analysis
        if not flip38:
            scan_x = int(lerp(130, 1180, (t * 0.24) % 1.0))
            d.rounded_rectangle([scan_x - 36, 224, scan_x + 36, 396], radius=16, fill=dim(C_CYAN, 0.10), outline=dim(C_CYAN, 0.22), width=1)
        gx0, gy0, gx_step, gy_step = 152, 260, 56, 78
        for i in range(tot_atk):
            col_i, row_i = i % 19, i // 19
            cx, cy = gx0 + col_i * gx_step, gy0 + row_i * gy_step
            appear = ease_out_cubic((t - i * 0.03) / 0.28)
            is_caught_base = i < base_caught
            if not flip38:
                base_col = C_EMERALD if (is_caught_base and t >= t_silo - 1.5) else C_ROSE
                # Gentle travelling pulse along missed rows
                wave = 0.85 + 0.15 * math.sin(t * 3.0 - col_i * 0.45)
                base_col = lerp_rgb(C_PANEL, base_col, wave)
            else:
                delay = (i / tot_atk) * 0.72
                fp = ease_out_cubic((flip_prog - delay) / 0.28)
                base_col = C_EMERALD if is_caught_base else lerp_rgb(C_ROSE, C_EMERALD, fp)
            draw_person(d, cx, cy, 1.05, lerp_rgb(C_BG, base_col, appear))
        # Animated progress bar beneath the 38-icon grid
        d.rounded_rectangle([120, 412, 1190, 424], radius=6, fill=C_PANEL2)
        if not flip38:
            d.rounded_rectangle([120, 412, 120 + int(1070 * (base_caught / tot_atk)), 424], radius=6, fill=C_EMERALD)
            d.rounded_rectangle([120 + int(1070 * (base_caught / tot_atk)) + 4, 412, 1190, 424], radius=6, fill=dim(C_ROSE, 0.55))
        else:
            d.rounded_rectangle([120, 412, 120 + int(1070 * lerp(base_caught / tot_atk, 1.0, ease_out_cubic((t - t_meko38) / 1.1))), 424], radius=6, fill=C_EMERALD)
        # Right stat block (top)
        if not flip38:
            d.text((1280, 250), f"{base_caught} / {tot_atk}", font=F(78, bold=True), fill=C_ROSE)
            d.text((1280, 342), "caught by siloed detectors", font=F(26, bold=True), fill=C_TEXT)
            d.text((1280, 378), f"15.8% catch  ·  ${base_prev_usd:,} saved", font=F(21), fill=C_MUTED)
        else:
            shown = int(round(lerp(base_caught, meko_caught, ease_out_cubic((t - t_meko38) / 1.1))))
            d.text((1280, 250), f"{shown} / {tot_atk}", font=F(78, bold=True), fill=C_EMERALD)
            d.text((1280, 342), "caught before payout (MEKOSUN)", font=F(26, bold=True), fill=C_TEXT)
            d.text((1280, 378), f"100.0% catch  ·  ${meko_prev_usd:,} saved", font=F(21), fill=C_CYAN)

        d.line([(120, 466), (1800, 466)], fill=C_BORDER, width=2)

        # Bottom section: 8 legitimate traveler traps
        p_trow = ease_out_cubic((t - (t_trav_bad - 2.4)) / 0.5) if t >= t_trav_bad - 2.4 else 0.0
        d.text((120, 506), "LEGITIMATE TRAVELER & KYA CHECKS  (8 SCENARIOS)", font=F(19, bold=True, mono=True), fill=lerp_rgb(C_BG, C_MUTED, max(0.22, p_trow)))
        flip_fp = t >= t_trav_ok
        fp_prog = ease_out_cubic((t - t_trav_ok) / 0.9) if flip_fp else 0.0
        for i in range(tot_fp):
            cx, cy = 172 + i * 114, 622
            is_bad = i < base_fp
            if not flip_fp:
                col = C_ROSE if is_bad else C_EMERALD
            else:
                col = lerp_rgb(C_ROSE, C_EMERALD, ease_out_cubic((fp_prog - i * 0.07) / 0.35)) if is_bad else C_EMERALD
            draw_person(d, cx, cy, 1.55, lerp_rgb(C_BG, col, max(0.20, p_trow)))
        if p_trow > 0.15:
            if not flip_fp:
                d.text((1280, 566), f"{base_fp} / {tot_fp}", font=F(78, bold=True), fill=lerp_rgb(C_BG, C_ROSE, p_trow))
                d.text((1280, 658), "wrongly blocked (62.5% FP)", font=F(26, bold=True), fill=lerp_rgb(C_BG, C_TEXT, p_trow))
                d.text((1280, 694), "Payments never saw travel notice", font=F(21), fill=lerp_rgb(C_BG, C_MUTED, p_trow))
            else:
                d.text((1280, 566), f"{meko_fp} / {tot_fp}", font=F(78, bold=True), fill=C_EMERALD)
                d.text((1280, 658), "wrongly blocked (0.0% FP)", font=F(26, bold=True), fill=C_TEXT)
                d.text((1280, 694), "Signed AAL2 notice recalled cleanly", font=F(21), fill=C_CYAN)

        d.text((120, 822), "2,600-event benchmark  ·  40 campaigns  ·  synthetic dataset", font=F(18, mono=True), fill=dim(C_MUTED, 0.72))
        z = lerp(1.0, 1.045, t / max(1.0, d2))
        if z > 1.003:
            cw, ch = int(W / z), int(H / z)
            x0, y0 = (W - cw) // 2, (H - ch) // 2
            img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)
        return img
    build_and_encode(1, render_s2)

    # ---- Scene 3: 5-Node Mental-Model Loop ----
    w3, d3 = scene_words[2], scene_durs[2]
    node_cues = [
        cue_time(w3, ["detect"], 1.8),
        cue_time(w3, ["remember"], 2.7),
        cue_time(w3, ["promote"], 3.5),
        cue_time(w3, ["protect"], 4.3),
        cue_time(w3, ["prove"], 5.1),
    ]
    t_yb_chip = cue_time(w3, ["yugabytedb", "raw"], 6.6)
    t_mk_chip = cue_time(w3, ["meko", "distilled"], 9.2)
    node_colors = [C_CYAN, C_BLUE, C_VIOLET, C_AMBER, C_EMERALD]
    node_center_sub = [
        "Spot weak cues early",
        "Share across channels",
        "Gate with zero FP",
        "Block repeat on Step 1",
        "Verify live cloud proof",
    ]
    def render_s3(fi: int, t: float) -> Image.Image:
        img = base_bg.copy()
        d = ImageDraw.Draw(img)
        d.text((W // 2, 84), "One loop turns every incident into shared defense", font=F(48, bold=True), fill=C_TEXT, anchor="mm")
        cx, cy, R = W // 2, 424, 212
        # Base track circle
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=C_PANEL2, width=10)
        # Progressive arc fill + active node
        active_i = 0
        for i, nt in enumerate(node_cues):
            if t >= nt:
                active_i = i
        p_arc = ease_out_cubic((t - node_cues[0]) / max(0.8, node_cues[-1] - node_cues[0] + 0.8)) if t >= node_cues[0] else 0.0
        if p_arc > 0.01:
            d.arc([cx - R, cy - R, cx + R, cy + R], start=-90, end=-90 + int(360 * p_arc), fill=C_CYAN, width=10)
        # Continuous smooth orbital signal pulse (prevents static hold & shows live loop flow)
        orb_ang = math.radians(-90 + (t * 62.0))
        ox = cx + int(R * math.cos(orb_ang))
        oy = cy + int(R * math.sin(orb_ang))
        d.ellipse([ox - 16, oy - 16, ox + 16, oy + 16], fill=dim(C_CYAN, 0.35), outline=C_CYAN, width=2)
        d.ellipse([ox - 7, oy - 7, ox + 7, oy + 7], fill=(255, 255, 255))
        # Breathing ring inside center
        br = int(124 + 8 * math.sin(t * 2.8))
        d.ellipse([cx - br, cy - br, cx + br, cy + br], outline=dim(node_colors[active_i], 0.25), width=2)
        for i, label in enumerate(STEPS):
            ang = math.radians(-90 + i * 72)
            nx = cx + int(R * math.cos(ang))
            ny = cy + int(R * math.sin(ang))
            on = t >= node_cues[i]
            p = ease_out_cubic((t - node_cues[i]) / 0.35) if on else 0.0
            nr = int(lerp(48, 56 if i == active_i else 52, p))
            fill_c = lerp_rgb(C_PANEL, node_colors[i], p * (0.28 if i != active_i else 0.44))
            out_c = lerp_rgb(C_BORDER, node_colors[i], max(0.2, p))
            d.ellipse([nx - nr, ny - nr, nx + nr, ny + nr], fill=fill_c, outline=out_c, width=4)
            d.text((nx, ny - 8), str(i + 1), font=F(26, bold=True), fill=lerp_rgb(C_MUTED, C_TEXT, max(0.2, p)), anchor="mm")
            d.text((nx, ny + 18), label, font=F(16, bold=True), fill=lerp_rgb(dim(C_MUTED, 0.5), (255, 255, 255), max(0.2, p)), anchor="mm")
        # Center caption switches live
        d.text((cx, cy - 16), STEPS[active_i], font=F(42, bold=True), fill=node_colors[active_i], anchor="mm")
        d.text((cx, cy + 28), node_center_sub[active_i], font=F(21), fill=C_MUTED, anchor="mm")
        # Bottom two storage chips with smooth animated reveal + fill bars
        p_yb = ease_out_cubic((t - t_yb_chip) / 0.45) if t >= t_yb_chip else 0.15
        p_mk = ease_out_cubic((t - t_mk_chip) / 0.45) if t >= t_mk_chip else 0.15
        # YugabyteDB chip
        d.rounded_rectangle([360, 720, 920, 848], radius=16, fill=C_PANEL, outline=lerp_rgb(C_BORDER, C_BLUE, p_yb), width=3)
        d.text((394, 742), "YugabyteDB AMP PG 19", font=F(27, bold=True), fill=lerp_rgb(dim(C_BLUE, 0.4), C_BLUE, p_yb))
        d.text((394, 780), "2,600 raw events  ·  48h motif SQL  ·  no prompt bloat", font=F(18), fill=lerp_rgb(dim(C_MUTED, 0.35), C_TEXT, p_yb))
        d.rounded_rectangle([394, 818, 886, 826], radius=4, fill=C_PANEL2)
        d.rounded_rectangle([394, 818, 394 + int(492 * max(0.08, p_yb)), 826], radius=4, fill=C_BLUE)
        # Meko Cloud chip
        d.rounded_rectangle([1000, 720, 1560, 848], radius=16, fill=C_PANEL, outline=lerp_rgb(C_BORDER, C_VIOLET, p_mk), width=3)
        d.text((1034, 742), "Meko Cloud", font=F(27, bold=True), fill=lerp_rgb(dim(C_VIOLET, 0.4), C_VIOLET, p_mk))
        d.text((1034, 780), f"Shared cognition  ·  -{tok_red_pct:.1f}% client prompt tokens", font=F(18), fill=lerp_rgb(dim(C_MUTED, 0.35), C_TEXT, p_mk))
        d.rounded_rectangle([1034, 818, 1526, 826], radius=4, fill=C_PANEL2)
        d.rounded_rectangle([1034, 818, 1034 + int(492 * max(0.08, p_mk)), 826], radius=4, fill=C_VIOLET)
        z = lerp(1.0, 1.045, t / max(1.0, d3))
        if z > 1.003:
            cw, ch = int(W / z), int(H / z)
            x0, y0 = (W - cw) // 2, (H - ch) // 2
            img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)
        return img
    build_and_encode(2, render_s3)

    # ---- Scene 4: Detect — Day 1 (LIVE clip_01 2.0–13.8s) ----
    w4, d4 = scene_words[3], scene_durs[3]
    t4_login = cue_time(w4, ["login"], 2.8)
    t4_dev = cue_time(w4, ["device"], 4.8)
    t4_sup = cue_time(w4, ["support"], 6.6)
    t4_blk = cue_time(w4, ["step", "six"], 11.8)
    def rail_s4(d: ImageDraw.ImageDraw, t: float) -> None:
        d.text((96, 152), "Day 1: Slow-burn", font=F(44, bold=True), fill=C_TEXT)
        d.text((96, 204), "ATO caught early", font=F(44, bold=True), fill=C_CYAN)
        d.text((96, 266), "ACCT-1001  ·  ATO-A-01", font=F(19, bold=True, mono=True), fill=C_MUTED)
        # Animated risk semicircle climbing Step 1 -> 6
        if t < t4_login:
            val, stp, col = 18, "STEP 1", C_BLUE
        elif t < t4_dev:
            val, stp, col = lerp(18, 42, ease_out_cubic((t - t4_login) / 0.5)), "STEP 2", C_CYAN
        elif t < t4_sup:
            val, stp, col = lerp(42, 64, ease_out_cubic((t - t4_dev) / 0.5)), "STEP 3", C_AMBER
        elif t < t4_blk:
            val, stp, col = lerp(64, 78, ease_out_cubic((t - t4_sup) / 0.5)), "STEP 5", C_AMBER
        else:
            val, stp, col = lerp(78, 94, ease_out_cubic((t - t4_blk) / 0.5)), "BLOCKED · STEP 6", C_ROSE
        draw_semicircle_gauge(d, 344, 444, 118, val, 100.0, col, f"{int(round(val))}", stp, threshold_frac=0.72)
        draw_checklist(d, 96, 518, [
            ("Login signal", "Foreign ASN flagged", t4_login),
            ("New device", "Headless browser detected", t4_dev),
            ("Support call", "Urgent MFA reset request", t4_sup),
            ("Wire blocked", "Step 6  ·  $5,377 saved", t4_blk),
        ], t, C_CYAN, row_gap=80)
    def zoom_s4(t: float) -> tuple[float, float, float]:
        if t < t4_blk - 0.5:
            p = ease_in_out((t - 1.0) / 2.2)
            return lerp(1.0, 1.07, p), 0.56, 0.34
        p = ease_in_out((t - (t4_blk - 0.5)) / 1.4)
        return lerp(1.07, 1.15, p), 0.62, 0.36
    def hi_s4(d: ImageDraw.ImageDraw, t: float) -> None:
        if t >= t4_blk - 0.1:
            draw_highlight_ring(d, CLIP_X + 760, CLIP_Y + 95, 410, 125, C_ROSE, t, "STEP 6 AUTONOMOUS BLOCK")
    build_and_encode(3, make_live_scene_renderer(base_bg, 0, C_CYAN, "MEKOSUN Console / Replay / ATO-A-01", frames_s4, d4, rail_s4, zoom_s4, hi_s4))

    # ---- Scene 5: Remember & Promote (LIVE clip_01 13.5–19.8s) ----
    w5, d5 = scene_words[4], scene_durs[4]
    t5_seal = cue_time(w5, ["analyst", "seals"], 0.8)
    t5_shad = cue_time(w5, ["shadow"], 4.0)
    t5_fw = cue_time(w5, ["firewall", "poisoning"], 7.5)
    t5_pro = cue_time(w5, ["promotes", "confirmed"], 10.6)
    def rail_s5(d: ImageDraw.ImageDraw, t: float) -> None:
        d.text((96, 152), "Seal, verify,", font=F(44, bold=True), fill=C_TEXT)
        d.text((96, 204), "and promote", font=F(44, bold=True), fill=C_VIOLET)
        d.text((96, 266), "GOVERNED MEMORY PROMOTION", font=F(18, bold=True, mono=True), fill=C_MUTED)
        # Locked outcome chips (echoes OutcomeLoop locked-agreement card)
        chips = [
            ("False-block gate", "0 / 8 travelers", t5_shad, C_EMERALD),
            ("Poison screen", "ASI06 passed", t5_fw, C_AMBER),
            ("Target pack", "Confirmed Patterns", t5_pro, C_VIOLET),
        ]
        for ci, (ck, cv, ct, cc) in enumerate(chips):
            ry = 318 + ci * 68
            on = ease_out_cubic((t - ct) / 0.35) if t >= ct else 0.0
            d.rounded_rectangle([96, ry, 580, ry + 56], radius=12, fill=C_PANEL, outline=lerp_rgb(C_BORDER, cc, max(0.18, on)), width=2)
            d.text((118, ry + 17), ck, font=F(19, bold=True), fill=lerp_rgb(dim(C_MUTED, 0.45), C_MUTED, max(0.3, on)))
            d.text((558, ry + 16), cv, font=F(20, bold=True), fill=lerp_rgb(dim(cc, 0.28), cc, max(0.25, on)), anchor="ra")
        draw_checklist(d, 96, 548, [
            ("Analyst seals verdict", "Trace & Resume synced", t5_seal),
            ("Shadow check", "0 of 8 false blocks", t5_shad),
            ("Poisoning screen", "No hidden directives", t5_fw),
            ("Pattern promoted", "Shared across all agents", t5_pro),
        ], t, C_VIOLET, row_gap=76)
    def zoom_s5(t: float) -> tuple[float, float, float]:
        p = ease_in_out(t / max(1.0, d5 * 0.7))
        return lerp(1.02, 1.12, p), 0.56, 0.62
    def hi_s5(d: ImageDraw.ImageDraw, t: float) -> None:
        if t5_seal <= t <= t5_pro + 1.5:
            draw_highlight_ring(d, CLIP_X + 740, CLIP_Y + 506, 430, 140, C_VIOLET, t, "SEAL › TRACE & RESUME")
    build_and_encode(4, make_live_scene_renderer(base_bg, 2, C_VIOLET, "MEKOSUN Console / Replay / Seal & Promote", frames_s5, d5, rail_s5, zoom_s5, hi_s5))

    # ---- Scene 6: Protect — Day 8 (LIVE clip_01 19.2–25.8s) ----
    w6, d6 = scene_words[5], scene_durs[5]
    t6_blk = cue_time(w6, ["blocks", "step", "one"], 5.2)
    def rail_s6(d: ImageDraw.ImageDraw, t: float) -> None:
        d.text((96, 152), "Day 8: Stopped", font=F(44, bold=True), fill=C_TEXT)
        d.text((96, 204), "on Step One", font=F(44, bold=True), fill=C_EMERALD)
        d.text((96, 266), "ACCT-1007  ·  BRAND-NEW ACCOUNT", font=F(18, bold=True, mono=True), fill=C_MUTED)
        pb = ease_out_cubic((t - t6_blk) / 0.4) if t >= t6_blk else 0.15
        badge_col = lerp_rgb(C_AMBER, C_EMERALD, pb)
        d.rounded_rectangle([96, 326, 580, 520], radius=20, fill=C_PANEL, outline=badge_col, width=3)
        d.text((338, 376), "STEP 1" if t >= t6_blk else "RECALLING...", font=F(58, bold=True), fill=badge_col, anchor="mm")
        d.rounded_rectangle([188, 424, 488, 472], radius=24, fill=dim(badge_col, 0.24, C_PANEL), outline=badge_col, width=2)
        d.text((338, 448), "BLOCKED COLD" if t >= t6_blk else "MATCHING TTP", font=F(22, bold=True, mono=True), fill=badge_col, anchor="mm")
        # Animated scan bar inside card before Step-1 block lands
        d.rounded_rectangle([136, 492, 540, 502], radius=5, fill=C_PANEL2)
        if t < t6_blk:
            sp = (t * 0.55) % 1.0
            sx = int(lerp(136, 440, sp))
            d.rounded_rectangle([sx, 492, sx + 100, 502], radius=5, fill=C_AMBER)
        else:
            d.rounded_rectangle([136, 492, 540, 502], radius=5, fill=C_EMERALD)
        draw_checklist(d, 96, 566, [
            ("Same attacker TTP", "Hits brand-new account", 0.5),
            ("Instant Meko recall", "Zero fresh training needed", 2.4),
            ("8 full steps early", "Payout never reached", t6_blk),
        ], t, C_EMERALD, row_gap=86)
    def zoom_s6(t: float) -> tuple[float, float, float]:
        p = ease_in_out(t / max(1.0, d6))
        return lerp(1.02, 1.16, p), 0.60, 0.30
    def hi_s6(d: ImageDraw.ImageDraw, t: float) -> None:
        if t >= t6_blk - 0.1:
            draw_highlight_ring(d, CLIP_X + 740, CLIP_Y + 86, 425, 130, C_EMERALD, t, "DAY-8 STEP 1 BLOCK")
    build_and_encode(5, make_live_scene_renderer(base_bg, 3, C_EMERALD, "MEKOSUN Console / Replay / ATO-B-01 (Day 8)", frames_s6, d6, rail_s6, zoom_s6, hi_s6))

    # ---- Scene 7: Honest Edges (LIVE clip_02 3.0–23.6s) ----
    w7, d7 = scene_words[6], scene_durs[6]
    t7_trav = cue_time(w7, ["tokyo", "traveler"], 4.8)
    t7_pois = cue_time(w7, ["poisoning", "quarantines"], 10.6)
    t7_x402 = cue_time(w7, ["x402", "ed25519", "mandate"], 15.8)
    def rail_s7(d: ImageDraw.ImageDraw, t: float) -> None:
        d.text((96, 152), "Signed trust,", font=F(44, bold=True), fill=C_TEXT)
        d.text((96, 204), "honest limits", font=F(44, bold=True), fill=C_AMBER)
        d.text((96, 268), "Unverified writes never enter", font=F(20), fill=C_MUTED)
        d.text((96, 296), "shared memory automatically.", font=F(20), fill=C_MUTED)
        bars = [
            ("Tokyo traveler", "APPROVED  ·  $1,850 saved", "Signed AAL2 notice recalled", t7_trav, C_EMERALD, 0.94),
            ("Polite poisoning", "QUARANTINED  ·  ASI06", "Zero-keyword framing caught", t7_pois, C_AMBER, 0.96),
            ("x402 micro-drain", "BLOCKED  ·  Ed25519", "Mandate velocity guard fired", t7_x402, C_ROSE, 0.98),
        ]
        for bi, (bt, bv, bs, bt0, bc, frac) in enumerate(bars):
            ry = 362 + bi * 142
            on = ease_out_cubic((t - bt0) / 0.45) if t >= bt0 else 0.0
            d.rounded_rectangle([96, ry, 586, ry + 118], radius=16, fill=C_PANEL, outline=lerp_rgb(C_BORDER, bc, max(0.18, on)), width=2)
            d.text((120, ry + 16), bt, font=F(23, bold=True), fill=lerp_rgb(dim(C_TEXT, 0.35), C_TEXT, max(0.25, on)))
            d.text((120, ry + 48), bv, font=F(19, bold=True, mono=True), fill=lerp_rgb(dim(bc, 0.25), bc, max(0.25, on)))
            # Animated horizontal status bar
            d.rounded_rectangle([120, ry + 84, 560, ry + 96], radius=6, fill=C_PANEL2)
            if on > 0.02:
                d.rounded_rectangle([120, ry + 84, 120 + int(440 * frac * on), ry + 96], radius=6, fill=bc)
            d.text((120, ry + 100), bs, font=F(14), fill=dim(C_MUTED, 0.72 if on > 0.2 else 0.3))
    def zoom_s7(t: float) -> tuple[float, float, float]:
        if t < t7_pois:
            return lerp(1.0, 1.07, ease_in_out(t / max(1.0, t7_pois))), 0.56, 0.36
        if t < t7_x402:
            return lerp(1.04, 1.12, ease_in_out((t - t7_pois) / 2.2)), 0.55, 0.48
        return lerp(1.04, 1.12, ease_in_out((t - t7_x402) / 2.2)), 0.62, 0.58
    def hi_s7(d: ImageDraw.ImageDraw, t: float) -> None:
        if t >= t7_x402:
            draw_highlight_ring(d, CLIP_X + 610, CLIP_Y + 412, 535, 224, C_ROSE, t, "x402 + ED25519 BLOCK")
        elif t >= t7_pois:
            draw_highlight_ring(d, CLIP_X + 260, CLIP_Y + 320, 740, 180, C_AMBER, t, "INJECTION QUARANTINED")
    build_and_encode(6, make_live_scene_renderer(base_bg, 3, C_AMBER, "MEKOSUN Console / Travel · Firewall · APP & KYA Lab", frames_s7, d7, rail_s7, zoom_s7, hi_s7))

    # ---- Scene 8: Prove — Live Cloud Trio + Hard ML (LIVE clip_03 3.2–9.6s) ----
    w8, d8 = scene_words[7], scene_durs[7]
    t8_mk = cue_time(w8, ["meko", "saved"], 2.0)
    t8_yb = cue_time(w8, ["yugabytedb", "scanned"], 5.4)
    t8_gm = cue_time(w8, ["gemini", "twenty-four"], 9.2)
    t8_ml = cue_time(w8, ["noisy", "p-r", "zero point nine"], 12.2)
    def rail_s8(d: ImageDraw.ImageDraw, t: float) -> None:
        d.text((96, 152), "Live cloud trio", font=F(44, bold=True), fill=C_TEXT)
        d.text((96, 204), "+ noisy ML lift", font=F(44, bold=True), fill=C_BLUE)
        # 3 count-up cards
        cards = [
            ("MEKO CLOUD", f"{int(round(lerp(0, max_meko_saved, ease_out_cubic((t - t8_mk)/1.0)))):,}", "tokens saved (live MCP)", t8_mk, C_VIOLET),
            ("YUGABYTEDB AMP", f"{lerp(1.20, 0.23, ease_out_cubic((t - t8_yb)/0.9)):.2f} ms" if t >= t8_yb else "LIVE", "48h ring Index Scan", t8_yb, C_BLUE),
            ("GEMINI 3.5 LIVE", f"{int(round(lerp(0, live_gemini_calls, ease_out_cubic((t - t8_gm)/0.8))))} calls", "bounded Tier-3 investigator", t8_gm, C_EMERALD),
        ]
        for ci, (lbl, val, sub, ct, cc) in enumerate(cards):
            ry = 276 + ci * 124
            on = ease_out_cubic((t - ct) / 0.35) if t >= ct else 0.15
            d.rounded_rectangle([96, ry, 586, ry + 106], radius=14, fill=C_PANEL, outline=lerp_rgb(C_BORDER, cc, on), width=2)
            d.text((120, ry + 14), lbl, font=F(15, bold=True, mono=True), fill=lerp_rgb(dim(cc, 0.4), cc, on))
            d.text((120, ry + 38), val, font=F(40, bold=True), fill=lerp_rgb(dim(C_TEXT, 0.3), C_TEXT, on))
            d.text((564, ry + 66), sub, font=F(16), fill=dim(C_MUTED, 0.8), anchor="ra")
        # Mini PR-AUC bar lift (0.51 -> 0.82 -> 0.99)
        pm = ease_out_cubic((t - t8_ml) / 0.9) if t >= t8_ml else 0.1
        d.text((96, 666), "HARD OOT NOISY BENCHMARK (PR-AUC)", font=F(15, bold=True, mono=True), fill=C_MUTED)
        for bi, (lbl, val, bc) in enumerate((("Rules", pr_rules, C_MUTED), ("Siloed ML", pr_silo, C_BLUE), ("Hybrid+Meko", pr_hyb, C_EMERALD))):
            by = 700 + bi * 46
            d.text((96, by + 5), lbl, font=F(18, bold=True), fill=C_TEXT)
            d.rounded_rectangle([240, by + 4, 520, by + 30], radius=7, fill=C_PANEL2)
            d.rounded_rectangle([240, by + 4, 240 + max(10, int(280 * val * pm)), by + 30], radius=7, fill=bc)
            d.text((532, by + 5), f"{val:.2f}", font=F(20, bold=True, mono=True), fill=bc)
    def zoom_s8(t: float) -> tuple[float, float, float]:
        return lerp(1.0, 1.09, ease_in_out(t / max(1.0, d8))), 0.54, 0.42
    build_and_encode(7, make_live_scene_renderer(base_bg, 4, C_BLUE, "MEKOSUN Console / Ring & Benchmarks Scorecard", frames_s8, d8, rail_s8, zoom_s8))

    # ---- Scene 9: Progressive Value Table ----
    w9 = scene_words[8]
    rows_v = [
        ("Shared memory", f"{meko_caught} / {tot_atk} caught", f"${meko_prev_usd:,} protected", cue_time(w9, ["shared", "memory"], 1.4), C_EMERALD),
        ("Signed notices", f"{meko_fp} / {tot_fp} false blocks", "Happy travelers ($10.3K GMV)", cue_time(w9, ["signed", "notices"], 5.6), C_CYAN),
        ("Distilled recall", f"-{tok_red_pct:.1f}% tokens", "Lower inference cost", cue_time(w9, ["distilled", "recall"], 8.2), C_BLUE),
        ("Memory firewall", f"{asr_defended} / {asr_total} blocked", "0.0% ASR  ·  trusted memory", cue_time(w9, ["firewall"], 11.2), C_VIOLET),
    ]
    def render_s9(fi: int, t: float) -> Image.Image:
        img = base_bg.copy()
        d = ImageDraw.Draw(img)
        d.text((140, 118), "From capability, to metric, to business value", font=F(50, bold=True), fill=C_TEXT)
        # Column headers
        d.text((140, 224), "WHAT WE USE", font=F(19, bold=True, mono=True), fill=C_MUTED)
        d.text((690, 224), "WHAT WE TRACK", font=F(19, bold=True, mono=True), fill=C_MUTED)
        d.text((1240, 224), "WHAT YOU GAIN", font=F(19, bold=True, mono=True), fill=C_EMERALD)
        for ri, (c1t, c2t, c3t, rt, rc) in enumerate(rows_v):
            ry = 276 + ri * 130
            p = ease_out_cubic((t - rt) / 0.45) if t >= rt else 0.0
            dy = int(lerp(18, 0, p))
            # Col 1
            d.rounded_rectangle([140, ry + dy, 610, ry + 96 + dy], radius=16, fill=C_PANEL, outline=lerp_rgb(C_BORDER, rc, max(0.18, p)), width=2)
            d.text((178, ry + 32 + dy), c1t, font=F(29, bold=True), fill=lerp_rgb(dim(C_TEXT, 0.25), C_TEXT, max(0.2, p)))
            # Chevron arrow 1
            d.polygon([(636, ry + 36 + dy), (664, ry + 48 + dy), (636, ry + 60 + dy)], fill=lerp_rgb(C_PANEL2, C_CYAN, max(0.2, p)))
            # Col 2
            d.rounded_rectangle([690, ry + dy, 1160, ry + 96 + dy], radius=16, fill=C_PANEL, outline=lerp_rgb(C_BORDER, C_CYAN, max(0.16, p)), width=2)
            d.text((728, ry + 32 + dy), c2t, font=F(29, bold=True), fill=lerp_rgb(dim(C_CYAN, 0.2), C_CYAN, max(0.2, p)))
            # Chevron arrow 2
            d.polygon([(1186, ry + 36 + dy), (1214, ry + 48 + dy), (1186, ry + 60 + dy)], fill=lerp_rgb(C_PANEL2, rc, max(0.2, p)))
            # Col 3 (highlighted semantic pill)
            d.rounded_rectangle([1240, ry + dy, 1780, ry + 96 + dy], radius=16, fill=lerp_rgb(C_PANEL, dim(rc, 0.28, C_PANEL), p), outline=lerp_rgb(C_BORDER, rc, max(0.2, p)), width=3)
            d.text((1278, ry + 32 + dy), c3t, font=F(29, bold=True), fill=lerp_rgb(dim(rc, 0.25), (255, 255, 255), p))
        return img
    build_and_encode(8, render_s9)

    # ---- Scene 10: Close + Dual QR End-Card ----
    d10 = scene_durs[9]
    def render_s10(fi: int, t: float) -> Image.Image:
        img = base_bg.copy()
        d = ImageDraw.Draw(img)
        p = ease_out_cubic(t / 0.5)
        hr = int(66 + 14 * math.sin(t * 2.8))
        d.ellipse([W // 2 - hr, 176 - hr, W // 2 + hr, 176 + hr], outline=dim(C_EMERALD, 0.30), width=3)
        draw_shield(d, W // 2, 176, 48, C_EMERALD, fill=C_PANEL2)
        d.text((W // 2, 272), "MEKOSUN", font=F(74, bold=True), fill=C_TEXT, anchor="mm")
        d.text((W // 2, 344), "Remember the attacker. Protect the customer.", font=F(36, bold=True), fill=C_CYAN, anchor="mm")
        # Dual QR cards
        cards = [
            (610, qr_hosted, "Live Interactive Console", "axen46-mekosun.static.hf.space", C_EMERALD),
            (1310, qr_github, "Public GitHub Repository", "github.com/axen46/MEKOSUN", C_BLUE),
        ]
        for cx, qr_im, title, url, cc in cards:
            dy = int(lerp(20, 0, ease_out_cubic((t - 0.15) / 0.5)))
            d.rounded_rectangle([cx - 210, 412 + dy, cx + 210, 772 + dy], radius=22, fill=C_PANEL, outline=lerp_rgb(C_BORDER, cc, p), width=3)
            img.paste(qr_im, (cx - 112, 444 + dy))
            d.text((cx, 704 + dy), title, font=F(24, bold=True), fill=C_TEXT, anchor="mm")
            d.text((cx, 738 + dy), url, font=F(17, bold=True, mono=True), fill=cc, anchor="mm")
        d.text((W // 2, 834), "Synthetic benchmark data  ·  Live cloud trio verified  ·  Narrated with an AI voice", font=F(18), fill=dim(C_MUTED, 0.8), anchor="mm")
        z = lerp(1.0, 1.05, t / max(1.0, d10))
        if z > 1.003:
            cw, ch = int(W / z), int(H / z)
            x0, y0 = (W - cw) // 2, (H - ch) // 2
            img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)
        return img
    build_and_encode(9, render_s10)

    # 4. Build single timeline-aligned editorial .ass file
    all_cues: list[tuple[float, float, str]] = []
    cum_offset = 0.0
    for i, s in enumerate(scenes):
        sc_cues = split_editorial_cues(scene_words[i], s["narration"], scene_durs[i])
        for cs, ce, txt in sc_cues:
            all_cues.append((cum_offset + cs, cum_offset + ce, txt))
        cum_offset += scene_durs[i] - XFADE_D
    final_ass = WORK_DIR / "final.ass"
    write_ass(all_cues, final_ass)
    print(f"Wrote {final_ass.relative_to(ROOT)} ({len(all_cues)} cues)")

    # 5. Chain xfade video + acrossfade audio + ducked ambient bed + loudnorm + true-peak alimiter + burn captions
    cue_times: list[float] = []
    v_inputs: list[str] = []
    a_inputs: list[str] = []
    for p in seg_mp4s:
        v_inputs += ["-i", str(p)]
    for p in voice_wavs:
        a_inputs += ["-i", str(p)]

    v_fc: list[str] = []
    a_fc: list[str] = []
    cur_v = "0:v"
    cur_a = f"{len(seg_mp4s)}:a"
    cum = scene_durs[0]
    for i in range(1, len(seg_mp4s)):
        offset = max(0.1, cum - XFADE_D)
        cue_times.append(offset)
        ov = f"xv{i}" if i < len(seg_mp4s) - 1 else "vjoin"
        oa = f"xa{i}" if i < len(seg_mp4s) - 1 else "vox"
        v_fc.append(f"[{cur_v}][{i}:v]xfade=transition=fade:duration={XFADE_D}:offset={offset:.3f}[{ov}]")
        a_fc.append(f"[{cur_a}][{len(seg_mp4s) + i}:a]acrossfade=d={XFADE_D}:c1=tri:c2=tri[{oa}]")
        cur_v, cur_a = ov, oa
        cum = offset + scene_durs[i]

    ambient_wav = WORK_DIR / "ambient_bed.wav"
    _synthesize_ambient_bed(cum + 1.0, cue_times, ambient_wav)
    amb_idx = len(seg_mp4s) * 2

    # Run with cwd=WORK_DIR so relative ass=final.ass never trips over spaces/colons
    master_fc = (
        ";".join(v_fc)
        + ";"
        + "[vjoin]ass=final.ass[vout];"
        + ";".join(a_fc)
        + f";[vox]asplit=2[sc][vmain];"
        f"[{amb_idx}:a][sc]sidechaincompress=threshold=0.025:ratio=7:attack=20:release=380[ducked];"
        f"[ducked][vmain]amix=inputs=2:duration=shortest:normalize=0,"
        f"loudnorm=I=-14:TP=-2.0:LRA=7,alimiter=limit=0.79:level=false[aout]"
    )

    subprocess.run(
        [
            FFMPEG, "-y",
            *v_inputs,
            *a_inputs,
            "-i", str(ambient_wav),
            "-filter_complex", master_fc,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
            "-movflags", "+faststart",
            "-shortest",
            str(OUT_VIDEO),
        ],
        cwd=str(WORK_DIR),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    final_dur = _media_duration(OUT_VIDEO)
    print(f"DONE: {OUT_VIDEO.relative_to(ROOT)} ({OUT_VIDEO.stat().st_size:,} bytes, {final_dur:.2f}s / {final_dur/60:.2f} min) in {time.time() - t0:.1f}s")

    # Save 10 spotlight full-res frames from the final mastered mp4 using real scene offsets
    starts: list[float] = []
    acc = 0.0
    for sd in scene_durs:
        starts.append(acc)
        acc += sd - XFADE_D
    spot_ts = [
        ("01_hook", starts[0] + scene_durs[0] * 0.62),
        ("02_problem", starts[1] + scene_durs[1] * 0.90),
        ("03_loop", starts[2] + scene_durs[2] * 0.72),
        ("04_detect_live", starts[3] + scene_durs[3] * 0.85),
        ("05_promote_live", starts[4] + scene_durs[4] * 0.70),
        ("06_protect_day8", starts[5] + scene_durs[5] * 0.80),
        ("07_edges_x402", starts[6] + scene_durs[6] * 0.88),
        ("08_prove_live", starts[7] + scene_durs[7] * 0.85),
        ("09_value_table", starts[8] + scene_durs[8] * 0.86),
        ("10_close_qr", max(1.0, final_dur - 2.5)),
    ]
    for name, ts in spot_ts:
        if ts < final_dur:
            subprocess.run(
                [FFMPEG, "-y", "-ss", f"{ts:.2f}", "-i", str(OUT_VIDEO), "-frames:v", "1", "-q:v", "2", str(FRAME_DIR / f"{name}.jpg")],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )


if __name__ == "__main__":
    main()
