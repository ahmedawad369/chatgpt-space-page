/* scenes_gen.js - generic, DATA-DRIVEN overlay project "gen" (cloned-voice Shorts S02..S14).
 *
 * Same look and geometry as the S04 v3 Short (lower-third explainer card, small AI tag at the very bottom, fine-print footer), but nothing is hand-built per pack:
 * every beat of the timeline carries its own rows (typed pills, a banner, an ask card, letter badges, a stamp, a bar pair), an optional band line (source / emergency
 * numbers) and a time anchor per row ("line n, fraction f of that spoken line"). plan_timeline_gen.py writes the timeline from layout_SXX.json + the real clip durations.
 *
 * Registers window.PROJECTS.gen = { cfgFor(tl), scenes, helpers }.   The engine calls cfgFor(tl) in setTimeline (engine.js patch).
 * Everything is SVG and a pure function of time (no timers, no unseeded random), exactly like scenes_s04.js.
 *
 * Row kinds (layout rows[]):
 *   pill   {text}                       white pill, emerald dot marker (default). "\n" in text = second line.
 *   hero   {text}                       emerald banner, gold rim, cream text, centred
 *   ask    {label, text}                white card: gold label line ("اسأل دكتورك:") + the question
 *   badge  {badge, text}                pill with a gold letter badge instead of the dot (F / A / S / T ...)
 *   stamp  {text}                       red rotated stamp (only where the pack asks for one)
 *   bars   {bars:[{label,value,text}]}  horizontal bar pair drawn to scale from zero (value = the number from the pack; text = the label printed at the bar end)
 * Band (beat.band): {kind: emerg|src|text, text, [line n, f]} - with line/f the band fades in when that spoken line reaches the fraction f (default: 0.1 s into the beat).
 * Row field static: true/false overrides the beat default (the first beat is instant = every row static) - "static": false = a row of the first beat that arrives at its spoken line/f (e.g. a stamp, the answer chip).
 * Common row fields: at {n, f} (event time), static (drawn from frame 0, no entrance), gold (true: gold rim instead of emerald)
 */
'use strict';
(function () {
  const C = L.C, el = L.el, g = L.g;
  const PR = (window.PROJECTS = window.PROJECTS || {});
  const T = PR.s04.helpers.T;                       // RTL-aware text helpers (measure / text / typed) shared with scenes_s04.js
  const SC = {};
  const KUFI = '"Noto Kufi Arabic","Noto Naskh Arabic",Inter,sans-serif';
  const NASKH = '"Noto Naskh Arabic","Noto Kufi Arabic",Inter,sans-serif';
  const INTER = 'Inter,"Noto Naskh Arabic",sans-serif';
  const CXT = 486;                                  // centre of the safe zone (x 64.8..907.2)
  const STAGE = { w: 844, h: 262 };                 // panel stage inside the card (origin x 78, y 878 before the card shift)
  const RX = 822, LX = 10;                          // right / left edge of the rows in stage coordinates
  const SOFT = () => window.SHADOW.soft;
  const wipe = (lt, t0, d) => L.eOut3(L.seg(lt, t0, d || 0.5));

  const evt = (env, a) => {                         // beat-local time of {n, f}; falls back to the start of the beat
    if (!a) return 0.1;
    const ln = env.beat.lines.find((l) => l.n === a.n) || env.beat.lines[0];
    return ln.start + (a.f || 0) * (ln.end - ln.start) - env.beat.start;
  };

  /* ---------------------------------------------------------------- row layout solver: rows -> sizes and y positions that fit the 262 px stage */
  const LH = 1.28;
  function rowLines(r) {
    if (r.kind === 'ask') return [r.label].concat(String(r.text).split('\n'));
    if (r.kind === 'bars') return (r.bars || []).map((b) => b.label);
    return String(r.text).split('\n');
  }
  function solve(rows) {
    const n = rows.length;
    let size = n <= 1 ? 56 : n === 2 ? 50 : n === 3 ? 44 : 38;
    const heightOf = (r, s) => {
      const nl = rowLines(r).length;
      if (r.kind === 'bars') return nl * (s * 1.05 + 16) + 18;
      if (r.kind === 'stamp') return s * 1.5 + 36;
      return Math.max(54, nl * s * LH + 24);
    };
    const GAP = 12;
    let H;
    for (;;) {
      H = rows.reduce((a, r) => a + heightOf(r, size), 0) + GAP * (n - 1);
      if (H <= STAGE.h - 12 || size <= 30) break;
      size -= 2;
    }
    let y = Math.max(6, (STAGE.h - H) / 2);
    return rows.map((r) => { const h = heightOf(r, size); const o = { r, size, h, y }; y += h + GAP; return o; });
  }

  /* ---------------------------------------------------------------- row drawers: each returns { g, parts:[typed...], set(p) } */
  function drawLines(parent, lines, o) {            // typed text lines inside a box (x0..x1, y0, h)
    const lh = o.size * LH, top = o.y0 + (o.h - lines.length * lh) / 2;
    return lines.map((str, li) => {
      const sz = o.sizes ? o.sizes[li] : o.size;
      const base = top + (li + 1) * lh - lh * 0.22;
      const opts = { x: o.x, y: base, size: sz, family: o.fonts ? o.fonts[li] : KUFI, weight: 700, fill: o.fills ? o.fills[li] : C.ink, align: o.align || 'right', maxW: o.maxW };
      return o.static ? T.text(parent, str, opts) : T.typed(parent, str, opts);
    });
  }
  const textW = (lines, size, fam) => Math.max.apply(null, lines.map((s) => T.measure(s, size, { family: fam || KUFI })));

  function drawPill(parent, o, d) {                 // pill / badge / ask
    const r = o.r, size = o.size;
    let lines = rowLines(r), fonts = null, fills = null, sizes = null;
    if (r.kind === 'ask') { sizes = [size * 0.82].concat(lines.slice(1).map(() => size)); fonts = [NASKH].concat(lines.slice(1).map(() => KUFI)); fills = [C.goldDD].concat(lines.slice(1).map(() => C.ink)); }
    const tw = Math.min(textW(lines, size), 700);
    const pw = Math.min(tw + 118, RX - LX), x0 = RX - pw, y0 = o.y;
    const rad = Math.min(35, o.h / 2);
    const rim = r.gold ? C.gold : C.em2;
    if (!d.static) el('rect', { x: x0, y: y0, width: pw, height: o.h, rx: rad, fill: 'none', stroke: C.em2, 'stroke-opacity': 0.28, 'stroke-width': 3, 'stroke-dasharray': '10 9' }, parent);
    const rg = g(parent);
    const bg = g(rg, { filter: SOFT() });
    el('rect', { x: x0, y: y0, width: pw, height: o.h, rx: rad, fill: '#fff' }, bg);
    el('rect', { x: x0, y: y0, width: pw, height: o.h, rx: rad, fill: 'none', stroke: rim, 'stroke-opacity': r.gold ? 0.9 : 0.35, 'stroke-width': r.gold ? 3.5 : 2.5 }, rg);
    const cy = y0 + o.h / 2;
    if (r.kind === 'badge') {
      el('circle', { cx: RX - 40, cy, r: Math.min(26, o.h / 2 - 6), fill: C.gold, stroke: C.goldD, 'stroke-width': 2 }, rg);
      T.text(rg, String(r.badge), { x: RX - 40, y: cy + 11, size: 32, family: INTER, weight: 800, fill: C.ink, align: 'center', rtl: false });
    } else {
      el('circle', { cx: RX - 36, cy, r: 17, fill: r.kind === 'ask' ? C.gold : C.em2 }, rg);
      el('circle', { cx: RX - 36, cy, r: 7, fill: r.kind === 'ask' ? '#fff' : C.goldL }, rg);
    }
    const parts = drawLines(rg, lines, { x: RX - 72, y0, h: o.h, size, sizes, fonts, fills, maxW: Math.min(700, pw - 108), static: d.static });
    return { g: rg, parts };
  }
  function drawHero(parent, o, d) {
    const r = o.r, size = o.size, lines = rowLines(r);
    const rg = g(parent), bg = g(rg, { filter: SOFT() });
    const w = RX - LX, y0 = o.y;
    el('rect', { x: LX, y: y0, width: w, height: o.h, rx: Math.min(48, o.h / 2), fill: C.em1 }, bg);
    el('rect', { x: LX, y: y0, width: w, height: o.h, rx: Math.min(48, o.h / 2), fill: 'none', stroke: C.gold, 'stroke-width': 4 }, rg);
    const parts = drawLines(rg, lines, { x: (LX + RX) / 2, y0, h: o.h, size: size * 1.05, fills: lines.map(() => C.cream), maxW: w - 70, align: 'center', static: d.static });
    return { g: rg, parts };
  }
  function drawStamp(parent, o, d) {
    const r = o.r, size = o.size * 1.45;
    const rg = g(parent);
    const tw = Math.min(T.measure(String(r.text), size, { family: KUFI }), 640), w = tw + 90, h = size * 1.55;
    const cx = (LX + RX) / 2, cy = o.y + o.h / 2;
    const inner = g(rg);
    el('rect', { x: cx - w / 2, y: cy - h / 2, width: w, height: h, rx: 18, fill: '#fff', 'fill-opacity': 0.94, stroke: C.red, 'stroke-width': 7 }, inner);
    el('rect', { x: cx - w / 2 + 9, y: cy - h / 2 + 9, width: w - 18, height: h - 18, rx: 11, fill: 'none', stroke: C.red, 'stroke-width': 2.5, 'stroke-opacity': 0.7 }, inner);
    const t = T.text(inner, String(r.text), { x: cx, y: cy + size * 0.36, size, family: KUFI, weight: 700, fill: C.redD, align: 'center', maxW: 640 });
    inner.setAttribute('transform', 'rotate(-5 ' + cx + ' ' + cy + ')');
    return { g: rg, parts: [], stamp: true, cx, cy };
  }
  function drawBars(parent, o, d) {
    const r = o.r, bars = r.bars, size = o.size * 1.05, lab = bars.map((b) => b.label);
    const rg = g(parent);
    const labW = Math.min(Math.max.apply(null, lab.map((s) => T.measure(s, size, { family: KUFI }))), 330);
    const x0 = 40, xEnd = RX - labW - 26;
    const vmax = Math.max.apply(null, bars.map((b) => b.value));
    const trackW = (xEnd - x0) - 150;                                   // room for the value text at the bar end
    const rowH = size * 1.05 + 16, parts = [], grow = [];
    bars.forEach((b, i) => {
      const cy = o.y + 9 + i * rowH + rowH / 2;
      T.text(rg, b.label, { x: RX, y: cy + size * 0.34, size, family: KUFI, weight: 700, fill: C.ink, align: 'right', maxW: labW });
      const len = trackW * b.value / vmax;                              // to scale, zero baseline
      const bx = xEnd;                                                  // bars grow to the left from the label side
      const barH = rowH * 0.62;
      el('rect', { x: x0, y: cy - barH / 2, width: xEnd - x0, height: barH, rx: barH / 2, fill: C.cream2, 'fill-opacity': 0.7 }, rg);
      const rect = el('rect', { x: bx, y: cy - barH / 2, width: 0, height: barH, rx: barH / 2, fill: i === 0 ? C.em3 : C.gold }, rg);
      const vt = T.text(rg, b.text, { x: bx, y: cy + size * 0.32, size: size * 0.95, family: INTER, weight: 800, fill: C.ink, align: 'left', rtl: false });
      grow.push({ rect, vt: vt.el, bx, len, cy });         // vt.el: T.text returns {el,...}; the update loop needs the DOM node
    });
    return { g: rg, parts: [], grow };
  }

  /* ---------------------------------------------------------------- the one scene */
  SC.cards = {
    ref: 6,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage);
      const placed = solve(b.rows);
      const items = placed.map((o) => {
        const d = { static: o.r.static !== undefined ? !!o.r.static : !!b.instant };   // explicit "static": false lets a row of the first (instant) beat arrive on its spoken word
        let it;
        if (o.r.kind === 'hero') it = drawHero(root, o, d);
        else if (o.r.kind === 'stamp') it = drawStamp(root, o, d);
        else if (o.r.kind === 'bars') it = drawBars(root, o, d);
        else it = drawPill(root, o, d);
        it.o = o; it.d = d;
        return it;
      });
      return {
        update(e) {
          items.forEach((it) => {
            const at = evt(e, it.o.r.at);
            const inst = it.d.static;
            const p = inst ? 1 : L.eOut3(L.seg(e.lt, at, 0.22));
            if (it.stamp) {
              const s = inst ? 1 : L.spring(L.seg(e.lt, at, 0.5));
              L.op(it.g, inst ? 1 : L.seg(e.lt, at, 0.1));
              L.tf(it.g, 0, 0, 0.6 + 0.4 * s, 0.6 + 0.4 * s, 0, it.cx, it.cy);
              return;
            }
            L.op(it.g, p);
            L.tf(it.g, inst ? 0 : (1 - p) * 40, 0);
            if (it.grow) {
              it.grow.forEach((gr, i) => {
                const gp = inst ? 1 : wipe(e.lt, at + 0.15 + i * 0.35, 0.7);
                const w = Math.max(0.01, gr.len * gp);
                L.attr(gr.rect, 'x', L.r2(gr.bx - w)); L.attr(gr.rect, 'width', L.r2(w));
                L.attr(gr.vt, 'x', L.r2(gr.bx - w - 12)); gr.vt.setAttribute('text-anchor', 'end');
                L.op(gr.vt, gp > 0.15 ? 1 : 0);
              });
            }
            it.parts.forEach((t, i) => { if (t.set) t.set(inst ? 1 : wipe(e.lt, at + 0.08 + i * 0.16, 0.55)); });
          });
        }
      };
    },
    band(parent, b, env) {                           // row A of the card band: source line / emergency numbers / plain note (per beat)
      const gg = g(parent);
      const bd = b.band;
      if (bd && bd.text) {
        let runs, size = 24, y = 1196;
        if (bd.kind === 'emerg') {
          size = 38; y = 1196;
          runs = String(bd.text).split(/(\d+)/).filter((s) => s !== '').map((s) => (/^\d+$/.test(s) ? { t: s, fill: C.goldL, k: 1.2 } : { t: s, fill: C.cream }));
        } else if (bd.kind === 'src') {
          runs = [{ t: bd.text, fill: C.cream }];
        } else runs = [{ t: bd.text, fill: C.cream }];
        T.text(gg, runs, { x: CXT, y, size, family: NASKH, weight: 700, align: 'center', maxW: 812 });
      }
      return { update(e) { const t0 = bd && bd.at ? Math.max(0.1, evt(e, bd.at)) : 0.1; L.op(gg, bd && bd.text ? ((b.instant && !(bd.at)) ? 1 : L.eOut3(L.seg(e.lt, t0, 0.35))) : 0); } };
    }
  };

  /* ---------------------------------------------------------------- project config (built from the timeline) */
  function cfgFor(tl) {
    const G = tl.gen || {};
    return {
      segments: tl.beats.length,
      aiTagBottom: true,
      panelDy: 420,
      shellClipY: 1266,
      endScene: '__none__',
      desc: G.desc || 'Dr. Ahmed Awad - Family Physician | AI-generated presenter and voice',
      /* AI disclosure: one small line at the very bottom for the WHOLE video: Arabic | English (wording from the pack hook / the tag in the timeline) */
      buildAiTag(root) {
        const gg = g(root);
        const ar = G.tagAr || 'مقدّم وصوت بالذكاء الاصطناعي', en = G.tagEn || 'AI-generated presenter & voice';
        const FS = 25, BH = 42, BY = 1778, BCX = 540;
        const wAr = T.measure(ar, FS, { family: NASKH }), wEn = L.measure(en, FS, 600, -0.2), sep = 34;
        const bw = wAr + sep + wEn + 44;
        el('rect', { x: BCX - bw / 2, y: BY, width: bw, height: BH, rx: BH / 2, fill: '#06251D', 'fill-opacity': 0.82, stroke: C.gold, 'stroke-opacity': 0.7, 'stroke-width': 1.6 }, gg);
        T.text(gg, ar, { x: BCX + bw / 2 - 22, y: BY + BH / 2 + 8.5, size: FS, family: NASKH, weight: 700, fill: C.cream, align: 'right' });
        L.text(gg, '|', { x: BCX + bw / 2 - 22 - wAr - sep / 2, y: BY + BH / 2 + 8.5, 'font-size': FS, 'font-weight': 600, fill: C.goldL, 'text-anchor': 'middle' });
        L.text(gg, en, { x: BCX - bw / 2 + 22, y: BY + BH / 2 + 8.5, 'font-size': FS, 'font-weight': 600, fill: C.cream, 'letter-spacing': -0.2 });
        return gg;
      },
      /* footer (general information line) inside the card band, row B, from footerFrom; credential lower third in the last 4 s (above the card) */
      buildFooter(ctx) {
        const tlx = ctx.tl || tl;
        const from = tlx.footerFrom === undefined ? 0 : tlx.footerFrom;
        const gp = g(ctx.shellRoot);
        T.text(gp, G.footer || 'معلومات عامة للتثقيف، مش بديل لدكتورك', { x: CXT, y: 1238, size: 24, family: NASKH, weight: 700, fill: C.cream, align: 'center', maxW: 760 });
        const gc = g(ctx.hudRoot);
        const cred = G.credential || 'د. أحمد عوض، طبيب أسرة (MBBCh, MSc, LMCC, CCFP)';
        const cw = 843, cx0 = 64, cy0 = 1196, chh = 74;
        el('rect', { x: cx0, y: cy0, width: cw, height: chh, rx: 22, fill: '#06251D', 'fill-opacity': 0.92, stroke: C.gold, 'stroke-opacity': 0.8, 'stroke-width': 2.5 }, gc);
        el('rect', { x: cx0 + cw - 24, y: cy0 + 14, width: 7, height: chh - 28, rx: 3.5, fill: C.gold }, gc);
        T.text(gc, [{ t: 'د. أحمد عوض، طبيب أسرة ', fill: C.cream }, { t: '(MBBCh, MSc, LMCC, CCFP)', fill: C.goldL, family: INTER, weight: 600 }],
          { x: cx0 + cw / 2 - 8, y: cy0 + 49, size: 36, family: NASKH, weight: 700, align: 'center', maxW: cw - 76 });
        return {
          set(t, vTop, shP) {
            L.op(gp, L.eOut3(L.seg(t, from, 0.35)));
            const cf = tlx.credentialFrom === undefined ? 1e9 : tlx.credentialFrom;
            const cp = L.eOut3(L.seg(t, cf, 0.35));
            L.op(gc, cp); L.tf(gc, (1 - cp) * -40, 0);
          }
        };
      }
    };
  }

  /* every string that may be visible, for verify_gen.js */
  function manifest(tl) {
    const G = tl.gen || {}, out = [];
    const add = (s) => { if (s) String(s).split('\n').forEach((x) => out.push(x)); };
    tl.beats.forEach((b) => {
      (b.rows || []).forEach((r) => { add(r.text); add(r.label); add(r.badge); (r.bars || []).forEach((x) => { add(x.label); add(x.text); }); });
      if (b.band) add(b.band.text);
    });
    add(G.footer); add(G.credential); add(G.tagAr); add(G.tagEn);
    return out;
  }

  PR.gen = { cfgFor, scenes: SC, manifest, helpers: { T } };
})();
