#!/usr/bin/env node
/**
 * Flagship Playwright Studio Recorder for MEKOSUN V3.6 Demo Video & Pitch Deck.
 *
 * Captures 3 real live UI clips (1600x900 .webm) with smooth cubic-bezier glowing cursor,
 * click ripples, and sleek step badges — plus 3 crisp 2x DPR UI spotlight screenshots.
 *
 * Usage:
 *   DEMO_URL=http://127.0.0.1:8089 node scripts/record_live_demo.mjs
 */

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const { chromium } = require('/opt/homebrew/lib/node_modules/@playwright/test');

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const REC_DIR = path.join(ROOT, 'docs', 'recordings');
const SHOT_DIR = path.join(ROOT, 'docs', 'screenshots');
const BASE_URL = process.env.DEMO_URL || 'http://127.0.0.1:8089';
const CHROME_FALLBACK = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

fs.mkdirSync(REC_DIR, { recursive: true });
fs.mkdirSync(SHOT_DIR, { recursive: true });

async function launchBrowser() {
  try {
    return await chromium.launch({ headless: true });
  } catch (err) {
    if (fs.existsSync(CHROME_FALLBACK)) {
      console.log('Falling back to system Google Chrome:', CHROME_FALLBACK);
      return await chromium.launch({ headless: true, executablePath: CHROME_FALLBACK });
    }
    throw err;
  }
}

async function injectStudioOverlay(page) {
  await page.addStyleTag({
    content: `
      #studio-cursor {
        position: fixed;
        width: 24px;
        height: 24px;
        border-radius: 50%;
        border: 2.5px solid #38bdf8;
        background: rgba(56, 189, 248, 0.22);
        box-shadow: 0 0 18px rgba(56, 189, 248, 0.85), 0 0 4px #ffffff;
        pointer-events: none;
        z-index: 999999;
        transform: translate(-50%, -50%);
        transition: left 0.42s cubic-bezier(0.22, 1, 0.36, 1), top 0.42s cubic-bezier(0.22, 1, 0.36, 1), transform 0.14s ease, border-color 0.14s ease;
      }
      #studio-cursor.clicking {
        transform: translate(-50%, -50%) scale(0.68);
        border-color: #10b981;
        background: rgba(16, 185, 129, 0.45);
        box-shadow: 0 0 28px rgba(16, 185, 129, 0.95);
      }
      .studio-ripple {
        position: fixed;
        width: 18px;
        height: 18px;
        border-radius: 50%;
        border: 2px solid #10b981;
        pointer-events: none;
        z-index: 999998;
        transform: translate(-50%, -50%) scale(1);
        opacity: 0.9;
        animation: studioRipple 0.55s cubic-bezier(0.22, 1, 0.36, 1) forwards;
      }
      @keyframes studioRipple {
        to { transform: translate(-50%, -50%) scale(3.4); opacity: 0; }
      }
      #studio-toast {
        position: fixed;
        left: 24px;
        bottom: 24px;
        padding: 9px 16px;
        border-radius: 999px;
        background: rgba(11, 18, 32, 0.92);
        border: 1px solid rgba(56, 189, 248, 0.45);
        color: #f8fafc;
        font: 600 13px/1.2 -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
        letter-spacing: 0.01em;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
        z-index: 999997;
        pointer-events: none;
        transition: opacity 0.25s ease;
        backdrop-filter: blur(8px);
      }
    `,
  });
  await page.evaluate(() => {
    if (!document.getElementById('studio-cursor')) {
      const c = document.createElement('div');
      c.id = 'studio-cursor';
      c.style.left = '800px';
      c.style.top = '450px';
      document.body.appendChild(c);
    }
    if (!document.getElementById('studio-toast')) {
      const t = document.createElement('div');
      t.id = 'studio-toast';
      t.style.opacity = '0';
      document.body.appendChild(t);
    }
  });
}

async function setToast(page, text) {
  await page.evaluate((msg) => {
    const t = document.getElementById('studio-toast');
    if (!t) return;
    t.textContent = msg;
    t.style.opacity = msg ? '1' : '0';
  }, text || '');
}

async function dismissWelcome(page) {
  await page.waitForTimeout(500);
  try {
    const dlg = page.locator('#welcomeModal');
    if (await dlg.isVisible({ timeout: 1500 })) {
      const btn = dlg.locator('button').last();
      await btn.click({ timeout: 2000 }).catch(() => {});
      await page.keyboard.press('Escape').catch(() => {});
      await page.waitForTimeout(300);
      await page.evaluate(() => {
        const el = document.getElementById('welcomeModal');
        if (el && el.open) el.close();
      }).catch(() => {});
      await page.waitForTimeout(300);
      return true;
    }
  } catch {}
  return false;
}

async function moveAndClick(page, locator, { pauseAfter = 1400, toast = null, label = '' } = {}) {
  try {
    await locator.first().waitFor({ state: 'visible', timeout: 7000 });
    await locator.first().scrollIntoViewIfNeeded().catch(() => {});
    const box = await locator.first().boundingBox();
    if (box) {
      if (toast !== null) await setToast(page, toast);
      const cx = Math.round(box.x + box.width / 2);
      const cy = Math.round(box.y + box.height / 2);
      await page.evaluate(({ x, y }) => {
        const el = document.getElementById('studio-cursor');
        if (el) {
          el.style.left = x + 'px';
          el.style.top = y + 'px';
        }
      }, { x: cx, y: cy });
      await page.waitForTimeout(460);
      await page.evaluate(({ x, y }) => {
        document.getElementById('studio-cursor')?.classList.add('clicking');
        const rip = document.createElement('div');
        rip.className = 'studio-ripple';
        rip.style.left = x + 'px';
        rip.style.top = y + 'px';
        document.body.appendChild(rip);
        setTimeout(() => rip.remove(), 600);
      }, { x: cx, y: cy });
      await locator.first().click({ timeout: 5000 });
      await page.waitForTimeout(160);
      await page.evaluate(() => document.getElementById('studio-cursor')?.classList.remove('clicking'));
      await page.waitForTimeout(pauseAfter);
      console.log('Clicked:', label || 'element');
      return true;
    }
  } catch (err) {
    console.log('Skipped:', label, '-', err.message.split('\n')[0]);
  }
  return false;
}

async function openFreshPage(browser, tmpName) {
  const tmpDir = path.join(REC_DIR, tmpName);
  fs.rmSync(tmpDir, { recursive: true, force: true });
  fs.mkdirSync(tmpDir, { recursive: true });
  const context = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    recordVideo: { dir: tmpDir, size: { width: 1600, height: 900 } },
    reducedMotion: 'no-preference',
  });
  const page = await context.newPage();
  await page.addInitScript(() => {
    try { localStorage.setItem('mekosun_welcome_seen', '1'); } catch {}
    try { localStorage.setItem('mekosun_onboarding_done', '1'); } catch {}
  });
  await page.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 30000 });
  await page.waitForTimeout(900);
  await dismissWelcome(page);
  await injectStudioOverlay(page);
  return { context, page, tmpDir };
}

async function finishClip(context, page, tmpDir, outName) {
  await setToast(page, '');
  const rawVideo = await page.video().path();
  await context.close();
  const outPath = path.join(REC_DIR, outName);
  fs.copyFileSync(rawVideo, outPath);
  fs.rmSync(tmpDir, { recursive: true, force: true });
  const sz = fs.statSync(outPath).size;
  console.log(`Saved ${outName}: ${(sz / 1024).toFixed(1)} KB`);
}

async function captureSpotlightCrops(browser) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 2,
  });
  const page = await context.newPage();
  await page.addInitScript(() => {
    try { localStorage.setItem('mekosun_welcome_seen', '1'); } catch {}
    try { localStorage.setItem('mekosun_onboarding_done', '1'); } catch {}
  });
  await page.goto(BASE_URL, { waitUntil: 'networkidle', timeout: 30000 });
  await page.waitForTimeout(1000);
  await dismissWelcome(page);

  // 1. ATO-A-01 SSE Waterfall + Meko KB Citations spotlight
  await page.getByText('ATO-A-01', { exact: false }).first().click().catch(() => {});
  await page.waitForTimeout(500);
  const streamBtn = page.getByRole('button', { name: /Stream Agents/i }).first();
  if (await streamBtn.isVisible().catch(() => false)) {
    await streamBtn.click();
    await page.waitForTimeout(3200);
  }
  const nextCatchBtn = page.getByRole('button', { name: /Next Catch/i }).first();
  if (await nextCatchBtn.isVisible().catch(() => false)) {
    await nextCatchBtn.click();
    await page.waitForTimeout(700);
  }
  await page.screenshot({
    path: path.join(SHOT_DIR, 'v36_crop_sse_kb.png'),
    clip: { x: 250, y: 68, width: 1170, height: 700 },
  });
  console.log('Saved v36_crop_sse_kb.png');

  // 2. Frontier Lab Ed25519 + RFC 9421 + x402 Micro-Drain spotlight
  await page.getByText('Frontier Lab', { exact: false }).first().click().catch(async () => {
    await page.goto(`${BASE_URL}/?tab=frontier`, { waitUntil: 'networkidle' });
  });
  await page.waitForTimeout(900);
  const x402Btn = page.locator('[data-kya-preset="x402"]').first();
  if (await x402Btn.isVisible().catch(() => false)) {
    await x402Btn.click();
    await page.waitForTimeout(1500);
  }
  const kyaCard = page.locator('#kyaForm').locator('..').first();
  try {
    const box = await kyaCard.boundingBox();
    if (box) {
      await page.screenshot({
        path: path.join(SHOT_DIR, 'v36_crop_kya_x402.png'),
        clip: {
          x: Math.max(0, Math.round(box.x - 16)),
          y: Math.max(0, Math.round(box.y - 16)),
          width: Math.min(1440 - Math.max(0, Math.round(box.x - 16)), Math.round(box.width + 32)),
          height: Math.min(900 - Math.max(0, Math.round(box.y - 16)), 740),
        },
      });
    } else {
      throw new Error('no box');
    }
  } catch {
    await page.screenshot({ path: path.join(SHOT_DIR, 'v36_crop_kya_x402.png'), clip: { x: 260, y: 120, width: 1140, height: 720 } });
  }
  console.log('Saved v36_crop_kya_x402.png');

  // 3. TMA-NM Firewall Sandbox spotlight
  await page.getByText('Firewall Sandbox', { exact: false }).first().click().catch(async () => {
    await page.goto(`${BASE_URL}/?tab=firewall`, { waitUntil: 'networkidle' });
  });
  await page.waitForTimeout(900);
  const attackBtn = page.getByRole('button', { name: /Paraphrased|Concierge|Run Attack|Test Injection/i }).first();
  if (await attackBtn.isVisible().catch(() => false)) {
    await attackBtn.click();
    await page.waitForTimeout(1600);
  }
  await page.screenshot({
    path: path.join(SHOT_DIR, 'v36_crop_firewall.png'),
    clip: { x: 250, y: 78, width: 1170, height: 710 },
  });
  console.log('Saved v36_crop_firewall.png');

  await context.close();
}

async function main() {
  const browser = await launchBrowser();
  try {
    // Capture high-DPI 2x spotlight crops first
    await captureSpotlightCrops(browser);

    // Clip 1: Day-1 ATO-A-01 -> SSE Stream -> KB Citation -> Seal -> Day-8 ATO-B-01 Step 1
    {
      const { context, page, tmpDir } = await openFreshPage(browser, '_tmp_c1');
      await setToast(page, 'Day 1 · ATO-A-01 — Slow-Burn Account Takeover');
      await moveAndClick(page, page.getByText('ATO-A-01', { exact: false }), { pauseAfter: 1100, label: 'ATO-A-01' });
      const streamed = await moveAndClick(page, page.getByRole('button', { name: /Stream Agents/i }), {
        pauseAfter: 5600,
        toast: 'Live SSE Multi-Agent Pipeline → Meko Cloud Shared Memory',
        label: 'Stream Agents',
      });
      if (!streamed) await page.waitForTimeout(3000);
      await moveAndClick(page, page.getByRole('button', { name: /Next Catch/i }), {
        pauseAfter: 2500,
        toast: 'Step 6 Blocked Autonomously · $5,377.70 Saved (4 Steps Early)',
        label: 'Next Catch ATO-A-01',
      });
      await moveAndClick(page, page.getByRole('button', { name: /Seal & Approve|Seal Verdict/i }), {
        pauseAfter: 2200,
        toast: 'Human Trace & Resume → 0/8-FP Shadow Gate → memory_promote()',
        label: 'Seal Verdict',
      });
      await moveAndClick(page, page.getByText('ATO-B-01', { exact: false }), {
        pauseAfter: 2600,
        toast: 'Day 8 · Brand-New Account ATO-B-01 — Recalled from Meko!',
        label: 'ATO-B-01',
      });
      await moveAndClick(page, page.getByRole('button', { name: /Next Catch/i }), {
        pauseAfter: 2800,
        toast: 'Blocked on Step 1 · 8 Full Steps Early!',
        label: 'Next Catch ATO-B-01',
      });
      await finishClip(context, page, tmpDir, 'clip_01_ato_day1_to_day8.webm');
    }

    // Clip 2: FP-TRAVEL-01 (ALLOW) -> Firewall Sandbox (POISON-E-03) -> Frontier Lab x402 Micro-Drain
    {
      const { context, page, tmpDir } = await openFreshPage(browser, '_tmp_c2');
      await moveAndClick(page, page.getByText('FP-TRAVEL-01', { exact: false }), {
        pauseAfter: 2600,
        toast: 'FP-TRAVEL-01 · Verified AAL2 Notice Recalled → $1,850 Hotel Allowed',
        label: 'FP-TRAVEL-01',
      });
      await moveAndClick(page, page.getByText('Firewall Sandbox', { exact: false }), {
        pauseAfter: 1600,
        toast: 'TMA-NM + MemoryGraft Firewall (OWASP ASI06 · 0.0% ASR)',
        label: 'Firewall Tab',
      });
      await moveAndClick(page, page.getByRole('button', { name: /Paraphrased|Concierge|Run Attack|Test Injection/i }), {
        pauseAfter: 3200,
        toast: 'Zero-Keyword Concierge Poisoning Quarantined as INJECTION_SUSPECT',
        label: 'Run Poison Probe',
      });
      await moveAndClick(page, page.getByText('Frontier Lab', { exact: false }), {
        pauseAfter: 1500,
        toast: 'KYA Mandate Verifier · Ed25519 + RFC 9421 + x402 Guard',
        label: 'Frontier Lab Tab',
      });
      await moveAndClick(page, page.locator('[data-kya-preset="x402"]'), {
        pauseAfter: 3800,
        toast: 'x402 Micro-Drain Burst Blocked · Ed25519 Signature Verified',
        label: 'x402 Preset',
      });
      await page.mouse.wheel(0, 260);
      await page.waitForTimeout(2200);
      await finishClip(context, page, tmpDir, 'clip_02_travel_poison_x402.webm');
    }

    // Clip 3: Benchmarks & Rings + Meko Datapacks & Self-Learning
    {
      const { context, page, tmpDir } = await openFreshPage(browser, '_tmp_c3');
      await moveAndClick(page, page.getByText('Benchmarks', { exact: false }), {
        pauseAfter: 3400,
        toast: '2,600-Event A/B Scorecard & 48h Temporal Fraud-Ring Graph',
        label: 'Benchmarks Tab',
      });
      await page.mouse.wheel(0, 320);
      await page.waitForTimeout(1800);
      await moveAndClick(page, page.getByText('Meko Datapacks', { exact: false }), {
        pauseAfter: 3400,
        toast: 'Live Meko Cloud Datapacks, Self-Learning & KB Playbooks',
        label: 'Meko Datapacks Tab',
      });
      await finishClip(context, page, tmpDir, 'clip_03_benchmarks_live_cloud.webm');
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
