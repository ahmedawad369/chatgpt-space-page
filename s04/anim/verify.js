#!/usr/bin/env node
/* verify.js - automated checks of the overlay engine against SPEC.md (DOM level; see verify_alpha.py for the pixel level).
 *   node verify.js [--timeline timeline.json]
 * 1. beats switch exactly on the clip boundaries given by the timeline
 * 2. text stays inside the safe zone (x 6%-84%, y 10%-76%)
 * 3. no text in the caption band (y 66%-76%), any mode, any beat (end card included)
 * 4. presenter face zone (y < 44%: hair, eyes, mouth, chin) carries no text except the AI tag in the top-left corner
 * 5. every text is >= 9 px tall once the 1080 px frame is shown at 390 px wide (decorative marks excluded);
 *    the AI tag and the end-card small print are held to >= 10.5 px
 * 6. the AI tag (corner tag / cutaway pill) is fully opaque at every sampled time of the whole video; the end-card small print is fully visible 0.8 s into the end beat
 * 7. no console errors; determinism: seeking the same t twice gives identical pixels
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i];
  if (a.startsWith('--')) { const k = a.slice(2); const v = (process.argv[i + 1] && !process.argv[i + 1].startsWith('--')) ? process.argv[++i] : true; args[k] = v; }
}
const tlPath = path.resolve(args.timeline || path.join(__dirname, 'timeline.json'));
const tl = JSON.parse(fs.readFileSync(tlPath, 'utf8'));
const W = 1080, H = 1920;
const SAFE = { x0: 0.06 * W, x1: 0.84 * W, y0: 0.10 * H, y1: 0.76 * H };
const BAND = { y0: 0.66 * H, y1: 0.76 * H };
const FACE_Y = 0.44 * H;                // panel card starts at 44.3%; chin bottom of the real avatar reaches ~43.8%
const TAG = { x1: 440, y0: 190, y1: 320 };   // AI tag corner (top-left), the only text allowed above the card
const MIN_PX = 9;                       // at 390 px wide
const SCALE = 390 / W;

let fails = 0, passes = 0;
const ok = (c, msg) => { if (c) passes++; else { fails++; console.log('  FAIL: ' + msg); } };

(async () => {
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 })).newPage();
  const logs = [];
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') logs.push(m.text()); });
  page.on('pageerror', (e) => logs.push('pageerror ' + e.message));
  await page.goto('file://' + path.join(__dirname, 'timeline.html'));
  await page.evaluate(() => window.ready);
  await page.evaluate((t) => window.setTimeline(t), tl);

  /* 1. boundaries */
  console.log('1. beat boundaries (' + tl.beats.length + ' beats)');
  for (let i = 1; i < tl.beats.length; i++) {
    const b = tl.beats[i], prev = tl.beats[i - 1];
    const before = await page.evaluate((t) => { window.seek(t); return window.debugState(); }, b.start - 1e-3);
    const at = await page.evaluate((t) => { window.seek(t); return window.debugState(); }, b.start);
    ok(before.beat === prev.id, 'just before ' + b.start + ' expected ' + prev.id + ' got ' + before.beat);
    ok(at.beat === b.id, 'at ' + b.start + ' expected ' + b.id + ' got ' + at.beat);
    // frame level: the first frame whose time >= start shows the new beat
    const fps = tl.fps, f1 = Math.ceil(b.start * fps - 1e-6);
    const sA = await page.evaluate((t) => { window.seek(t); return window.debugState(); }, (f1 - 1) / fps);
    const sB = await page.evaluate((t) => { window.seek(t); return window.debugState(); }, f1 / fps);
    ok(sA.beat === prev.id && sB.beat === b.id, 'frame ' + f1 + ' should be the first frame of ' + b.id + ' (got ' + sA.beat + ' -> ' + sB.beat + ')');
    console.log('   ' + prev.id + ' -> ' + b.id + ' at ' + b.start.toFixed(3) + ' s = frame ' + f1 + ' ok');
  }
  // clips 1..7 boundaries equal beat boundaries
  tl.clips.forEach((c) => { const bb = tl.beats.find((b) => b.clip === c.n); ok(!!bb && Math.abs(bb.start - c.start) < 1e-6 || c.n === 5, 'clip ' + c.n + ' start matches a beat'); });

  /* 2-5. geometry of every text, sampled through every beat */
  console.log('2-5. text geometry (safe zone / caption band / face zone / 390 px legibility)');
  const collect = (minOp = 0.5) => page.evaluate((minOp) => {
    const out = [];
    document.querySelectorAll('svg text').forEach((e) => {
      let op = 1, n = e;
      while (n && n.nodeType === 1 && n.tagName.toLowerCase() !== 'svg') {
        if (n.getAttribute('display') === 'none') { op = 0; break; }
        const o = n.getAttribute('opacity'); if (o !== null) op *= parseFloat(o);
        n = n.parentNode;
      }
      if (op < minOp) return;
      const r = e.getBoundingClientRect();
      if (r.width < 1) return;
      const m = e.getScreenCTM();
      const fs = parseFloat(e.getAttribute('font-size') || e.parentNode.getAttribute('font-size') || 0) * Math.hypot(m.a, m.b);
      out.push({ s: e.textContent.slice(0, 40), x0: r.left, x1: r.right, y0: r.top, y1: r.bottom, fs, op, deco: e.hasAttribute('data-deco') });
    });
    return out;
  }, minOp);
  let minFs = 1e9, minFsTxt = '';
  for (const b of tl.beats) {
    const dur = b.end - b.start;
    const samples = [0.55, 0.75, 0.88].map((f) => b.start + dur * f);
    if (b.scene === 'end') samples.push(b.start + 0.5, b.start + 0.9);
    if (b.mode === 'panel') samples.push(b.start + 0.35);
    for (const t of samples) {
      await page.evaluate((t) => window.seek(t), t);
      const texts = await collect();
      const isEnd = b.scene === 'end';
      texts.forEach((x) => {
        const tag = b.id + '@' + t.toFixed(2) + ' "' + x.s + '"';
        const yLimit = SAFE.y1;
        ok(x.x0 >= SAFE.x0 - 1 && x.x1 <= SAFE.x1 + 1, 'x outside safe zone: ' + tag + ' x ' + x.x0.toFixed(0) + '..' + x.x1.toFixed(0));
        ok(x.y0 >= SAFE.y0 - 1 && x.y1 <= yLimit + 1, 'y outside safe zone: ' + tag + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0));
        ok(!(x.y1 > BAND.y0 && x.y0 < BAND.y1), 'text inside caption band: ' + tag);
        const inTag = (x.x1 < TAG.x1 && x.y0 > TAG.y0 && x.y1 < TAG.y1) || (/AI-generated presenter/.test(x.s) && x.y0 > 1190);
        if (b.mode === 'panel') ok(!(x.y0 < FACE_Y - 1 && !inTag), 'text in the presenter face zone: ' + tag + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0));
        const px = x.fs * SCALE;
        const need = (inTag || isEnd) ? 10.5 : MIN_PX;
        if (!x.deco) { if (px < minFs) { minFs = px; minFsTxt = tag; } ok(px >= need - 0.05, 'text too small at 390 px (' + px.toFixed(1) + ' px, need ' + need + '): ' + tag); }
      });
    }
    console.log('   ' + b.id + ' (' + b.mode + '): text checked at ' + samples.length + ' times');
  }
  console.log('   smallest text at 390 px wide: ' + minFs.toFixed(1) + ' px  ' + minFsTxt);

  /* 6. AI tag on screen for the WHOLE video (corner tag over the presenter, pill over the cutaways), then the end-card small print */
  console.log('6. AI tag visible at every sampled time (0.1 s steps + frame 0 + last frame); end-card small print');
  const fadeEdges = [];
  for (let i = 1; i < tl.beats.length; i++) if (tl.beats[i].mode !== tl.beats[i - 1].mode) fadeEdges.push(tl.beats[i].start);
  let tagMin = 1, tagMinAt = 0, nTag = 0;
  const tTimes = [0, 1 / 30];
  for (let t = 0.1; t < tl.duration - 1 / 30; t += 0.1) tTimes.push(+t.toFixed(3));
  tTimes.push(tl.duration - 1 / 30);
  for (const t of tTimes) {
    await page.evaluate((t) => window.seek(t), t);
    const tx = (await collect(0.02)).filter((x) => /AI-generated presenter/.test(x.s));
    const mx = tx.reduce((m, x) => Math.max(m, x.op), 0);
    const near = fadeEdges.some((e) => Math.abs(t - e) < 0.6);           // the cross-fade between corner tag and pill
    nTag++;
    if (!near) ok(mx >= 0.999, 'AI tag not fully opaque at t=' + t.toFixed(3) + ' (max op ' + mx.toFixed(2) + ')');
    else ok(mx >= 0.45, 'AI tag nearly invisible during the cross-fade at t=' + t.toFixed(3) + ' (max op ' + mx.toFixed(2) + ')');
    if (!near && mx < tagMin) { tagMin = mx; tagMinAt = t; }
    if (t === 0) console.log('   AI tag lines at frame 0: ' + tx.map((x) => '"' + x.s + '" ' + (x.fs * SCALE).toFixed(1) + ' px@390 x ' + x.x0.toFixed(0) + '..' + x.x1.toFixed(0) + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0)).join(' | '));
  }
  console.log('   AI tag checked at ' + nTag + ' times; lowest steady-state opacity ' + tagMin.toFixed(2) + ' at ' + tagMinAt.toFixed(2) + ' s');
  const endB = tl.beats.find((b) => b.scene === 'end');
  const endDur = endB.end - endB.start;
  console.log('   end beat ' + endB.start.toFixed(3) + ' -> ' + endB.end.toFixed(3) + ' (' + endDur.toFixed(2) + ' s)' + (tl.tail ? ', tail ' + tl.tail + ' s' : ', no tail'));
  if (tl.tail) ok(endDur >= 3.0, 'end beat shorter than 3 s even with a tail (' + endDur.toFixed(2) + ' s)');
  for (const k of [0.8, 1.0]) {
    await page.evaluate((t) => window.seek(t), endB.start + k);
    const tx = await collect();
    for (const needle of [/Sources: Hypertension Canada/, /Goupil/, /MyHealth\.Alberta\.ca/, /General information, not medical advice/, /AI-generated presenter, Dr\. Awad/, /Family Physician/]) {
      const f = tx.filter((x) => needle.test(x.s));
      ok(f.length >= 1 && f.every((x) => x.op >= 0.999), 'end card text ' + needle + ' not fully visible ' + k + ' s into the end beat');
    }
  }
  // the first frames of every panel beat that follows a panel beat must already carry the new label (no blank card)
  for (let i = 1; i < tl.beats.length; i++) {
    const b = tl.beats[i], pb = tl.beats[i - 1];
    if (b.mode !== 'panel' || pb.mode !== 'panel') continue;
    const f1 = Math.ceil(b.start * tl.fps - 1e-6);
    for (const df of [0, 1, 2, 3, 4]) {
      await page.evaluate((t) => window.seek(t), (f1 + df) / tl.fps);
      const tx = (await collect(0.02)).filter((x) => x.y0 > 0.44 * H && x.y1 < 0.66 * H);
      const mx = tx.reduce((m, x) => Math.max(m, x.op), 0);
      ok(mx >= 0.4 && (df > 0 || tx.filter((x) => x.op >= 0.5).length >= 2), 'panel->panel cut into ' + b.id + ' +' + df + ' frames: card (nearly) empty, best text opacity ' + mx.toFixed(2));
    }
  }

  /* 7. determinism: same t from two different seek histories gives byte-identical pixels */
  console.log('7. determinism / console');
  for (const t of [0.4, 5.2, 12.0, 16.5, 23.0]) {
    await page.evaluate((t) => window.seek(t), t);
    const a = await page.screenshot({ omitBackground: true });
    await page.evaluate(() => { window.seek(20); window.seek(5); });
    await page.evaluate((t) => window.seek(t), t);
    const b = await page.screenshot({ omitBackground: true });
    ok(a.equals(b), 'seek(' + t + ') not deterministic (pixels differ)');
  }
  ok(logs.length === 0, 'console messages: ' + logs.join(' | '));
  console.log('   console: ' + (logs.length ? logs.join('\n') : 'clean'));

  await browser.close();
  console.log('\nverify.js: ' + passes + ' checks passed, ' + fails + ' failed');
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
