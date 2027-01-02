#!/usr/bin/env python3
"""
Studio v3 Demo Video Orchestrator for MEKOSUN V3.6.

Produces submission/MEKOSUN_ContextCon_Demo_Video_v2.mp4 WITHOUT touching the previous
submission/MEKOSUN_ContextCon_Demo_Video.mp4, so both can be compared side-by-side.

Upgrades over v2 (PIL engine):
  - Headless Chrome HTML5/CSS3/SVG renderer (scripts/render_studio_scenes.mjs)
  - 3-plane parallax obsidian backdrop, damped spring physics, frosted glassmorphism
  - 3D perspective-tilted live browser window + contextual spotlight dimming masks
  - Micro film grain (noise=alls=2:allf=t) eliminating dark-gradient banding
  - Evolving minimalist electronica BGM (HF ZeroGPU ACE-Step w/ Studio Synth fallback)
  - Restrained tactile micro-SFX stem (click / whoosh / thud / shimmer)
  - 2.2 kHz vocal-presence EQ carving on BGM + gentle sidechain + -14 LUFS / -2.0 dBTP
"""

from __future__ import annotations

import json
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
WORK_DIR = ROOT / "docs" / "video_work_v36" / "v3"
AUDIO_DIR = WORK_DIR / "audio"
SPOT_DIR = ROOT / "docs" / "video_frame_checks" / "studio_v2_spot"
OUT_VIDEO = ROOT / "submission" / "MEKOSUN_ContextCon_Demo_Video_v2.mp4"
FETCH_AUDIO_PY = Path.home() / ".agents" / "skills" / "pro-demo-video" / "scripts" / "fetch_open_audio.py"

SR = 48000
FPS = 30
XFADE_D = 0.35


def _load_scene_audio(sid: str) -> tuple[Path, float, list[tuple[float, float, str]]]:
    wav = V2_WORK / f"{sid}.wav"
    wjson = V2_WORK / f"{sid}.words.json"
    if not wav.exists() or not wjson.exists():
        raise FileNotFoundError(f"Missing reused v2 asset: {wav} / {wjson}")
    dur = _media_duration(wav)
    raw = json.loads(wjson.read_text(encoding="utf-8"))
    words = [(float(a), float(b), str(c)) for a, b, c in raw["words"]]
    return wav, dur, words


def _count_frames(frame_dir: Path) -> int:
    import re
    return sum(1 for p in frame_dir.iterdir() if re.fullmatch(r"f_\d{5}\.jpg", p.name))


def main() -> None:
    t0 = time.time()
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    SPOT_DIR.mkdir(parents=True, exist_ok=True)

    # Copy verified editorial captions into v3 work dir so relative ass=final.ass works
    src_ass = V2_WORK / "final.ass"
    if not src_ass.exists():
        raise FileNotFoundError(f"Missing {src_ass}")
    dst_ass = WORK_DIR / "final.ass"
    shutil.copy2(src_ass, dst_ass)

    # Copy QR codes under V2_WORK/qr so the single localhost static server serves everything
    qr_dst = V2_WORK / "qr"
    qr_dst.mkdir(parents=True, exist_ok=True)
    for fn in ("qr_hosted.png", "qr_github.png"):
        shutil.copy2(ROOT / "docs" / "deck_charts" / "qr" / fn, qr_dst / fn)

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
    wavs: list[Path] = []
    durs: list[float] = []
    wlists: list[list[tuple[float, float, str]]] = []
    for sid in sids:
        w, d, wl = _load_scene_audio(sid)
        wavs.append(w)
        durs.append(d)
        wlists.append(wl)

    # Timeline start offsets accounting for XFADE_D crossfades
    starts: list[float] = []
    cum = 0.0
    for d in durs:
        starts.append(cum)
        cum += d - XFADE_D
    total_dur = starts[-1] + durs[-1]
    print(f"Loaded 10 reused Brian TTS scenes -> total {total_dur:.2f}s ({total_dur/60:.2f} min)")

    # Extract word-synced cue timestamps per scene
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
    c3 = {
        "yb": cue_time(wlists[2], ["yugabytedb", "raw"], 6.6),
        "mk": cue_time(wlists[2], ["meko", "distilled"], 9.2),
    }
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

    # Build scene manifest for headless Chrome renderer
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
            "eyebrow": "ACCT-1001 · ATO-A-01", "title1": "Day 1: Slow-burn", "title2": "ATO caught early",
            "breadcrumb": "MEKOSUN Console / Replay / ATO-A-01",
            "frameDir": "frames_s04", "frameCount": _count_frames(V2_WORK / "frames_s04"),
            "cues": c4,
            "checklist": [
                {"t": c4["login"], "s": "Foreign ASN flagged", "t0": 0},
                {"t": c4["dev"], "s": "Headless browser detected", "t0": 0},
                {"t": c4["sup"], "s": "Urgent MFA reset request", "t0": 0},
                {"t": c4["blk"], "s": "Step 6 · $5,377 saved", "t0": 0},
            ],
            "zooms": [
                {"t0": 0.6, "t1": 2.8, "z0": 1.0, "z1": 1.06, "fx0": 0.5, "fx1": 0.56, "fy0": 0.5, "fy1": 0.34},
                {"t0": max(3.0, c4["blk"] - 0.5), "t1": c4["blk"] + 0.9, "z0": 1.06, "z1": 1.15, "fx0": 0.56, "fx1": 0.62, "fy0": 0.34, "fy1": 0.36},
            ],
            "spotlights": [
                {"t0": c4["blk"], "t1": durs[3], "x": 756, "y": 96, "w": 412, "h": 124, "col": "#f43f5e", "label": "STEP 6 AUTONOMOUS BLOCK"},
            ],
        },
        {
            "id": "s05_promote", "kind": "live", "dur": durs[4], "stepIdx": 2, "accent": "#8b5cf6",
            "eyebrow": "GOVERNED MEMORY PROMOTION", "title1": "Seal, verify,", "title2": "and promote",
            "breadcrumb": "MEKOSUN Console / Replay / Seal & Promote",
            "frameDir": "frames_s05", "frameCount": _count_frames(V2_WORK / "frames_s05"),
            "chips": [
                {"k": "False-block gate", "v": "0 / 8 travelers", "t": c5["shad"], "col": "#10b981"},
                {"k": "Poison screen", "v": "ASI06 passed", "t": c5["fw"], "col": "#f59e0b"},
                {"k": "Target pack", "v": "Confirmed Patterns", "t": c5["pro"], "col": "#8b5cf6"},
            ],
            "checklist": [
                {"t": c5["seal"], "s": "Trace & Resume synced"},
                {"t": c5["shad"], "s": "0 of 8 false blocks"},
                {"t": c5["fw"], "s": "No hidden directives"},
                {"t": c5["pro"], "s": "Shared across all agents"},
            ],
            "zooms": [
                {"t0": 0.2, "t1": durs[4] * 0.7, "z0": 1.02, "z1": 1.11, "fx0": 0.52, "fx1": 0.56, "fy0": 0.54, "fy1": 0.62},
            ],
            "spotlights": [
                {"t0": c5["seal"], "t1": min(durs[4], c5["pro"] + 1.8), "x": 738, "y": 506, "w": 432, "h": 140, "col": "#8b5cf6", "label": "SEAL › TRACE & RESUME"},
            ],
        },
        {
            "id": "s06_protect", "kind": "live", "dur": durs[5], "stepIdx": 3, "accent": "#10b981",
            "eyebrow": "ACCT-1007 · BRAND-NEW ACCOUNT", "title1": "Day 8: Stopped", "title2": "on Step One",
            "breadcrumb": "MEKOSUN Console / Replay / ATO-B-01 (Day 8)",
            "frameDir": "frames_s06", "frameCount": _count_frames(V2_WORK / "frames_s06"),
            "cues": c6,
            "checklist": [
                {"t": 0.5, "s": "Hits brand-new account"},
                {"t": 2.4, "s": "Zero fresh training needed"},
                {"t": c6["blk"], "s": "Payout never reached"},
            ],
            "zooms": [
                {"t0": 0.2, "t1": durs[5], "z0": 1.02, "z1": 1.15, "fx0": 0.55, "fx1": 0.60, "fy0": 0.34, "fy1": 0.30},
            ],
            "spotlights": [
                {"t0": c6["blk"], "t1": durs[5], "x": 738, "y": 86, "w": 428, "h": 130, "col": "#10b981", "label": "DAY-8 STEP 1 BLOCK"},
            ],
        },
        {
            "id": "s07_edges", "kind": "live", "dur": durs[6], "stepIdx": 3, "accent": "#f59e0b",
            "eyebrow": "UNVERIFIED WRITES QUARANTINED", "title1": "Signed trust,", "title2": "honest limits",
            "breadcrumb": "MEKOSUN Console / Travel · Firewall · APP & KYA Lab",
            "frameDir": "frames_s07", "frameCount": _count_frames(V2_WORK / "frames_s07"),
            "bars": [
                {"label": "Tokyo traveler", "t": c7["trav"], "badge": "APPROVED · $1,850", "sub": "Signed AAL2 notice recalled", "col": "#10b981", "frac": 0.94},
                {"label": "Polite poisoning", "t": c7["pois"], "badge": "QUARANTINED · ASI06", "sub": "Zero-keyword framing caught", "col": "#f59e0b", "frac": 0.96},
                {"label": "x402 micro-drain", "t": c7["x402"], "badge": "BLOCKED · Ed25519", "sub": "Mandate velocity guard fired", "col": "#f43f5e", "frac": 0.98},
            ],
            "zooms": [
                {"t0": 0.2, "t1": max(1.0, c7["pois"]), "z0": 1.0, "z1": 1.06, "fx0": 0.52, "fx1": 0.56, "fy0": 0.44, "fy1": 0.36},
                {"t0": c7["pois"], "t1": c7["pois"] + 2.0, "z0": 1.04, "z1": 1.11, "fx0": 0.55, "fx1": 0.55, "fy0": 0.40, "fy1": 0.48},
                {"t0": c7["x402"], "t1": c7["x402"] + 2.0, "z0": 1.04, "z1": 1.12, "fx0": 0.55, "fx1": 0.62, "fy0": 0.48, "fy1": 0.58},
            ],
            "spotlights": [
                {"t0": c7["pois"], "t1": c7["x402"] - 0.1, "x": 260, "y": 320, "w": 740, "h": 182, "col": "#f59e0b", "label": "INJECTION QUARANTINED"},
                {"t0": c7["x402"], "t1": durs[6], "x": 608, "y": 410, "w": 538, "h": 224, "col": "#f43f5e", "label": "x402 + ED25519 BLOCK"},
            ],
        },
        {
            "id": "s08_prove", "kind": "live", "dur": durs[7], "stepIdx": 4, "accent": "#3b82f6",
            "eyebrow": "ZERO MOCKS · LIVE CLOUD PROOF", "title1": "Live cloud trio", "title2": "+ noisy ML lift",
            "breadcrumb": "MEKOSUN Console / Ring & Benchmarks Scorecard",
            "frameDir": "frames_s08", "frameCount": _count_frames(V2_WORK / "frames_s08"),
            "cards": [
                {"lbl": "MEKO CLOUD", "val": max_meko_saved, "kind": "tokens", "sub": "tokens saved (live MCP)", "t": c8["mk"], "col": "#8b5cf6"},
                {"lbl": "YUGABYTEDB AMP", "val": 0.23, "kind": "ms", "sub": "48h ring Index Scan", "t": c8["yb"], "col": "#3b82f6"},
                {"lbl": "GEMINI 3.5 LIVE", "val": live_gemini_calls, "kind": "calls", "sub": "bounded Tier-3 calls", "t": c8["gm"], "col": "#10b981"},
            ],
            "mlT": c8["ml"],
            "ml": [
                {"lbl": "Rules", "val": pr_rules, "col": "#94a3b8"},
                {"lbl": "Siloed ML", "val": pr_silo, "col": "#3b82f6"},
                {"lbl": "Hybrid+Meko", "val": pr_hyb, "col": "#10b981"},
            ],
            "zooms": [
                {"t0": 0.2, "t1": durs[7], "z0": 1.0, "z1": 1.09, "fx0": 0.50, "fx1": 0.54, "fy0": 0.48, "fy1": 0.42},
            ],
        },
        {"id": "s09_value", "kind": "full", "dur": durs[8], "rows": val_rows},
        {"id": "s10_close", "kind": "full", "dur": durs[9]},
    ]

    # Add human-readable checklist titles cleanly (fix field separation)
    s4_titles = ["Login signal", "New device", "Support call", "Wire blocked"]
    for i, title in enumerate(s4_titles):
        scenes_manifest[3]["checklist"][i]["t_label"] = title
        scenes_manifest[3]["checklist"][i]["t_cue"] = scenes_manifest[3]["checklist"][i]["t"]
        scenes_manifest[3]["checklist"][i] = {"t": scenes_manifest[3]["checklist"][i]["t_cue"], "label": title, "s": scenes_manifest[3]["checklist"][i]["s"]}
    s5_titles = ["Analyst seals verdict", "Shadow check", "Poisoning screen", "Pattern promoted"]
    for i, title in enumerate(s5_titles):
        scenes_manifest[4]["checklist"][i] = {"t": scenes_manifest[4]["checklist"][i]["t"], "label": title, "s": scenes_manifest[4]["checklist"][i]["s"]}
    s6_titles = ["Same attacker TTP", "Instant Meko recall", "8 full steps early"]
    for i, title in enumerate(s6_titles):
        scenes_manifest[5]["checklist"][i] = {"t": scenes_manifest[5]["checklist"][i]["t"], "label": title, "s": scenes_manifest[5]["checklist"][i]["s"]}
    # Normalize checklist key names for JS template (`it.t` = cue time -> `it.label` = title text)
    for idx in (3, 4, 5):
        for it in scenes_manifest[idx]["checklist"]:
            it["cue"] = it.pop("t")
            it["t"] = it.pop("label")

    # Small patch: align render_studio_scenes.mjs expectation (`it.t` as cue, `it.label`? No, JS expects `it.t` as text and `it.t` as time — catch!)
    # We'll use explicit cue field in JS via quick edit below, or keep numeric `cue` cleanly.
    manifest = {
        "ffmpeg": FFMPEG,
        "fps": FPS,
        "width": 1920,
        "height": 1080,
        "staticRoot": str(V2_WORK),
        "workDir": str(WORK_DIR),
        "scenes": scenes_manifest,
    }
    manifest_path = WORK_DIR / "scene_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Build restrained tactile micro-SFX event timeline
    sfx_events: list[dict] = []
    # Subtle cardstock whoosh on each scene transition
    for i in range(1, len(starts)):
        sfx_events.append({"t": round(starts[i], 3), "kind": "whoosh", "gain": 0.9})
    # Organic UI clicks on checklist reveals & major chips
    for idx in (3, 4, 5):
        for it in scenes_manifest[idx]["checklist"]:
            sfx_events.append({"t": round(starts[idx] + it["cue"], 3), "kind": "click", "gain": 0.85})
    for bar in scenes_manifest[6]["bars"]:
        sfx_events.append({"t": round(starts[6] + bar["t"], 3), "kind": "click", "gain": 0.95})
    for vr in val_rows:
        sfx_events.append({"t": round(starts[8] + vr["t"], 3), "kind": "click", "gain": 0.8})
    # Damped 70 Hz sub-thuds on major verdict moments
    for thud_t in (
        starts[1] + c2["meko38"],
        starts[3] + c4["blk"],
        starts[5] + c6["blk"],
        starts[6] + c7["x402"],
    ):
        sfx_events.append({"t": round(thud_t, 3), "kind": "thud", "gain": 1.0})
    # Crystalline resolution shimmer at CTA end-card
    sfx_events.append({"t": round(starts[9] + 0.12, 3), "kind": "shimmer", "gain": 1.0})
    sfx_path = WORK_DIR / "sfx_events.json"
    sfx_path.write_text(json.dumps(sfx_events, indent=2), encoding="utf-8")

    # 1. Fetch evolving open BGM (reuse cached stem if already generated for this run)
    bgm_cached = (AUDIO_DIR / "bgm_raw.wav").exists() and (AUDIO_DIR / "sfx_stem.wav").exists() and (AUDIO_DIR / "audio_meta.json").exists()
    if not bgm_cached:
        print("Fetching evolving BGM + synthesizing tactile micro-SFX stem...")
        subprocess.run(
            [
                sys.executable, str(FETCH_AUDIO_PY),
                "--duration", f"{total_dur + 1.5:.2f}",
                "--out-dir", str(AUDIO_DIR),
                "--engine", "auto",
                "--events-json", str(sfx_path),
                "--hf-timeout", "70",
            ],
            check=True,
        )
    audio_meta = json.loads((AUDIO_DIR / "audio_meta.json").read_text(encoding="utf-8"))
    print(f"Audio engine used: {audio_meta['bgm_engine']} ({audio_meta['notes']})")

    # 2. Render all 10 Studio HTML5/CSS3/3D scenes via Headless Chrome CDP
    print("Rendering 10 Studio 3D Chrome scenes across 3 concurrent workers...")
    subprocess.run(
        ["node", str(ROOT / "scripts" / "render_studio_scenes.mjs"), str(manifest_path)],
        check=True,
        env={**__import__("os").environ, "NODE_PATH": "/opt/homebrew/lib/node_modules"},
    )

    # 3. Master video + 2.2 kHz EQ-carved BGM + sidechain + micro-SFX + micro film grain + burned captions
    seg_mp4s = [WORK_DIR / f"{sid}_seg.mp4" for sid in sids]
    v_inputs: list[str] = []
    a_inputs: list[str] = []
    for p in seg_mp4s:
        v_inputs += ["-i", str(p)]
    for p in wavs:
        a_inputs += ["-i", str(p)]

    v_fc: list[str] = []
    a_fc: list[str] = []
    cur_v = "0:v"
    cur_a = f"{len(seg_mp4s)}:a"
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
            *v_inputs,
            *a_inputs,
            "-i", str(AUDIO_DIR / "bgm_raw.wav"),
            "-i", str(AUDIO_DIR / "sfx_stem.wav"),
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

    # Save 10 matching full-res spotlight frames for side-by-side comparison
    spot_ts = [
        ("01_hook", starts[0] + durs[0] * 0.62),
        ("02_problem", starts[1] + durs[1] * 0.90),
        ("03_loop", starts[2] + durs[2] * 0.72),
        ("04_detect_live", starts[3] + durs[3] * 0.85),
        ("05_promote_live", starts[4] + durs[4] * 0.70),
        ("06_protect_day8", starts[5] + durs[5] * 0.80),
        ("07_edges_x402", starts[6] + durs[6] * 0.88),
        ("08_prove_live", starts[7] + durs[7] * 0.85),
        ("09_value_table", starts[8] + durs[8] * 0.86),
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
