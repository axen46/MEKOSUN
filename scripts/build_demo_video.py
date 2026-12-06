#!/usr/bin/env python3
"""Produce 1920x1080 30fps narrated enterprise demo video for MEKOSUN ContextCon Challenge 03."""

from __future__ import annotations

import asyncio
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
WORK_DIR = Path(
    "/Users/apratimsarkar/.gemini/antigravity/brain/f1dc2c28-45d8-4db4-99a2-06df5bddf4d8/scratch/video_build"
)
FRAME_CHECK_DIR = WORK_DIR / "check_frames"

REC3 = Path(
    "/Users/apratimsarkar/.gemini/antigravity/brain/b6d274d9-f24f-4103-a0b7-3eb084b7af38/recording_3.mp4"
)
REC4 = Path(
    "/Users/apratimsarkar/.gemini/antigravity/brain/b6d274d9-f24f-4103-a0b7-3eb084b7af38/recording_4.mp4"
)

VOICE = "en-US-AndrewMultilingualNeural"
SR = 48000

C_BG = (9, 11, 16)
C_PANEL = (17, 21, 32)
C_BORDER = (43, 52, 72)
C_TEXT = (244, 246, 250)
C_MUTED = (155, 166, 186)
C_BLUE = (79, 124, 255)
C_EMERALD = (45, 212, 160)
C_VIOLET = (159, 135, 255)
C_CYAN = (56, 189, 248)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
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
FONT_SUB = _load_font(20, bold=False)
FONT_TAG = _load_font(18, bold=True)
FONT_CAP = _load_font(24, bold=True)


CHAPTERS = [
    {
        "id": "ch1_hook",
        "tag": "01 · THE PROBLEM & SOLUTION",
        "title": "Eliminating Fraud Agent Amnesia & Travel False Declines",
        "caption": "Siloed Baseline: 15.8% autonomous catch & 62.5% travel FP  ->  MEKOSUN Collective Memory: 100.0% catch & 0.0% FP",
        "color": C_BLUE,
        "narration": (
            "Enterprise fraud detectors fail in silos. On slow-burn account takeovers, login, device, and "
            "support agents miss attacker breadcrumbs until money leaves, catching just fifteen point eight percent autonomously. "
            "Meanwhile, uncorroborated heuristics falsely block sixty-two point five percent of legitimate travelers, like an "
            "eighteen-hundred-fifty-dollar Tokyo hotel stay, while stuffing raw histories into prompts wastes over three hundred "
            "fifty thousand LLM tokens. Meet MEKOSUN: collective-memory multi-agent fraud defense uniting Meko Cloud and YugabyteDB."
        ),
        "visual": {"type": "image", "path": ROOT / "docs/screenshots/01_replay_copilot_kb_sse.png", "zoom": (1.0, 1.07)},
    },
    {
        "id": "ch2_arch",
        "tag": "02 · ARCHITECTURE (MEKO + YUGABYTEDB)",
        "title": "Two-Speed Hot (<1ms) / Warm Context Plane + Outbound MCP",
        "caption": "2,600 raw events & 384-d pgvector motifs stay in YugabyteDB  ·  All 6 Meko primitives coordinate asynchronously",
        "color": C_VIOLET,
        "narration": (
            "MEKOSUN splits intelligence across a Two-Speed Hot and Warm Context Plane. Twenty-six hundred raw events, "
            "forty-eight-hour temporal motifs, and three-eighty-four-dimensional HNSW embeddings stay inside YugabyteDB "
            "YSQL and pgvector—never inside LLM prompts. HotContextCache scores transactions in zero point zero zero six milliseconds median. "
            "Asynchronously, WarmMekoWorker executes all six Meko Cloud primitives: dual governed datapacks, Knowledge Base playbook RAG, "
            "Trace and Resume analyst threads, SHA-256 SAR artifacts, server-side compression saving two hundred thirteen thousand tokens live, "
            "plus an outbound five-tool MCP server."
        ),
        "visual": {"type": "image", "path": ROOT / "docs/architecture/previews/01_MEKOSUN_System_Architecture.png", "zoom": (1.0, 1.05)},
    },
    {
        "id": "ch3_replay",
        "tag": "03 · LIVE REPLAY & SHARED MEMORY LOOP",
        "title": "Day-1 Step-6 Catch + Trace & Resume -> Day-8 Step-1 Block",
        "caption": "ATO-A-01 stopped 4 steps pre-payout  ·  Analyst Seal promotes rule (0/8 FP)  ·  Week-2 ATO-B-01 blocked on Step 1",
        "color": C_EMERALD,
        "narration": (
            "Inside the live console, streaming campaign ATO-A-01 fires Login, Device, YugabyteDB, Meko shared memory, Conformal certainty, "
            "and Devil's Advocate—halting payout autonomously at Step Six, four steps early. Every escalated decision cites retrieved Meko "
            "Knowledge Base playbooks and supports interactive What-If Counterfactuals. When an analyst seals the case via Trace and Resume, "
            "zero-FP shadow regression and YugabyteDB AMP safely promote that pattern into fraud-confirmed-patterns, "
            "blocking Week-Two repeat attacker ATO-B-01 automatically on Step One across a brand-new account."
        ),
        "visual": {
            "type": "video_then_image",
            "video": REC3,
            "v_start": 165.0,
            "v_dur": 20.0,
            "image": ROOT / "docs/architecture/previews/02_MEKOSUN_Shared_Memory_Lifecycle.png",
        },
    },
    {
        "id": "ch4_frontier",
        "tag": "04 · 2026 FRONTIER DEFENSES & CONSORTIUM",
        "title": "TMA-NM Memory Firewall, Bank A↔B Consortium & AP2 KYA Mandates",
        "caption": "4/4 Paraphrased Poisoning stopped  ·  Zero-PII Bank B HMAC Block (0.99)  ·  5-Point AP2 + Visa TAP Checks",
        "color": C_CYAN,
        "narration": (
            "Legacy rules break against twenty-twenty-six threats. In our Firewall Sandbox, paraphrased concierge framing—POISON-E-03—tries "
            "to bypass wire controls. Write-time HMAC provenance quarantines untrusted text at AAL1 while reserving exemption authority "
            "strictly for verified AAL2 records, neutralizing four of four poisoning attacks. In the APP and KYA Lab, MEKOSUN intercepts "
            "coerced passkey holders with a cognitive speed-bump and shares salted zero-PII HMAC tokens so receiving Bank B blocks mule cash-outs "
            "at zero point nine nine risk, alongside cryptographic five-point AP2 shopping mandate enforcement."
        ),
        "visual": {
            "type": "video_then_image",
            "video": REC4,
            "v_start": 168.0,
            "v_dur": 18.0,
            "image": ROOT / "docs/screenshots/05_frontier_app_kya_lab.png",
        },
    },
    {
        "id": "ch5_governance",
        "tag": "05 · POLICY SIMULATOR & SELF-LEARNING PROOF",
        "title": "Pareto Threshold Tuning, 48h Fraud Rings & Self-Learning Lift",
        "caption": "Meko Self-Learning lifted 5% -> 55% (1d)  ·  213,200 Meko tokens compressed live  ·  94.15% routine traffic = $0 LLM",
        "color": C_VIOLET,
        "narration": (
            "Security leaders adjust operating thresholds live along our twenty-six-hundred-event Pareto curve inside Ring and Benchmarks, "
            "and inspect multi-account mule clusters on our forty-eight-hour bipartite graph. On the live Meko Cloud Self-Learning dashboard, "
            "targeted shortfall remediation lifted retrieval quality from five percent to fifty-five percent in the one-day window, while Meko "
            "server-side compression saved two hundred thirteen thousand tokens live and bounded Tier-Three escalation kept ninety-four percent of events "
            "at zero LLM token cost."
        ),
        "visual": {
            "type": "two_images",
            "img1": ROOT / "docs/screenshots/03_benchmarks_policy_rings.png",
            "img2": ROOT / "docs/screenshots/04_selflearning_governance.png",
        },
    },
    {
        "id": "ch6_close",
        "tag": "06 · VERIFIED SCORECARD & LIVE DEMO",
        "title": "100.0% Autonomous Catch · $172,320 Prevented · 0.0% Travel FP",
        "caption": "Live Hosted Demo: https://axen46-mekosun.static.hf.space  |  GitHub: https://github.com/axen46/MEKOSUN  |  21/21 pytest + 5/5 Vitest",
        "color": C_EMERALD,
        "narration": (
            "Across two thousand six hundred events, MEKOSUN delivers one hundred percent autonomous pre-takeover catch—up eighty-four "
            "point two percentage points over siloed baselines—zero percent false travel blocks saving ten thousand two hundred ninety dollars "
            "in legitimate GMV, one hundred seventy-two thousand dollars prevented with zero missed fraud, and sixty percent fewer client prompt tokens. "
            "Explore the hosted interactive demo right now at axen46-mekosun.static.hf.space or reproduce everything from our public GitHub repository."
        ),
        "visual": {
            "type": "two_images",
            "img1": ROOT / "submission/deck_close_slide.png",  # rendered right below!
            "img2": Path("/Users/apratimsarkar/.gemini/antigravity/brain/f1dc2c28-45d8-4db4-99a2-06df5bddf4d8/scratch/charts/chart_01_ab_lift.png"),
        },
    },
]


def _render_close_card(out_path: Path) -> None:
    """Create crisp closing scorecard card at 1920x1080."""
    img = Image.new("RGB", (1920, 1080), C_BG)
    d = ImageDraw.Draw(img)
    f_h = _load_font(52, True)
    f_sub = _load_font(28, False)
    f_kv = _load_font(56, True)
    f_kl = _load_font(22, True)
    f_link = _load_font(28, True)

    d.rounded_rectangle((80, 70, 1840, 230), radius=20, fill=C_PANEL, outline=C_BLUE, width=3)
    d.text((130, 102), "MEKOSUN V3.5 — Remember the Attacker", font=f_h, fill=C_TEXT)
    d.text((130, 168), "ContextCon Challenge 03  ·  Meko Cloud (All 6 Primitives) + YugabyteDB YSQL/pgvector + Outbound MCP", font=f_sub, fill=C_MUTED)

    kpis = [
        ("AUTONOMOUS CATCH", "100.0%", "38/38 (+84.2 pp vs baseline)", C_EMERALD),
        ("TRAVEL & KYA FP", "0.0%", "$10,290 GMV preserved", C_CYAN),
        ("FRAUD PREVENTED", "$172,320", "$0.00 missed fraud loss", C_BLUE),
        ("PROMPT TOKENS", "-60.2%", "213.2k Meko cloud saved live", C_VIOLET),
    ]
    for i, (kl, kv, ks, col) in enumerate(kpis):
        x0 = 80 + i * 448
        d.rounded_rectangle((x0, 280, x0 + 420, 560), radius=18, fill=C_PANEL, outline=col, width=3)
        d.text((x0 + 30, 315), kl, font=f_kl, fill=C_MUTED)
        d.text((x0 + 30, 368), kv, font=f_kv, fill=col)
        d.text((x0 + 30, 468), ks, font=f_sub, fill=C_TEXT)

    d.rounded_rectangle((80, 610, 1840, 960), radius=20, fill=C_PANEL, outline=C_EMERALD, width=3)
    d.text((130, 650), "Try It Live · Audit The Code · Reproduce Locally", font=_load_font(34, True), fill=C_EMERALD)
    d.text((130, 725), "Live Interactive Console:   https://axen46-mekosun.static.hf.space", font=f_link, fill=C_TEXT)
    d.text((130, 780), "Public GitHub Repo:         https://github.com/axen46/MEKOSUN", font=f_link, fill=C_TEXT)
    d.text((130, 835), "Test Suites Verified:         21/21 Python pytest  ·  5/5 React Vitest  ·  WCAG 2.1 AA", font=f_link, fill=C_CYAN)
    d.text((130, 890), "3-Command Local Run:      pip install -r requirements.txt && python3 run_eval.py --compare && python3 ui_server.py", font=_load_font(23, False), fill=C_MUTED)
    img.save(out_path)


async def _tts_chapter(text: str, mp3_path: Path) -> None:
    comm = edge_tts.Communicate(text, VOICE, rate="+3%")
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


def _build_overlay_png(idx: int, total: int, tag: str, title: str, caption: str, accent: tuple[int, int, int], progress: float, out_path: Path) -> None:
    """Create 1920x1080 transparent RGBA chrome overlay (header, subtle vignette, lower-third caption, progress bar)."""
    ov = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Top bar header background
    d.rectangle((0, 0, 1920, 82), fill=(9, 11, 16, 232))
    d.line((0, 82, 1920, 82), fill=(*accent, 210), width=2)

    # Tag pill dynamically sized to fit any chapter label without colliding with title
    tag_w = int(d.textlength(tag, font=FONT_TAG))
    pill_x0 = 36
    pill_x1 = pill_x0 + tag_w + 36
    d.rounded_rectangle((pill_x0, 18, pill_x1, 62), radius=22, fill=(23, 28, 42, 245), outline=(*accent, 255), width=2)
    d.text((pill_x0 + 18, 29), tag, font=FONT_TAG, fill=(*accent, 255))

    title_x = pill_x1 + 24
    title_font = FONT_TITLE
    if title_x + d.textlength(title, font=title_font) > 1750:
        title_font = _load_font(25, bold=True)
    d.text((title_x, 24), title, font=title_font, fill=(*C_TEXT, 255))
    d.text((1810, 29), f"{idx + 1} / {total}", font=FONT_TAG, fill=(*C_MUTED, 255))

    # Bottom lower-third caption bar
    d.rectangle((0, 994, 1920, 1080), fill=(9, 11, 16, 236))
    d.line((0, 994, 1920, 994), fill=(43, 52, 72, 220), width=2)
    d.text((44, 1018), caption, font=FONT_CAP, fill=(*C_TEXT, 255))

    # Progress bar along bottom edge
    d.rectangle((0, 1072, 1920, 1080), fill=(25, 32, 48, 255))
    d.rectangle((0, 1072, int(1920 * max(0.05, min(1.0, progress))), 1080), fill=(*accent, 255))
    ov.save(out_path)


def _render_image_segment(img_path: Path, overlay_path: Path, dur: float, zoom_range: tuple[float, float], out_mp4: Path) -> None:
    """Render smooth zoompan over a single high-DPI visual + RGBA studio chrome."""
    # Pre-composite framed still at 2x scale cleanly so zoompan runs crisp & fast
    base_canvas = WORK_DIR / f"{out_mp4.stem}_canvas.png"
    canvas = Image.new("RGB", (1920, 1080), C_BG)
    with Image.open(img_path).convert("RGB") as src:
        # Fit into 1840x888 stage (leaving top 82px & bottom 86px clean for chrome!)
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
    # Use zoompan on inner region? Even cleaner: scale whole canvas gently + overlay chrome on top!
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


def _render_video_clip_with_overlay(rec_path: Path, start_s: float, dur: float, overlay_path: Path, out_mp4: Path) -> None:
    """Slice real UI screen recording segment and frame inside 1920x1080 dark studio overlay."""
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
    """Generate warm low-volume ambient synth chord pad (Cmaj9 -> G6 -> Am9 -> Fmaj7)."""
    n = int(SR * duration_s)
    t = np.linspace(0.0, duration_s, n, dtype=np.float32)
    chords = [
        [130.81, 196.00, 246.94, 293.66],  # Cmaj9
        [98.00, 196.00, 246.94, 329.63],   # G6
        [110.00, 196.00, 261.63, 329.63],  # Am7
        [87.31, 174.61, 220.00, 261.63],   # Fmaj7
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

    # Global fade in/out + low gain (-26 dB background bed)
    fade_s = min(int(SR * 2.5), n // 6)
    sig_l[:fade_s] *= np.linspace(0, 1, fade_s, dtype=np.float32)
    sig_r[:fade_s] *= np.linspace(0, 1, fade_s, dtype=np.float32)
    sig_l[-fade_s:] *= np.linspace(1, 0, fade_s, dtype=np.float32)
    sig_r[-fade_s:] *= np.linspace(1, 0, fade_s, dtype=np.float32)

    stereo = np.stack([sig_l, sig_r], axis=1) * 0.065
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)
    wavfile.write(str(out_wav), SR, pcm)


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    FRAME_CHECK_DIR.mkdir(parents=True, exist_ok=True)
    OUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)

    close_card = ROOT / "submission" / "deck_close_slide.png"
    _render_close_card(close_card)

    # 1. Generate neural narration audio per chapter + pad to 48kHz stereo WAV
    chapter_wavs: list[Path] = []
    chapter_durs: list[float] = []
    for ch in CHAPTERS:
        raw_mp3 = WORK_DIR / f"{ch['id']}.mp3"
        if not raw_mp3.exists() or raw_mp3.stat().st_size < 1000:
            asyncio.run(_tts_chapter(ch["narration"], raw_mp3))
        speech_dur = _media_duration(raw_mp3)
        pad_dur = round(speech_dur + 0.85, 2)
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

    # 2. Render each chapter visual segment
    chapter_videos: list[Path] = []
    elapsed = 0.0
    for idx, (ch, dur) in enumerate(zip(CHAPTERS, chapter_durs)):
        elapsed += dur
        ov_path = WORK_DIR / f"{ch['id']}_overlay.png"
        _build_overlay_png(idx, len(CHAPTERS), ch["tag"], ch["title"], ch["caption"], ch["color"], elapsed / total_dur, ov_path)
        vis = ch["visual"]
        seg_mp4 = WORK_DIR / f"{ch['id']}_video.mp4"

        if vis["type"] == "image":
            _render_image_segment(vis["path"], ov_path, dur, vis["zoom"], seg_mp4)
        elif vis["type"] == "video_then_image":
            d_vid = min(vis["v_dur"], dur * 0.52)
            d_img = max(1.5, dur - d_vid)
            part_a = WORK_DIR / f"{ch['id']}_part_a.mp4"
            part_b = WORK_DIR / f"{ch['id']}_part_b.mp4"
            _render_video_clip_with_overlay(vis["video"], vis["v_start"], d_vid, ov_path, part_a)
            _render_image_segment(vis["image"], ov_path, d_img, (1.0, 1.05), part_b)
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
            _render_image_segment(vis["img1"], ov_path, d1, (1.0, 1.05), part_a)
            _render_image_segment(vis["img2"], ov_path, d2, (1.0, 1.06), part_b)
            lst = WORK_DIR / f"{ch['id']}_list.txt"
            lst.write_text(f"file '{part_a}'\nfile '{part_b}'\n", encoding="utf-8")
            subprocess.run(
                [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(seg_mp4)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
            )

        chapter_videos.append(seg_mp4)
        # Extract verification frame from middle of chapter
        mid_t = dur * 0.55
        subprocess.run(
            [FFMPEG, "-y", "-ss", f"{mid_t:.2f}", "-i", str(seg_mp4), "-frames:v", "1", str(FRAME_CHECK_DIR / f"{ch['id']}.png")],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
        )

    # 3. Concatenate video & voiceover cleanly, mix with warm ambient pad, normalize -14 LUFS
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

    if close_card.exists():
        close_card.unlink()

    print(f"Created {OUT_VIDEO.relative_to(ROOT)} ({OUT_VIDEO.stat().st_size:,} bytes, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
