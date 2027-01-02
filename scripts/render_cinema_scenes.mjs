#!/usr/bin/env node
/**
 * Cinema Retina v3 Headless Chrome Renderer.
 *
 * Full-Hero 77% Screen-Space Stage (1736x854 rounded dark-glass window, 1736x818 viewport),
 * true 2560x1440 Retina source frames for razor-sharp 1.65x-1.85x macro-zooms, compact
 * floating frosted-glass HUD (auto-compacts on deep zooms), and subtle 3D glide.
 */

import { createRequire } from 'module';
import { spawn } from 'child_process';
import fs from 'fs';
import http from 'http';
import path from 'path';

const require = createRequire(import.meta.url);
const { chromium } = require('/opt/homebrew/lib/node_modules/@playwright/test');

const CHROME_BIN = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const manifestPath = process.argv[2];
if (!manifestPath || !fs.existsSync(manifestPath)) {
  console.error('Usage: node scripts/render_cinema_scenes.mjs <scene_manifest.json>');
  process.exit(2);
}

const manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf-8'));
const { ffmpeg, fps = 30, width = 1920, height = 1080, staticRoot, workDir, scenes } = manifest;

const MIME = {
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml', '.webp': 'image/webp',
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const reqPath = decodeURIComponent((req.url || '/').split('?')[0]);
      const full = path.join(rootDir, reqPath);
      if (!full.startsWith(rootDir) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
        res.writeHead(404); res.end('Not found'); return;
      }
      res.writeHead(200, { 'Content-Type': MIME[path.extname(full).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-cache' });
      fs.createReadStream(full).pipe(res);
    });
    srv.listen(0, '127.0.0.1', () => resolve({ srv, baseUrl: `http://127.0.0.1:${srv.address().port}` }));
  });
}

function buildStageHTML(baseUrl) {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  :root {
    --bg: #05080f;
    --panel: rgba(11, 16, 28, 0.78);
    --text: #f8fafc;
    --muted: #94a3b8;
    --emerald: #10b981;
    --cyan: #22d3ee;
    --blue: #3b82f6;
    --violet: #8b5cf6;
    --amber: #f59e0b;
    --rose: #f43f5e;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: ${width}px; height: ${height}px; overflow: hidden;
    background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
    font-variant-numeric: tabular-nums;
  }
  #bg-mesh {
    position: fixed; inset: -60px; pointer-events: none; z-index: 0;
    background:
      radial-gradient(960px 580px at 84% 12%, rgba(59,130,246,0.16), transparent 62%),
      radial-gradient(880px 560px at 14% 86%, rgba(16,185,129,0.14), transparent 64%),
      linear-gradient(155deg, #04070e 0%, #070c17 55%, #04070e 100%);
  }
  #bg-grid {
    position: fixed; inset: 0; pointer-events: none; z-index: 1;
    background-image: radial-gradient(rgba(148,163,184,0.14) 1.2px, transparent 1.2px);
    background-size: 40px 40px;
    opacity: 0.42;
  }
  #bg-vignette {
    position: fixed; inset: 0; pointer-events: none; z-index: 2;
    background: linear-gradient(to bottom, rgba(4,7,14,0.22) 0%, transparent 14%, transparent 84%, rgba(3,6,12,0.86) 100%);
  }
  #stage {
    position: relative; width: 100%; height: 100%; z-index: 10;
    perspective: 2200px; perspective-origin: 50% 48%;
  }
  .glass {
    background: var(--panel);
    backdrop-filter: blur(26px) saturate(145%);
    -webkit-backdrop-filter: blur(26px) saturate(145%);
    border: 1px solid rgba(255,255,255,0.10);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.14), 0 24px 64px rgba(0,0,0,0.56);
  }
  /* Compact Top Progress Pill Rail (54px high) */
  #top-rail {
    position: absolute; top: 20px; left: 92px; right: 92px; height: 54px;
    display: flex; align-items: center; gap: 18px; padding: 0 22px;
    border-radius: 14px;
    background: rgba(9, 13, 24, 0.72);
    backdrop-filter: blur(20px);
    border: 1px solid rgba(255,255,255,0.08);
    box-shadow: 0 12px 32px rgba(0,0,0,0.42);
    z-index: 40;
  }
  .step-seg { flex: 1; display: flex; flex-direction: column; gap: 5px; }
  .step-lbl { font-size: 14px; font-weight: 600; color: rgba(148,163,184,0.45); letter-spacing: -0.01em; }
  .step-lbl.past { color: #94a3b8; }
  .step-lbl.active { color: #ffffff; font-weight: 700; }
  .step-track { height: 4px; border-radius: 99px; background: rgba(148,163,184,0.16); position: relative; }
  .step-fill { height: 100%; border-radius: 99px; position: relative; }
  .step-dot { position: absolute; right: -4px; top: -3px; width: 10px; height: 10px; border-radius: 50%; background: #fff; box-shadow: 0 0 12px currentColor; }
  .brand-tag {
    font: 700 12px/1 ui-monospace, "SF Mono", Menlo, monospace; letter-spacing: 0.08em;
    color: rgba(34,211,238,0.92); padding: 6px 11px; border-radius: 99px;
    border: 1px solid rgba(34,211,238,0.32); background: rgba(34,211,238,0.09); white-space: nowrap;
  }

  /* FULL-HERO 77% SCREEN-SPACE WINDOW (1736x854 -> 1736x818 viewport!) */
  #hero-wrap {
    position: absolute; left: 92px; top: 96px; width: 1736px; height: 854px;
    transform-style: preserve-3d; transform-origin: 50% 50%; will-change: transform;
  }
  #hero-frame {
    width: 100%; height: 100%; border-radius: 18px; overflow: hidden;
    background: #090b10;
    border: 1px solid rgba(255,255,255,0.15);
    box-shadow:
      0 52px 130px rgba(0,0,0,0.78),
      0 14px 36px rgba(0,0,0,0.5),
      inset 0 1px 0 rgba(255,255,255,0.18);
    position: relative;
  }
  #win-bar {
    height: 36px; padding: 0 16px;
    display: flex; align-items: center; gap: 9px;
    background: linear-gradient(180deg, #161d2d, #0f1522);
    border-bottom: 1px solid rgba(148,163,184,0.16);
  }
  .dot { width: 11px; height: 11px; border-radius: 50%; }
  .crumb { margin-left: 10px; font: 500 14px/1 ui-monospace, "SF Mono", Menlo, monospace; color: #cbd5e1; }
  .res-pill {
    margin-left: auto; margin-right: 8px; padding: 4px 10px; border-radius: 99px;
    font: 700 11px/1 ui-monospace, "SF Mono", Menlo, monospace;
    color: #22d3ee; background: rgba(34,211,238,0.10); border: 1px solid rgba(34,211,238,0.34);
  }
  .live-pill {
    display: flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 99px;
    font: 700 11px/1 ui-monospace, "SF Mono", Menlo, monospace;
    color: #10b981; background: rgba(16,185,129,0.14); border: 1px solid rgba(16,185,129,0.45);
  }
  .live-dot { width: 6px; height: 6px; border-radius: 50%; background: #10b981; box-shadow: 0 0 8px #10b981; }
  #win-viewport {
    position: relative; width: 1736px; height: 818px; overflow: hidden; background: #090b10;
  }
  #clip-img {
    position: absolute; left: 0; top: 0; width: 1736px; height: 818px;
    object-fit: cover; object-position: top center; transform-origin: 0 0; will-change: transform;
  }
  /* Subtle Spotlight Ring + Optional Soft Vignette */
  #spotlight-mask {
    position: absolute; border-radius: 14px; pointer-events: none;
    box-shadow: 0 0 0 2600px rgba(3, 6, 13, 0.44), 0 0 40px rgba(34,211,238,0.42);
    border: 2.5px solid #22d3ee; opacity: 0;
  }
  #spotlight-tag {
    position: absolute; pointer-events: none;
    padding: 6px 14px; border-radius: 99px;
    font: 700 13px/1 ui-monospace, "SF Mono", Menlo, monospace;
    letter-spacing: 0.05em; color: #f8fafc;
    background: rgba(5,9,18,0.92); border: 1.5px solid #22d3ee;
    box-shadow: 0 12px 30px rgba(0,0,0,0.6);
    opacity: 0; white-space: nowrap;
  }

  /* Compact Floating Frosted-Glass HUD (stays out of the way of Retina UI!) */
  #hud {
    position: absolute; left: 118px; bottom: 146px; width: 356px;
    border-radius: 18px; padding: 18px 20px; z-index: 35;
    transform-origin: bottom left; will-change: transform, opacity;
  }
  #hud-badge {
    position: absolute; left: 118px; bottom: 146px; z-index: 36;
    display: flex; align-items: center; gap: 10px;
    padding: 10px 18px; border-radius: 99px;
    font: 700 15px/1 ui-monospace, "SF Mono", Menlo, monospace;
    opacity: 0; pointer-events: none;
  }
  .hud-eyebrow { font: 700 11px/1 ui-monospace, "SF Mono", Menlo, monospace; letter-spacing: 0.09em; color: #94a3b8; text-transform: uppercase; }
  .hud-title { font-size: 24px; font-weight: 800; letter-spacing: -0.025em; margin-top: 6px; line-height: 1.1; }
  .hud-ck { display: flex; flex-direction: column; gap: 7px; margin-top: 12px; }
  .hck-row { display: flex; align-items: center; gap: 10px; font-size: 14px; font-weight: 600; color: #cbd5e1; }
  .hck-dot { width: 19px; height: 19px; border-radius: 50%; flex-shrink: 0; display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 800; }

  /* Full-Canvas Kinetic Lead-In / Story Scenes */
  .full-canvas {
    position: absolute; inset: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; padding: 60px 100px 110px;
  }
  .mask-clip { overflow: hidden; padding-bottom: 6px; }
  .val-row { display: grid; grid-template-columns: 440px 44px 440px 44px 510px; align-items: center; width: 1478px; }
  .val-cell { padding: 24px 28px; border-radius: 18px; font-size: 27px; font-weight: 700; letter-spacing: -0.02em; }
  .val-arrow { text-align: center; font-size: 28px; font-weight: 800; color: #22d3ee; }

  /* Kinetic Chapter Pill Banner (brief 1.5s pop-in on live scene open) */
  #chapter-flash {
    position: absolute; top: 124px; right: 124px; z-index: 45;
    padding: 9px 16px; border-radius: 99px;
    font: 700 13px/1 ui-monospace, "SF Mono", Menlo, monospace;
    letter-spacing: 0.06em; color: #f8fafc;
    background: rgba(7,12,24,0.88); backdrop-filter: blur(18px);
    opacity: 0; pointer-events: none;
  }
</style>
</head>
<body>
  <div id="bg-mesh"></div>
  <div id="bg-grid"></div>
  <div id="bg-vignette"></div>
  <div id="stage"></div>

<script>
const BASE_URL = ${JSON.stringify(baseUrl)};
const STEPS = ["Detect", "Remember", "Promote", "Protect", "Prove"];
const VW = 1736, VH = 818;

function clamp(v, a = 0, b = 1) { return Math.max(a, Math.min(b, v)); }
function lerp(a, b, t) { return a + (b - a) * clamp(t); }
function easeOut(x) { x = clamp(x); return 1 - Math.pow(1 - x, 3); }
function easeInOut(x) { x = clamp(x); return x * x * (3 - 2 * x); }
function spring(t, t0, zeta = 0.68, wn = 11.5) {
  const dt = t - t0;
  if (dt <= 0) return 0;
  if (zeta >= 1) return clamp(1 - Math.exp(-wn * dt) * (1 + wn * dt), 0, 1.04);
  const wd = wn * Math.sqrt(1 - zeta * zeta);
  return 1 - Math.exp(-zeta * wn * dt) * (Math.cos(wd * dt) + (zeta / Math.sqrt(1 - zeta * zeta)) * Math.sin(wd * dt));
}
function hexAlpha(hex, a) {
  const h = hex.replace('#', '');
  const r = parseInt(h.slice(0,2),16), g = parseInt(h.slice(2,4),16), b = parseInt(h.slice(4,6),16);
  return 'rgba(' + r + ',' + g + ',' + b + ',' + clamp(a).toFixed(3) + ')';
}
function shieldSVG(size, color) {
  return '<svg width="' + size + '" height="' + size + '" viewBox="0 0 100 100" fill="none">' +
    '<defs><linearGradient id="sg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="' + color + '" stop-opacity="0.34"/><stop offset="100%" stop-color="#0e1627" stop-opacity="0.90"/></linearGradient></defs>' +
    '<path d="M50 6 L88 22 L82 62 C78 78 65 89 50 95 C35 89 22 78 18 62 L12 22 Z" fill="url(#sg)" stroke="' + color + '" stroke-width="4.5" stroke-linejoin="round"/>' +
    '<path d="M33 51 L45 63 L69 38" stroke="#ffffff" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>' +
    '</svg>';
}
function personSVG(size, color, glow) {
  const style = glow ? 'filter:drop-shadow(0 0 8px ' + hexAlpha(color, 0.55) + ');' : '';
  return '<svg width="' + size + '" height="' + Math.round(size * 1.15) + '" viewBox="0 0 36 42" style="' + style + '">' +
    '<circle cx="18" cy="11" r="7.5" fill="' + color + '"/>' +
    '<rect x="6" y="21" width="24" height="19" rx="8" fill="' + color + '"/>' +
    '</svg>';
}

let SCENE = null;
let clipImgEl = null;

function topRailHTML(activeIdx, color) {
  let segs = '';
  for (let i = 0; i < STEPS.length; i++) {
    const cls = i < activeIdx ? 'past' : (i === activeIdx ? 'active' : '');
    const fillCol = i < activeIdx ? hexAlpha(color, 0.55) : (i === activeIdx ? color : 'transparent');
    segs += '<div class="step-seg">' +
      '<div class="step-lbl ' + cls + '">' + (i + 1) + '. ' + STEPS[i] + '</div>' +
      '<div class="step-track"><div class="step-fill" id="sf-' + i + '" style="width:' + (i < activeIdx ? 100 : 0) + '%;background:' + fillCol + ';color:' + color + '">' +
      (i === activeIdx ? '<div class="step-dot"></div>' : '') +
      '</div></div></div>';
  }
  return '<div id="top-rail">' + segs + '<div class="brand-tag">MEKOSUN V3.6</div></div>';
}

function buildHudBody(s) {
  let body = '';
  if (s.id === 's04_detect') {
    body = '<div style="display:flex;align-items:center;gap:14px;margin-top:10px;">' +
      '<svg width="112" height="68" viewBox="0 0 112 68">' +
        '<defs><linearGradient id="hgg" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="#3b82f6"/><stop offset="55%" stop-color="#f59e0b"/><stop offset="100%" stop-color="#f43f5e"/></linearGradient></defs>' +
        '<path d="M 10 60 A 46 46 0 0 1 102 60" fill="none" stroke="rgba(148,163,184,0.18)" stroke-width="11" stroke-linecap="round"/>' +
        '<path id="hg-arc" d="M 10 60 A 46 46 0 0 1 102 60" fill="none" stroke="url(#hgg)" stroke-width="11" stroke-linecap="round" stroke-dasharray="144.5" stroke-dashoffset="118"/>' +
        '<text id="hg-num" x="56" y="54" text-anchor="middle" fill="#22d3ee" font-size="28" font-weight="800">18</text>' +
      '</svg>' +
      '<div><div id="hg-lbl" style="font:700 13px/1 ui-monospace,monospace;color:#22d3ee;">STEP 1</div>' +
      '<div style="font-size:13px;color:#94a3b8;margin-top:4px;">ACCT-1001 · ATO-A-01</div></div></div>';
  } else if (s.id === 's05_promote') {
    body = '<div style="display:flex;flex-direction:column;gap:6px;margin-top:10px;">' + s.chips.map((c, i) =>
      '<div id="hchip-' + i + '" style="display:flex;justify-content:space-between;padding:7px 10px;border-radius:9px;background:rgba(5,9,18,0.62);border:1px solid rgba(148,163,184,0.16);font-size:13px;">' +
      '<span style="color:#94a3b8;font-weight:600;">' + c.k + '</span>' +
      '<span style="font:700 12px/1 ui-monospace,monospace;color:' + c.col + ';">' + c.v + '</span></div>'
    ).join('') + '</div>';
  } else if (s.id === 's06_protect') {
    body = '<div id="hpb" style="margin-top:10px;padding:12px 14px;border-radius:12px;background:rgba(5,9,18,0.62);border:1.5px solid #f59e0b;display:flex;justify-content:space-between;align-items:center;">' +
      '<div><div id="hpbn" style="font-size:28px;font-weight:800;color:#f59e0b;">RECALLING</div>' +
      '<div style="font-size:12px;color:#94a3b8;">ACCT-1007 · new account</div></div>' +
      '<span id="hpbs" style="font:700 12px/1 ui-monospace,monospace;padding:6px 10px;border-radius:99px;background:rgba(245,158,11,0.16);color:#f59e0b;">TTP HIT</span></div>';
  } else if (s.id === 's07_edges') {
    body = '<div style="display:flex;flex-direction:column;gap:7px;margin-top:10px;">' + s.bars.map((b, i) =>
      '<div id="heb-' + i + '" style="padding:8px 10px;border-radius:10px;background:rgba(5,9,18,0.62);border:1px solid rgba(148,163,184,0.16);">' +
      '<div style="display:flex;justify-content:space-between;font-size:13px;"><span style="font-weight:700;color:#f8fafc;">' + b.label + '</span>' +
      '<span style="font:700 11px/1 ui-monospace,monospace;color:' + b.col + ';">' + b.badge + '</span></div>' +
      '<div style="height:4px;border-radius:99px;background:rgba(148,163,184,0.14);margin-top:6px;overflow:hidden;"><div id="hebf-' + i + '" style="height:100%;width:0%;background:' + b.col + ';"></div></div></div>'
    ).join('') + '</div>';
  } else if (s.id === 's08_prove') {
    body = '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:7px;margin-top:10px;">' + s.cards.map((c, i) =>
      '<div id="hpc-' + i + '" style="padding:8px 9px;border-radius:10px;background:rgba(5,9,18,0.62);border:1px solid rgba(148,163,184,0.16);text-align:center;">' +
      '<div style="font:700 9px/1 ui-monospace,monospace;color:' + c.col + ';">' + c.short + '</div>' +
      '<div id="hpcv-' + i + '" style="font-size:17px;font-weight:800;color:#f8fafc;margin-top:4px;">0</div></div>'
    ).join('') + '</div>' +
    '<div style="margin-top:9px;display:flex;flex-direction:column;gap:5px;">' + s.ml.map((m, i) =>
      '<div style="display:grid;grid-template-columns:82px 1fr 34px;align-items:center;gap:6px;font-size:11px;">' +
      '<span style="color:#cbd5e1;font-weight:600;">' + m.lbl + '</span>' +
      '<div style="height:6px;border-radius:4px;background:rgba(148,163,184,0.16);overflow:hidden;"><div id="hmlf-' + i + '" style="height:100%;width:0%;background:' + m.col + ';"></div></div>' +
      '<span style="font:700 11px/1 ui-monospace,monospace;color:' + m.col + ';text-align:right;">' + m.val.toFixed(2) + '</span></div>'
    ).join('') + '</div>';
  }
  if (s.checklist) {
    body += '<div class="hud-ck">' + s.checklist.map((it, i) =>
      '<div class="hck-row" id="hck-' + i + '">' +
      '<div class="hck-dot" id="hckd-' + i + '">' + (i + 1) + '</div>' +
      '<span>' + it.t + '</span></div>'
    ).join('') + '</div>';
  }
  return body;
}

function mountLiveLayout(s) {
  const stage = document.getElementById('stage');
  // Place floating HUD on bottom-left or top-left depending on active focus side
  const hudPos = s.hudCorner === 'top-left' ? 'top:118px;bottom:auto;' : 'bottom:138px;top:auto;';
  stage.innerHTML =
    topRailHTML(s.stepIdx, s.accent) +
    '<div id="hero-wrap"><div id="hero-frame">' +
      '<div id="win-bar">' +
        '<div class="dot" style="background:#f43f5e"></div><div class="dot" style="background:#f59e0b"></div><div class="dot" style="background:#10b981"></div>' +
        '<div class="crumb">' + s.breadcrumb + '</div>' +
        '<div class="res-pill">2.7K RETINA CAPTURE</div>' +
        '<div class="live-pill"><div class="live-dot"></div>DARK UI</div>' +
      '</div>' +
      '<div id="win-viewport">' +
        '<img id="clip-img" alt=""/>' +
        '<div id="spotlight-mask"></div>' +
        '<div id="spotlight-tag"></div>' +
      '</div>' +
    '</div></div>' +
    '<div id="hud" class="glass" style="' + hudPos + '">' +
      '<div class="hud-eyebrow">' + s.eyebrow + '</div>' +
      '<div class="hud-title" style="color:' + s.accent + ';">' + s.hudTitle + '</div>' +
      buildHudBody(s) +
    '</div>' +
    '<div id="hud-badge" class="glass" style="' + hudPos + 'border:1.5px solid ' + s.accent + ';color:' + s.accent + ';">' + s.compactBadge + '</div>' +
    '<div id="chapter-flash" style="border:1.5px solid ' + s.accent + ';">' + s.chapterTag + '</div>';
  clipImgEl = document.getElementById('clip-img');
}

function mountFullScene(s) {
  const stage = document.getElementById('stage');
  if (s.id === 's01_hook') {
    stage.innerHTML = '<div class="full-canvas">' +
      '<div id="h-shield" style="position:relative;display:flex;align-items:center;justify-content:center;margin-bottom:26px;">' +
        '<div id="h-halo" style="position:absolute;width:190px;height:190px;border-radius:50%;border:2px solid rgba(16,185,129,0.35);box-shadow:0 0 80px rgba(16,185,129,0.28);"></div>' +
        shieldSVG(126, '#10b981') +
      '</div>' +
      '<div class="mask-clip"><div id="h-word" style="font-size:108px;font-weight:800;letter-spacing:-0.04em;color:#ffffff;line-height:1;">MEKOSUN</div></div>' +
      '<div id="h-bar" style="width:420px;height:5px;border-radius:99px;margin:22px 0 30px;background:linear-gradient(90deg,#10b981,#22d3ee,#3b82f6);box-shadow:0 0 26px rgba(34,211,238,0.5);"></div>' +
      '<div class="mask-clip"><div id="h-q" style="font-size:46px;font-weight:700;letter-spacing:-0.025em;color:#22d3ee;text-align:center;">What if every fraud agent remembered every attacker?</div></div>' +
      '<div id="h-sub" style="margin-top:20px;font-size:23px;color:#94a3b8;">Meko Cloud &nbsp;·&nbsp; YugabyteDB AMP PG 19 &nbsp;·&nbsp; Gemini 3.5 Flash-Lite</div>' +
    '</div>';
  } else if (s.id === 's02_problem') {
    let atkIcons = '', fpIcons = '';
    for (let i = 0; i < s.totAtk; i++) atkIcons += '<div id="ai-' + i + '" style="display:flex;justify-content:center;">' + personSVG(36, '#f43f5e', false) + '</div>';
    for (let i = 0; i < s.totFp; i++) fpIcons += '<div id="fi-' + i + '" style="display:flex;justify-content:center;">' + personSVG(54, '#f43f5e', false) + '</div>';
    stage.innerHTML = '<div class="full-canvas" style="align-items:stretch;justify-content:flex-start;padding:74px 116px 115px;gap:28px;">' +
      '<div style="font-size:48px;font-weight:800;letter-spacing:-0.03em;">Siloed detectors miss slow attacks and block real customers</div>' +
      '<div class="glass" style="border-radius:24px;padding:30px 38px;display:grid;grid-template-columns:1fr 390px;gap:38px;align-items:center;">' +
        '<div><div style="font:700 15px/1 ui-monospace,monospace;letter-spacing:0.09em;color:#94a3b8;margin-bottom:20px;">SLOW-BURN &amp; COORDINATED ATTACKS  (' + s.totAtk + ' CAMPAIGNS)</div>' +
          '<div style="position:relative;"><div id="p-scan" style="position:absolute;top:-10px;bottom:-10px;width:64px;border-radius:14px;background:linear-gradient(90deg,transparent,rgba(34,211,238,0.18),transparent);border:1px solid rgba(34,211,238,0.22);pointer-events:none;"></div>' +
          '<div style="display:grid;grid-template-columns:repeat(19,1fr);gap:14px 10px;">' + atkIcons + '</div></div>' +
          '<div style="height:10px;border-radius:99px;background:rgba(148,163,184,0.14);margin-top:24px;overflow:hidden;"><div id="p-bar38" style="height:100%;width:16%;border-radius:99px;background:#10b981;"></div></div></div>' +
        '<div style="padding-left:16px;border-left:1px solid rgba(148,163,184,0.16);">' +
          '<div id="p-stat1" style="font-size:80px;font-weight:800;letter-spacing:-0.04em;color:#f43f5e;line-height:1;">' + s.baseCaught + ' / ' + s.totAtk + '</div>' +
          '<div id="p-lbl1" style="font-size:25px;font-weight:700;margin-top:12px;">caught by siloed detectors</div>' +
          '<div id="p-sub1" style="font-size:19px;color:#94a3b8;margin-top:6px;">15.8% catch &nbsp;·&nbsp; $' + s.basePrev.toLocaleString() + ' saved</div></div></div>' +
      '<div id="p-row2" class="glass" style="border-radius:24px;padding:30px 38px;display:grid;grid-template-columns:1fr 390px;gap:38px;align-items:center;">' +
        '<div><div style="font:700 15px/1 ui-monospace,monospace;letter-spacing:0.09em;color:#94a3b8;margin-bottom:20px;">LEGITIMATE TRAVELER &amp; KYA CHECKS  (' + s.totFp + ' SCENARIOS)</div>' +
          '<div style="display:grid;grid-template-columns:repeat(8,1fr);gap:14px;">' + fpIcons + '</div></div>' +
        '<div style="padding-left:16px;border-left:1px solid rgba(148,163,184,0.16);">' +
          '<div id="p-stat2" style="font-size:80px;font-weight:800;letter-spacing:-0.04em;color:#f43f5e;line-height:1;">' + s.baseFp + ' / ' + s.totFp + '</div>' +
          '<div id="p-lbl2" style="font-size:25px;font-weight:700;margin-top:12px;">wrongly blocked (62.5% FP)</div>' +
          '<div id="p-sub2" style="font-size:19px;color:#94a3b8;margin-top:6px;">Payments never saw travel notice</div></div></div>' +
      '<div style="font:500 16px/1 ui-monospace,monospace;color:rgba(148,163,184,0.68);">2,600-event benchmark &nbsp;·&nbsp; 40 campaigns &nbsp;·&nbsp; synthetic dataset</div>' +
    '</div>';
  } else if (s.id === 's03_loop') {
    const nCols = ["#22d3ee", "#3b82f6", "#8b5cf6", "#f59e0b", "#10b981"];
    let nodes = '';
    for (let i = 0; i < 5; i++) {
      const ang = (-90 + i * 72) * Math.PI / 180;
      const nx = 300 + Math.round(215 * Math.cos(ang));
      const ny = 290 + Math.round(215 * Math.sin(ang));
      nodes += '<g transform="translate(' + nx + ',' + ny + ')">' +
        '<circle id="lnc-' + i + '" r="52" fill="#0e1627" stroke="' + nCols[i] + '" stroke-width="4"/>' +
        '<text y="-7" text-anchor="middle" fill="#f8fafc" font-size="25" font-weight="800">' + (i + 1) + '</text>' +
        '<text y="19" text-anchor="middle" fill="#f8fafc" font-size="15" font-weight="700">' + STEPS[i] + '</text></g>';
    }
    stage.innerHTML = '<div class="full-canvas" style="justify-content:flex-start;padding-top:64px;">' +
      '<div style="font-size:48px;font-weight:800;letter-spacing:-0.03em;margin-bottom:8px;">One loop turns every incident into shared defense</div>' +
      '<svg width="600" height="580" viewBox="0 0 600 580" style="overflow:visible;">' +
        '<defs><filter id="glw"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>' +
        '<circle cx="300" cy="290" r="215" fill="none" stroke="rgba(148,163,184,0.16)" stroke-width="10"/>' +
        '<circle id="l-arc" cx="300" cy="290" r="215" fill="none" stroke="#22d3ee" stroke-width="10" stroke-linecap="round" stroke-dasharray="1351" stroke-dashoffset="1351" transform="rotate(-90 300 290)" filter="url(#glw)"/>' +
        '<circle id="l-breath" cx="300" cy="290" r="126" fill="none" stroke="rgba(34,211,238,0.22)" stroke-width="2"/>' +
        '<g id="l-orb" filter="url(#glw)"><circle r="13" fill="rgba(34,211,238,0.38)"/><circle r="6" fill="#ffffff"/></g>' +
        '<text id="l-ct" x="300" y="282" text-anchor="middle" fill="#22d3ee" font-size="44" font-weight="800" letter-spacing="-1">Detect</text>' +
        '<text id="l-cs" x="300" y="320" text-anchor="middle" fill="#94a3b8" font-size="20">Spot weak cues early</text>' + nodes +
      '</svg>' +
      '<div style="display:grid;grid-template-columns:1fr 1fr;gap:34px;width:1240px;margin-top:8px;">' +
        '<div id="chip-yb" class="glass" style="padding:22px 28px;border-radius:18px;border-left:5px solid #3b82f6;">' +
          '<div style="font-size:26px;font-weight:800;color:#3b82f6;">YugabyteDB AMP PG 19</div>' +
          '<div style="font-size:18px;color:#cbd5e1;margin-top:6px;">2,600 raw events &nbsp;·&nbsp; 48h motif SQL &nbsp;·&nbsp; no prompt bloat</div>' +
          '<div style="height:7px;border-radius:99px;background:rgba(148,163,184,0.14);margin-top:14px;overflow:hidden;"><div id="yb-fill" style="height:100%;width:10%;background:#3b82f6;border-radius:99px;"></div></div></div>' +
        '<div id="chip-mk" class="glass" style="padding:22px 28px;border-radius:18px;border-left:5px solid #8b5cf6;">' +
          '<div style="font-size:26px;font-weight:800;color:#8b5cf6;">Meko Cloud</div>' +
          '<div style="font-size:18px;color:#cbd5e1;margin-top:6px;">Shared cognition &nbsp;·&nbsp; -' + s.tokRedPct.toFixed(1) + '% client prompt tokens</div>' +
          '<div style="height:7px;border-radius:99px;background:rgba(148,163,184,0.14);margin-top:14px;overflow:hidden;"><div id="mk-fill" style="height:100%;width:10%;background:#8b5cf6;border-radius:99px;"></div></div></div></div></div>';
  } else if (s.id === 's09_value') {
    let rows = s.rows.map((r, i) =>
      '<div id="vr-' + i + '" class="val-row">' +
        '<div class="glass val-cell" style="color:#f8fafc;border-left:5px solid ' + r.col + ';">' + r.c1 + '</div>' +
        '<div class="val-arrow">›</div>' +
        '<div class="glass val-cell" style="color:#22d3ee;">' + r.c2 + '</div>' +
        '<div class="val-arrow" style="color:' + r.col + ';">›</div>' +
        '<div class="glass val-cell" style="color:#ffffff;border:1.5px solid ' + hexAlpha(r.col, 0.55) + ';background:' + hexAlpha(r.col, 0.22) + ';">' + r.c3 + '</div></div>'
    ).join('');
    stage.innerHTML = '<div class="full-canvas" style="gap:24px;">' +
      '<div style="width:1478px;font-size:50px;font-weight:800;letter-spacing:-0.03em;margin-bottom:8px;">From capability, to metric, to business value</div>' +
      '<div class="val-row" style="margin-bottom:-6px;">' +
        '<div style="font:700 16px/1 ui-monospace,monospace;letter-spacing:0.1em;color:#94a3b8;padding-left:10px;">WHAT WE USE</div><div></div>' +
        '<div style="font:700 16px/1 ui-monospace,monospace;letter-spacing:0.1em;color:#94a3b8;padding-left:10px;">WHAT WE TRACK</div><div></div>' +
        '<div style="font:700 16px/1 ui-monospace,monospace;letter-spacing:0.1em;color:#10b981;padding-left:10px;">WHAT YOU GAIN</div></div>' + rows + '</div>';
  } else if (s.id === 's10_close') {
    stage.innerHTML = '<div class="full-canvas" style="gap:18px;padding-bottom:130px;">' +
      '<div style="position:relative;display:flex;align-items:center;justify-content:center;margin-bottom:6px;">' +
        '<div id="c-halo" style="position:absolute;width:145px;height:145px;border-radius:50%;border:2px solid rgba(16,185,129,0.34);box-shadow:0 0 60px rgba(16,185,129,0.22);"></div>' +
        shieldSVG(94, '#10b981') + '</div>' +
      '<div style="font-size:74px;font-weight:800;letter-spacing:-0.035em;line-height:1;">MEKOSUN</div>' +
      '<div style="font-size:34px;font-weight:700;color:#22d3ee;letter-spacing:-0.02em;margin-bottom:22px;">Remember the attacker. Protect the customer.</div>' +
      '<div style="display:flex;gap:64px;">' +
        '<div id="qr-0" class="glass" style="width:390px;padding:30px;border-radius:26px;text-align:center;border:2px solid rgba(16,185,129,0.55);">' +
          '<div style="display:inline-block;padding:12px;border-radius:16px;background:#f8fafc;"><img src="' + BASE_URL + '/qr/qr_hosted.png" width="210" height="210" style="display:block;"/></div>' +
          '<div style="font-size:23px;font-weight:800;margin-top:18px;">Live Interactive Console</div>' +
          '<div style="font:600 15px/1 ui-monospace,monospace;color:#10b981;margin-top:8px;">axen46-mekosun.static.hf.space</div></div>' +
        '<div id="qr-1" class="glass" style="width:390px;padding:30px;border-radius:26px;text-align:center;border:2px solid rgba(59,130,246,0.55);">' +
          '<div style="display:inline-block;padding:12px;border-radius:16px;background:#f8fafc;"><img src="' + BASE_URL + '/qr/qr_github.png" width="210" height="210" style="display:block;"/></div>' +
          '<div style="font-size:23px;font-weight:800;margin-top:18px;">Public GitHub Repository</div>' +
          '<div style="font:600 15px/1 ui-monospace,monospace;color:#3b82f6;margin-top:8px;">github.com/axen46/MEKOSUN</div></div></div>' +
      '<div style="margin-top:20px;font-size:17px;color:rgba(148,163,184,0.78);">Synthetic benchmark data &nbsp;·&nbsp; Live cloud trio verified &nbsp;·&nbsp; Narrated with an AI voice</div></div>';
  }
}

window.loadScene = async function(s) {
  SCENE = s;
  if (s.kind === 'live') mountLiveLayout(s);
  else mountFullScene(s);
  await document.fonts.ready;
  return true;
};

window.renderFrame = async function(fi, t) {
  const s = SCENE;
  document.getElementById('bg-grid').style.backgroundPosition = (t * 9).toFixed(1) + 'px ' + (t * 5).toFixed(1) + 'px';
  document.getElementById('bg-mesh').style.transform = 'translate(' + (Math.sin(t * 0.25) * 16).toFixed(1) + 'px,' + (Math.cos(t * 0.20) * 10).toFixed(1) + 'px)';

  if (s.kind === 'live') {
    const sf = document.getElementById('sf-' + s.stepIdx);
    if (sf) sf.style.width = clamp(t / Math.max(0.5, s.dur) * 100, 4, 100).toFixed(2) + '%';

    // Chapter flash pill in first 2.2s
    const cf = document.getElementById('chapter-flash');
    if (cf) {
      const a = Math.min(easeOut(t / 0.35), easeOut((2.6 - t) / 0.45));
      cf.style.opacity = clamp(a).toFixed(3);
      cf.style.transform = 'translateY(' + ((1 - easeOut(t / 0.35)) * -10).toFixed(1) + 'px)';
    }

    // Double-buffered proportional swap across true 2560x1440 Retina frames
    if (s.frameCount > 0 && clipImgEl) {
      const totalF = Math.max(1, Math.round(s.dur * 30));
      const idx = Math.min(s.frameCount, Math.max(1, Math.round((fi / Math.max(1, totalF - 1)) * (s.frameCount - 1)) + 1));
      const url = BASE_URL + '/' + s.frameDir + '/f_' + String(idx).padStart(5, '0') + '.jpg';
      if (clipImgEl.dataset.src !== url) {
        const nextImg = new Image();
        nextImg.src = url;
        await nextImg.decode().then(() => {
          clipImgEl.dataset.src = url;
          clipImgEl.src = url;
        }).catch(() => {});
      }
    }

    // Compute smooth camera macro-zoom (1.0x -> 1.85x Retina!)
    let z = 1.0, fx = 0.5, fy = 0.5;
    if (s.zooms) {
      for (const zg of s.zooms) {
        if (t >= zg.t0) {
          const p = easeInOut((t - zg.t0) / Math.max(0.4, zg.t1 - zg.t0));
          z = lerp(zg.z0, zg.z1, p);
          fx = lerp(zg.fx0, zg.fx1, p);
          fy = lerp(zg.fy0, zg.fy1, p);
        }
      }
    }

    // Gentle 3D perspective glide flattening cleanly during macro close-ups
    const enter = spring(t, 0, 0.78, 8.0);
    const flat = clamp((z - 1.0) / 0.55);
    const rotY = lerp(-2.2, 0.0, flat) + Math.sin(t * 0.4) * 0.16 * (1 - flat);
    const rotX = lerp(0.9, 0.0, flat);
    const ws = lerp(0.97, 1.0, clamp(enter, 0, 1.02));
    document.getElementById('hero-wrap').style.transform =
      'rotateY(' + rotY.toFixed(3) + 'deg) rotateX(' + rotX.toFixed(3) + 'deg) scale(' + ws.toFixed(4) + ')';

    if (clipImgEl) {
      const maxTx = VW * (z - 1), maxTy = VH * (z - 1);
      const tx = -clamp(fx * VW * z - VW / 2, 0, maxTx);
      const ty = -clamp(fy * VH * z - VH / 2, 0, maxTy);
      clipImgEl.style.transform = 'translate(' + tx.toFixed(1) + 'px,' + ty.toFixed(1) + 'px) scale(' + z.toFixed(4) + ')';
    }

    // Auto-compact floating HUD into minimal pill during deep macro-zooms (gives UI max breathing room!)
    const compactThreshold = s.compactAt || 1.62;
    const isCompact = z >= compactThreshold;
    const hud = document.getElementById('hud');
    const hbadge = document.getElementById('hud-badge');
    const hSp = spring(t, 0.08, 0.76, 10);
    hud.style.opacity = isCompact ? '0' : clamp(hSp, 0, 1).toFixed(3);
    hud.style.transform = 'translateY(' + ((1 - clamp(hSp, 0, 1.03)) * 20).toFixed(1) + 'px) scale(' + (isCompact ? '0.92' : '1') + ')';
    hbadge.style.opacity = isCompact ? '1' : '0';

    // Update checklist dots
    if (s.checklist) {
      for (let i = 0; i < s.checklist.length; i++) {
        const it = s.checklist[i];
        const p = t >= it.cue ? easeOut((t - it.cue) / 0.35) : 0;
        const row = document.getElementById('hck-' + i);
        const dot = document.getElementById('hckd-' + i);
        row.style.opacity = (0.38 + 0.62 * p).toFixed(3);
        row.style.color = p > 0.1 ? '#ffffff' : '#cbd5e1';
        dot.style.background = p > 0.1 ? s.accent : 'rgba(30,41,59,0.9)';
        dot.style.color = p > 0.1 ? '#04070e' : '#94a3b8';
        dot.textContent = p > 0.25 ? '✓' : String(i + 1);
      }
    }

    // Scene-specific compact HUD widgets
    if (s.id === 's04_detect') {
      const c = s.cues;
      let val = 18, lbl = 'STEP 1', col = '#3b82f6';
      if (t >= c.blk) { val = lerp(78, 94, easeOut((t - c.blk)/0.5)); lbl = 'BLOCKED · STEP 6'; col = '#f43f5e'; }
      else if (t >= c.sup) { val = lerp(64, 78, easeOut((t - c.sup)/0.5)); lbl = 'STEP 5'; col = '#f59e0b'; }
      else if (t >= c.dev) { val = lerp(42, 64, easeOut((t - c.dev)/0.5)); lbl = 'STEP 3'; col = '#f59e0b'; }
      else if (t >= c.login) { val = lerp(18, 42, easeOut((t - c.login)/0.5)); lbl = 'STEP 2'; col = '#22d3ee'; }
      document.getElementById('hg-arc').setAttribute('stroke-dashoffset', (144.5 * (1 - val / 100)).toFixed(1));
      const gn = document.getElementById('hg-num'); gn.textContent = String(Math.round(val)); gn.setAttribute('fill', col);
      const gl = document.getElementById('hg-lbl'); gl.textContent = lbl; gl.style.color = col;
    } else if (s.id === 's05_promote') {
      s.chips.forEach((c, i) => {
        const el = document.getElementById('hchip-' + i);
        const p = t >= c.t ? easeOut((t - c.t) / 0.35) : 0;
        el.style.opacity = (0.35 + 0.65 * p).toFixed(3);
        el.style.borderColor = p > 0.1 ? hexAlpha(c.col, 0.55) : 'rgba(148,163,184,0.16)';
      });
    } else if (s.id === 's06_protect') {
      if (t >= s.cues.blk) {
        document.getElementById('hpb').style.borderColor = '#10b981';
        document.getElementById('hpbn').textContent = 'STEP 1'; document.getElementById('hpbn').style.color = '#10b981';
        document.getElementById('hpbs').textContent = 'BLOCKED COLD'; document.getElementById('hpbs').style.color = '#10b981';
        document.getElementById('hpbs').style.background = 'rgba(16,185,129,0.18)';
      }
    } else if (s.id === 's07_edges') {
      s.bars.forEach((b, i) => {
        const p = t >= b.t ? easeOut((t - b.t) / 0.55) : 0;
        document.getElementById('heb-' + i).style.opacity = (0.34 + 0.66 * p).toFixed(3);
        document.getElementById('heb-' + i).style.borderColor = p > 0.1 ? hexAlpha(b.col, 0.55) : 'rgba(148,163,184,0.16)';
        document.getElementById('hebf-' + i).style.width = (b.frac * 100 * p).toFixed(1) + '%';
      });
    } else if (s.id === 's08_prove') {
      s.cards.forEach((c, i) => {
        const p = t >= c.t ? easeOut((t - c.t) / 0.9) : 0;
        document.getElementById('hpc-' + i).style.opacity = (0.38 + 0.62 * clamp(p * 1.5)).toFixed(3);
        const vEl = document.getElementById('hpcv-' + i);
        if (c.kind === 'tokens') vEl.textContent = Math.round(lerp(0, c.val, p) / 1000) + 'K';
        else if (c.kind === 'ms') vEl.textContent = t >= c.t ? lerp(1.20, c.val, p).toFixed(2) + 'ms' : 'LIVE';
        else vEl.textContent = Math.round(lerp(0, c.val, p)) + '';
      });
      const pm = t >= s.mlT ? easeOut((t - s.mlT) / 0.9) : 0.14;
      s.ml.forEach((m, i) => { document.getElementById('hmlf-' + i).style.width = (m.val * 100 * pm).toFixed(1) + '%'; });
    }

    // Subtle contextual spotlight dimming mask
    const mask = document.getElementById('spotlight-mask');
    const tag = document.getElementById('spotlight-tag');
    let activeSpot = null;
    if (s.spotlights) for (const sp of s.spotlights) if (t >= sp.t0 && t <= sp.t1) activeSpot = sp;
    if (activeSpot) {
      const a = Math.min(easeOut((t - activeSpot.t0) / 0.35), easeOut((activeSpot.t1 - t) / 0.35));
      mask.style.opacity = a.toFixed(3);
      mask.style.left = activeSpot.x + 'px'; mask.style.top = activeSpot.y + 'px';
      mask.style.width = activeSpot.w + 'px'; mask.style.height = activeSpot.h + 'px';
      mask.style.borderColor = activeSpot.col;
      mask.style.boxShadow = '0 0 0 2600px rgba(3,6,13,' + (0.44 * a).toFixed(3) + '), 0 0 40px ' + hexAlpha(activeSpot.col, 0.55);
      tag.style.opacity = a.toFixed(3); tag.textContent = activeSpot.label;
      tag.style.borderColor = activeSpot.col;
      tag.style.left = Math.max(16, Math.min(VW - 280, activeSpot.x)) + 'px';
      tag.style.top = Math.max(12, activeSpot.y - 34) + 'px';
    } else {
      mask.style.opacity = '0'; tag.style.opacity = '0';
    }
    return true;
  }

  // Full-Canvas Scenes
  if (s.id === 's01_hook') {
    const p1 = spring(t, 0.0, 0.72, 10);
    const p2 = spring(t, s.cues.q, 0.72, 10);
    document.getElementById('h-shield').style.transform = 'scale(' + clamp(p1, 0.6, 1.06).toFixed(4) + ')';
    document.getElementById('h-halo').style.transform = 'scale(' + (1 + 0.09 * Math.sin(t * 2.6)).toFixed(4) + ')';
    document.getElementById('h-word').style.transform = 'translateY(' + ((1 - clamp(p1, 0, 1.03)) * 110).toFixed(1) + 'px)';
    document.getElementById('h-bar').style.transform = 'scaleX(' + clamp(p1, 0, 1).toFixed(4) + ')';
    document.getElementById('h-q').style.transform = 'translateY(' + ((1 - clamp(p2, 0, 1.03)) * 68).toFixed(1) + 'px)';
    document.getElementById('h-sub').style.opacity = easeOut((t - (s.cues.q + 0.7)) / 0.55).toFixed(3);
  } else if (s.id === 's02_problem') {
    const c = s.cues;
    const flip38 = t >= c.meko38;
    const fp38 = flip38 ? easeOut((t - c.meko38) / 1.4) : 0;
    const scan = document.getElementById('p-scan');
    scan.style.opacity = flip38 ? '0' : '1';
    if (!flip38) scan.style.left = (((t * 0.28) % 1) * 920).toFixed(1) + 'px';
    for (let i = 0; i < s.totAtk; i++) {
      const el = document.getElementById('ai-' + i);
      const isBase = i < s.baseCaught;
      const col = flip38 ? ((isBase || fp38 > (i / s.totAtk) * 0.72 + 0.12) ? '#10b981' : '#f43f5e') : ((isBase && t >= c.silo - 1.2) ? '#10b981' : '#f43f5e');
      if (el.dataset.c !== col) { el.dataset.c = col; el.innerHTML = personSVG(36, col, col === '#10b981'); }
      el.style.opacity = easeOut((t - i * 0.028) / 0.28).toFixed(3);
    }
    document.getElementById('p-bar38').style.width = ((flip38 ? lerp(s.baseCaught / s.totAtk, 1, easeOut((t - c.meko38) / 1.0)) : s.baseCaught / s.totAtk) * 100).toFixed(1) + '%';
    if (flip38) {
      const st1 = document.getElementById('p-stat1');
      st1.textContent = Math.round(lerp(s.baseCaught, s.totAtk, easeOut((t - c.meko38) / 1.0))) + ' / ' + s.totAtk; st1.style.color = '#10b981';
      document.getElementById('p-lbl1').textContent = 'caught before payout (MEKOSUN)';
      const sb1 = document.getElementById('p-sub1'); sb1.textContent = '100.0% catch · $' + s.mekoPrev.toLocaleString() + ' saved'; sb1.style.color = '#22d3ee';
    }
    document.getElementById('p-row2').style.opacity = Math.max(0.22, easeOut((t - (c.travBad - 2.2)) / 0.5)).toFixed(3);
    const flipFp = t >= c.travOk, fpp = flipFp ? easeOut((t - c.travOk) / 0.9) : 0;
    for (let i = 0; i < s.totFp; i++) {
      const el = document.getElementById('fi-' + i);
      const col = (i >= s.baseFp || (flipFp && fpp > i * 0.07 + 0.1)) ? '#10b981' : '#f43f5e';
      if (el.dataset.c !== col) { el.dataset.c = col; el.innerHTML = personSVG(54, col, col === '#10b981'); }
    }
    if (flipFp) {
      const st2 = document.getElementById('p-stat2'); st2.textContent = '0 / ' + s.totFp; st2.style.color = '#10b981';
      document.getElementById('p-lbl2').textContent = 'wrongly blocked (0.0% FP)';
      const sb2 = document.getElementById('p-sub2'); sb2.textContent = 'Signed AAL2 notice recalled cleanly'; sb2.style.color = '#22d3ee';
    }
  } else if (s.id === 's03_loop') {
    const nCols = ["#22d3ee", "#3b82f6", "#8b5cf6", "#f59e0b", "#10b981"];
    const subs = ["Spot weak cues early", "Share across channels", "Gate with zero FP", "Block repeat on Step 1", "Verify live cloud proof"];
    let ai = 0; for (let i = 0; i < 5; i++) if (t >= s.nodeCues[i]) ai = i;
    const pArc = t >= s.nodeCues[0] ? easeOut((t - s.nodeCues[0]) / Math.max(0.8, s.nodeCues[4] - s.nodeCues[0] + 0.8)) : 0;
    document.getElementById('l-arc').setAttribute('stroke-dashoffset', (1351 * (1 - pArc)).toFixed(1));
    const ang = (-90 + t * 65) * Math.PI / 180;
    document.getElementById('l-orb').setAttribute('transform', 'translate(' + (300 + 215 * Math.cos(ang)).toFixed(1) + ',' + (290 + 215 * Math.sin(ang)).toFixed(1) + ')');
    document.getElementById('l-breath').setAttribute('r', (124 + 9 * Math.sin(t * 2.8)).toFixed(1));
    document.getElementById('l-ct').textContent = STEPS[ai]; document.getElementById('l-ct').setAttribute('fill', nCols[ai]);
    document.getElementById('l-cs').textContent = subs[ai];
    for (let i = 0; i < 5; i++) {
      const c = document.getElementById('lnc-' + i);
      c.setAttribute('r', i === ai ? '56' : '50');
      c.setAttribute('fill', t >= s.nodeCues[i] ? hexAlpha(nCols[i], i === ai ? 0.34 : 0.18) : '#0e1627');
    }
    const pYb = t >= s.cues.yb ? easeOut((t - s.cues.yb) / 0.5) : 0.16;
    const pMk = t >= s.cues.mk ? easeOut((t - s.cues.mk) / 0.5) : 0.16;
    document.getElementById('chip-yb').style.opacity = (0.38 + 0.62 * pYb).toFixed(3);
    document.getElementById('chip-mk').style.opacity = (0.38 + 0.62 * pMk).toFixed(3);
    document.getElementById('yb-fill').style.width = (Math.max(0.1, pYb) * 100).toFixed(1) + '%';
    document.getElementById('mk-fill').style.width = (Math.max(0.1, pMk) * 100).toFixed(1) + '%';
  } else if (s.id === 's09_value') {
    s.rows.forEach((r, i) => {
      const el = document.getElementById('vr-' + i);
      el.style.opacity = (0.28 + 0.72 * (t >= r.t ? easeOut((t - r.t) / 0.45) : 0)).toFixed(3);
      el.style.transform = 'translateY(' + ((1 - clamp(t >= r.t ? spring(t, r.t, 0.72, 11) : 0, 0, 1.03)) * 22).toFixed(1) + 'px)';
    });
  } else if (s.id === 's10_close') {
    document.getElementById('c-halo').style.transform = 'scale(' + (1 + 0.11 * Math.sin(t * 2.8)).toFixed(4) + ')';
    const floatY = Math.sin(t * 1.4) * 5;
    document.getElementById('qr-0').style.transform = 'perspective(1200px) rotateY(4deg) translateY(' + ((1 - clamp(spring(t, 0.08, 0.7, 9),0,1.03))*28 + floatY).toFixed(1) + 'px)';
    document.getElementById('qr-1').style.transform = 'perspective(1200px) rotateY(-4deg) translateY(' + ((1 - clamp(spring(t, 0.22, 0.7, 9),0,1.03))*28 - floatY).toFixed(1) + 'px)';
  }
  return true;
};
</script>
</body>
</html>`;
}

function encodeViaFFmpeg(outPath) {
  const ff = spawn(ffmpeg, [
    '-y', '-f', 'image2pipe', '-vcodec', 'mjpeg', '-r', String(fps), '-i', '-',
    '-c:v', 'libx264', '-preset', 'fast', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(fps), '-an',
    outPath,
  ], { stdio: ['pipe', 'ignore', 'pipe'] });
  ff._stderrChunks = [];
  ff.stderr.on('data', (d) => { ff._stderrChunks.push(d); if (ff._stderrChunks.length > 20) ff._stderrChunks.shift(); });
  ff.stdin.on('error', () => {});
  return ff;
}

async function renderScene(browser, baseUrl, scene) {
  const t0 = Date.now();
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  await page.setContent(buildStageHTML(baseUrl), { waitUntil: 'load' });
  await page.evaluate(async (s) => { await window.loadScene(s); }, scene);

  const outMp4 = path.join(workDir, `${scene.id}_seg.mp4`);
  const nFrames = Math.max(1, Math.round(scene.dur * fps));
  const ff = encodeViaFFmpeg(outMp4);
  const donePromise = new Promise((resolve, reject) => {
    ff.on('close', (code) => code === 0 ? resolve() : reject(new Error(`ffmpeg ${code} on ${scene.id}: ${Buffer.concat(ff._stderrChunks).toString().slice(-800)}`)));
    ff.on('error', reject);
  });

  for (let fi = 0; fi < nFrames; fi++) {
    await page.evaluate(async ({ f, sec }) => { await window.renderFrame(f, sec); }, { f: fi, sec: fi / fps });
    const { data } = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 93, clip: { x: 0, y: 0, width, height, scale: 1 } });
    if (ff.stdin.destroyed || ff.killed || ff.exitCode !== null) break;
    if (!ff.stdin.write(Buffer.from(data, 'base64'))) await new Promise((r) => ff.stdin.once('drain', r));
  }
  ff.stdin.end();
  await donePromise;
  await context.close();
  console.log(`Rendered ${scene.id} (${nFrames}f, ${scene.dur.toFixed(2)}s) in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  return outMp4;
}

async function main() {
  const tStart = Date.now();
  const { srv, baseUrl } = await startStaticServer(staticRoot);
  const browser = await chromium.launch({
    headless: true,
    executablePath: fs.existsSync(CHROME_BIN) ? CHROME_BIN : undefined,
    args: ['--disable-gpu-vsync', '--no-sandbox', `--window-size=${width},${height}`],
  });
  try {
    const queue = [...scenes];
    const workers = Array.from({ length: Math.min(3, queue.length) }, async () => {
      while (queue.length > 0) {
        const sc = queue.shift();
        if (sc) await renderScene(browser, baseUrl, sc);
      }
    });
    await Promise.all(workers);
    console.log(`ALL ${scenes.length} CINEMA RETINA SCENES DONE in ${((Date.now() - tStart) / 1000).toFixed(1)}s`);
  } finally {
    await browser.close();
    srv.close();
  }
}

main().catch((err) => { console.error(err); process.exit(1); });
