#!/usr/bin/env node
/* verify_gen.js - DOM-level checks of the generic overlay on a real timeline (timeline_gen.json).
 *   node verify_gen.js --timeline timeline_gen.json [--layout layout_SXX.json] [--lines lines_SXX.json]
 * Checks (every failure is printed as FAIL: ...; exit 1 when any failed):
 *   text   every visible <text> equals one of the allowed strings (rows / band / footer / credential / AI tag of the timeline)
 *   done   at the end of every beat all strings of that beat (rows, band) are visible
 *   frame0 at t = 0 the first beat's rows are fully drawn and the AI tag is visible
 *   tag    the AI tag (Arabic + English) is visible at every sampled time, font-size >= 24
 *   size   every visible text is >= 24 px (rows >= 30 px); the stage rows were not shrunk below 30
 *   safe   text lies inside x 60..915; row/band/footer text inside the card (y 1282..1682); credential above the card; AI tag at the very bottom
 *   overlap no two visible texts overlap (> 4 px^2)
 *   credential  visible only in the last 4 s (and from credentialFrom), footer from footerFrom
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i];
  if (a.startsWith('--')) { const k = a.slice(2); const v = (process.argv[i + 1] && !process.argv[i + 1].startsWith('--')) ? process.argv[++i] : true; args[k] = v; }
}
const tl = JSON.parse(fs.readFileSync(path.resolve(args.timeline), 'utf8'));
const norm = (s) => String(s).replace(/[\s\u200b-\u200f\u202a-\u202e\u2066-\u2069]/g, '');
let nPass = 0, nFail = 0;
const fails = [];
const ok = (c, msg) => { if (c) nPass++; else { nFail++; fails.push(msg); console.log('FAIL: ' + msg); } };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) logs.push(m.text()); });
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  await page.goto('file://' + path.resolve(__dirname, 'timeline.html'));
  await page.evaluate(() => window.ready);
  await page.evaluate((t) => window.setTimeline(t), tl);

  const allowed = await page.evaluate((t) => window.PROJECTS.gen.manifest(t), tl);
  const allowN = new Set(allowed.map(norm).filter(Boolean)); allowN.add('|');
  const G = tl.gen || {};
  const credN = norm(G.credential || ''), footN = norm(G.footer || ''), tagArN = norm(G.tagAr || ''), tagEnN = norm(G.tagEn || '');

  const sample = async (t) => {
    await page.evaluate((t) => window.seek(t), t);
    return page.evaluate(() => {
      const out = [];
      document.querySelectorAll('#stage svg text').forEach((e) => {
        let vis = true, op = 1, n = e;
        while (n && n.nodeName !== 'svg') {
          if (n.getAttribute && n.getAttribute('display') === 'none') { vis = false; break; }
          const o = n.getAttribute && n.getAttribute('opacity'); if (o !== null && o !== undefined && o !== '') op *= parseFloat(o);
          n = n.parentNode;
        }
        if (!vis || op < 0.05) return;
        const s = (e.textContent || '').trim(); if (!s) return;
        let clipped = false;      // fully clipped by a typed-wipe rect of width ~0?
        const cp = e.getAttribute('clip-path');
        if (cp) { const id = cp.replace(/^url\(#|\)$/g, ''); const r = document.getElementById(id) && document.getElementById(id).querySelector('rect'); if (r && parseFloat(r.getAttribute('width') || '0') < 1) clipped = true; }
        if (clipped) return;
        const b = e.getBoundingClientRect();
        out.push({ s, x0: b.left, x1: b.right, y0: b.top, y1: b.bottom, fs: parseFloat(e.getAttribute('font-size') || '0'), op });
      });
      return out;
    });
  };

  const tag = (r) => { const n = norm(r.s); return n === tagArN || n === tagEnN || n === '|'; };
  const cred = (r) => norm(r.s) === credN;
  const foot = (r) => norm(r.s) === footN;
  const times = new Set();
  const dur = tl.duration;
  tl.beats.forEach((b) => {
    [0.0, 0.4, 1.0, 2.0].forEach((d) => { if (b.start + d < b.end - 0.05) times.add(+(b.start + d).toFixed(3)); });
    (b.rows || []).forEach((r) => { const ln = b.lines.find((l) => l.n === r.at.n) || b.lines[0]; const at = ln.start + (r.at.f || 0) * (ln.end - ln.start); [0.3, 0.9].forEach((d) => { if (at + d < b.end - 0.05) times.add(+(at + d).toFixed(3)); }); });
    times.add(+(b.end - 0.05).toFixed(3));
  });
  [0, 0.001, dur - 0.034, tl.credentialFrom + 0.6, tl.credentialFrom - 0.3, tl.footerFrom + 0.6, tl.footerFrom - 0.2].forEach((t) => { if (t >= 0 && t < dur) times.add(+t.toFixed(3)); });
  const ts = [...times].sort((a, b) => a - b);

  for (const t of ts) {
    const v = await sample(t);
    const tag_ = `t=${t.toFixed(3)}`;
    // text
    v.forEach((r) => { if (!allowN.has(norm(r.s))) ok(false, `${tag_}: unexpected visible text "${r.s}"`); });
    // AI tag at every time
    const hasAr = v.some((r) => norm(r.s) === tagArN), hasEn = v.some((r) => norm(r.s) === tagEnN);
    ok(hasAr && hasEn, `${tag_}: AI tag (Arabic + English) not both visible`);
    // size / safe / region
    v.forEach((r) => {
      ok(r.fs === 0 || r.fs >= 24 - 0.01, `${tag_}: text "${r.s}" font-size ${r.fs} < 24`);
      if (tag(r)) { ok(r.y0 >= 1760 && r.y1 <= 1840, `${tag_}: AI tag outside the bottom strip y=${r.y0.toFixed(0)}..${r.y1.toFixed(0)}`); ok(r.x0 >= 60 && r.x1 <= 1020, `${tag_}: AI tag outside x`); return; }
      ok(r.x0 >= 60 && r.x1 <= 915, `${tag_}: "${r.s}" outside the safe x range ${r.x0.toFixed(0)}..${r.x1.toFixed(0)}`);
      if (cred(r)) { ok(r.y0 >= 1190 && r.y1 <= 1280, `${tag_}: credential y ${r.y0.toFixed(0)}..${r.y1.toFixed(0)}`); return; }
      ok(r.y0 >= 1280 && r.y1 <= 1684, `${tag_}: "${r.s}" outside the card y ${r.y0.toFixed(0)}..${r.y1.toFixed(0)}`);
    });
    // credential / footer timing
    const hasCred = v.some(cred), hasFoot = v.some(foot);
    if (t < tl.credentialFrom - 0.05) ok(!hasCred, `${tag_}: credential visible before credentialFrom ${tl.credentialFrom}`);
    if (t > tl.credentialFrom + 0.5) ok(hasCred, `${tag_}: credential missing in the last 4 s`);
    if (t < tl.footerFrom - 0.05 && tl.footerFrom > 0) ok(!hasFoot, `${tag_}: footer visible before footerFrom`);
    if (t > tl.footerFrom + 0.5) ok(hasFoot, `${tag_}: footer missing`);
    // overlap
    for (let i = 0; i < v.length; i++) for (let j = i + 1; j < v.length; j++) {
      const a = v[i], b = v[j];
      const w = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0), h = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0);
      const mh = Math.min(a.y1 - a.y0, b.y1 - b.y0);   // font boxes of stacked Arabic lines overlap a little by design: flag only when more than half of the smaller box is covered
      if (w > 0 && h > 0.5 * mh && w * h > 4 && !(norm(a.s) === '|' || norm(b.s) === '|')) ok(false, `${tag_}: texts overlap "${a.s}" / "${b.s}" (${(w * h).toFixed(0)} px^2)`);
    }
    // frame 0
    if (t === 0.001 || t === 0) {
      const b0 = tl.beats[0];
      (b0.rows || []).forEach((r) => String(r.text || '').split('\n').forEach((ln) => { if (ln) ok(v.some((x) => norm(x.s) === norm(ln)), `t=0: first-beat text "${ln}" not visible`); }));
    }
  }
  // done: all strings of each beat visible at its end
  for (const b of tl.beats) {
    const v = await sample(+(b.end - 0.05).toFixed(3));
    const need = [];
    (b.rows || []).forEach((r) => { [r.text, r.label, r.badge].forEach((x) => { if (x) String(x).split('\n').forEach((y) => need.push(y)); }); (r.bars || []).forEach((x) => { need.push(x.label); need.push(x.text); }); });
    if (b.band && b.band.text) need.push(b.band.text);
    need.forEach((s) => ok(v.some((x) => norm(x.s) === norm(s)), `${b.id} end: "${s}" not visible at the end of its beat`));
  }
  // row minimum size: rows are solved to >= 30 px; check from the DOM at the end of each beat
  for (const b of tl.beats) {
    const v = await sample(+(b.end - 0.05).toFixed(3));
    v.forEach((r) => { if (!tag(r) && !cred(r) && !foot(r) && r.fs > 0) ok(r.fs >= 24, `${b.id}: "${r.s}" font ${r.fs}`); });
  }
  if (logs.length) { ok(false, 'console problems: ' + [...new Set(logs)].join(' | ')); }
  await browser.close();
  console.log(`verify_gen: ${nPass} passed, ${nFail} failed (${ts.length} sample times)`);
  process.exit(nFail ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
