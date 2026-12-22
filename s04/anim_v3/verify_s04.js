#!/usr/bin/env node
/* verify_s04.js (anim_v2, 12-line version) - automated checks of the S04 overlay (diabetes + Ramadan Short) against SPEC.md / SPEC_S04_v2.md.  DOM level (pixels: see render + contact sheet).
 *   node verify_s04.js [--timeline timeline_s04.json] [--pack /home/user/shorts/shorts-batch-1.json] [--lines /home/user/shorts/s04/finish/lines_S04_final.json]
 *                      [--orig-lines /home/user/shorts/recording/S04/lines_S04.json]
 * anim_v2 changes: lines 2, 11 and 12 are not spoken any more (lines file = 12 lines; planner / verifier accept the gaps); the removed on-screen content must be ABSENT
 * (rendered text, scenes_s04.js, timeline): the Canadian-guidelines source tag, the '3 شهور' / 'شهر' labels, the typed assessment-timing line, any 'N months before
 * Ramadan' wording; only numbers 1, 2 (type 1 or 2), 123, 911 and the source years 2019 / 2021 may be visible; the emergency string is required in beat 5 + the end card
 * only (no full-frame emergency card, no emergency text anywhere else).
 *
 * Adapted from verify.js (BP Short).  What is the same: safe zone x 6-84 % / y 10-76 %, caption band 66-76 % empty, nothing but the AI tag above the card
 * (y < 44 %) while the presenter is visible, AI tag opaque at every sampled time of the whole video, end-card small print visible 0.8 s into the end card,
 * panel->panel cuts never leave an empty card, determinism, clean console.
 * What is new / stricter for S04:
 *   - beats start/end on LINE boundaries of lines_S04.json (beat -> line mapping checked against the recording script, every line covered)
 *   - every visible text must be one of the manifest strings (scenes_s04.js) = pack onScreen/visual text or a plain label of it; and the manifest strings
 *     that must come from the pack are found verbatim in the pack item (when the pack file is available)
 *   - no raster images / foreignObject anywhere (no logos, no photos): typed text + flat vector icons only
 *   - AI tag: corner tag (2 lines) while the presenter is visible, one-line pill over the cutaways + end card; opaque (>= 0.999) at every 0.1 s sample
 *   - footer 'معلومات عامة للتثقيف، مش بديل لدكتورك' opaque from beat 2 (footerFrom) to the last frame, absent before
 *   - credential lower third (exact string) only in the last 4 s: absent before credentialFrom, opaque from credentialFrom + 0.5 s to the last frame
 *   - end card: sources small print >= 30 px, fully visible 0.8 s into the end beat
 *   - exact emergency string in the emergency card (b4b), in beat 5 and on the end card
 *   - RTL: digit / Latin runs read left-to-right and Arabic runs right-to-left inside every RTL line (glyph positions of the rendered text), runs follow each other right-to-left
 *   - minimum text size 10.5 px on a 390 px wide phone (29.1 px at 1080) for every non-decorative text (BP: 9 px for body text)
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i];
  if (a.startsWith('--')) { const k = a.slice(2); const v = (process.argv[i + 1] && !process.argv[i + 1].startsWith('--')) ? process.argv[++i] : true; args[k] = v; }
}
const tlPath = path.resolve(args.timeline || path.join(__dirname, 'timeline_s04.json'));
const packPath = args.pack || '/home/user/shorts/shorts-batch-1.json';
const linesPath = args.lines || '/home/user/shorts/s04/finish/lines_S04_final.json';
const origLinesPath = args['orig-lines'] || '/home/user/shorts/recording/S04/lines_S04.json';
const tl = JSON.parse(fs.readFileSync(tlPath, 'utf8'));
const W = 1080, H = 1920;
const SAFE = { x0: 0.06 * W, x1: 0.84 * W, y0: 0.10 * H, y1: 0.76 * H };
const BAND = { y0: 0.66 * H, y1: 0.76 * H };
const FACE_Y = 0.44 * H;
// v3: the panel card is drawn PDY px lower (PCFG.panelDy, read from the page below).  Panel-mode text may therefore reach y 90 % (lower third, user decision) and the
// burned captions of panel beats sit in the chest area y 52-62 % (finish_s04.py --caption-y-panel 0.62); full-mode beats keep SAFE / BAND unchanged.
let PDY = 0, AIB = false;
const PANEL_SAFE_Y1 = 0.90 * H;
const BAND_PANEL = { y0: 0.52 * H, y1: 0.62 * H };
const TAG = { x1: 440, y0: 190, y1: 320 };   // AI tag corner (top-left), the only text allowed above the card
const SCALE = 390 / W;
const MIN_PX = 10.5;                          // at 390 px wide, all non-decorative text (BP Short: 9 px body / 10.5 px tag + end card)
const MIN_SRC_PX = 30;                        // end-card sources small print, at 1080 px wide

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
  PDY = await page.evaluate(() => { const p = window.PROJECTS && window.PROJECTS.s04; return (p && p.cfg && p.cfg.panelDy) || 0; });
  console.log('panelDy (panel card shift) = ' + PDY + ' px');
  AIB = await page.evaluate(() => { const p = window.PROJECTS && window.PROJECTS.s04; return !!(p && p.cfg && p.cfg.aiTagBottom); });
  console.log('aiTagBottom (small AI tag at the bottom of the frame) = ' + AIB);
  const M = await page.evaluate(() => window.PROJECTS.s04.manifest);
  const seek = (t) => page.evaluate((t) => window.seek(t), t);
  const lastT = tl.duration - 1 / tl.fps;

  /* 0. timeline sanity + beat -> line mapping against the recording script */
  console.log('0. timeline / beat -> line mapping (' + tl.beats.length + ' beats, ' + tl.duration.toFixed(2) + ' s' + (tl.provisional ? ', PROVISIONAL durations' : ', real durations') + ')');
  ok(tl.project === 's04', 'timeline.project must be "s04"');
  ok(tl.width === 1080 && tl.height === 1920 && tl.fps === 30, 'timeline must be 1080x1920 @ 30 fps');
  ok(Math.abs(tl.duration * tl.fps - Math.round(tl.duration * tl.fps)) < 1e-6, 'duration is a whole number of frames');
  let lines = null;
  if (fs.existsSync(linesPath)) lines = JSON.parse(fs.readFileSync(linesPath, 'utf8'));
  ok(!!lines && lines.length === 12, 'lines file readable and has 12 lines (' + (lines ? lines.length : 'n/a') + ')');
  const EXPECT_N = [1, 3, 4, 5, 6, 7, 8, 9, 10, 13, 14, 15];
  if (lines) ok(JSON.stringify(lines.map((l) => l.n)) === JSON.stringify(EXPECT_N), 'lines file must be n = ' + EXPECT_N.join(',') + ' (got ' + lines.map((l) => l.n).join(',') + ')');
  ok(JSON.stringify(tl.removedLines || null) === JSON.stringify([2, 11, 12]), 'timeline.removedLines must be [2,11,12] (got ' + JSON.stringify(tl.removedLines) + ')');
  ok(!tl.beats.some((b) => b.id === 'b4b'), 'beat b4b (full-frame emergency card) must not exist in the 12-line timeline');
  ok(tl.lines.length === 12 && tl.clips.length === 12, 'timeline carries exactly 12 lines / 12 clips');
  // the present lines are the pack's own lines, unchanged (compare with the original 15-line file) - EXCEPT the lines Dr. Awad said differently
  // in the recording (asRecorded: true; only line 5 is allowed): for those the file keeps the pack wording in packAr/packEn (must equal the original)
  // and ar/en carry what was actually said (captions and SRT follow the recording, not the pack)
  const AS_RECORDED_OK = [5];
  if (fs.existsSync(origLinesPath) && lines) {
    const orig = JSON.parse(fs.readFileSync(origLinesPath, 'utf8'));
    lines.forEach((l) => {
      const o = orig.find((x) => x.n === l.n);
      if (l.asRecorded) {
        ok(AS_RECORDED_OK.includes(l.n), 'line ' + l.n + ' is marked asRecorded but only ' + AS_RECORDED_OK.join(',') + ' may differ from the pack');
        ok(!!o && o.ar === l.packAr && o.en === l.packEn && o.beat === l.beat, 'line ' + l.n + ': packAr/packEn/beat must equal the original pack entry in ' + origLinesPath);
        ok(typeof l.ar === 'string' && l.ar.trim().length > 0 && typeof l.en === 'string' && l.en.trim().length > 0, 'line ' + l.n + ': as-recorded ar/en must be non-empty');
      } else {
        ok(!!o && o.ar === l.ar && o.en === l.en && o.beat === l.beat, 'line ' + l.n + ' differs from ' + origLinesPath);
      }
    });
    console.log('   as-recorded lines (differ from the pack on purpose): ' + (lines.filter((l) => l.asRecorded).map((l) => l.n).join(',') || 'none'));
  }
  if (lines) {
    const tlLine = (n) => tl.lines.find((l) => l.n === n);
    lines.forEach((l) => {
      const tlL = tlLine(l.n);
      ok(!!tlL && tlL.packBeat === l.beat, 'line ' + l.n + ' belongs to pack beat ' + l.beat + ' (timeline says ' + (tlL && tlL.packBeat) + ')');
      const inBeats = tl.beats.filter((b) => b.lines.some((x) => x.n === l.n));
      ok(inBeats.length >= 1, 'line ' + l.n + ' is not covered by any beat');
      inBeats.forEach((b) => ok(b.packBeat === l.beat, 'beat ' + b.id + ' (pack beat ' + b.packBeat + ') carries line ' + l.n + ' of pack beat ' + l.beat));
    });
    for (let k = 1; k < lines.length; k++) { const n = lines[k].n, pn = lines[k - 1].n; ok(Math.abs(tlLine(n).start - tlLine(pn).end) < 1e-6 + (tl.gap || 0) + 1e-9, 'line ' + n + ' starts where line ' + pn + ' ends'); }
    // beats start / end on line boundaries (exceptions: the full-frame question card hookq ends at the hook-card time inside line 1, the presenter beat 'hook' starts there)
    tl.beats.forEach((b, i) => {
      const first = b.lines[0], last = b.lines[b.lines.length - 1];
      if (b.id === 'hook') ok(b.start > 0 && b.start < first.end, 'hook beat starts inside line 1 (presenter enters at ' + b.start + ' s)');
      else ok(Math.abs(b.start - first.start) < 1e-6, 'beat ' + b.id + ' starts at the start of its first line (' + b.start + ' vs ' + first.start + ')');
      if (b.id === 'hookq') ok(Math.abs(b.end - tl.beats[i + 1].start) < 1e-6, 'hookq ends where the hook beat starts');
      else if (i < tl.beats.length - 1) ok(Math.abs(b.end - last.end) < 1e-6 + (tl.gap || 0), 'beat ' + b.id + ' ends at the end of its last line (' + b.end + ' vs ' + last.end + ')');
      else ok(Math.abs(b.end - (last.end + (tl.tail || 0))) < 1e-6, 'last beat ends at the last line + tail (' + b.end + ')');
      if (i > 0) ok(Math.abs(b.start - tl.beats[i - 1].end) < 1e-6, 'beat ' + b.id + ' starts where the previous beat ends');
    });
    ok(Math.abs(tl.duration - (tlLine(15).end + (tl.tail || 0))) < 1e-6, 'duration = last line end + tail');
    console.log('   all ' + lines.length + ' lines mapped (removed: ' + (tl.removedLines || []).join(',') + '); ' + tl.beats.map((b) => b.id + '[' + b.lines.map((x) => x.n).join(',') + ']').join(' '));
  }

  /* 1. boundaries (frame exact) */
  console.log('1. beat boundaries (frame exact)');
  for (let i = 1; i < tl.beats.length; i++) {
    const b = tl.beats[i], prev = tl.beats[i - 1];
    const f1 = Math.ceil(b.start * tl.fps - 1e-6);
    await seek((f1 - 1) / tl.fps); const sA = await page.evaluate(() => window.debugState());
    await seek(f1 / tl.fps); const sB = await page.evaluate(() => window.debugState());
    ok(sA.beat === prev.id && sB.beat === b.id, 'frame ' + f1 + ' should be the first frame of ' + b.id + ' (got ' + sA.beat + ' -> ' + sB.beat + ')');
    console.log('   ' + prev.id + ' -> ' + b.id + ' at ' + b.start.toFixed(3) + ' s = frame ' + f1 + ' ok');
  }

  /* 1b. no raster / foreign content anywhere */
  await seek(1.0);
  // the only <image> allowed is the engine's 256 px mid-grey film-grain / dither tile inside a <pattern id="grain_*"> (not content)
  const foreign = await page.evaluate(() => [...document.querySelectorAll('svg image, svg foreignObject, img, video, canvas, iframe')]
    .filter((e) => !(e.tagName.toLowerCase() === 'image' && e.parentNode.tagName.toLowerCase() === 'pattern' && /^grain_/.test(e.parentNode.id) && /^data:image\/png/.test(e.getAttribute('href') || '') && e.getAttribute('width') === '256'))
    .map((e) => e.tagName));
  ok(foreign.length === 0, 'raster / foreign elements present (' + foreign.join(',') + '): no logos, photos or generated images allowed (only the engine grain tile)');

  /* helpers: collect every <text> (full string, geometry, effective opacity) */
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
      const full = e.textContent.replace(/\s+/g, ' ').trim();
      out.push({ s: full.slice(0, 40), full, x0: r.left, x1: r.right, y0: r.top, y1: r.bottom, fs, op, deco: e.hasAttribute('data-deco') });
    });
    return out;
  }, minOp);
  const byMode = (t) => tl.beats.find((b) => t >= b.start - 1e-9 && t < b.end - 1e-9) || tl.beats[tl.beats.length - 1];

  /* 2-5. geometry of every text, sampled through every beat */
  console.log('2-5. text geometry (safe zone / caption band / face zone / 390 px legibility)');
  let minFs = 1e9, minFsTxt = '';
  for (const b of tl.beats) {
    const dur = b.end - b.start;
    const samples = [0.55, 0.75, 0.88, 0.97].map((f) => b.start + dur * f);
    if (b.scene === 'end') samples.push(b.start + 0.5, b.start + 0.9);
    if (b.mode === 'panel') samples.push(b.start + 0.35);
    for (const t of samples) {
      await seek(t);
      const texts = await collect();
      const isEnd = b.scene === 'end';
      texts.forEach((x) => {
        const tag = b.id + '@' + t.toFixed(2) + ' "' + x.s + '"';
        ok(x.x0 >= SAFE.x0 - 1 && x.x1 <= SAFE.x1 + 1, 'x outside safe zone: ' + tag + ' x ' + x.x0.toFixed(0) + '..' + x.x1.toFixed(0));
        const panelV3 = b.mode === 'panel' && PDY > 0;
        const safeY1 = panelV3 ? PANEL_SAFE_Y1 : SAFE.y1, band = panelV3 ? BAND_PANEL : BAND;
        const smallPrint = (x.full === M.footer || x.full === M.src) && PDY > 0;          // v3b: 'general information' footer + 'source' line are fine print (24 px), user decision
        const aiBottom = AIB && x.full === M.pill && x.y0 >= 0.90 * H;          // v3b: the small AI tag lives at the very bottom (user decision), outside the usual safe zone
        if (!aiBottom) ok(x.y0 >= SAFE.y0 - 1 && x.y1 <= safeY1 + 1, 'y outside safe zone: ' + tag + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0));
        ok(!(x.y1 > band.y0 && x.y0 < band.y1), 'text inside caption band: ' + tag + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0));
        if (panelV3) ok(x.y0 >= 0.66 * H - 1 || (x.x1 < TAG.x1 && x.y0 > TAG.y0 && x.y1 < TAG.y1), 'panel text above the lower third (y < 66 %): ' + tag + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0));
        const inTag = (x.x1 < TAG.x1 && x.y0 > TAG.y0 && x.y1 < TAG.y1) || (/AI-generated presenter/.test(x.s) && x.y0 > 1190);
        if (b.mode === 'panel') ok(!(x.y0 < FACE_Y - 1 && !inTag), 'text in the presenter face zone: ' + tag + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0));
        const px = x.fs * SCALE;
        if (!x.deco) { if (px < minFs) { minFs = px; minFsTxt = tag; } ok(px >= (aiBottom || smallPrint ? 8.5 : MIN_PX) - 0.05, 'text too small at 390 px (' + px.toFixed(1) + ' px, need ' + (aiBottom || smallPrint ? 8.5 : MIN_PX) + '): ' + tag); }
        if (isEnd && M.srcPrint.includes(x.full)) ok(x.fs >= MIN_SRC_PX - 0.05, 'end-card sources print below ' + MIN_SRC_PX + ' px: ' + tag + ' (' + x.fs.toFixed(1) + ' px)');
      });
    }
    console.log('   ' + b.id + ' (' + b.mode + '): text checked at ' + samples.length + ' times');
  }
  console.log('   smallest text at 390 px wide: ' + minFs.toFixed(1) + ' px  ' + minFsTxt);

  /* 6. whole-video checks on a 0.1 s grid (+ frame 0 and last frame): AI tag, footer, credential, text whitelist */
  console.log('6. AI tag / footer / credential / text whitelist at every 0.1 s sample (+ frame 0, last frame)');
  const fadeEdges = [];
  for (let i = 1; i < tl.beats.length; i++) if (tl.beats[i].mode !== tl.beats[i - 1].mode) fadeEdges.push(tl.beats[i].start);
  const allowed = new Set([M.tag1, M.tag2, M.pill, M.hookQ, M.hookRam, M.b2a, M.b2b, M.b2c, M.src, M.b3goal, M.b3meds, M.b3meal, M.b3glu,
    M.b4low, M.b4or, M.b4high, M.b4res, M.emerg, M.b5a, M.b5ask, M.b5q1, M.b5q2, M.footer, M.cred].concat(M.srcPrint));
  const FORBID = [
    { re: /الإرشادات الكندية|الارشادات الكندية|الكندية/, why: 'Canadian-guidelines source tag (line 2)' },
    { re: /تقييم قبل رمضان|بشهر|لتلات|تلات شهور|3 شهور|قبل رمضان/, why: 'assessment-timing claim (line 2)' },
    { re: /(^|\s)شهر(\s|$)|شهور|شهرين/, why: 'month label' },
    { re: /\bmonths?\b|\bbefore Ramadan\b/i, why: 'English month / before-Ramadan wording' }
  ];
  const ALLOWED_NUMBERS = new Set(['1', '2', '123', '911', '2019', '2021']);
  const tTimes = [0, 1 / tl.fps];
  for (let t = 0.1; t < lastT; t += 0.1) tTimes.push(+t.toFixed(3));
  tTimes.push(lastT);
  let tagMin = 1, tagMinAt = 0, footMin = 1, nChecked = 0, credFirst = null;
  const seenStrings = new Set();
  for (const t of tTimes) {
    await seek(t);
    const all = await collect(0.02);
    const hi = all.filter((x) => x.op >= 0.5);
    nChecked++;
    const b = byMode(t);
    const near = fadeEdges.some((e) => Math.abs(t - e) < 0.6);          // cross-fade between corner tag and pill
    // whitelist: every text that is even faintly visible must be a manifest string
    // (the 2-letter 'AI' badge inside the cutaway pill is part of the AI tag, engine HUD, decorative)
    all.forEach((x) => { seenStrings.add(x.full); ok(allowed.has(x.full) || (x.full === 'AI' && x.deco && x.y0 > 1190), 't=' + t.toFixed(2) + ' (' + b.id + '): text not in the manifest / pack: "' + x.full + '"'); });
    // AI tag
    const opOf = (pred) => all.filter(pred).reduce((m, x) => Math.max(m, x.op), 0);
    const corner1 = opOf((x) => x.full === M.tag1 && x.x1 < TAG.x1 && x.y0 > TAG.y0 && x.y1 < TAG.y1);
    const corner2 = opOf((x) => x.full === M.tag2 && x.x1 < TAG.x1 && x.y0 > TAG.y0 && x.y1 < TAG.y1);
    const pill = opOf((x) => x.full === M.pill && x.y0 > 1190);
    if (AIB) {
      const pillB = opOf((x) => x.full === M.pill && x.y0 >= 0.90 * H);
      const oldPill = opOf((x) => x.full === M.pill && x.y0 > 1190 && x.y0 < 0.90 * H);
      ok(pillB >= 0.999, 'bottom AI tag not fully opaque at t=' + t.toFixed(3) + ' (' + pillB.toFixed(2) + ')');
      ok(corner1 === 0 && corner2 === 0 && oldPill === 0, 'old corner tag / cutaway pill still drawn at t=' + t.toFixed(3));
      if (pillB < tagMin) { tagMin = pillB; tagMinAt = t; }
    } else if (!near) {
      if (b.mode === 'panel') ok(corner1 >= 0.999 && corner2 >= 0.999, 'corner AI tag (2 lines) not fully opaque at t=' + t.toFixed(3) + ' (' + corner1.toFixed(2) + ', ' + corner2.toFixed(2) + ')');
      else ok(pill >= 0.999, 'AI pill not fully opaque at t=' + t.toFixed(3) + ' (' + pill.toFixed(2) + ')');
      const m = b.mode === 'panel' ? Math.min(corner1, corner2) : pill;
      if (m < tagMin) { tagMin = m; tagMinAt = t; }
    } else ok(Math.max(corner1, corner2, pill) >= 0.45, 'AI tag nearly invisible during the cross-fade at t=' + t.toFixed(3));
    if (t === 0) console.log('   frame 0 AI tag: ' + all.filter((x) => /AI-generated presenter/.test(x.s) || x.full === M.tag2).map((x) => '"' + x.full + '" ' + (x.fs * SCALE).toFixed(1) + ' px@390 x ' + x.x0.toFixed(0) + '..' + x.x1.toFixed(0) + ' y ' + x.y0.toFixed(0) + '..' + x.y1.toFixed(0) + ' op ' + x.op.toFixed(2)).join(' | '));
    // footer: absent before footerFrom, opaque from footerFrom + 0.4 s to the end
    const foot = opOf((x) => x.full === M.footer);
    if (t < tl.footerFrom - 0.02) ok(foot < 0.02, 'footer visible before beat 2 at t=' + t.toFixed(3) + ' (op ' + foot.toFixed(2) + ')');
    else if (t >= tl.footerFrom + 0.4) {
      if (!near) { ok(foot >= 0.999, 'footer not fully opaque at t=' + t.toFixed(3) + ' (op ' + foot.toFixed(2) + ')'); footMin = Math.min(footMin, foot); } else ok(foot >= 0.45, 'footer nearly invisible during the cross-fade at t=' + t.toFixed(3));
    }
    // credential: exact string, last 4 s only
    const cred = opOf((x) => x.full === M.cred);
    const credAny = opOf((x) => /MBBCh|CCFP|طبيب أسرة/.test(x.full));
    if (t < tl.credentialFrom - 0.02) ok(credAny < 0.02, 'credential visible before the last 4 s at t=' + t.toFixed(3));
    else if (t >= tl.credentialFrom + 0.5) { ok(cred >= 0.999, 'credential (exact string) not fully opaque at t=' + t.toFixed(3) + ' (op ' + cred.toFixed(2) + ')'); }
    if (cred >= 0.999 && credFirst === null) credFirst = t;
    // no emergency number outside beat 4b / 5 / end (plain: they must appear exactly as the pack string everywhere)
    all.filter((x) => /123|911/.test(x.full)).forEach((x) => ok(x.full === M.emerg, 'emergency numbers only inside the exact emergency string (t=' + t.toFixed(2) + ' "' + x.full + '")'));
    // 12-line version: the emergency string lives in beat 5 + the end card only (never as a full-frame card, never before beat 5)
    if (b.id !== 'b5' && b.id !== 'end') all.filter((x) => /123|911|الإسعاف/.test(x.full)).forEach((x) => ok(false, 'emergency text outside beat 5 / end card at t=' + t.toFixed(2) + ' (' + b.id + ') "' + x.full + '"'));
    // removed content (line 2): no timing claim, no source tag, no month labels, no stray numbers
    all.forEach((x) => {
      const hit = FORBID.find((f) => f.re.test(x.full));
      ok(!hit, 'removed content visible at t=' + t.toFixed(2) + ' (' + b.id + '): ' + (hit && hit.why) + ' in "' + x.full + '"');
      (x.full.match(/\d+/g) || []).forEach((num) => ok(ALLOWED_NUMBERS.has(num), 'unexpected number "' + num + '" on screen at t=' + t.toFixed(2) + ' in "' + x.full + '"'));
    });
  }
  console.log('   checked ' + nChecked + ' times; lowest steady-state AI-tag opacity ' + tagMin.toFixed(2) + ' at ' + tagMinAt.toFixed(2) + ' s; lowest steady-state footer opacity ' + footMin.toFixed(2));
  ok(tl.credentialFrom >= tl.duration - 4 - 1e-6, 'credential must start no earlier than 4 s before the end (credentialFrom ' + tl.credentialFrom + ', duration ' + tl.duration + ')');
  ok(tl.credentialFrom <= tl.duration - 2.5, 'credential on screen for at least 2.5 s');
  console.log('   credential first fully opaque at ' + (credFirst === null ? 'never' : credFirst.toFixed(2)) + ' s (video ends ' + tl.duration.toFixed(2) + ' s; last 4 s start ' + (tl.duration - 4).toFixed(2) + ' s)');
  ok(credFirst !== null && credFirst >= tl.duration - 4 - 0.05, 'credential visible earlier than the last 4 s');
  // every manifest string is actually used (nothing declared but never shown)
  // v3b: with the small bottom AI tag the two-line corner tag strings (tag1 / tag2) are intentionally not drawn any more; the one-line M.pill is the AI disclosure
  Object.entries(M).forEach(([k, v]) => (Array.isArray(v) ? v : [v]).forEach((s) => ok(seenStrings.has(s) || (AIB && (k === 'tag1' || k === 'tag2')), 'manifest string never shown: ' + k + ' "' + s + '"')));

  /* 6b. end card */
  const endB = tl.beats.find((b) => b.scene === 'end');
  const endDur = endB.end - endB.start;
  console.log('   end beat ' + endB.start.toFixed(3) + ' -> ' + endB.end.toFixed(3) + ' (' + endDur.toFixed(2) + ' s)' + (tl.tail ? ', tail ' + tl.tail + ' s' : ', no tail'));
  ok(endDur >= 3.0, 'end beat shorter than 3 s (' + endDur.toFixed(2) + ' s)');
  for (const k of [0.8, 1.0]) {
    await seek(endB.start + k);
    const tx = await collect();
    const need = M.srcPrint.concat([M.footer, M.emerg, M.pill, M.b5a, M.b5ask, M.b5q1, M.b5q2]);
    if (endB.start + k >= tl.credentialFrom + 0.5) need.push(M.cred);
    need.forEach((s) => {
      const f = tx.filter((x) => x.full === s);
      ok(f.length >= 1 && f.every((x) => x.op >= 0.999), 'end card text "' + s + '" not fully visible ' + k + ' s into the end beat');
    });
  }
  // exact emergency string where the 12-line version puts it: beat 5 band + end card (text only; the numbers are not spoken)
  for (const [id, f] of [['b5', 0.5], ['b5', 0.8], ['end', 0.5]]) {
    const bb = tl.beats.find((b) => b.id === id);
    await seek(bb.start + (bb.end - bb.start) * f);
    const tx = (await collect()).filter((x) => x.full === M.emerg);
    ok(tx.length >= 1 && tx.every((x) => x.op >= 0.999), 'emergency string "' + M.emerg + '" missing / not opaque in ' + id);
  }

  /* 6c. panel -> panel cuts: no empty card on the first frames */
  for (let i = 1; i < tl.beats.length; i++) {
    const b = tl.beats[i], pb = tl.beats[i - 1];
    if (b.mode !== 'panel' || pb.mode !== 'panel') continue;
    const f1 = Math.ceil(b.start * tl.fps - 1e-6);
    for (const df of [0, 1, 2, 3, 4]) {
      await seek((f1 + df) / tl.fps);
      const tx = (await collect(0.02)).filter((x) => x.y0 > 0.44 * H + PDY && x.y1 < 0.66 * H + PDY);
      const mx = tx.reduce((m, x) => Math.max(m, x.op), 0);
      ok(mx >= 0.4 && (df > 0 || tx.filter((x) => x.op >= 0.5).length >= 2), 'panel->panel cut into ' + b.id + ' +' + df + ' frames: card (nearly) empty, best text opacity ' + mx.toFixed(2));
    }
  }

  /* 7. RTL: glyph positions of the rendered text */
  console.log('7. RTL correctness (rendered glyph positions): digit / Latin runs L->R, Arabic runs R->L, runs in reading order');
  const rtlProbe = () => page.evaluate(() => {
    const out = [];
    const isAr = (c) => /[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]/.test(c) && !/\p{Mn}/u.test(c);
    const isLt = (c) => /[A-Za-z0-9]/.test(c);
    document.querySelectorAll('svg text').forEach((e) => {
      let op = 1, n = e;
      while (n && n.nodeType === 1 && n.tagName.toLowerCase() !== 'svg') {
        if (n.getAttribute('display') === 'none') { op = 0; break; }
        const o = n.getAttribute('opacity'); if (o !== null) op *= parseFloat(o);
        n = n.parentNode;
      }
      if (op < 0.5 || e.getBoundingClientRect().width < 1) return;
      const rtl = e.getAttribute('direction') === 'rtl';
      const txt = e.textContent, N = e.getNumberOfChars();
      const hasAr = [...txt].some((c) => /[\u0600-\u06FF]/.test(c));
      const cls = [];
      for (let i = 0; i < N; i++) {
        const c = txt[i];
        if (!(isAr(c) || isLt(c))) continue;
        const s = e.getStartPositionOfChar(i).x, en = e.getEndPositionOfChar(i).x;
        cls.push({ k: isAr(c) ? 'A' : 'L', lo: Math.min(s, en), hi: Math.max(s, en), s, en, i });
      }
      // runs of the same class
      const runs = [];
      cls.forEach((c) => { const r = runs[runs.length - 1]; if (r && r.k === c.k) r.cs.push(c); else runs.push({ k: c.k, cs: [c] }); });
      const probs = [];
      if (hasAr && !rtl) probs.push('Arabic text without direction="rtl"');
      if (hasAr && !/isolate/.test(e.getAttribute('style') || '')) probs.push('Arabic text without unicode-bidi:isolate');
      runs.forEach((r) => {
        for (let j = 1; j < r.cs.length; j++) {
          const d = r.cs[j].s - r.cs[j - 1].s;                 // logical order: Arabic goes right-to-left (d <= 0), Latin / digits left-to-right (d >= 0)
          if (r.k === 'A' && d > 0.6) probs.push('Arabic run runs left-to-right near char ' + r.cs[j].i);
          if (r.k === 'L' && d < -0.6) probs.push('Latin/digit run runs right-to-left near char ' + r.cs[j].i);
        }
        r.lo = Math.min(...r.cs.map((c) => c.lo)); r.hi = Math.max(...r.cs.map((c) => c.hi));
      });
      for (let j = 1; j < runs.length; j++) {
        if (rtl && runs[j].hi > runs[j - 1].lo + 1.5) probs.push('run ' + j + ' (' + runs[j].k + ') is not left of run ' + (j - 1));
        if (!rtl && runs[j].lo < runs[j - 1].hi - 1.5) probs.push('run ' + j + ' (' + runs[j].k + ') is not right of run ' + (j - 1));
      }
      out.push({ s: txt.slice(0, 44), rtl, nRuns: runs.length, mixed: new Set(runs.map((r) => r.k)).size > 1, probs });
    });
    return out;
  });
  let rtlTexts = 0, rtlMixed = 0;
  const rtlSeen = new Set();
  for (const b of tl.beats) {
    for (const f of [0.6, 0.97]) {
      const t = b.start + (b.end - b.start) * f;
      await seek(t);
      for (const r of await rtlProbe()) {
        rtlTexts++; if (r.mixed) { rtlMixed++; rtlSeen.add(r.s); }
        ok(r.probs.length === 0, 'RTL/bidi problem in ' + b.id + '@' + t.toFixed(2) + ' "' + r.s + '": ' + r.probs.join('; '));
      }
    }
  }
  console.log('   ' + rtlTexts + ' rendered text lines checked, ' + rtlMixed + ' mixed Arabic + digit/Latin lines; distinct mixed lines: ' + rtlSeen.size);
  ok(rtlMixed >= 8, 'RTL check should have seen mixed lines (only ' + rtlMixed + ')');

  /* 8. manifest strings that must be the pack's own words are found verbatim in the pack item */
  console.log('8. manifest vs pack');
  let packItem = null;
  try { const d = JSON.parse(fs.readFileSync(packPath, 'utf8')); packItem = (Array.isArray(d) ? d : d.items || []).find((x) => x.id === 'S04'); } catch (e) { /* pack mirror not available */ }
  if (!packItem) console.log('   pack file not available (' + packPath + '): manifest-vs-pack check SKIPPED');
  else {
    const blob = JSON.stringify(packItem).normalize('NFC');
    const notPack = new Set(['tag1', 'tag2', 'pill', 'srcPrint']);            // coordinator's v3c tag wording; sources print derived from claims[].source
    let n = 0;
    Object.entries(M).forEach(([k, v]) => { if (notPack.has(k)) return; n++; ok(blob.includes(v.normalize('NFC')), 'manifest "' + k + '" = "' + v + '" not found verbatim in the pack item S04'); });
    // source print: each named source appears in the pack's claims
    ['Diabetes Canada', 'Ramadan and Diabetes', 'Can J Diabetes 2019', 'IDF-DAR', 'Practical Guidelines', 'Government of Canada', 'Parks Canada', 'MedlinePlus'].forEach((s) => ok(blob.includes(s), 'sources print names "' + s + '" which is not in the pack claims'));
    console.log('   ' + n + ' manifest strings found verbatim in the pack; sources print names checked against claims[]');
  }

  /* 8b. removed strings are absent from the scenes source and from the timeline file (line 2 / lines 11-12 content) */
  console.log('8b. removed content absent from scenes_s04.js, timeline and manifest');
  const srcScenes = fs.readFileSync(path.join(__dirname, 'scenes_s04.js'), 'utf8');
  const tlText = fs.readFileSync(tlPath, 'utf8');
  const NEEDLES = ['تقييم قبل رمضان بشهر لتلات شهور', 'الإرشادات الكندية', '3 شهور', 'بشهر', 'لتلات', '1 to 3 months', 'months before Ramadan'];
  NEEDLES.forEach((nd) => {
    ok(!srcScenes.includes(nd), 'scenes_s04.js still contains removed string "' + nd + '"');
    ok(!tlText.includes(nd), 'timeline still contains removed string "' + nd + '"');
    Object.entries(M).forEach(([k, v]) => (Array.isArray(v) ? v : [v]).forEach((sv) => ok(!sv.includes(nd), 'manifest ' + k + ' contains removed string "' + nd + '"')));
  });
  ['hookSrc', 'hook3', 'hook1', 'hookText'].forEach((k) => ok(!(k in M), 'manifest key ' + k + ' must be gone'));
  ok(!/SC\.b4b\s*=/.test(srcScenes), 'scenes_s04.js still defines the b4b scene');

  /* 9. determinism: same t from two different seek histories gives byte-identical pixels */
  console.log('9. determinism / console');
  for (const t of [0.4, 1.7, 0.27, 0.48, 0.64, 0.77, 0.90, 0.99].map((f, i) => (i < 2 ? f : f * tl.duration))) {
    await seek(t);
    const a = await page.screenshot({ omitBackground: true });
    await page.evaluate(() => { window.seek(20); window.seek(5); });
    await seek(t);
    const b2 = await page.screenshot({ omitBackground: true });
    ok(a.equals(b2), 'seek(' + t + ') not deterministic (pixels differ)');
  }
  ok(logs.length === 0, 'console messages: ' + logs.join(' | '));
  console.log('   console: ' + (logs.length ? logs.join('\n') : 'clean'));

  await browser.close();
  console.log('\nverify_s04.js: ' + passes + ' checks passed, ' + fails + ' failed');
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
