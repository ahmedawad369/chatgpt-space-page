#!/usr/bin/env node
/* snap.js - developer tool: render single frames to opaque PNGs over a grey / mock-presenter background.
 *   node snap.js --t 1.0,2.0 --out /tmp/x [--timeline timeline.json] [--bg grey|mock|none] [--width 1080] [--console]
 * Prints console errors/warnings of the page. */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i];
  if (a.startsWith('--')) { const k = a.slice(2); const v = (process.argv[i + 1] && !process.argv[i + 1].startsWith('--')) ? process.argv[++i] : true; args[k] = v; }
}
const times = String(args.t || '1.0').split(',').map(Number);
const out = args.out || '/tmp/claude-0/s/239244097360/scratchpad/anim/snap';
const bg = args.bg || 'grey';
fs.mkdirSync(out, { recursive: true });

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) logs.push(m.type() + ': ' + m.text()); });
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  await page.goto('file://' + path.resolve(__dirname, 'timeline.html'));
  await page.evaluate(() => window.ready);
  if (args.timeline) {
    const tl = JSON.parse(fs.readFileSync(args.timeline, 'utf8'));
    await page.evaluate((tl) => window.setTimeline(tl), tl);
  }
  if (bg === 'mock') {
    await page.evaluate(() => {
      const d = document.body;
      d.style.background = 'radial-gradient(ellipse at 50% 22%, #8a7f76 0%, #4a4540 55%, #2b2825 100%)';
    });
  } else if (bg === 'grey') {
    await page.evaluate(() => { document.body.style.background = '#808080'; });
  }
  for (const t of times) {
    await page.evaluate((t) => window.seek(t), t);
    const f = path.join(out, 'f_' + t.toFixed(2).replace('.', '_') + '.png');
    await page.screenshot({ path: f, omitBackground: bg === 'none' });
    const st = await page.evaluate(() => window.debugState());
    console.log(f, JSON.stringify(st));
  }
  if (logs.length) console.log('CONSOLE:\n' + logs.join('\n')); else console.log('console: clean');
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
