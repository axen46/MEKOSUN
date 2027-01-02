#!/usr/bin/env node
/**
 * True 2.7K Retina (1366x768 @ 2x DPR = 2732x1536) CDP UI Recorder for MEKOSUN.
 *
 * Bypasses Playwright's blurry default VP8 recordVideo entirely by capturing raw
 * quality-100 CDP screencast frames to /tmp and resampling timestamps cleanly onto
 * a constant 30 fps visually-lossless H.264 MP4 (libx264 -crf 12).
 *
 * Usage:
 *   DEMO_URL=http://127.0.0.1:8088 NODE_PATH=/opt/homebrew/lib/node_modules node scripts/record_retina_clips.mjs
 */

import { createRequire } from 'module';
import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

const require = createRequire(import.meta.url);
const { chromium } = require('/opt/homebrew/lib/node_modules/@playwright/test');

const BASE_URL = process.env.DEMO_URL || 'http://127.0.0.1:8088';
const OUT_ROOT = process.env.RETINA_OUT || '/tmp/mekosun_retina_v4';
const CLIP_DIR = path.join(OUT_ROOT, 'clips');
const CHROME_BIN = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const FFMPEG = process.env.FFMPEG_BIN || '/Library/Frameworks/Python.framework/Versions/3.14/lib/python3.14/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1';

const VP_W = 1366;
const VP_H = 768;
const DPR = 2;
const FPS = 30;

fs.mkdirSync(CLIP_DIR, { recursive: true });

async function injectCursor(page) {
  await page.addStyleTag({
    content: `
      #studio-cursor {
        position: fixed; width: 32px; height: 32px; border-radius: 50%;
        border: 3px solid #22d3ee; background: rgba(34,211,238,0.18);
        box-shadow: 0 0 22px rgba(34,211,238,0.85), 0 0 4px #ffffff;
        pointer-events: none; z-index: 999999; transform: translate(-50%,-50%);
        transition: left 0.42s cubic-bezier(0.22,1,0.36,1), top 0.42s cubic-bezier(0.22,1,0.36,1), transform 0.14s ease, border-color 0.14s ease;
      }
      #studio-cursor.clicking {
        transform: translate(-50%,-50%) scale(0.66);
        border-color: #10b981; background: rgba(16,185,129,0.42);
        box-shadow: 0 0 30px rgba(16,185,129,0.95);
      }
      .studio-ripple {
        position: fixed; width: 22px; height: 22px; border-radius: 50%;
        border: 2.5px solid #10b981; pointer-events: none; z-index: 999998;
        transform: translate(-50%,-50%) scale(1); opacity: 0.92;
        animation: studioRipple 0.55s cubic-bezier(0.22,1,0.36,1) forwards;
      }
      @keyframes studioRipple { to { transform: translate(-50%,-50%) scale(3.5); opacity: 0; } }
    `,
  });
  await page.evaluate(() => {
    if (!document.getElementById('studio-cursor')) {
      const c = document.createElement('div');
      c.id = 'studio-cursor';
      c.style.left = '683px';
      c.style.top = '384px';
      document.body.appendChild(c);
    }
  });
}

async function dismissModalsAndEnforceDark(page) {
  await page.waitForTimeout(400);
  await page.evaluate(() => {
    const dlg = document.getElementById('welcomeModal');
    if (dlg && dlg.open) dlg.close();
  }).catch(() => {});
  await page.keyboard.press('Escape').catch(() => {});
  const isDark = await page.evaluate(() => {
    const m = document.querySelector('meta[name="color-scheme"]');
    const bg = getComputedStyle(document.body).backgroundColor;
    const isDarkBg = bg.includes('9, 11, 16') || bg.includes('11, 15') || bg.includes('7, 9') || (m && m.content === 'dark');
    return isDarkBg;
  });
  if (!isDark) {
    await page.locator('#themeBtn').click({ timeout: 3000 }).catch(() => {});
    await page.waitForTimeout(300);
  }
}

async function moveAndClick(page, locator, { pauseAfter = 1400, label = '' } = {}) {
  try {
    await locator.first().waitFor({ state: 'visible', timeout: 7000 });
    await locator.first().scrollIntoViewIfNeeded().catch(() => {});
    const box = await locator.first().boundingBox();
    if (!box) return false;
    const cx = Math.round(box.x + box.width / 2);
    const cy = Math.round(box.y + box.height / 2);
    await page.evaluate(({ x, y }) => {
      const el = document.getElementById('studio-cursor');
      if (el) { el.style.left = x + 'px'; el.style.top = y + 'px'; }
    }, { x: cx, y: cy });
    await page.waitForTimeout(440);
    await page.evaluate(({ x, y }) => {
      document.getElementById('studio-cursor')?.classList.add('clicking');
      const r = document.createElement('div');
      r.className = 'studio-ripple';
      r.style.left = x + 'px'; r.style.top = y + 'px';
      document.body.appendChild(r);
      setTimeout(() => r.remove(), 600);
    }, { x: cx, y: cy });
    await locator.first().click({ timeout: 5000 });
    await page.waitForTimeout(160);
    await page.evaluate(() => document.getElementById('studio-cursor')?.classList.remove('clicking'));
    await page.waitForTimeout(pauseAfter);
    console.log('  Clicked:', label || 'element');
    return true;
  } catch (err) {
    console.log('  Skipped:', label, '-', err.message.split('\n')[0]);
    return false;
  }
}

async function recordClip(browser, clipName, startQuery, actionFn) {
  const tStartAll = Date.now();
  const rawDir = path.join(OUT_ROOT, `raw_${clipName}`);
  fs.rmSync(rawDir, { recursive: true, force: true });
  fs.mkdirSync(rawDir, { recursive: true });

  const context = await browser.newContext({
    viewport: { width: VP_W, height: VP_H },
    deviceScaleFactor: DPR,
    colorScheme: 'dark',
    reducedMotion: 'no-preference',
  });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send('Emulation.setDeviceMetricsOverride', {
    width: VP_W, height: VP_H, deviceScaleFactor: DPR, mobile: false,
  });
  await page.addInitScript(() => {
    try { localStorage.setItem('mekosun_welcome_seen', '1'); } catch {}
    try { localStorage.setItem('mekosun_onboarding_done', '1'); } catch {}
    try { localStorage.setItem('mekosun_sidebar_collapsed', 'true'); } catch {}
    try { localStorage.setItem('color-scheme', 'dark'); } catch {}
  });

  await page.goto(`${BASE_URL}/${startQuery}`, { waitUntil: 'networkidle', timeout: 30000 });
  await page.waitForTimeout(700);
  await dismissModalsAndEnforceDark(page);
  await injectCursor(page);
  await page.waitForTimeout(300);

  // Capture crisp initial frame so t=0 always exists
  const frames = [];
  let idx = 0;
  let recording = true;
  const wallStart = Date.now() / 1000;

  const snapInit = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 100 });
  const initFile = path.join(rawDir, `f_${String(idx++).padStart(5, '0')}.jpg`);
  fs.writeFileSync(initFile, Buffer.from(snapInit.data, 'base64'));
  frames.push({ file: initFile, t: 0 });

  cdp.on('Page.screencastFrame', async ({ data, metadata, sessionId }) => {
    if (recording) {
      const f = path.join(rawDir, `f_${String(idx++).padStart(5, '0')}.jpg`);
      fs.writeFileSync(f, Buffer.from(data, 'base64'));
      const t = Math.max(0, Date.now() / 1000 - wallStart);
      frames.push({ file: f, t });
    }
    await cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
  });

  await cdp.send('Page.startScreencast', {
    format: 'jpeg',
    quality: 100,
    maxWidth: VP_W * DPR,
    maxHeight: VP_H * DPR,
    everyNthFrame: 1,
  });

  console.log(`\n[REC] ${clipName} (${startQuery}) ...`);
  await actionFn(page);
  const totalDur = Math.max(1.0, Date.now() / 1000 - wallStart);
  recording = false;
  await cdp.send('Page.stopScreencast').catch(() => {});
  await context.close();

  // Resample timestamped frames cleanly onto constant 30fps visually-lossless H.264 MP4
  const outMp4 = path.join(CLIP_DIR, `${clipName}.mp4`);
  const ff = spawn(FFMPEG, [
    '-y',
    '-f', 'image2pipe',
    '-vcodec', 'mjpeg',
    '-r', String(FPS),
    '-i', '-',
    '-vf', `scale=${VP_W * DPR}:${VP_H * DPR}:flags=lanczos`,
    '-c:v', 'libx264',
    '-preset', 'fast',
    '-crf', '12',
    '-pix_fmt', 'yuv420p',
    '-r', String(FPS),
    '-an',
    outMp4,
  ], { stdio: ['pipe', 'ignore', 'pipe'] });
  const errBufs = [];
  ff.stderr.on('data', (d) => { errBufs.push(d); if (errBufs.length > 20) errBufs.shift(); });
  ff.stdin.on('error', () => {});
  const done = new Promise((resolve, reject) => {
    ff.on('close', (code) => code === 0 ? resolve() : reject(new Error(`ffmpeg ${code}: ${Buffer.concat(errBufs).toString()}`)));
  });

  frames.sort((a, b) => a.t - b.t);
  const nOut = Math.max(1, Math.round(totalDur * FPS));
  let fi = 0;
  let cachedFile = '';
  let cachedBuf = null;
  for (let k = 0; k < nOut; k++) {
    const tk = k / FPS;
    while (fi + 1 < frames.length && frames[fi + 1].t <= tk) fi++;
    const fp = frames[fi].file;
    if (fp !== cachedFile) { cachedFile = fp; cachedBuf = fs.readFileSync(fp); }
    if (!ff.stdin.write(cachedBuf)) await new Promise((r) => ff.stdin.once('drain', r));
  }
  ff.stdin.end();
  await done;
  fs.rmSync(rawDir, { recursive: true, force: true });

  const sz = fs.statSync(outMp4).size;
  console.log(`[OK] ${clipName}.mp4 — ${(sz / 1024 / 1024).toFixed(2)} MB, ${totalDur.toFixed(2)}s, ${frames.length} raw -> ${nOut} @ 30fps (${((Date.now() - tStartAll) / 1000).toFixed(1)}s)`);
  return outMp4;
}

async function main() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: fs.existsSync(CHROME_BIN) ? CHROME_BIN : undefined,
    args: ['--no-sandbox', '--disable-gpu-vsync', `--window-size=${VP_W},${VP_H}`],
  });
  try {
    // 1. s04_detect: ATO-A-01 -> Stream Agents -> Next Catch (Step 6 BLOCK)
    await recordClip(browser, 'clip_s04_detect', '?tab=replay&cid=ATO-A-01', async (page) => {
      await page.waitForTimeout(900);
      await moveAndClick(page, page.getByRole('button', { name: /Stream Agents/i }), { pauseAfter: 5600, label: 'Stream Agents' });
      await moveAndClick(page, page.getByRole('button', { name: /Next Catch/i }), { pauseAfter: 2800, label: 'Next Catch ATO-A-01' });
      await page.mouse.wheel(0, 120);
      await page.waitForTimeout(1600);
    });

    // 2. s05_promote: ATO-A-01 -> Next Catch -> Seal & Approve Verdict
    await recordClip(browser, 'clip_s05_promote', '?tab=replay&cid=ATO-A-01', async (page) => {
      await page.waitForTimeout(600);
      await moveAndClick(page, page.getByRole('button', { name: /Next Catch/i }), { pauseAfter: 1600, label: 'Next Catch' });
      await moveAndClick(page, page.getByRole('button', { name: /Seal & Approve|Seal Verdict/i }), { pauseAfter: 3600, label: 'Seal Verdict' });
      await page.waitForTimeout(1400);
    });

    // 3. s06_protect: ATO-B-01 (Day 8) -> Next Catch (Step 1 BLOCK)
    await recordClip(browser, 'clip_s06_protect', '?tab=replay&cid=ATO-B-01', async (page) => {
      await page.waitForTimeout(1000);
      await moveAndClick(page, page.getByRole('button', { name: /Next Catch/i }), { pauseAfter: 3800, label: 'Next Catch ATO-B-01' });
      await page.waitForTimeout(1400);
    });

    // 4. s07_edges: FP-TRAVEL-01 (ALLOW) -> Firewall Sandbox (POISON-E-03) -> APP & KYA Lab (x402)
    await recordClip(browser, 'clip_s07_edges', '?tab=replay&cid=FP-TRAVEL-01', async (page) => {
      await page.waitForTimeout(2600);
      await moveAndClick(page, page.locator('#tab-sandbox'), { pauseAfter: 1300, label: 'Firewall Sandbox' });
      await moveAndClick(page, page.getByRole('button', { name: /Run POISON-E-03|Zero-Keyword Concierge/i }), { pauseAfter: 3200, label: 'Run POISON-E-03' });
      await moveAndClick(page, page.locator('#tab-v2lab'), { pauseAfter: 1400, label: 'APP & KYA Lab' });
      await moveAndClick(page, page.locator('[data-kya-preset="x402"]'), { pauseAfter: 3200, label: 'x402 Preset' });
      await page.evaluate(() => window.scrollBy({ top: 320, behavior: 'smooth' }));
      await page.waitForTimeout(2800);
    });

    // 5. s08_prove: Ring & Benchmarks Scorecard + Policy Threshold Simulator scroll
    await recordClip(browser, 'clip_s08_prove', '?tab=intelligence', async (page) => {
      await page.waitForTimeout(3400);
      await page.evaluate(() => window.scrollBy({ top: 340, behavior: 'smooth' }));
      await page.waitForTimeout(2800);
      await page.evaluate(() => window.scrollBy({ top: -180, behavior: 'smooth' }));
      await page.waitForTimeout(1800);
    });

    console.log('\nALL 5 RETINA 2.7K CLIPS COMPLETE:', CLIP_DIR);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
