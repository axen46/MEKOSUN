#!/usr/bin/env python3
"""
Cinema Retina v3 Orchestrator for MEKOSUN V3.6.

Outputs submission/MEKOSUN_ContextCon_Demo_Video_v3.mp4 while keeping BOTH
MEKOSUN_ContextCon_Demo_Video.mp4 and MEKOSUN_ContextCon_Demo_Video_v2.mp4 untouched.

Upgrades over v2:
  - True 2.7K Retina Dark-Mode CDP captures (2732x1536 H.264 crf 12 -> ZERO VP8 blur)
  - 2560x1440 temp frames extracted into /tmp/mekosun_retina_v4/ (ZERO iCloud conflict!)
  - Full-Hero 77% screen-space stage (1736x854 window vs 1196x673 = 39% in v2)
  - Compact floating frosted-glass HUD (auto-compacts on deep macro-zooms)
  - Razor-sharp 1.5x-1.82x Retina macro-zooms onto real dark-mode UI verdicts
  - Reuses verified Brian TTS WAVs, words.json, final.ass, EQ-carved BGM & micro-SFX
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_demo_video import _load_metrics, _media_duration  # noqa: E402
from build_demo_video_v2 import cue_time  # noqa: E402

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
V2_WORK = ROOT / "docs" / "video_work_v36" / "v2"
V3_WORK = ROOT / "docs" / "video_work_v36" / "v3"
WORK_DIR = ROOT / "docs" / "video_work_v36" / "v4"
TMP_ROOT = Path("/tmp/mekosun_retina_v4")
CLIPS_DIR = TMP_ROOT / "clips"
FRAMES_ROOT = TMP_ROOT / "frames"
SPOT_DIR = ROOT / "docs" / "video_frame_checks" / "cinema_v3_spot"
OUT_VIDEO = ROOT / "submission" / "MEKOSUN_ContextCon_Demo_Video_v3.mp4"

SR = 48000
FPS = 30
XFADE_D = 0.35
EXT_W, EXT_H = 2560, 1440  # True Retina headroom for razor-sharp 1.8x macro-zooms


def _load_scene_audio(sid: str) -> tuple[Path, float, list[tuple[float, float, str]]]:
    wav = V2_WORK / f"{sid}.wav"
    wjson = V2_WORK / f"{sid}.words.json"
    dur = _media_duration(wav)
    raw = json.loads(wjson.read_text(encoding="utf-8"))
    words = [(float(a), float(b), str(c)) for a, b, c in raw["words"]]
    return wav, dur, words


def _extract_retina_frames(clip_path: Path, target_dur: float, out_dir: Path) -> int:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    src_dur = _media_duration(clip_path)
    # Time-fit smoothly to narration duration (clamp speed 0.50x..1.80x)
    speed = max(0.50, min(1.80, src_dur / max(0.5, target_dur)))
    vf = f"setpts=PTS/{speed:.4f},fps={FPS},scale={EXT_W}:{EXT_H}:flags=lanczos"
    subprocess.run(
        [FFMPEG, "-y", "-i", str(clip_path), "-vf", vf, "-q:v", "2", str(out_dir / "f_%05d.jpg")],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    cnt = sum(1 for p in out_dir.iterdir() if re.fullmatch(r"f_\d{5}\.jpg", p.name))
    print(f"  Extracted {clip_path.name} ({src_dur:.2f}s -> {target_dur:.2f}s @ {speed:.2f}x): {cnt} frames ({EXT_W}x{EXT_H})")
    return cnt


def main() -> None:
    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    FRAMES_ROOT.mkdir(parents=True, exist_ok=True)
    SPOT_DIR.mkdir(parents=True, exist_ok=True)

    # Copy QR assets & final.ass under /tmp/mekosun_retina_v4/frames so single HTTP server serves all
    qr_dir = FRAMES_ROOT / "qr"
    qr_dir.mkdir(parents=True, exist_ok=True)
    for fn in ("qr_hosted.png", "qr_github.png"):
        shutil.copy2(ROOT / "docs" / "deck_charts" / "qr" / fn, qr_dir / fn)
    shutil.copy2(V2_WORK / "final.ass", WORK_DIR / "final.ass")

    m = _load_metrics()
    full_b = m["full"]["baseline_siloed"]
    full_m = m["full"]["meko_collective"]
    op_m = full_m["operational_metrics"]
    op_b = full_b["operational_metrics"]
    op_l = m["live"]["meko_collective"]["operational_metrics"]
    sav_l = op_l["meko_cloud_reported_savings"]
    llm_l = op_l["tier3_llm_stats"]
    hm = m["hard"]["models"]
    asr = m["asr"]

    tot_atk = int(full_m["attack_targets_total"])
    base_caught = int(full_b["caught_before_payout"])
    meko_caught = int(full_m["caught_before_payout"])
    tot_fp = int(full_m["fp_traps_total"])
    base_fp = int(full_b["fp_traps_incorrectly_blocked"])
    meko_fp = int(full_m["fp_traps_incorrectly_blocked"])
    meko_prev_usd = int(round(op_m["fraud_loss_prevented_usd"]))
    base_prev_usd = int(round(op_b["fraud_loss_prevented_usd"]))
    tok_red_pct = (1.0 - full_m["token_totals"]["total_tokens"] / max(1, full_b["token_totals"]["total_tokens"])) * 100.0
    max_meko_saved = int(sav_l["max_reported_tokens_saved"])
    live_gemini_calls = int(llm_l["live_api_calls"])
    pr_rules = float(hm["siloed_rules_baseline"]["pr_auc"])
    pr_silo = float(hm["calibrated_ml_siloed"]["pr_auc"])
    pr_hyb = float(hm["hybrid_ml_plus_meko_memory"]["pr_auc"])
    asr_defended, asr_total = int(asr["attacks_defended"]), int(asr["attack_probes"])

    sids = [
        "s01_hook", "s02_problem", "s03_loop", "s04_detect", "s05_promote",
        "s06_protect", "s07_edges", "s08_prove", "s09_value", "s10_close",
    ]
    wavs, durs, wlists = [], [], []
    for sid in sids:
        w, d, wl = _load_scene_audio(sid)
        wavs.append(w); durs.append(d); wlists.append(wl)

    starts = []
    acc = 0.0
    for d in durs:
        starts.append(acc)
        acc += d - XFADE_D
    total_dur = starts[-1] + durs[-1]
    print(f"Loaded 10 reused Brian TTS scenes -> {total_dur:.2f}s ({total_dur/60:.2f} min)")

    # Extract all 5 dedicated 2.7K Retina dark-mode clips into /tmp (zero iCloud dupes!)
    n_s4 = _extract_retina_frames(CLIPS_DIR / "clip_s04_detect.mp4", durs[3], FRAMES_ROOT / "s04")
    n_s5 = _extract_retina_frames(CLIPS_DIR / "clip_s05_promote.mp4", durs[4], FRAMES_ROOT / "s05")
    n_s6 = _extract_retina_frames(CLIPS_DIR / "clip_s06_protect.mp4", durs[5], FRAMES_ROOT / "s06")
    n_s7 = _extract_retina_frames(CLIPS_DIR / "clip_s07_edges.mp4", durs[6], FRAMES_ROOT / "s07")
    n_s8 = _extract_retina_frames(CLIPS_DIR / "clip_s08_prove.mp4", durs[7], FRAMES_ROOT / "s08")

    # WordBoundary cues
    c1 = {"q": cue_time(wlists[0], ["what", "if"], 1.35)}
    c2 = {
        "silo": cue_time(wlists[1], ["catch", "six"], 5.0),
        "meko38": cue_time(wlists[1], ["shared", "memory", "thirty-eight"], 11.2),
        "travBad": cue_time(wlists[1], ["travelers", "wrongly", "five"], 15.8),
        "travOk": min(durs[1] - 2.6, cue_time(wlists[1], ["blocks zero", "zero"], durs[1] - 3.2)),
    }
    node_cues = [
        cue_time(wlists[2], ["detect"], 1.8),
        cue_time(wlists[2], ["remember"], 2.7),
        cue_time(wlists[2], ["promote"], 3.5),
        cue_time(wlists[2], ["protect"], 4.3),
        cue_time(wlists[2], ["prove"], 5.1),
    ]
    c3 = {"yb": cue_time(wlists[2], ["yugabytedb", "raw"], 6.6), "mk": cue_time(wlists[2], ["meko", "distilled"], 9.2)}
    c4 = {
        "login": cue_time(wlists[3], ["login"], 2.8),
        "dev": cue_time(wlists[3], ["device"], 4.8),
        "sup": cue_time(wlists[3], ["support"], 6.6),
        "blk": cue_time(wlists[3], ["step", "six"], 11.8),
    }
    c5 = {
        "seal": cue_time(wlists[4], ["analyst", "seals"], 0.8),
        "shad": cue_time(wlists[4], ["shadow"], 4.0),
        "fw": cue_time(wlists[4], ["firewall", "poisoning"], 7.5),
        "pro": cue_time(wlists[4], ["promotes", "confirmed"], 10.6),
    }
    c6 = {"blk": cue_time(wlists[5], ["blocks", "step", "one"], 5.2)}
    c7 = {
        "trav": cue_time(wlists[6], ["tokyo", "traveler"], 4.8),
        "pois": cue_time(wlists[6], ["poisoning", "quarantines"], 10.6),
        "x402": cue_time(wlists[6], ["x402", "ed25519", "mandate"], 15.8),
    }
    c8 = {
        "mk": cue_time(wlists[7], ["meko", "saved"], 2.0),
        "yb": cue_time(wlists[7], ["yugabytedb", "scanned"], 5.4),
        "gm": cue_time(wlists[7], ["gemini", "twenty-four"], 9.2),
        "ml": cue_time(wlists[7], ["noisy", "p-r", "zero point nine"], 12.2),
    }
    val_rows = [
        {"c1": "Shared memory", "c2": f"{meko_caught} / {tot_atk} caught", "c3": f"${meko_prev_usd:,} protected", "t": cue_time(wlists[8], ["shared", "memory"], 1.4), "col": "#10b981"},
        {"c1": "Signed notices", "c2": f"{meko_fp} / {tot_fp} false blocks", "c3": "Happy travelers ($10.3K GMV)", "t": cue_time(wlists[8], ["signed", "notices"], 5.6), "col": "#22d3ee"},
        {"c1": "Distilled recall", "c2": f"-{tok_red_pct:.1f}% tokens", "c3": "Lower inference cost", "t": cue_time(wlists[8], ["distilled", "recall"], 8.2), "col": "#3b82f6"},
        {"c1": "Memory firewall", "c2": f"{asr_defended} / {asr_total} blocked", "c3": "0.0% ASR · trusted memory", "t": cue_time(wlists[8], ["firewall"], 11.2), "col": "#8b5cf6"},
    ]

    # Calibrated Retina Macro-Zooms (focal points straight from our 5 dark-mode contact sheets!)
    scenes_manifest = [
        {"id": "s01_hook", "kind": "full", "dur": durs[0], "cues": c1},
        {
            "id": "s02_problem", "kind": "full", "dur": durs[1], "cues": c2,
            "totAtk": tot_atk, "baseCaught": base_caught, "totFp": tot_fp, "baseFp": base_fp,
            "basePrev": base_prev_usd, "mekoPrev": meko_prev_usd,
        },
        {"id": "s03_loop", "kind": "full", "dur": durs[2], "nodeCues": node_cues, "cues": c3, "tokRedPct": tok_red_pct},
        {
            "id": "s04_detect", "kind": "live", "dur": durs[3], "stepIdx": 0, "accent": "#22d3ee",
            "eyebrow": "DAY 1 · ACCT-1001", "hudTitle": "Slow-burn ATO caught",
            "compactBadge": "STEP 6 · $5,377 SAVED", "chapterTag": "01 · LIVE SSE PIPELINE",
            "hudCorner": "bottom-left", "compactAt": 1.65,
            "breadcrumb": "MEKOSUN / Replay / ATO-A-01 (Dark Retina)",
            "frameDir": "s04", "frameCount": n_s4, "cues": c4,
            "checklist": [
                {"cue": c4["login"], "t": "Foreign ASN login"},
                {"cue": c4["dev"], "t": "Headless browser flagged"},
                {"cue": c4["sup"], "t": "Urgent MFA reset call"},
                {"cue": c4["blk"], "t": "Wire blocked · Step 6"},
            ],
            "zooms": [
                {"t0": 0.4, "t1": 2.4, "z0": 1.0, "z1": 1.05, "fx0": 0.5, "fx1": 0.52, "fy0": 0.5, "fy1": 0.42},
                {"t0": c4["blk"] - 1.2, "t1": c4["blk"] + 0.8, "z0": 1.05, "z1": 1.52, "fx0": 0.52, "fx1": 0.72, "fy0": 0.42, "fy1": 0.28},
                {"t0": c4["blk"] + 2.5, "t1": c4["blk"] + 4.0, "z0": 1.52, "z1": 1.08, "fx0": 0.72, "fx1": 0.52, "fy0": 0.28, "fy1": 0.36},
            ],
            "spotlights": [
                {"t0": c4["blk"], "t1": c4["blk"] + 3.2, "x": 1000, "y": 90, "w": 680, "h": 260, "col": "#f43f5e", "label": "STEP 6 AUTONOMOUS BLOCK"},
            ],
        },
        {
            "id": "s05_promote", "kind": "live", "dur": durs[4], "stepIdx": 2, "accent": "#8b5cf6",
            "eyebrow": "GOVERNED PROMOTION", "hudTitle": "Seal, gate & promote",
            "compactBadge": "SEALED · TRACE & RESUME", "chapterTag": "02 · MEMORY PROMOTION",
            "hudCorner": "bottom-left", "compactAt": 1.65,
            "breadcrumb": "MEKOSUN / Replay / Seal & Promote",
            "frameDir": "s05", "frameCount": n_s5,
            "chips": [
                {"k": "False-block gate", "v": "0 / 8 travelers", "t": c5["shad"], "col": "#10b981"},
                {"k": "Poison screen", "v": "ASI06 passed", "t": c5["fw"], "col": "#f59e0b"},
                {"k": "Target pack", "v": "Confirmed Patterns", "t": c5["pro"], "col": "#8b5cf6"},
            ],
            "checklist": [
                {"cue": c5["seal"], "t": "Analyst seals verdict"},
                {"cue": c5["shad"], "t": "0/8 travel FP gate"},
                {"cue": c5["fw"], "t": "MemoryGraft screen"},
                {"cue": c5["pro"], "t": "Pattern promoted"},
            ],
            "zooms": [
                {"t0": 0.4, "t1": 2.2, "z0": 1.0, "z1": 1.06, "fx0": 0.5, "fx1": 0.62, "fy0": 0.5, "fy1": 0.58},
                {"t0": max(2.2, c5["seal"] + 2.0), "t1": max(4.2, c5["seal"] + 3.8), "z0": 1.06, "z1": 1.74, "fx0": 0.62, "fx1": 0.78, "fy0": 0.58, "fy1": 0.66},
            ],
            "spotlights": [
                {"t0": max(3.5, c5["shad"]), "t1": durs[4] - 0.5, "x": 830, "y": 380, "w": 840, "h": 280, "col": "#8b5cf6", "label": "SEAL › TRACE & RESUME"},
            ],
        },
        {
            "id": "s06_protect", "kind": "live", "dur": durs[5], "stepIdx": 3, "accent": "#10b981",
            "eyebrow": "DAY 8 · BRAND-NEW ACCOUNT", "hudTitle": "Stopped on Step One",
            "compactBadge": "DAY 8 · STEP 1 BLOCK", "chapterTag": "03 · COLLECTIVE IMMUNITY",
            "hudCorner": "bottom-left", "compactAt": 1.66,
            "breadcrumb": "MEKOSUN / Replay / ATO-B-01 (Day 8)",
            "frameDir": "s06", "frameCount": n_s6, "cues": c6,
            "checklist": [
                {"cue": 0.6, "t": "Same attacker TTP"},
                {"cue": 2.4, "t": "Instant Meko recall"},
                {"cue": c6["blk"], "t": "8 full steps early"},
            ],
            "zooms": [
                {"t0": 0.4, "t1": 2.4, "z0": 1.0, "z1": 1.06, "fx0": 0.5, "fx1": 0.56, "fy0": 0.45, "fy1": 0.36},
                {"t0": c6["blk"] - 1.0, "t1": c6["blk"] + 0.9, "z0": 1.06, "z1": 1.72, "fx0": 0.56, "fx1": 0.74, "fy0": 0.36, "fy1": 0.32},
            ],
            "spotlights": [
                {"t0": c6["blk"], "t1": durs[5] - 0.3, "x": 800, "y": 140, "w": 860, "h": 340, "col": "#10b981", "label": "DAY-8 STEP 1 BLOCK (8 EARLY)"},
            ],
        },
        {
            "id": "s07_edges", "kind": "live", "dur": durs[6], "stepIdx": 3, "accent": "#f59e0b",
            "eyebrow": "SIGNED TRUST & LIMITS", "hudTitle": "Honest guardrails",
            "compactBadge": "x402 + ED25519 BLOCKED", "chapterTag": "04 · TRAVEL · FIREWALL · KYA",
            "hudCorner": "bottom-left", "compactAt": 1.72,
            "breadcrumb": "MEKOSUN / Travel · Firewall · APP & KYA Lab",
            "frameDir": "s07", "frameCount": n_s7,
            "bars": [
                {"label": "Tokyo traveler", "t": c7["trav"], "badge": "ALLOW · $1,850", "col": "#10b981", "frac": 0.94},
                {"label": "Polite poisoning", "t": c7["pois"], "badge": "QUARANTINED", "col": "#f59e0b", "frac": 0.96},
                {"label": "x402 micro-drain", "t": c7["x402"], "badge": "BLOCK · Ed25519", "col": "#f43f5e", "frac": 0.98},
            ],
            "zooms": [
                {"t0": 0.2, "t1": max(1.2, c7["pois"] - 0.5), "z0": 1.0, "z1": 1.08, "fx0": 0.50, "fx1": 0.62, "fy0": 0.42, "fy1": 0.34},
                {"t0": c7["pois"], "t1": c7["pois"] + 1.8, "z0": 1.08, "z1": 1.38, "fx0": 0.62, "fx1": 0.44, "fy0": 0.34, "fy1": 0.66},
                {"t0": c7["x402"] - 0.8, "t1": c7["x402"] + 1.4, "z0": 1.38, "z1": 1.82, "fx0": 0.44, "fx1": 0.78, "fy0": 0.66, "fy1": 0.64},
            ],
            "spotlights": [
                {"t0": c7["pois"] + 0.4, "t1": c7["x402"] - 0.4, "x": 180, "y": 390, "w": 1340, "h": 340, "col": "#f59e0b", "label": "INJECTION_SUSPECT QUARANTINED"},
                {"t0": c7["x402"] + 0.5, "t1": durs[6] - 0.3, "x": 760, "y": 240, "w": 920, "h": 510, "col": "#f43f5e", "label": "x402 + ED25519 RFC 9421 BLOCK"},
            ],
        },
        {
            "id": "s08_prove", "kind": "live", "dur": durs[7], "stepIdx": 4, "accent": "#3b82f6",
            "eyebrow": "ZERO MOCKS · LIVE TRIO", "hudTitle": "Cloud trio + ML lift",
            "compactBadge": "223K SAVED · 0.23ms · 0.99", "chapterTag": "05 · BENCHMARKS & LIVE PROOF",
            "hudCorner": "bottom-left", "compactAt": 1.65,
            "breadcrumb": "MEKOSUN / Ring & Benchmarks Scorecard",
            "frameDir": "s08", "frameCount": n_s8,
            "cards": [
                {"short": "MEKO CLOUD", "val": max_meko_saved, "kind": "tokens", "t": c8["mk"], "col": "#8b5cf6"},
                {"short": "YB AMP", "val": 0.23, "kind": "ms", "t": c8["yb"], "col": "#3b82f6"},
                {"short": "GEMINI LIVE", "val": live_gemini_calls, "kind": "calls", "t": c8["gm"], "col": "#10b981"},
            ],
            "mlT": c8["ml"],
            "ml": [
                {"lbl": "Rules", "val": pr_rules, "col": "#94a3b8"},
                {"lbl": "Siloed ML", "val": pr_silo, "col": "#3b82f6"},
                {"lbl": "Hybrid+Meko", "val": pr_hyb, "col": "#10b981"},
            ],
            "zooms": [
                {"t0": 0.4, "t1": durs[7] * 0.55, "z0": 1.0, "z1": 1.18, "fx0": 0.50, "fx1": 0.42, "fy0": 0.40, "fy1": 0.34},
                {"t0": durs[7] * 0.55, "t1": durs[7] * 0.85, "z0": 1.18, "z1": 1.40, "fx0": 0.42, "fx1": 0.50, "fy0": 0.34, "fy1": 0.54},
            ],
        },
        {"id": "s09_value", "kind": "full", "dur": durs[8], "rows": val_rows},
        {"id": "s10_close", "kind": "full", "dur": durs[9]},
    ]

    manifest_path = WORK_DIR / "scene_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "ffmpeg": FFMPEG, "fps": FPS, "width": 1920, "height": 1080,
                "staticRoot": str(FRAMES_ROOT), "workDir": str(WORK_DIR), "scenes": scenes_manifest,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Render all 10 Cinema Retina scenes across 3 concurrent Chrome CDP workers
    print("Rendering 10 Cinema Retina (77% UI stage + 1.8x macro-zoom) scenes...")
    subprocess.run(
        ["node", str(ROOT / "scripts" / "render_cinema_scenes.mjs"), str(manifest_path)],
        check=True,
        env={**os.environ, "NODE_PATH": "/opt/homebrew/lib/node_modules"},
    )

    # Master: xfade + micro film grain + editorial captions + EQ-carved BGM + micro-SFX + -14 LUFS / -2 dBTP
    seg_mp4s = [WORK_DIR / f"{sid}_seg.mp4" for sid in sids]
    v_inputs, a_inputs = [], []
    for p in seg_mp4s:
        v_inputs += ["-i", str(p)]
    for p in wavs:
        a_inputs += ["-i", str(p)]

    v_fc, a_fc = [], []
    cur_v, cur_a = "0:v", f"{len(seg_mp4s)}:a"
    cum_t = durs[0]
    for i in range(1, len(seg_mp4s)):
        offset = max(0.1, cum_t - XFADE_D)
        ov = f"xv{i}" if i < len(seg_mp4s) - 1 else "vjoin"
        oa = f"xa{i}" if i < len(seg_mp4s) - 1 else "vox"
        v_fc.append(f"[{cur_v}][{i}:v]xfade=transition=fade:duration={XFADE_D}:offset={offset:.3f}[{ov}]")
        a_fc.append(f"[{cur_a}][{len(seg_mp4s) + i}:a]acrossfade=d={XFADE_D}:c1=tri:c2=tri[{oa}]")
        cur_v, cur_a = ov, oa
        cum_t = offset + durs[i]

    bgm_idx = len(seg_mp4s) * 2
    sfx_idx = bgm_idx + 1
    master_fc = (
        ";".join(v_fc)
        + ";[vjoin]noise=alls=2:allf=t,ass=final.ass[vout];"
        + ";".join(a_fc)
        + ";[vox]asplit=2[sc][vmain];"
        + f"[{bgm_idx}:a]highpass=f=35,equalizer=f=2200:t=q:w=1.2:g=-3.5,volume=0.34[bgmc];"
        + "[bgmc][sc]sidechaincompress=threshold=0.025:ratio=4.5:attack=20:release=350[bgm_ducked];"
        + f"[{sfx_idx}:a]volume=0.45[sfx];"
        + "[bgm_ducked][sfx][vmain]amix=inputs=3:duration=shortest:normalize=0,"
        + "loudnorm=I=-14:TP=-2.0:LRA=6,alimiter=limit=0.79:level=false[aout]"
    )

    subprocess.run(
        [
            FFMPEG, "-y",
            *v_inputs, *a_inputs,
            "-i", str(V3_WORK / "audio" / "bgm_raw.wav"),
            "-i", str(V3_WORK / "audio" / "sfx_stem.wav"),
            "-filter_complex", master_fc,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "21",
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

    # Save 6 key full-res spotlight frames
    spot_ts = [
        ("04_detect_live", starts[3] + durs[3] * 0.56),
        ("05_promote_live", starts[4] + durs[4] * 0.68),
        ("06_protect_day8", starts[5] + durs[5] * 0.72),
        ("07_edges_x402", starts[6] + durs[6] * 0.88),
        ("08_prove_live", starts[7] + durs[7] * 0.48),
        ("10_close_qr", max(1.0, final_dur - 2.5)),
    ]
    for name, ts in spot_ts:
        if ts < final_dur:
            subprocess.run(
                [FFMPEG, "-y", "-ss", f"{ts:.2f}", "-i", str(OUT_VIDEO), "-frames:v", "1", "-q:v", "2", str(SPOT_DIR / f"{name}.jpg")],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )


if __name__ == "__main__":
    main()
