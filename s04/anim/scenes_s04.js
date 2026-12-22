/* scenes_s04.js - S04 ("diabetes + Ramadan fasting: the assessment before Ramadan", 46 s, Egyptian-Arabic voice, English captions).
 *
 * Registers window.PROJECTS.s04 = { cfg, scenes, manifest }. The engine picks it up when the timeline says  "project": "s04"
 * (plan_timeline_s04.py writes that). Everything here is drawn as SVG, deterministic, a pure function of time (no timers, no random).
 *
 * Content rule: every on-screen string comes from the pack "Shorts batch 1: scripts and captions" (S04: beats[].onScreen / visual, hook,
 * claims[].source, filmingNote) or is a plain label of it. MANIFEST below lists each string with its pack source; verify_s04.js
 * fails if any other text is ever visible. Numbers on screen: only 3 (the '3 شهور' label), 1 and 2 (type 1 or 2), 123 and 911.
 *
 * RTL: every Arabic line is an SVG <text direction="rtl"> (unicode-bidi: isolate), so digits / Latin runs (123, 911, MBBCh...) stay
 * left-to-right inside the right-to-left line and the brackets mirror correctly. Fonts: Noto Kufi Arabic (big typed lines) and
 * Noto Naskh Arabic (small print), Latin runs fall back to Inter.
 *
 * Timing: scenes never use absolute seconds. Every event is "line n, fraction f of that line" (env.beat.lines comes from the timeline),
 * so when the real recording replaces the provisional durations only plan_timeline_s04.py has to be re-run.
 */
'use strict';
(function () {
  const C = L.C, el = L.el, g = L.g;
  const PR = (window.PROJECTS = window.PROJECTS || {});
  const SC = {};

  /* ============================================================================================ geometry (same constants as the BP engine) */
  const CARD = { x: 40, y: 862, w: 1000, h: 400 };
  const BAND = { y: 1147, h: 115 };
  const PX = 78, PY = 878;                          // panel stage origin (844 x 262)
  const CXT = 486;                                  // centre of the safe zone (x 64.8..907.2): centred lines stay inside it
  const RX = 900;                                   // right edge (abs) of right-aligned Arabic lines (safe zone ends at 907)
  const RXL = RX - PX;                              // same, in panel-stage coordinates

  /* ============================================================================================ manifest: every on-screen string + pack source */
  const M = {
    // AI disclosure (HUD, engine.js; wording from the v3c Short as instructed - see SPEC_S04.md note on the pack's own tag wording)
    tag1: 'AI-generated presenter', tag2: "Dr. Awad's own voice", pill: "AI-generated presenter, Dr. Awad's own voice",
    // beat 1
    hookQ: 'عندك سكر وناوي تصوم؟',
    hookSrc: 'الإرشادات الكندية',
    hook3: '3 شهور', hook1: 'شهر', hookRam: 'رمضان',
    hookText: 'تقييم قبل رمضان بشهر لتلات شهور',
    // beat 2
    b2a: 'التقييم شخصي عند دكتورك', b2b: 'ممكن دكتورك ينصحك تصوم أو لأ', b2c: 'للبالغين بسكر نوع 1 أو 2',
    src: 'المصدر: Diabetes Canada',
    // beat 3
    b3goal: 'الهدف: تقليل خطر هبوط السكر', b3meds: 'الأدوية', b3meal: 'الأكل', b3glu: 'قياس السكر',
    // beat 4
    b4low: 'هبوط سكر', b4or: 'أو', b4high: 'أعراض ارتفاع السكر', b4res: 'تفطر + مساعدة طبية فورا',
    emerg: 'الإسعاف: 123 (مصر) / 911 (كندا وأمريكا)',
    // beat 5
    b5a: 'ماتغيّرش دواك لوحدك', b5ask: 'اسأل دكتورك:', b5q1: 'إمتى أعمل التقييم؟', b5q2: 'وعلاجي محتاج يتعدّل ولا لأ؟',
    // always-on / last 4 s
    footer: 'معلومات عامة للتثقيف، مش بديل لدكتورك',
    cred: 'د. أحمد عوض، طبيب أسرة (MBBCh, MSc, LMCC, CCFP)',
    // end-card small print (sources named in the pack's claims[]; no URLs - the pack keeps URLs in the YouTube description only)
    srcPrint: [
      'Sources: Diabetes Canada, Ramadan and Diabetes;',
      'position statement, Can J Diabetes 2019;',
      'IDF-DAR Practical Guidelines 2021.',
      'Emergency numbers: Government of Canada,',
      'Parks Canada, MedlinePlus (NIH).'
    ]
  };

  /* ============================================================================================ text helpers (RTL aware) */
  const KUFI = '"Noto Kufi Arabic","Noto Naskh Arabic",Inter,sans-serif';
  const NASKH = '"Noto Naskh Arabic","Noto Kufi Arabic",Inter,sans-serif';
  const INTER = 'Inter,"Noto Naskh Arabic",sans-serif';
  const T = {};
  let mSvg = null, uid = 0;
  const msvg = () => {
    if (!mSvg || !mSvg.isConnected) {
      mSvg = L.el('svg', { width: 2600, height: 400, style: 'position:absolute;left:-9000px;top:0;visibility:hidden' });
      document.body.appendChild(mSvg);
    }
    return mSvg;
  };
  const asRuns = (r) => (typeof r === 'string' ? [{ t: r }] : r);
  function applyRuns(textEl, runs, o) {
    runs.forEach((r) => {
      const a = {};
      if (r.fill) a.fill = r.fill;
      if (r.k && r.k !== 1) a['font-size'] = L.r2(o.size * r.k);
      if (r.weight) a['font-weight'] = r.weight;
      if (r.family) a['font-family'] = r.family;
      if (r.stroke) { a.stroke = r.stroke; a['stroke-width'] = r.strokeW || 0; a['paint-order'] = 'stroke'; }
      const ts = L.el('tspan', a, textEl);
      ts.textContent = r.t;
    });
  }
  const baseAttrs = (o, size) => {
    const a = { 'font-size': size, 'font-weight': o.weight || 700, 'font-family': o.family || KUFI };
    if (o.rtl !== false) { a.direction = 'rtl'; a.style = 'unicode-bidi:isolate'; }
    return a;
  };
  T.measure = (runs, size, o) => {
    runs = asRuns(runs);
    const t = L.el('text', baseAttrs(o || {}, size), msvg());
    applyRuns(t, runs, { size });
    const w = t.getComputedTextLength();
    t.remove();
    return w;
  };
  /* T.text: one line. o: x, y, size, weight, family, fill, align ('right' = RTL start edge at x | 'center' | 'left'), maxW (auto shrink), rtl (default true) */
  T.text = (parent, runs, o) => {
    runs = asRuns(runs);
    let size = o.size, w = T.measure(runs, size, o);
    if (o.maxW && w > o.maxW) { size = size * o.maxW / w; w = T.measure(runs, size, o); }
    size = Math.round(size * 100) / 100;
    const align = o.align || (o.rtl === false ? 'left' : 'right');
    const rtl = o.rtl !== false;
    const anchor = align === 'center' ? 'middle' : (align === 'right') === rtl ? 'start' : 'end';
    const a = Object.assign(baseAttrs(o, size), { x: o.x, y: o.y, 'text-anchor': anchor, fill: o.fill || C.ink });
    if (o.stroke) { a.stroke = o.stroke; a['stroke-width'] = o.strokeW || 0; a['paint-order'] = 'stroke'; a['stroke-linejoin'] = 'round'; }
    const e = L.el('text', a, parent);
    applyRuns(e, runs, { size });
    let x0, x1;
    if (align === 'center') { x0 = o.x - w / 2; x1 = o.x + w / 2; } else if (align === 'right') { x0 = o.x - w; x1 = o.x; } else { x0 = o.x; x1 = o.x + w; }
    return { el: e, w, x0, x1, y: o.y, size };
  };
  /* T.typed: a line that is "typed" in by a wipe from its start edge (right edge for Arabic). set(p): 0..1 */
  T.typed = (parent, runs, o) => {
    const t = T.text(parent, runs, o);
    const id = 'tw' + (++uid);
    const cp = L.el('clipPath', { id }, L.defs);
    const pad = 10, h = t.size * 2.4;
    const rect = L.el('rect', { y: o.y - t.size * 1.45, height: h, x: t.x0 - pad, width: 0 }, cp);
    t.el.setAttribute('clip-path', 'url(#' + id + ')');
    const rtl = o.rtl !== false;
    t.set = (p) => {
      p = L.clamp(p);
      const full = t.w + pad * 2;
      const w = p >= 0.999 ? full + 4 : full * p;
      L.op(t.el, p > 0.001 ? 1 : 0);
      L.attr(rect, 'x', L.r2(rtl ? t.x1 + pad - w : t.x0 - pad));
      L.attr(rect, 'width', L.r2(w));
    };
    return t;
  };
  const evt = (env, n, f) => {                       // beat-local time of "fraction f of spoken line n"
    const ln = env.beat.lines.find((l) => l.n === n) || env.beat.lines[0];
    return ln.start + f * (ln.end - ln.start) - env.beat.start;
  };
  const wipe = (lt, t0, d) => L.eOut3(L.seg(lt, t0, d || 0.5));
  const pop = (lt, t0, d) => L.spring(L.seg(lt, t0, d || 0.55));
  const SOFT = () => window.SHADOW.soft;

  /* ============================================================================================ flat icons (no brand, no text, no numbers) */
  const capsule = (parent, cx, cy, rot, c1, c2) => {
    const gg = g(parent, { transform: 'translate(' + cx + ' ' + cy + ') rotate(' + rot + ')' });
    el('path', { d: 'M 0 -10 H -15 A 10 10 0 0 0 -15 10 H 0 Z', fill: c1 }, gg);
    el('path', { d: 'M 0 -10 H 15 A 10 10 0 0 1 15 10 H 0 Z', fill: c2 }, gg);
    el('path', { d: 'M -22 -5 H 24', stroke: '#fff', 'stroke-width': 3, 'stroke-opacity': 0.35, 'stroke-linecap': 'round' }, gg);
    return gg;
  };
  function iconPills(p) {                           // generic weekly pill organiser + two capsules
    const gg = g(p);
    el('rect', { x: -68, y: -16, width: 136, height: 62, rx: 14, fill: C.em2 }, gg);
    el('rect', { x: -68, y: -16, width: 136, height: 14, rx: 7, fill: '#fff', opacity: 0.14 }, gg);
    for (let i = 0; i < 4; i++) {
      if (i === 2) {                                // one lid open: dark slot + raised lid
        el('rect', { x: -60 + i * 31, y: -6, width: 26, height: 44, rx: 7, fill: C.em0 }, gg);
        el('rect', { x: -60 + i * 31, y: -26, width: 26, height: 18, rx: 6, fill: C.cream2, transform: 'rotate(-14 ' + (-47 + i * 31) + ' -8)' }, gg);
      } else {
        el('rect', { x: -60 + i * 31, y: -6, width: 26, height: 44, rx: 7, fill: C.cream }, gg);
        el('rect', { x: -60 + i * 31, y: 22, width: 26, height: 16, rx: 7, fill: '#000', opacity: 0.07 }, gg);
      }
    }
    capsule(gg, -30, -46, -28, C.gold, '#fff');
    capsule(gg, 38, -42, 24, C.green, '#fff');
    return gg;
  }
  function iconPlate(p) {                           // plate, fork and knife, generic food shapes
    const gg = g(p);
    el('ellipse', { cx: 0, cy: 6, rx: 62, ry: 58, fill: '#000', opacity: 0.1 }, gg);
    el('circle', { r: 58, fill: '#fff', stroke: C.cream4, 'stroke-width': 4 }, gg);
    el('circle', { r: 42, fill: '#F7F2E4', stroke: C.cream3, 'stroke-width': 2 }, gg);
    [[-16, -10, 14], [2, -16, 13], [-2, -2, 15]].forEach((c) => el('circle', { cx: c[0], cy: c[1], r: c[2], fill: C.greenD }, gg));
    [[-16, -10, 7], [2, -16, 6.5], [-2, -2, 8]].forEach((c) => el('circle', { cx: c[0], cy: c[1], r: c[2], fill: C.green, opacity: 0.8 }, gg));
    el('circle', { cx: 18, cy: 14, r: 12, fill: '#E8924F' }, gg);
    el('circle', { cx: 18, cy: 14, r: 5, fill: '#F4B27A' }, gg);
    el('path', { d: 'M -28 18 Q -14 30 6 26 Q -4 36 -22 32 Z', fill: C.woodL }, gg);
    // fork (left) and knife (right)
    const fk = g(gg, { transform: 'translate(-88 0)' });
    el('rect', { x: -3.5, y: -4, width: 7, height: 58, rx: 3.5, fill: C.steelD }, fk);
    for (let i = -1; i <= 1; i++) el('rect', { x: i * 8 - 2, y: -52, width: 4.4, height: 48, rx: 2.2, fill: C.steel }, fk);
    el('path', { d: 'M -12 -6 Q 0 8 12 -6 L 12 -12 L -12 -12 Z', fill: C.steel }, fk);
    const kn = g(gg, { transform: 'translate(86 0)' });
    el('rect', { x: -4, y: -2, width: 8, height: 56, rx: 4, fill: C.steelD }, kn);
    el('path', { d: 'M -5 -52 Q 12 -44 11 -6 L -5 -6 Z', fill: C.steel }, kn);
    return gg;
  }
  function iconMeter(p) {                           // generic glucose meter: blank screen, strip, drop. No numbers, no brand.
    const gg = g(p);
    el('rect', { x: -33, y: -48, width: 66, height: 102, rx: 15, fill: '#000', opacity: 0.12, transform: 'translate(4 6)' }, gg);
    el('rect', { x: -33, y: -48, width: 66, height: 102, rx: 15, fill: C.ink2 }, gg);
    el('rect', { x: -33, y: -48, width: 66, height: 20, rx: 10, fill: '#fff', opacity: 0.1 }, gg);
    el('rect', { x: -23, y: -38, width: 46, height: 36, rx: 7, fill: '#CDE7DA' }, gg);
    el('path', { d: 'M 0 -33 C 7 -23 11 -18 11 -13 A 11 11 0 0 1 -11 -13 C -11 -18 -7 -23 0 -33 Z', fill: C.redL, opacity: 0.95 }, gg);
    el('circle', { cx: 0, cy: 22, r: 12, fill: C.gold }, gg);
    el('circle', { cx: 0, cy: 22, r: 5, fill: C.goldD }, gg);
    el('circle', { cx: -16, cy: 44, r: 4.5, fill: C.mint3 }, gg);
    el('circle', { cx: 16, cy: 44, r: 4.5, fill: C.mint3 }, gg);
    el('rect', { x: -9, y: -76, width: 18, height: 32, rx: 4, fill: '#fff', stroke: C.cream4, 'stroke-width': 2 }, gg);
    el('rect', { x: -9, y: -76, width: 18, height: 10, rx: 4, fill: C.em3 }, gg);
    return gg;
  }
  function iconCalendar(p, w, h) {                  // flat calendar page (no date numbers), origin = centre
    const gg = g(p);
    el('rect', { x: -w / 2 + 3, y: -h / 2 + 7, width: w, height: h, rx: 16, fill: '#000', opacity: 0.12 }, gg);
    el('rect', { x: -w / 2, y: -h / 2, width: w, height: h, rx: 16, fill: '#fff', stroke: C.cream4, 'stroke-width': 3 }, gg);
    el('path', { d: 'M ' + (-w / 2) + ' ' + (-h / 2 + 34) + ' V ' + (-h / 2 + 16) + ' A 16 16 0 0 1 ' + (-w / 2 + 16) + ' ' + (-h / 2) + ' H ' + (w / 2 - 16) + ' A 16 16 0 0 1 ' + (w / 2) + ' ' + (-h / 2 + 16) + ' V ' + (-h / 2 + 34) + ' Z', fill: C.em2 }, gg);
    [-w / 4, w / 4].forEach((x) => el('rect', { x: x - 6, y: -h / 2 - 8, width: 12, height: 24, rx: 6, fill: C.gold, stroke: C.goldD, 'stroke-width': 2 }, gg));
    const gx = w - 36, gy = h - 62;
    for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) {
      el('rect', { x: -gx / 2 + c * (gx / 4) + 2, y: -h / 2 + 46 + r * (gy / 3.2), width: gx / 4 - 8, height: gy / 3.2 - 8, rx: 4, fill: (r === 0 && c === 3) ? C.gold : C.cream3, opacity: (r === 0 && c === 3) ? 1 : 0.75 }, gg);
    }
    return gg;
  }

  /* ============================================================================================ shared pieces */
  /* one band row (card label band): source line in beats 2-4a, emergency line in beat 5 */
  const emergRuns = (kDigit, goldFill, base) => [
    { t: 'الإسعاف: ', fill: base },
    { t: '123', fill: goldFill, k: kDigit },
    { t: ' (مصر) / ', fill: base },
    { t: '911', fill: goldFill, k: kDigit },
    { t: ' (كندا وأمريكا)', fill: base }
  ];
  const bandSource = (parent) => {
    const gg = g(parent);
    const t = T.text(gg, [{ t: 'المصدر: ', fill: C.goldL }, { t: 'Diabetes Canada', fill: C.cream, family: INTER, weight: 600 }],
      { x: CXT, y: 1192, size: 37, family: NASKH, weight: 700, align: 'center' });
    return { update(e) { const a = L.eOut3(L.seg(e.lt, 0.1, 0.35)); L.op(gg, a); } };
  };

  /* ============================================================================================ the Ramadan timeline (hook): 3 months -> 1 month -> Ramadan, drawn to scale, time flows right to left */
  function buildTimeline(parent, dark) {
    const P = dark ? { axis: C.cream, bracket: C.goldL, mFill: C.em1, mStroke: C.goldL, mDot: C.goldL, label: C.cream, ram: C.goldL, win: 0.34 }
      : { axis: C.em2, bracket: C.goldD, mFill: '#fff', mStroke: C.goldD, mDot: C.goldD, label: C.ink, ram: C.goldDD, win: 0.38 };
    const root = g(parent);
    const AX = { x0: 800, x1: 156, y: 160 };                         // axis: "now" side on the right, Ramadan on the left
    const xA = 746, xB = 156 + (746 - 156) / 3;                        // 3 months and 1 month before Ramadan (to scale)
    // chip: plain-text source tag (no logo, no brand colours)
    const chipG = g(root);
    const chipT = T.text(chipG, M.hookSrc, { x: (xA + xB) / 2, y: 54, size: 38, family: NASKH, weight: 700, fill: C.ink, align: 'center' });
    const cw = chipT.w + 52;
    const chipBg = el('rect', { x: (xA + xB) / 2 - cw / 2, y: 12, width: cw, height: 58, rx: 29, fill: '#fff', stroke: C.ink3, 'stroke-width': 2.5 }, chipG);
    chipG.insertBefore(chipBg, chipT.el);
    // window highlight + axis
    const win = el('rect', { x: xB, y: AX.y - 22, width: xA - xB, height: 44, rx: 22, fill: C.gold, opacity: P.win }, root);
    const axis = el('line', { x1: AX.x0, y1: AX.y, x2: AX.x1 + 6, y2: AX.y, stroke: P.axis, 'stroke-width': 9, 'stroke-linecap': 'round' }, root);
    const head = el('path', { d: 'M ' + (AX.x1 + 22) + ' ' + (AX.y - 18) + ' L ' + (AX.x1 + 2) + ' ' + AX.y + ' L ' + (AX.x1 + 22) + ' ' + (AX.y + 18), fill: 'none', stroke: P.axis, 'stroke-width': 9, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, root);
    // bracket from the '3 months' marker to the '1 month' marker
    const bracket = el('path', { d: 'M ' + xA + ' 126 V 100 H ' + xB + ' V 126', fill: 'none', stroke: P.bracket, 'stroke-width': 9, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, root);
    const bLen = 26 + (xA - xB) + 26;
    // markers
    const mk = () => { const m = g(root); el('circle', { cx: 0, cy: 0, r: 20, fill: P.mFill, stroke: P.mStroke, 'stroke-width': 6 }, m); el('circle', { cx: 0, cy: 0, r: 7, fill: P.mDot }, m); return m; };
    const mA = mk(), mB = mk();
    // calendar page = Ramadan
    const cal = g(root);
    iconCalendar(cal, 112, 124);
    const calPulse = el('circle', { r: 86, fill: 'none', stroke: C.gold, 'stroke-width': 4, opacity: 0 }, cal);
    // labels (typed)
    const lbl = { size: 42, weight: 700, family: KUFI, fill: P.label, align: 'center' };
    const l3 = T.typed(root, M.hook3, Object.assign({ x: xA, y: 232 }, lbl));
    const l1 = T.typed(root, M.hook1, Object.assign({ x: xB, y: 232 }, lbl));
    const lr = T.typed(root, M.hookRam, Object.assign({ x: 84, y: 232 }, lbl, { fill: P.ram }));
    return {
      g: root,
      /* at: seconds since the graphic started (ignored when done); done: everything fully drawn, idle shimmer only; t: absolute time */
      set(at, done, t) {
        const q = (a, d) => (done ? 1 : L.eOut3(L.seg(at, a, d)));
        L.op(cal, done ? 1 : L.seg(at, 0.05, 0.2));
        const cp = done ? 1 : pop(at, 0.05, 0.5); L.tf(cal, 84, 108, cp, cp);
        lr.set(q(0.25, 0.3));
        L.draw(axis, q(0.0, 0.45), 644); L.op(head, q(0.35, 0.2));
        const pa = done ? 1 : pop(at, 0.3, 0.45), pb = done ? 1 : pop(at, 0.42, 0.45);
        L.tf(mA, xA, AX.y, pa, pa); L.tf(mB, xB, AX.y, pb, pb);
        l3.set(q(0.45, 0.3)); l1.set(q(0.55, 0.3));
        L.attr(win, 'width', L.r2((xA - xB) * q(0.5, 0.4))); L.attr(win, 'x', L.r2(xA - (xA - xB) * q(0.5, 0.4)));
        L.op(win, P.win + (done ? 0.12 * L.pulse(t, 2.4) : 0.06));
        L.draw(bracket, q(0.6, 0.4), bLen);
        const cq = q(0.85, 0.3); L.op(chipG, cq); L.tf(chipG, 0, (1 - cq) * -14);
        const sp = done ? 0 : L.seg(at, 0.5, 0.8); L.attr(calPulse, 'r', L.r2(70 + 36 * sp)); L.op(calPulse, sp > 0 && sp < 1 ? 0.6 * (1 - sp) : 0);
      }
    };
  }

  /* ============================================================================================ BEAT 1a - full-frame typed question card (0 .. ~1.5 s), graphic-first, drawn from frame 0 */
  SC.hookq = {
    ref: 1.5,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage, { transform: 'translate(-78 -452)' });
      const qc = g(root);
      const qg = g(qc, { filter: window.SHADOW.card });
      const QY = 480;
      el('rect', { x: 64, y: QY, width: 843, height: 200, rx: 40, fill: C.cream }, qg);
      el('rect', { x: 64, y: QY, width: 843, height: 200, rx: 40, fill: 'none', stroke: C.gold, 'stroke-width': 5 }, qc);
      el('rect', { x: 64 + 843 - 20 - 5, y: QY + 20, width: 5, height: 160, rx: 2.5, fill: C.gold }, qc);   // accent bar on the RTL start (right) side
      T.text(qc, M.hookQ, { x: CXT - 6, y: QY + 125, size: 74, family: KUFI, weight: 700, fill: C.ink, align: 'center', maxW: 730 });
      const tlG = g(root, { transform: 'translate(66 780)' });
      const tl = buildTimeline(tlG, true);
      return {
        update(e) {
          const s = 1 + 0.012 * (1 - L.eOut3(L.seg(e.lt, 0, 0.6)));     // settle: frame 0 is already complete, only a 1.2 % ease
          L.tf(qc, 0, 0, s, s, 0, CXT, 580);
          tl.set(e.lt, false, e.t);
        }
      };
    }
  };

  /* ============================================================================================ BEAT 1b - the presenter enters; calendar timeline beside him + typed hook text */
  SC.hook = {
    ref: 3,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage);
      const tl = buildTimeline(g(root, { transform: 'translate(12 4)' }), false);
      return { update(e) { tl.set(e.lt, true, e.t); } };
    },
    band(parent, b, env) {
      const gg = g(parent);
      const sz = 46;
      const h = T.typed(gg, [{ t: 'تقييم قبل رمضان ', fill: C.cream }, { t: 'بشهر لتلات شهور', fill: C.goldL }], { x: CXT, y: 1214, size: sz, family: KUFI, weight: 700, align: 'center', maxW: 812 });
      return { update(e) { h.set(wipe(e.lt, evt(e, 2, 0.3), 0.7)); } };
    }
  };

  /* ============================================================================================ BEAT 2 - personal assessment / your doctor / adults with type 1 or 2 (lines 3-5) */
  SC.b2 = {
    ref: 10,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage);
      const rows = [M.b2a, M.b2b, M.b2c].map((str, i) => {
        const y0 = 8 + i * 84;
        const tw = T.measure(str, 44, { family: KUFI });
        const pw = Math.min(tw + 118, 812), x0 = 822 - pw;
        el('rect', { x: x0, y: y0, width: pw, height: 70, rx: 35, fill: 'none', stroke: C.em2, 'stroke-opacity': 0.28, 'stroke-width': 3, 'stroke-dasharray': '10 9' }, root);   // empty slot, visible from the first frame (the card is never blank at a cut)
        const rg = g(root);
        const bg = g(rg, { filter: SOFT() });
        el('rect', { x: x0, y: y0, width: pw, height: 70, rx: 35, fill: '#fff' }, bg);
        el('rect', { x: x0, y: y0, width: pw, height: 70, rx: 35, fill: 'none', stroke: C.em2, 'stroke-opacity': 0.35, 'stroke-width': 2.5 }, rg);
        el('circle', { cx: 786, cy: y0 + 35, r: 17, fill: C.em2 }, rg);
        el('circle', { cx: 786, cy: y0 + 35, r: 7, fill: C.goldL }, rg);
        const t = T.typed(rg, str, { x: 750, y: y0 + 53, size: 44, family: KUFI, weight: 700, fill: C.ink, align: 'right', maxW: 700 });
        return { rg, t, y0 };
      });
      return {
        update(e) {
          const at = [evt(e, 3, 0.5), evt(e, 4, 0.3), evt(e, 5, 0.3)];
          rows.forEach((r, i) => {
            const p = L.eOut3(L.seg(e.lt, at[i], 0.22));
            L.op(r.rg, p); L.tf(r.rg, (1 - p) * 40, 0);
            r.t.set(wipe(e.lt, at[i] + 0.08, 0.55));
          });
        }
      };
    },
    band(parent, b, env) { return bandSource(parent); }
  };

  /* ============================================================================================ BEAT 3 - the aim + what is discussed (lines 6-7) */
  SC.b3 = {
    ref: 6,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage);
      const head = T.typed(root, [{ t: 'الهدف: ', fill: C.goldDD }, { t: 'تقليل خطر هبوط السكر', fill: C.ink }], { x: RXL - 8, y: 52, size: 46, family: KUFI, weight: 700, align: 'right', maxW: 790 });
      const tiles = [[M.b3meds, iconPills, 0.8], [M.b3meal, iconPlate, 0.8], [M.b3glu, iconMeter, 0.84]].map((d, i) => {
        const w = 252, x = 570 - i * 272, y = 72, h = 168;
        const tg = g(root);
        const slot = el('rect', { x, y, width: w, height: h, rx: 28, fill: 'none', stroke: C.em2, 'stroke-opacity': 0.28, 'stroke-width': 3, 'stroke-dasharray': '10 9' }, root);
        const card = g(tg);
        const bg = g(card, { filter: SOFT() });
        el('rect', { x, y, width: w, height: h, rx: 28, fill: '#fff' }, bg);
        el('rect', { x, y, width: w, height: h, rx: 28, fill: 'none', stroke: C.em2, 'stroke-opacity': 0.35, 'stroke-width': 2.5 }, card);
        const ic = g(card, { transform: 'translate(' + (x + w / 2) + ' ' + (y + 72) + ') scale(' + d[2] + ')' });
        d[1](ic);
        T.text(card, d[0], { x: x + w / 2, y: y + h - 20, size: 36, family: KUFI, weight: 700, fill: C.ink, align: 'center', maxW: w - 24 });
        return { tg, slot, card, x, y, w, h };
      });
      return {
        update(e) {
          head.set(wipe(e.lt, evt(e, 6, 0.2), 0.7));
          const at = [evt(e, 7, 0.38), evt(e, 7, 0.58), evt(e, 7, 0.74)];
          tiles.forEach((t, i) => {
            L.op(t.slot, 1);
            L.op(t.card, L.seg(e.lt, at[i], 0.12));
            L.tf(t.card, 0, (1 - L.eOut3(L.seg(e.lt, at[i], 0.4))) * 30, 1, 1);
          });
        }
      };
    },
    band(parent, b, env) { return bandSource(parent); }
  };

  /* ============================================================================================ BEAT 4a - low sugar OR high-sugar symptoms -> break the fast + medical help (lines 8-10) */
  SC.b4a = {
    ref: 8,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage);
      const FS = 40;
      const wl = T.measure(M.b4low, FS, { family: KUFI }) + 64, wh = T.measure(M.b4high, FS, { family: KUFI }) + 64, wo = 76, gap = 14;
      const tot = wl + wh + wo + gap * 2;
      const xR = 413 + tot / 2;                      // group centred on x = 413 (stage), right edge xR
      const box = (x, w, str, y) => {
        const gg = g(root);
        const bg = g(gg, { filter: SOFT() });
        el('rect', { x, y, width: w, height: 82, rx: 41, fill: '#fff' }, bg);
        el('rect', { x, y, width: w, height: 82, rx: 41, fill: 'none', stroke: C.goldD, 'stroke-width': 4 }, gg);
        const t = T.text(gg, str, { x: x + w / 2, y: y + 56, size: FS, family: KUFI, weight: 700, fill: C.ink, align: 'center' });
        return gg;
      };
      const xl = xR - wl, xo = xl - gap - wo, xh = xo - gap - wh;
      const boxL = box(xl, wl, M.b4low, 2);
      const orG = g(root);
      T.text(orG, M.b4or, { x: xo + wo / 2, y: 60, size: 40, family: KUFI, weight: 700, fill: C.goldDD, align: 'center' });
      const boxH = box(xh, wh, M.b4high, 2);
      // join + arrow
      const cxL = xl + wl / 2, cxH = xh + wh / 2, xm = 413, yj = 106;
      const j1 = el('path', { d: 'M ' + cxL + ' 86 V ' + yj + ' H ' + xm, fill: 'none', stroke: C.em2, 'stroke-width': 8, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, root);
      const j2 = el('path', { d: 'M ' + cxH + ' 86 V ' + yj + ' H ' + xm, fill: 'none', stroke: C.em2, 'stroke-width': 8, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, root);
      const ar = el('path', { d: 'M ' + xm + ' ' + yj + ' V 150 M ' + (xm - 15) + ' 136 L ' + xm + ' 154 L ' + (xm + 15) + ' 136', fill: 'none', stroke: C.em2, 'stroke-width': 8, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, root);
      const l1 = (xR - wl / 2 - xm) + 0, l2 = (xm - xh - wh / 2);
      const wr = T.measure(M.b4res, 46, { family: KUFI }) + 76;
      const res = g(root);
      const resBg = g(res, { filter: SOFT() });
      el('rect', { x: xm - wr / 2, y: 158, width: wr, height: 88, rx: 44, fill: C.em1 }, resBg);
      el('rect', { x: xm - wr / 2, y: 158, width: wr, height: 88, rx: 44, fill: 'none', stroke: C.gold, 'stroke-width': 4 }, res);
      const rt = T.typed(res, [{ t: 'تفطر', fill: C.goldL }, { t: ' + مساعدة طبية فورا', fill: C.cream }], { x: xm, y: 220, size: 46, family: KUFI, weight: 700, fill: C.cream, align: 'center' });
      return {
        update(e) {
          const a1 = evt(e, 8, 0.55), a2 = evt(e, 9, 0.42), a3 = evt(e, 10, 0.02), a4 = evt(e, 10, 0.32);
          const p1 = pop(e.lt, a1, 0.5), p2 = pop(e.lt, a2, 0.5);
          L.op(boxL, L.seg(e.lt, a1, 0.12)); L.tf(boxL, 0, 0, p1, p1, 0, xl + wl / 2, 43);
          L.op(boxH, L.seg(e.lt, a2, 0.12)); L.tf(boxH, 0, 0, p2, p2, 0, xh + wh / 2, 43);
          L.op(orG, L.seg(e.lt, a2 - 0.05, 0.2));
          L.draw(j1, wipe(e.lt, a2 + 0.25, 0.4), 32 + l1 + 4); L.draw(j2, wipe(e.lt, a2 + 0.25, 0.4), 32 + l2 + 4);
          L.draw(ar, wipe(e.lt, a3, 0.4), 44 + 30);
          L.op(res, L.seg(e.lt, a4 - 0.05, 0.15));
          rt.set(wipe(e.lt, a4, 0.8));
        }
      };
    },
    band(parent, b, env) { return bandSource(parent); }
  };

  /* ============================================================================================ BEAT 4b - the emergency card (full cutaway while the numbers are spoken; typed text only) */
  SC.b4b = {
    ref: 6,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage, { transform: 'translate(-78 -452)' });
      const card = g(root);
      const cg = g(card, { filter: window.SHADOW.card });
      el('rect', { x: 64, y: 625, width: 843, height: 200, rx: 40, fill: C.cream }, cg);
      el('rect', { x: 64, y: 625, width: 843, height: 200, rx: 40, fill: 'none', stroke: C.gold, 'stroke-width': 5 }, card);
      el('rect', { x: 64 + 843 - 22 - 6, y: 625 + 20, width: 6, height: 160, rx: 3, fill: C.gold }, card);   // accent bar on the RTL start (right) side
      const runs = emergRuns(1.3, C.em2, C.ink);
      runs[0].fill = C.goldDD;
      const line = T.typed(card, runs, { x: CXT - 6, y: 745, size: 52, family: NASKH, weight: 700, align: 'center', maxW: 740 });
      // typed in three stages (RTL: right part first): label 'الإسعاف: ' at the start, then '123 (مصر)', then '/ 911 (كندا وأمريكا)' while the numbers are spoken
      const tot = T.measure(runs, line.size, { family: NASKH });
      const lab = T.measure([runs[0]], line.size, { family: NASKH }) / tot;
      const pre = T.measure([runs[0], runs[1], { t: ' (مصر)', fill: runs[2].fill }], line.size, { family: NASKH }) / tot;
      return {
        update(e) {
          const p = pop(e.lt, 0.05, 0.6);
          L.tf(card, 0, 0, p, p, 0, CXT, 725); L.op(card, L.seg(e.lt, 0.05, 0.15));
          const s0 = wipe(e.lt, 0.3, 0.5);                       // 'الإسعاف:' right away (the card is never an empty box)
          const s1 = wipe(e.lt, evt(e, 11, 0.45), 0.9);          // '123 (مصر)' while the Egypt number is spoken
          const s2 = wipe(e.lt, evt(e, 12, 0.25), 0.9);          // '/ 911 (كندا وأمريكا)' while the Canada / US number is spoken
          line.set(s2 > 0 ? pre + (1 - pre) * s2 : (s1 > 0 ? lab + (pre - lab) * s1 : lab * s0));
        }
      };
    }
  };

  /* ============================================================================================ BEAT 5 - don't change your medicine; ask your doctor (lines 13-14) + static emergency line */
  SC.b5 = {
    ref: 6,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage);
      const ban = g(root);
      const bg = g(ban, { filter: SOFT() });
      el('rect', { x: 10, y: 4, width: 812, height: 96, rx: 48, fill: C.em1 }, bg);
      el('rect', { x: 10, y: 4, width: 812, height: 96, rx: 48, fill: 'none', stroke: C.gold, 'stroke-width': 4 }, ban);
      const t1 = T.typed(ban, M.b5a, { x: 411, y: 74, size: 56, family: KUFI, weight: 700, fill: C.cream, align: 'center', maxW: 740 });
      const qc = g(root);
      const qbg = g(qc, { filter: SOFT() });
      el('rect', { x: 10, y: 116, width: 812, height: 142, rx: 34, fill: '#fff' }, qbg);
      el('rect', { x: 10, y: 116, width: 812, height: 142, rx: 34, fill: 'none', stroke: C.em2, 'stroke-opacity': 0.35, 'stroke-width': 2.5 }, qc);
      const ask = T.typed(qc, M.b5ask, { x: 790, y: 162, size: 38, family: NASKH, weight: 700, fill: C.goldDD, align: 'right' });
      const q1 = T.typed(qc, M.b5q1, { x: 790, y: 234, size: 58, family: KUFI, weight: 700, fill: C.ink, align: 'right', maxW: 740 });
      return {
        update(e) {
          const a1 = evt(e, 13, 0.08), a2 = evt(e, 13, 0.62), a3 = evt(e, 14, 0.4);
          const p1 = L.eOut3(L.seg(e.lt, a1, 0.25)); L.op(ban, p1); L.tf(ban, (1 - p1) * 40, 0);
          t1.set(wipe(e.lt, a1 + 0.1, 0.6));
          const p2 = L.eOut3(L.seg(e.lt, a2, 0.25)); L.op(qc, p2); L.tf(qc, (1 - p2) * 40, 0);
          ask.set(wipe(e.lt, a2 + 0.1, 0.4));
          q1.set(wipe(e.lt, a3, 0.7));
        }
      };
    },
    band(parent, b, env) {                          // static emergency line (pack beat 5): exact string, digits emphasised
      const gg = g(parent);
      const t = T.text(gg, emergRuns(1.25, C.goldL, C.cream), { x: CXT, y: 1194, size: 40, family: NASKH, weight: 700, align: 'center', maxW: 812 });
      return { update(e) { L.op(gg, L.eOut3(L.seg(e.lt, 0.1, 0.35))); } };
    }
  };

  /* ============================================================================================ END CARD - recap, credential (last 4 s only), emergency line, sources (line 15 + tail) */
  SC.end = {
    ref: 4,
    chrome: () => ({}),
    build(stage, b, env) {
      const root = g(stage, { transform: 'translate(-78 -452)' });
      // recap card: the safety line + the two questions
      const rc = g(root);
      const rg = g(rc, { filter: window.SHADOW.card });
      el('rect', { x: 64, y: 268, width: 843, height: 396, rx: 38, fill: C.cream }, rg);
      el('rect', { x: 64, y: 268, width: 843, height: 396, rx: 38, fill: 'none', stroke: C.gold, 'stroke-width': 5 }, rc);
      const t0 = T.typed(rc, M.b5a, { x: CXT, y: 358, size: 58, family: KUFI, weight: 700, fill: C.em1, align: 'center', maxW: 760 });
      el('rect', { x: CXT - 90, y: 392, width: 180, height: 5, rx: 2.5, fill: C.gold }, rc);
      T.text(rc, M.b5ask, { x: CXT, y: 458, size: 40, family: NASKH, weight: 700, fill: C.goldDD, align: 'center' });
      T.text(rc, M.b5q1, { x: CXT, y: 536, size: 56, family: KUFI, weight: 700, fill: C.ink, align: 'center', maxW: 760 });
      const q2 = T.typed(rc, M.b5q2, { x: CXT, y: 614, size: 56, family: KUFI, weight: 700, fill: C.ink, align: 'center', maxW: 760 });
      // credential lower third (only in the last 4 s of the video)
      const cred = g(root);
      const cw = 843, cx0 = 64, cy0 = 696, chh = 84;
      el('rect', { x: cx0, y: cy0, width: cw, height: chh, rx: 22, fill: '#06251D', 'fill-opacity': 0.92, stroke: C.gold, 'stroke-opacity': 0.8, 'stroke-width': 2.5 }, cred);
      el('rect', { x: cx0 + cw - 24, y: cy0 + 16, width: 7, height: chh - 32, rx: 3.5, fill: C.gold }, cred);
      T.text(cred, [{ t: 'د. أحمد عوض، طبيب أسرة ', fill: C.cream }, { t: '(MBBCh, MSc, LMCC, CCFP)', fill: C.goldL, family: INTER, weight: 600 }],
        { x: cx0 + cw / 2 - 8, y: cy0 + 55, size: 38, family: NASKH, weight: 700, align: 'center', maxW: cw - 76 });
      // emergency line (pack beat 5: static with the footer)
      const em = g(root);
      el('rect', { x: 64, y: 806, width: 843, height: 78, rx: 39, fill: '#06251D', 'fill-opacity': 0.85, stroke: C.gold, 'stroke-opacity': 0.55, 'stroke-width': 2 }, em);
      T.text(em, emergRuns(1.25, C.goldL, C.cream), { x: CXT, y: 860, size: 42, family: NASKH, weight: 700, align: 'center', maxW: 790 });
      // sources small print (>= 30 px), fully visible ~0.8 s into the card
      const fine = g(root);
      M.srcPrint.forEach((s, i) => {
        T.text(fine, s, { x: CXT, y: 934 + i * 39, size: 31, family: INTER, weight: 500, fill: C.cream, align: 'center', rtl: false });
      });
      return {
        update(e) {
          const lt = e.lt;
          const p = pop(lt, 0.08, 0.6);
          L.tf(rc, 0, 0, p, p, 0, CXT, 466); L.op(rc, L.seg(lt, 0.08, 0.15));
          t0.set(1); q2.set(wipe(lt, 0.15, 0.6));
          const tlk = window.__timeline || {};
          const cs = Math.max((tlk.credentialFrom || 0) - e.beat.start, 0.15);
          const cp = L.eOut3(L.seg(lt, cs, 0.35));
          L.op(cred, cp); L.tf(cred, (1 - cp) * -40, 0);
          const ep = L.eOut3(L.seg(lt, 0.3, 0.35)); L.op(em, ep); L.tf(em, 0, (1 - ep) * 14);
          const fp = L.eOut3(L.seg(lt, 0.4, 0.4)); L.op(fine, fp); L.tf(fine, 0, (1 - fp) * 12);
        }
      };
    }
  };

  /* ============================================================================================ project config: footer (beat 2 -> end) */
  const cfg = {
    segments: 5,                                    // one progress segment per pack beat
    shellClipY: 1266,                               // card drop shadow ends above the caption band (y 1267 = 66 %): pixel-level 'band is empty' rule
    endScene: 'end',
    desc: 'S04 - diabetes and Ramadan fasting | Dr. Ahmed Awad - Family Physician | AI-generated presenter, Dr. Awad\'s own voice',
    /* footer 'معلومات عامة للتثقيف، مش بديل لدكتورك': from beat 2 (tl.footerFrom) to the end.
     * panel beats: row B of the card band (inside the card shell, so it scales/fades with the card);
     * cutaway beats: a pill above the AI pill (both above the caption band, left of the right-hand UI); the pill is shown whenever the card shell is not. */
    buildFooter(ctx) {
      const tl = ctx.tl || {};
      const from = tl.footerFrom === undefined ? 0 : tl.footerFrom;
      const gp = g(ctx.shellRoot);
      T.text(gp, M.footer, { x: CXT, y: 1243, size: 33, family: NASKH, weight: 700, fill: C.cream, align: 'center', maxW: 760 });
      const gf = g(ctx.hudRoot);
      const probe = T.measure(M.footer, 33, { family: NASKH });
      const pw = Math.min(probe, 760) + 70, PCX = 520, PY = 1128, PH = 56;
      el('rect', { x: PCX - pw / 2, y: PY, width: pw, height: PH, rx: PH / 2, fill: '#06251D', 'fill-opacity': 0.88, stroke: C.gold, 'stroke-opacity': 0.75, 'stroke-width': 2.5 }, gf);
      T.text(gf, M.footer, { x: PCX, y: PY + 39, size: 33, family: NASKH, weight: 700, fill: C.cream, align: 'center', maxW: 760 });
      return {
        /* the two copies cross-fade against each other with the card shell's own opacity (clamp(1.6 p), see engine.js shell.set), so the sum is 1
         * at every instant of a panel <-> cutaway switch: the footer is never off screen, not even for one frame (cutaways are cuts, not fades). */
        set(t, vTop, shP) {
          const a = L.eOut3(L.seg(t, from, 0.35));
          const so = L.clamp(1.6 * (shP || 0));
          L.op(gp, a);                                  // inside the shell group: scales / fades with the card
          L.op(gf, a * (1 - so));
        }
      };
    }
  };

  PR.s04 = { cfg, scenes: SC, manifest: M, helpers: { T } };
})();
