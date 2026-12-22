#!/usr/bin/env node
/* render.js - render every frame of the overlay to numbered RGBA PNGs (transparent background).
 *
 *   node render.js [--timeline timeline.json] [--out FRAMES_DIR] [--workers 4] [--start N] [--end N]
 *
 * One headless Chromium per worker (frames are interleaved between workers), viewport 1080x1920, deviceScaleFactor 1.
 * Frames come straight from CDP Page.captureScreenshot with a transparent default background and optimizeForSpeed PNG
 * encoding. Files: FRAMES_DIR/f_00000.png ... (frame i = time i/fps). Exit code != 0 on any page error.
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i];
  if (a.startsWith('--')) { const k = a.slice(2); const v = (process.argv[i + 1] && !process.argv[i + 1].startsWith('--')) ? process.argv[++i] : true; args[k] = v; }
}
const HERE = __dirname;
const timelinePath = path.resolve(args.timeline || path.join(HERE, 'timeline.json'));
const outDir = path.resolve(args.out || '/tmp/claude-0/s/239244097360/scratchpad/anim/frames');
const workers = Math.max(1, parseInt(args.workers || '4', 10));
const tl = JSON.parse(fs.readFileSync(timelinePath, 'utf8'));
const fps = tl.fps || 30;
const total = Math.ceil(tl.duration * fps - 1e-6);
const first = args.start !== undefined ? parseInt(args.start, 10) : 0;
const last = Math.min(total - 1, args.end !== undefined ? parseInt(args.end, 10) : total - 1);
fs.mkdirSync(outDir, { recursive: true });
if (args.clean) for (const f of fs.readdirSync(outDir)) if (/^f_\d+\.png$/.test(f)) fs.unlinkSync(path.join(outDir, f));

const problems = [];

async function worker(w) {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') problems.push('console.' + m.type() + ': ' + m.text()); });
  page.on('pageerror', (e) => problems.push('pageerror: ' + e.message));
  await page.goto('file://' + path.join(HERE, 'timeline.html'));
  await page.evaluate(() => window.ready);
  await page.evaluate((t) => window.setTimeline(t), tl);
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  let n = 0;
  for (let i = first + w; i <= last; i += workers) {
    const t = i / fps;
    await page.evaluate((t) => window.seek(t), t);
    const shot = await cdp.send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true, fromSurface: true });
    fs.writeFileSync(path.join(outDir, 'f_' + String(i).padStart(5, '0') + '.png'), Buffer.from(shot.data, 'base64'));
    n++;
  }
  await browser.close();
  return n;
}

(async () => {
  const t0 = Date.now();
  console.log('render: ' + (last - first + 1) + ' frames (' + tl.duration + ' s @ ' + fps + ' fps), ' + workers + ' workers -> ' + outDir);
  const counts = await Promise.all(Array.from({ length: workers }, (_, w) => worker(w)));
  const secs = (Date.now() - t0) / 1000;
  const done = counts.reduce((a, b) => a + b, 0);
  console.log('render: wrote ' + done + ' frames in ' + secs.toFixed(1) + ' s (' + (done / secs).toFixed(1) + ' fps)');
  const uniq = [...new Set(problems)];
  if (uniq.length) { console.error('render: PAGE PROBLEMS:\n' + uniq.join('\n')); process.exit(2); }
  console.log('render: no console errors');
})().catch((e) => { console.error(e); process.exit(1); });
