#!/usr/bin/env node
/**
 * Local Live Screen Recorder for MEKOSUN Demo Video.
 *
 * Run this in your own macOS Terminal (outside sandbox restrictions) to capture
 * real live mouse-click recordings of:
 *   1. Hosted MEKOSUN Console (https://axen46-mekosun.static.hf.space) — end-to-end ATO-A-01 -> ATO-B-01
 *   2. Live Meko Cloud Portal (https://cloud.mekodata.ai) — optional interactive capture
 *
 * Output clips are saved to `docs/recordings/` and automatically picked up by
 * `python3 scripts/build_demo_video.py`.
 *
 * Usage:
 *   node scripts/record_live_demo.mjs
 *   /usr/local/bin/python3 scripts/build_demo_video.py
 */

import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const { chromium } = require('/opt/homebrew/lib/node_modules/@playwright/test');

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const OUT_DIR = path.join(ROOT, 'docs', 'recordings');
const HOSTED_URL = 'https://axen46-mekosun.static.hf.space';

fs.mkdirSync(OUT_DIR, { recursive: true });

async function injectCursor(page) {
  await page.addStyleTag({
    content: `
      #demo-cursor {
        position: fixed;
        width: 28px;
        height: 28px;
        border-radius: 50%;
        border: 3px solid #38bdf8;
        background: rgba(56, 189, 248, 0.22);
        box-shadow: 0 0 16px rgba(56, 189, 248, 0.8);
        pointer-events: none;
        z-index: 999999;
        transform: translate(-50%, -50%);
        transition: left 0.35s ease, top 0.35s ease, transform 0.12s ease;
      }
      #demo-cursor.clicking {
        transform: translate(-50%, -50%) scale(0.72);
        border-color: #2dd4a0;
        background: rgba(45, 212, 160, 0.45);
      }
    `,
  });
  await page.evaluate(() => {
    if (!document.getElementById('demo-cursor')) {
      const el = document.createElement('div');
      el.id = 'demo-cursor';
      el.style.left = '800px';
      el.style.top = '450px';
      document.body.appendChild(el);
    }
  });
}

async function moveAndClick(page, locator, pauseAfter = 1600) {
  try {
    await locator.first().waitFor({ state: 'visible', timeout: 6000 });
    const box = await locator.first().boundingBox();
    if (box) {
      const cx = Math.round(box.x + box.width / 2);
      const cy = Math.round(box.y + box.height / 2);
      await page.evaluate(({ x, y }) => {
        const el = document.getElementById('demo-cursor');
        if (el) {
          el.style.left = x + 'px';
          el.style.top = y + 'px';
        }
      }, { x: cx, y: cy });
      await page.waitForTimeout(450);
      await page.evaluate(() => document.getElementById('demo-cursor')?.classList.add('clicking'));
      await locator.first().click({ timeout: 5000 });
      await page.waitForTimeout(180);
      await page.evaluate(() => document.getElementById('demo-cursor')?.classList.remove('clicking'));
      await page.waitForTimeout(pauseAfter);
      return true;
    }
  } catch (err) {
    console.log('Skipped optional click:', err.message.split('\n')[0]);
  }
  return false;
}

async function recordHostedWalkthrough() {
  const tmpDir = path.join(OUT_DIR, '_tmp_hosted');
  fs.mkdirSync(tmpDir, { recursive: true });
  const browser = await chromium.launch({ headless: false });
  const context = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    recordVideo: { dir: tmpDir, size: { width: 1600, height: 900 } },
  });
  const page = await context.newPage();
  await page.goto(HOSTED_URL, { waitUntil: 'networkidle', timeout: 30000 });
  await page.waitForTimeout(1500);
  await injectCursor(page);

  // 1. Day-1 ATO-A-01 live replay
  await moveAndClick(page, page.getByText('ATO-A-01', { exact: false }), 1200);
  const streamed = await moveAndClick(page, page.getByRole('button', { name: /Stream Agents/i }), 5500);
  if (!streamed) {
    await moveAndClick(page, page.getByRole('button', { name: /Play/i }), 5000);
  }
  await moveAndClick(page, page.getByRole('button', { name: /Next Catch/i }), 2400);
  await moveAndClick(page, page.getByRole('button', { name: /Trace Spans/i }), 2600);
  await moveAndClick(page, page.getByRole('button', { name: /Cloud SAR/i }), 2600);
  await moveAndClick(page, page.getByRole('button', { name: /Explainability/i }), 1200);

  // 2. Day-8 Repeat Attacker ATO-B-01
  await moveAndClick(page, page.getByText('ATO-B-01', { exact: false }), 3000);
  await moveAndClick(page, page.getByRole('button', { name: /Next Catch/i }), 2800);

  // 3. Meko Datapacks & Self-Learning live telemetry tab
  await moveAndClick(page, page.getByText('Meko Datapacks & Storage', { exact: false }), 2500);
  await moveAndClick(page, page.getByRole('button', { name: /Self-Learning/i }), 3000);
  for (let i = 0; i < 5; i++) {
    await page.mouse.wheel(0, 140);
    await page.waitForTimeout(600);
  }

  await page.waitForTimeout(1000);
  const rawVideo = await page.video().path();
  await context.close();
  await browser.close();

  const outPath = path.join(OUT_DIR, 'live_hosted_walkthrough.webm');
  fs.copyFileSync(rawVideo, outPath);
  fs.rmSync(tmpDir, { recursive: true, force: true });
  console.log('Saved live hosted recording:', outPath);
}

recordHostedWalkthrough().catch((err) => {
  console.error(err);
  process.exit(1);
});
