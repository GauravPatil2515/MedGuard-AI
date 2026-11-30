// Records a real browser walkthrough of the fixed SAFE CAP+ / MedGuard AI app.
// Run from frontend/ with: node ../ciia_video_production/record_walkthrough.mjs
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require('../frontend/node_modules/@playwright/test');

const BASE = 'http://127.0.0.1:5173';
const OUT_DIR = fileURLToPath(new URL('./walkthrough', import.meta.url));

const browser = await chromium.launch({ channel: 'chrome', headless: true });
const context = await browser.newContext({
  viewport: { width: 1280, height: 800 },
  recordVideo: { dir: OUT_DIR, size: { width: 1280, height: 800 } },
});
const page = await context.newPage();

async function caption(text) {
  await page.evaluate((msg) => {
    let el = document.getElementById('walkthrough-caption');
    if (!el) {
      el = document.createElement('div');
      el.id = 'walkthrough-caption';
      Object.assign(el.style, {
        position: 'fixed', left: '0', right: '0', bottom: '0', zIndex: '2147483647',
        background: 'rgba(8, 32, 25, 0.92)', color: '#ffffff', padding: '18px 40px',
        fontSize: '22px', fontWeight: '650', letterSpacing: '0.01em', textAlign: 'center',
        fontFamily: 'system-ui, sans-serif', pointerEvents: 'none',
      });
      document.body.appendChild(el);
    }
    el.textContent = msg;
  }, text);
}

async function scene(url, text, ms = 4200) {
  await page.goto(`${BASE}${url}`, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(1800);
  await caption(text);
  await page.waitForTimeout(ms);
}

await page.goto(BASE, { waitUntil: 'domcontentloaded' });
await page.waitForTimeout(1200);
await caption('SAFE CAP+ / MedGuard AI — one patient record, one honest safety story');
await page.waitForTimeout(2500);

await page.getByRole('button', { name: /Sign in as Mrs/ }).click();
await page.waitForTimeout(2500);

await scene('/', 'Dashboard: doses, medicines and risk state come from one shared record', 4500);

// Demonstrate a real dose action on the pending Warfarin card.
const doseButton = page.getByRole('button', { name: /I HAVE TAKEN THIS PILL NOW/i }).first();
if (await doseButton.count()) {
  await caption('One tap logs the dose and updates adherence everywhere');
  await doseButton.click();
  await page.waitForTimeout(3500);
}

await scene('/safety', 'Warfarin + Amiodarone is reported as under monitoring, never all-clear', 4300);
await scene('/caregiver', 'Caregiver sees the same medicines and the same escalation', 4300);
await scene('/adherence', 'Adherence hub: no seeded test rows, no duplicate keys', 3800);
await scene('/scanner', 'Scan a signed bottle QR or upload a prescription', 4000);
await scene('/molecular', 'Molecular pass: hERG, Tox21, ClinTox and BBBP with empirical bounds', 5000);

// Audit ledger modal
await page.goto(`${BASE}/`, { waitUntil: 'domcontentloaded' });
await page.waitForTimeout(1500);
await caption('Every action lands in an append-only SHA-256 audit ledger');
await page.evaluate(() => {
  const btn = [...document.querySelectorAll('button')].find(b =>
    /audit|ledger/i.test(b.getAttribute('title') || b.getAttribute('aria-label') || b.innerText));
  if (btn) btn.click();
});
await page.waitForTimeout(3800);

await scene('/landing', 'Know before the first dose — the public clinical overview', 4300);

await context.close();
await browser.close();
console.log('WALKTHROUGH_VIDEO_DIR:', OUT_DIR);
