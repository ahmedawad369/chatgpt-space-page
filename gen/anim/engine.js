/* engine.js - deterministic overlay engine.
 *   window.setTimeline(tl)  builds every beat from a timeline.json object (see plan_timeline.py)
 *   window.seek(t)          draws the exact frame for time t (seconds) - pure function of t, synchronous
 *   window.ready            Promise: fonts loaded, DOM built, default timeline installed
 * Layers (back to front): full-mode backdrops/scenes, panel card (shell + progress rail), per-beat chrome + illustration, HUD (full-mode bar, AI tag).
 *
 * PROJECT SWITCH (S04 copy): a timeline may carry "project": "s04". The engine then takes its scene registry, progress-bar segment count,
 * footer and end scene name from window.PROJECTS[tl.project] (see scenes_s04.js). No "project" = the original blood-pressure Short (unchanged behaviour).
 *
 * Layout (1080x1920), measured on the real presenter (chin bottom reaches y ~840 = 43.8 % in the worst clip, lips ~34 %):
 *   panel card  y 862..1262 (44.9 %..65.7 %)  - never touches the lips or chin (v6: 18 px lower than v5 so the beard is not cut by the rim)
 *   captions    burned in later at about y 66 %..76 % (finish.py --caption-y 0.76); the card shadow is the only thing between 65 % and 66 %
 *   AI tag      top-left corner, y 198..290
 */
'use strict';
(function () {
  const C = L.C, W = 1080, H = 1920;
  const CX = 500;                                          // content centre (card is 40..1040; safe zone is 64..907)
  const CARD = { x: 40, y: 862, w: 1000, h: 400, r: 44 };  // y 44.9%..65.7% (v6: lowered 12 px so the card rim no longer clips the beard)
  const BAND = { y: 1147, h: 115 };                         // emerald label band inside the card (abs y)
  const PANEL_STAGE = { x: 78, y: 878, w: 844, h: 262 };    // illustration area inside the card (the pill sits in its top-left corner)
  const FULL_STAGE = { x: 78, y: 452, w: 844, h: 738 };     // illustration area of a full cutaway (ends above the caption band)
  const BAR_FULL = { x: 72, y: 168, w: 836, h: 10, gap: 10 };   // progress bar of the full-mode beats (no face visible there)
  const BAR_PANEL = { x: 84, y: BAND.y - 5, w: 912, h: 10, gap: 9 };  // progress rail sitting on the top edge of the label band
  const ENTER = 0.3, EXIT = 0.2, XF = 0.14;                // XF: cross-dissolve between two panel beats (the card never goes blank)

  const host = document.getElementById('stage');
  let svg, gFull, gShellLayer, gBeats, gHud, shell, hud;
  const BP_CFG = { segments: 7, endScene: 'end' };            // the original Short
  let PROJ = null;                                           // window.PROJECTS[tl.project] or null (= BP)
  let PCFG = BP_CFG;                                         // { segments, endScene, buildFooter?, desc? }
  let footer = null;                                         // project footer (S04): { set(t, vTop) }
  let PDY = 0;                                               // PCFG.panelDy: vertical shift (px) of the whole panel card + every panel-mode beat layer (S04 v3: card moved into the lower third)

  /* progress bar: 7 segments, one per step. style 'full' = over the emerald cutaways, 'panel' = rail on the card */
  function makeBar(parent, geom, style, nSeg) {
    const N = nSeg || 7;
    const segW = (geom.w - geom.gap * (N - 1)) / N;
    const root = L.g(parent);
    const segs = [];
    if (style === 'full') L.el('rect', { x: geom.x - 12, y: geom.y - 12, width: geom.w + 24, height: geom.h + 24, rx: 17, fill: '#05201A', opacity: 0.4 }, root);
    const gGold = L.grad('barGold_' + style, [[0, '#F2D98A'], [1, '#D4AF37']], { x1: 0, y1: 0, x2: 1, y2: 0 });
    for (let i = 0; i < N; i++) {
      const x = geom.x + i * (segW + geom.gap);
      const trackAttr = style === 'full'
        ? { fill: '#F6F1E3', opacity: 0.22 }
        : { fill: '#06241C', stroke: C.gold, 'stroke-opacity': 0.55, 'stroke-width': 1.5 };
      const track = L.el('rect', Object.assign({ x, y: geom.y, width: segW, height: geom.h, rx: geom.h / 2 }, trackAttr), root);
      const fill = L.el('rect', { x, y: geom.y, width: segW, height: geom.h, rx: geom.h / 2, fill: gGold }, root);
      const glow = L.el('rect', { x: x - 3, y: geom.y - 3, width: segW + 6, height: geom.h + 6, rx: geom.h / 2 + 3, fill: 'none', stroke: C.goldL, 'stroke-width': 2, opacity: 0 }, root);
      segs.push({ x, track, fill, glow, w: segW });
    }
    return {
      g: root,
      set(stepIdx, stepLt, t) {
        segs.forEach((s, i) => {
          const n = i + 1;
          let p = 0, glow = 0;
          if (n < stepIdx) p = 1;
          else if (n === stepIdx) { p = L.eOut3(L.seg(stepLt, 0.02, 0.4)); glow = 0.35 + 0.35 * L.pulse(stepLt, 1.1); }
          else if (stepIdx === N + 1) p = 1;
          L.attr(s.fill, 'width', L.r2(Math.max(0.01, s.w * p)));
          L.op(s.fill, p > 0.001 ? 1 : 0);
          L.op(s.glow, glow * (p > 0.2 ? 1 : 0));
        });
      }
    };
  }

  /* everything below is (re)built by buildBase(), so setTimeline() always starts from a clean DOM and clean <defs> */
  function buildBase() {
  host.innerHTML = '';
  svg = L.el('svg', { xmlns: 'http://www.w3.org/2000/svg', width: W, height: H, viewBox: '0 0 ' + W + ' ' + H }, host);
  L.defs = L.el('defs', {}, svg);
  gFull = L.g(svg); gShellLayer = L.g(svg, PDY ? { transform: 'translate(0 ' + PDY + ')' } : {}); gBeats = L.g(svg); gHud = L.g(svg);
  L.el('desc', {}, svg).textContent = PCFG.desc || 'Dr. Ahmed Awad - Family Physician | AI-generated presenter, Dr. Awad\'s own voice';

  /* ------------------------------------------------------------------ shared gradients / filters */
  const cardFill = L.grad('cardFill', [[0, '#FFFEF8'], [1, '#F0E8D0']], { x1: 0, y1: 0, x2: 0, y2: 1 });
  const bandFill = L.grad('bandFill', [[0, '#12634B'], [1, '#0B3B2E']], { x1: 0, y1: 0, x2: 0, y2: 1 });
  const goldLine = L.grad('goldLine', [[0, '#A8851F'], [0.5, '#F2D98A'], [1, '#A8851F']], { x1: 0, y1: 0, x2: 1, y2: 0 });
  const pillFill = L.grad('pillFill', [[0, '#14705A'], [1, '#0B3B2E']], { x1: 0, y1: 0, x2: 0, y2: 1 });
  const cardShadow = L.shadow('cardShadow', 8, 9, 0.38);
  const softShadow = L.shadow('softShadow', 6, 7, 0.28);
  window.SHADOW = { card: cardShadow, soft: softShadow };

  /* ------------------------------------------------------------------ panel card shell */
  shell = (() => {
    const root = L.g(gShellLayer);
    const body = L.g(root, { filter: cardShadow });
    if (PCFG.shellClipY) {                               // project option (S04): the card's drop shadow is cut at y = shellClipY so the caption band (66 %-76 %) stays fully transparent
      const sc = L.el('clipPath', { id: 'shellShadowClip' }, L.defs);
      L.el('rect', { x: 0, y: 0, width: W, height: PCFG.shellClipY }, sc);
      L.attr(body, 'clip-path', 'url(#shellShadowClip)');
    }
    const clip = L.el('clipPath', { id: 'cardClip' }, L.defs);
    L.el('rect', { x: CARD.x, y: CARD.y, width: CARD.w, height: CARD.h, rx: CARD.r }, clip);
    // illustration clip: the card above the label band (floors / springs can never spill onto the band)
    const sclip = L.el('clipPath', { id: 'stageClip' }, L.defs);
    L.el('rect', { x: CARD.x, y: CARD.y, width: CARD.w, height: BAND.y - CARD.y - 3 }, sclip);
    L.el('rect', { x: CARD.x, y: CARD.y, width: CARD.w, height: CARD.h, rx: CARD.r, fill: cardFill }, body);
    const inner = L.g(body, { 'clip-path': 'url(#cardClip)' });
    // faint chart-paper dots on the illustration area
    const pat = L.el('pattern', { id: 'dots', width: 28, height: 28, patternUnits: 'userSpaceOnUse' }, L.defs);
    L.el('circle', { cx: 14, cy: 14, r: 1.7, fill: '#12634B', opacity: 0.16 }, pat);
    L.el('rect', { x: CARD.x, y: CARD.y, width: CARD.w, height: BAND.y - CARD.y, fill: 'url(#dots)' }, inner);
    L.el('ellipse', { cx: 540, cy: CARD.y + 30, rx: 520, ry: 90, fill: '#fff', opacity: 0.55 }, inner);
    L.el('rect', { x: CARD.x, y: BAND.y, width: CARD.w, height: BAND.h + 4, fill: bandFill }, inner);
    L.el('rect', { x: CARD.x, y: BAND.y - 2, width: CARD.w, height: 4, fill: goldLine }, inner);
    const sheen = L.el('rect', { x: CARD.x, y: BAND.y - 2, width: 220, height: 4, fill: '#fff', opacity: 0.0 }, inner);
    L.el('rect', { x: CARD.x + 1.5, y: CARD.y + 1.5, width: CARD.w - 3, height: CARD.h - 3, rx: CARD.r - 1.5, fill: 'none', stroke: C.gold, 'stroke-opacity': 0.75, 'stroke-width': 3 }, body);
    const bar = makeBar(root, BAR_PANEL, 'panel', PCFG.segments);   // inherits the card's fade and scale
    return {
      root, bar,
      set(p, sheenT) {                                   // p: 0..1 visibility (spring), sheenT: 0..1 gold line sheen sweep
        L.show(root, p > 0.002);
        // scale + fade about the card centre only: the card never leaves its 44%-65% box (keeps the face and the caption band free)
        const q = L.clamp(p);
        const sc = 0.94 + 0.06 * q;
        L.tf(root, 0, 0, sc, sc, 0, CARD.x + CARD.w / 2, CARD.y + CARD.h / 2);
        L.attr(root, 'opacity', L.r2(L.clamp(q * 1.6)));
        if (sheenT !== undefined) {
          L.attr(sheen, 'x', L.r2(CARD.x - 220 + (CARD.w + 440) * sheenT));
          L.op(sheen, sheenT > 0 && sheenT < 1 ? 0.6 : 0);
        }
      }
    };
  })();

  /* ------------------------------------------------------------------ HUD: full-mode progress bar + AI tag */
  hud = (() => {
    const barTop = makeBar(gHud, BAR_FULL, 'full', PCFG.segments);
    const AIB = !!PCFG.aiTagBottom;                          // v3b: small AI tag at the bottom instead of the corner tag / cutaway pill
    // project footer (S04): persistent general-information line, one copy inside the card band (panel beats), one pill over the cutaways
    footer = PCFG.buildFooter ? PCFG.buildFooter({ shellRoot: shell.root, hudRoot: gHud, geom: { CARD, BAND, CX }, tl: TL }) : null;
    // AI tag, on screen for the WHOLE video. Panel beats (presenter visible): a text-only corner tag (x < 430, clear of the hair),
    // opaque from frame 0. Full-mode beats (emerald cutaways, presenter hidden, his voice continues): a one-line pill above the caption band.
    const tag = L.g(gHud);
    if (!AIB) {
    const FS = 29.6, l1 = 'AI-generated presenter', l2 = "Dr. Awad's own voice";
    const tw = 22 + Math.max(L.measure(l1, FS, 600, -0.5), L.measure(l2, FS, 600, -0.5)) + 14, th = 88;
    L.el('rect', { x: 64, y: 198, width: tw, height: th, rx: 22, fill: '#06251D', 'fill-opacity': 0.86, stroke: C.gold, 'stroke-opacity': 0.8, 'stroke-width': 2.5 }, tag);
    L.el('rect', { x: 64 + 10, y: 198 + 16, width: 5, height: th - 32, rx: 2.5, fill: C.gold }, tag);
    L.text(tag, l1, { x: 64 + 26, y: 198 + 37, 'font-size': FS, 'font-weight': 700, fill: C.cream, 'letter-spacing': -0.5 });
    L.text(tag, l2, { x: 64 + 26, y: 198 + 74, 'font-size': FS, 'font-weight': 700, fill: C.goldL, 'letter-spacing': -0.5 });
    }
    const pill = L.g(gHud);
    if (!AIB) {
    const PT = "AI-generated presenter, Dr. Awad's own voice", PFS = 30, PY = 1196, PH = 56, PCX = 520;   // PCX = the end card's centre line
    const pw = L.measure(PT, PFS, 600, -0.3) + 84;
    L.el('rect', { x: PCX - pw / 2, y: PY, width: pw, height: PH, rx: PH / 2, fill: '#06251D', 'fill-opacity': 0.88, stroke: C.gold, 'stroke-opacity': 0.75, 'stroke-width': 2.5 }, pill);
    L.el('circle', { cx: PCX - pw / 2 + 32, cy: PY + PH / 2, r: 17, fill: C.gold }, pill);
    L.text(pill, 'AI', { x: PCX - pw / 2 + 32, y: PY + PH / 2 + 6, 'text-anchor': 'middle', 'font-size': 17, 'font-weight': 800, fill: C.ink, 'data-deco': 1 });
    L.text(pill, PT, { x: PCX - pw / 2 + 60, y: PY + PH / 2 + 10.5, 'font-size': PFS, 'font-weight': 600, fill: C.cream, 'letter-spacing': -0.3 });
    }
    // v3b (Dr. Awad: 'make the AI label very small and add it to the bottom of the video'): ONE small one-line tag at the bottom, on screen for the whole video (every beat), opaque from frame 0.
    // The corner tag (panel beats) and the cutaway pill are not drawn in this mode.
    let btag = null;
    if (AIB && PCFG.buildAiTag) {
      btag = PCFG.buildAiTag(gHud);                           // gen: project-specific one-line AI disclosure (text and wording come from the timeline)
    } else if (AIB) {
      btag = L.g(gHud);
      const BT = "AI-generated presenter, Dr. Awad's own voice", BFS = 25, BH = 42, BY = 1778, BCX = 540;
      const bw = L.measure(BT, BFS, 600, -0.2) + 40;
      L.el('rect', { x: BCX - bw / 2, y: BY, width: bw, height: BH, rx: BH / 2, fill: '#06251D', 'fill-opacity': 0.82, stroke: C.gold, 'stroke-opacity': 0.7, 'stroke-width': 1.6 }, btag);
      L.text(btag, BT, { x: BCX - bw / 2 + 20, y: BY + BH / 2 + 8.5, 'font-size': BFS, 'font-weight': 600, fill: C.cream, 'letter-spacing': -0.2 });
    }
    return {
      barTop,
      set(stepIdx, stepLt, t, vTop) {
        barTop.set(stepIdx, stepLt, t);
        L.op(barTop.g, vTop);
        shell.bar.set(stepIdx, stepLt, t);
      },
      tag(t, vTop, shP) {
        // corner tag while the presenter is on screen; pill while an emerald cutaway covers him (cross-faded with the full-mode backdrop)
        if (AIB) L.op(btag, 1); else { L.op(tag, L.r2(1 - vTop)); L.op(pill, L.r2(vTop)); }
        if (footer) footer.set(t, vTop, shP || 0);
      }
    };
  })();

  }

  /* ------------------------------------------------------------------ full-mode backdrop (with a seeded, per-frame grain so the gradient survives x264 without contour steps) */
  let GRAIN_URL = null;
  function grainTile() {
    if (GRAIN_URL) return GRAIN_URL;
    const N = 256, cv = document.createElement('canvas');
    cv.width = cv.height = N;
    const cx = cv.getContext('2d'), im = cx.createImageData(N, N), rnd = L.rng(4242);
    const gauss = () => { let s = 0; for (let k = 0; k < 4; k++) s += rnd(); return (s - 2) * 1.732; };   // ~N(0,1)
    for (let i = 0; i < N * N; i++) {
      const v = Math.max(0, Math.min(255, Math.round(128 + 8 * gauss())));    // mid-grey: overlay-blended it scales with the local brightness
      im.data[i * 4] = im.data[i * 4 + 1] = im.data[i * 4 + 2] = v; im.data[i * 4 + 3] = 255;
    }
    cx.putImageData(im, 0, 0);
    GRAIN_URL = cv.toDataURL('image/png');
    return GRAIN_URL;
  }
  function buildFullBackdrop(parent, id) {
    const root = L.g(parent);
    const clip = L.el('clipPath', { id: 'reveal_' + id }, L.defs);
    const circ = L.el('circle', { cx: CX, cy: 860, r: 0 }, clip);
    const g = L.g(root, { 'clip-path': 'url(#reveal_' + id + ')' });
    const bg = L.grad('fbg_' + id, [[0, '#17715A'], [0.55, '#0F4C3A'], [1, '#082E24']], { type: 'radial', cx: 0.5, cy: 0.42, r: 0.85 });
    L.el('rect', { width: W, height: H, fill: bg }, g);
    const pat = L.el('pattern', { id: 'star_' + id, width: 130, height: 130, patternUnits: 'userSpaceOnUse' }, L.defs);
    L.el('path', { d: 'M 65 8 L 80 50 L 122 65 L 80 80 L 65 122 L 50 80 8 65 L 50 50 Z', fill: 'none', stroke: C.goldL, 'stroke-width': 1.6, opacity: 0.16 }, pat);
    L.el('circle', { cx: 65, cy: 65, r: 33, fill: 'none', stroke: C.goldL, 'stroke-width': 1.2, opacity: 0.1 }, pat);
    L.el('rect', { width: W, height: H, fill: 'url(#star_' + id + ')', opacity: 0.8 }, g);
    const vg = L.grad('fvg_' + id, [[0.55, '#000', 0], [1, '#02130E', 0.55]], { type: 'radial', cx: 0.5, cy: 0.5, r: 0.78 });
    L.el('rect', { width: W, height: H, fill: vg }, g);
    // film grain / dither: a 256 px tile shifted by a hash of the frame number (pure function of t), blended with 'overlay'
    const gp = L.el('pattern', { id: 'grain_' + id, width: 256, height: 256, patternUnits: 'userSpaceOnUse' }, L.defs);
    L.el('image', { href: grainTile(), width: 256, height: 256, 'image-rendering': 'pixelated' }, gp);
    L.el('rect', { width: W, height: H, fill: 'url(#grain_' + id + ')', style: 'mix-blend-mode:overlay' }, g);
    // gold motes drifting upward (seeded)
    const rnd = L.rng(777 + id.length * 13);
    const motes = [];
    for (let i = 0; i < 26; i++) motes.push({ x: rnd() * W, y0: rnd() * H, sp: 14 + rnd() * 26, r: 1.6 + rnd() * 3.2, ph: rnd() * 6.28, el: L.el('circle', { fill: C.goldL }, g) });
    return {
      root,
      set(t, reveal, fade) {
        L.show(root, reveal > 0.002 && fade > 0.002);
        L.attr(circ, 'r', L.r2(reveal * 1400));
        L.attr(root, 'opacity', L.r2(fade));
        const fr = Math.floor(t * 30 + 1e-6);                                   // frame index -> new grain every frame
        const hx = (Math.imul(fr + 1, 2654435761) >>> 0) % 256, hy = (Math.imul(fr + 7, 40503) >>> 0) % 256;
        L.attr(gp, 'patternTransform', 'translate(' + hx + ' ' + hy + ')');
        motes.forEach((m) => {
          const y = ((m.y0 - m.sp * t) % (H + 40) + H + 40) % (H + 40) - 20;
          L.attr(m.el, 'cx', L.r2(m.x + Math.sin(t * 0.7 + m.ph) * 14)); L.attr(m.el, 'cy', L.r2(y)); L.attr(m.el, 'r', m.r);
          L.attr(m.el, 'opacity', L.r2(0.18 + 0.22 * (0.5 + 0.5 * Math.sin(t * 1.3 + m.ph))));
        });
      }
    };
  }

  /* ------------------------------------------------------------------ per-beat chrome (pill + label) */
  function buildPill(parent, text, cx, y) {
    const g = L.g(parent);
    let parts;
    if (/^STEP\s/.test(text)) {
      const m = text.match(/^STEP (\d+) \/ (\d+)$/);
      parts = [['STEP', 30, 700, C.cream, 2], [m[1], 42, 800, C.goldL, 0], ['/ ' + m[2], 30, 700, '#9CC3B0', 0]];
    } else parts = [[text, 30, 700, C.cream, 2]];
    let w = 0; parts.forEach((p) => { p.mw = L.measure(p[0], p[1], p[2], p[4]); w += p.mw; });
    const gap = 10, padX = 26, PH = 56;
    const total = w + gap * (parts.length - 1) + padX * 2;
    L.el('rect', { x: 0, y: 0, width: total, height: PH, rx: PH / 2, fill: pillFill, stroke: C.gold, 'stroke-width': 2.5, 'stroke-opacity': 0.95 }, g);
    L.el('rect', { x: 3, y: 3, width: total - 6, height: 22, rx: 11, fill: '#fff', opacity: 0.08 }, g);
    let x = padX;
    parts.forEach((p) => {
      L.text(g, p[0], { x, y: p[1] > 34 ? 43 : 39, 'font-size': p[1], 'font-weight': p[2], fill: p[3], 'letter-spacing': p[4] });
      x += p.mw + gap;
    });
    return { g, w: total, set(lt, fast) {
      const a0 = fast ? 0 : 0.04;
      const p = L.spring(L.seg(lt, a0, fast ? 0.4 : 0.55));
      L.tf(g, cx, y, p, p, 0, 0, PH / 2);
      L.op(g, L.seg(lt, a0, fast ? 0.1 : 0.2));
    } };
  }

  /* ------------------------------------------------------------------ beats */
  let TL = null, beats = [], built = [], curBeat = -1;

  function clearBeats() {
    while (gBeats.firstChild) gBeats.removeChild(gBeats.firstChild);
    while (gFull.firstChild) gFull.removeChild(gFull.firstChild);
    built = []; curBeat = -1;
  }

  function buildBeat(b, i) {
    const REG = (PROJ && PROJ.scenes) || window.SCENES;
    const def = REG[b.scene] || REG.__blank || window.SCENES.__blank;
    if (!def) throw new Error('unknown scene ' + b.scene);
    const full = b.mode === 'full';
    const o = { b, def, full };
    const stageBox = full ? FULL_STAGE : PANEL_STAGE;
    o.stageBox = stageBox;
    if (full) o.bg = buildFullBackdrop(gFull, 'b' + i);
    o.root = L.g(gBeats, { display: 'none' });
    // panel content is clipped to the card so springs/slides can never leak above 44% (face) or below 65% (captions)
    // panel mode: everything of the beat lives in one group that is shifted by PDY (clip paths below are in that shifted user space, so they move with it)
    const panelRoot = full ? o.root : L.g(o.root, PDY ? { transform: 'translate(0 ' + PDY + ')' } : {});
    const hostG = full ? o.root : L.g(panelRoot, { 'clip-path': 'url(#cardClip)' });
    o.chrome = L.g(hostG);
    const ch = def.chrome ? def.chrome(b) : {};
    // label (band for panel mode, headline for full mode)
    if (ch.label) {
      if (full) o.label = L.label(o.chrome, ch.label, { size: ch.size || 60, lineH: (ch.size || 60) * 1.18, cx: CX, y: 340, fill: C.cream, hl: C.goldL, stroke: '#04150F', strokeW: 6 });
      else {
        const n = markupLines(ch.label), size = ch.size || 44, lh = ch.lineH || Math.round(size * 1.08);
        const y0 = BAND.y + 59 - ((n - 1) * lh) / 2 + size * 0.36;
        o.label = L.label(o.chrome, ch.label, { size, lineH: lh, cx: CX, y: y0, fill: C.cream, hl: C.goldL });
      }
    }
    if (ch.lower) {
      o.lower = L.g(o.chrome);
      L.el('rect', { x: 78, y: BAND.y + 22, width: 7, height: 76, rx: 3.5, fill: C.gold }, o.lower);
      L.text(o.lower, ch.lower[0], { x: 106, y: BAND.y + 62, 'font-size': 52, 'font-weight': 800, fill: C.cream });
      L.text(o.lower, ch.lower[1], { x: 108, y: BAND.y + 97, 'font-size': 33, 'font-weight': 600, fill: C.goldL, 'letter-spacing': 1.2 });
      L.el('desc', {}, o.lower).textContent = ch.lower[0] + ' - ' + ch.lower[1];
    }
    // stage (clipped to the card above the band in panel mode)
    const clipHost = full ? hostG : L.g(hostG, { 'clip-path': 'url(#stageClip)' });
    o.stageOuter = L.g(clipHost);
    o.stage = L.g(o.stageOuter, { transform: 'translate(' + stageBox.x + ' ' + stageBox.y + ')' });
    o.env = { mode: b.mode, w: stageBox.w, h: stageBox.h, ref: def.ref || 2.5, beat: b };
    o.scene = def.build(o.stage, b, o.env);
    // optional band content (S04): small print / source / emergency line drawn in the card's label band (panel) or free-form (full)
    if (def.band) o.band = def.band(o.chrome, b, o.env);
    // pill on top of the stage
    o.pillWrap = L.g(hostG);
    if (ch.pill) o.pill = buildPill(o.pillWrap, ch.pill, 64, full ? 214 : CARD.y + 14);
    return o;
  }
  function markupLines(m) { return m.split('|').length; }

  window.setTimeline = (tl) => {
    TL = tl;
    PROJ = (window.PROJECTS && tl.project && window.PROJECTS[tl.project]) || null;
    if (tl.project && !PROJ) throw new Error('unknown project ' + tl.project);
    PCFG = PROJ ? (PROJ.cfgFor ? PROJ.cfgFor(tl) : PROJ.cfg) : BP_CFG;     // gen: a project may build its config from the timeline
    PDY = (PCFG && PCFG.panelDy) || 0;
    buildBase();
    built = []; curBeat = -1;
    beats = tl.beats.slice().sort((a, b) => a.start - b.start);
    beats.forEach((b, i) => built.push(buildBeat(b, i)));
    window.__timeline = tl;
  };

  function beatIndexAt(t) {
    for (let i = beats.length - 1; i >= 0; i--) if (t >= beats[i].start - 1e-6) return i;
    return 0;
  }

  /* chrome + illustration of one beat at local time lt (lt may run past the end of the beat: used to hold the previous
   * beat's last frame while it dissolves into the next one). ex = exit weight 0..1, fast = quick entrance (panel to panel) */
  function drawBeat(o, b, lt, t, ex, fast, lastBeat) {
    const full = b.mode === 'full';
    const dur = Math.max(0.05, b.end - b.start);
    const inst = !!b.instant;                              // S04: first beat is graphic-first, fully drawn from frame 0 (no entrance)
    const ein = inst ? 1 : L.eOut3(L.seg(lt, 0, fast ? 0.28 : 0.42)), eina = inst ? 1 : L.eOut3(L.seg(lt, 0, fast ? 0.09 : 0.24));
    const slide = fast ? 30 : 70;
    const xo = (full ? 0 : (1 - ein) * slide) - (lastBeat && full ? 0 : ex * 46);
    const cop = (full ? (inst ? 1 : L.eOut3(L.seg(lt, 0.1, 0.3))) : eina) * (lastBeat && full ? 1 : 1 - L.eIn2(ex));
    L.op(o.chrome, cop);
    L.op(o.pillWrap, cop);
    L.tf(o.stageOuter, xo, 0);
    L.op(o.stageOuter, cop);
    if (o.pill) o.pill.set(lt, fast);
    if (o.label) o.label.update(lt, fast ? 0.02 : 0.18, fast ? 0.045 : 0.07, 22, fast ? 0.24 : 0.38);
    if (o.lower) { const a = L.eOut3(L.seg(lt, fast ? 0.02 : 0.2, fast ? 0.25 : 0.45)); L.op(o.lower, a); L.tf(o.lower, (1 - a) * -40, 0); }
    // scene
    const k = L.clamp((dur - 0.3) / o.env.ref, 0.55, 1);
    o.env.lt = lt; o.env.dur = dur; o.env.k = k; o.env.at = lt / k; o.env.t = t;
    // optional per-beat time warp: b.warp = [[authoredTime, beatLocalTime], ...] (increasing). Piecewise linear from (0,0); slope 1 after the last anchor.
    if (b.warp && b.warp.length) {
      let pa = 0, pl = 0, at2 = null;
      for (const [aa, ll] of b.warp) {
        if (lt <= ll) { at2 = pa + (aa - pa) * (ll > pl ? (lt - pl) / (ll - pl) : 1); break; }
        pa = aa; pl = ll;
      }
      o.env.at = at2 === null ? pa + (lt - pl) : at2;
    } o.env.enter = b.instant ? 1 : L.seg(lt, 0, ENTER); o.env.exit = ex;
    if (o.band) o.band.update(o.env);
    o.scene.update(o.env);
  }

  window.seek = (t) => {
    if (!TL) return;
    const fps = TL.fps || 30;
    t = Math.max(0, t);
    const i = beatIndexAt(t);
    const b = beats[i], o = built[i];
    const dur = Math.max(0.05, b.end - b.start);
    const lt = Math.min(Math.max(0, t - b.start), dur + 0.001);
    const full = b.mode === 'full';
    const prev = beats[i - 1], next = beats[i + 1];
    const prevPanel = !!prev && prev.mode === 'panel' && !full && Math.abs(prev.end - b.start) < 0.01;
    const nextPanel = !!next && next.mode === 'panel' && !full && Math.abs(next.start - b.end) < 0.01;
    const lastBeat = i === beats.length - 1;
    const enter = b.instant ? 1 : L.seg(lt, 0, ENTER), exit = nextPanel ? 0 : L.seg(lt, dur - EXIT, EXIT);
    // cross-dissolve weight of the previous panel beat (it is held on its last frame and fades out in XF seconds)
    const xf = prevPanel ? 1 - L.eOut2(L.seg(lt, 0, XF)) : 0;
    // visibility of beats
    if (curBeat !== i) {
      built.forEach((bo, k) => { if (bo.bg && k !== i) bo.bg.set(0, 0, 0); });
      curBeat = i;
    }
    built.forEach((bo, k) => {
      L.attr(bo.root, 'display', (k === i || (k === i - 1 && xf > 0.003)) ? 'inline' : 'none');
      L.attr(bo.root, 'opacity', k === i ? 1 : L.r2(xf));
    });
    // shell
    let shP = 0;                                         // card shell visibility 0..1 (0 in every full-mode beat); the project footer cross-fades with it
    if (!full) {
      const shin = prevPanel ? 1 : L.eOut3(enter);
      const shout = nextPanel ? 0 : L.eIn2(exit);
      const p = shin * (1 - shout);
      const sheen = (b.step || b.scene === 'hook') ? L.seg(lt, 0.25, 0.9) : undefined;
      shP = Math.max(0, p);
      shell.set(shP, sheen);
    } else shell.set(0);
    // full backdrop + full-mode progress bar
    let vTop = 0;
    if (full && o.bg) {
      const reveal = L.eOut3(enter);
      const fade = lastBeat ? 1 : 1 - L.eIn2(exit);
      o.bg.set(t, reveal, fade);
      vTop = reveal * fade;
    }
    // previous beat first (underneath), then the current one
    if (xf > 0.003) {
      const po = built[i - 1], pdur = Math.max(0.05, prev.end - prev.start);
      drawBeat(po, prev, pdur + lt, t, 0, false, false);
    }
    drawBeat(o, b, lt, t, exit, prevPanel, lastBeat);
    // HUD
    const stepIdx = b.scene === PCFG.endScene ? PCFG.segments + 1 : (b.step || 0);
    hud.set(stepIdx, lt, t, vTop);
    hud.tag(t, vTop, shP);
    window.__state = { t, beat: b.id, scene: b.scene, mode: b.mode, step: b.step || null, lt: L.r2(lt), index: i, xf: L.r2(xf) };
  };

  window.debugState = () => window.__state;

  /* default timeline = same planning rules as plan_timeline.py (keep in sync); the defaults are the real trimmed clip durations */
  window.planDefault = (durs, gap, tail) => {
    gap = gap || 0; tail = tail || 0;
    durs = durs || [3.6667, 4.2667, 3.3333, 4.4333, 4.3333, 3.1667, 2.1333];
    const clips = []; let t = 0;
    durs.forEach((d, n) => { clips.push({ n: n + 1, start: +t.toFixed(3), end: +(t + d).toFixed(3) }); t += d + gap; });
    const tt = clips[6].end + tail;
    const c = clips, c5 = c[4], d5 = c5.end - c5.start;
    const r3 = (x) => +x.toFixed(3);
    const cuts = [c5.start, r3(c5.start + d5 * 0.38), r3(c5.start + d5 * 0.72), c5.end];
    const mk = (id, scene, mode, s, e, step, label, clip) => ({ id, scene, mode, start: s, end: e, clip, step, of: 7, label });
    const bs = [
      mk('hook', 'hook', 'panel', c[0].start, c[1].start, null, 'BP WRONG? 7 STEPS', 1),
      mk('step1', 'step1', 'panel', c[1].start, c[2].start, 1, '30 min before: no coffee, smoking, exercise', 2),
      mk('step2', 'step2', 'panel', c[2].start, c[3].start, 2, 'Back supported, feet flat on the floor', 3),
      mk('step3', 'step3', 'full', c[3].start, c[4].start, 3, 'Bare arm, supported. Cuff at heart level.', 4),
      mk('step4', 'step4', 'panel', cuts[0], cuts[1], 4, 'Use the right cuff size', 5),
      mk('step5', 'step5', 'panel', cuts[1], cuts[2], 5, 'Rest 5 min', 5),
      mk('step6', 'step6', 'panel', cuts[2], cuts[3], 6, "Don't talk", 5),
      mk('step7', 'step7', 'panel', c[5].start, c[6].start, 7, '2 readings, 1 min apart. Write them down.', 6),
      mk('end', 'end', 'full', c[6].start, tt, null, 'Save this for next time', 7)
    ];
    return { fps: 30, width: 1080, height: 1920, duration: tt, tail, clips, beats: bs };
  };

  window.ready = (async () => {
    const fam = ['500', '600', '700', '800', '900'];
    await Promise.all(fam.map((w) => document.fonts.load(w + ' 40px Inter', 'Aa0123456789:/-')));
    await Promise.all([document.fonts.load('400 30px "Noto Sans Arabic"', 'ا'), document.fonts.load('400 30px Amiri', 'ا'),
      document.fonts.load('700 40px "Noto Kufi Arabic"', 'ا'), document.fonts.load('400 40px "Noto Kufi Arabic"', 'ا'),
      document.fonts.load('700 40px "Noto Naskh Arabic"', 'ا'), document.fonts.load('400 40px "Noto Naskh Arabic"', 'ا')]).catch(() => {});
    await document.fonts.ready;
    window.setTimeline(window.planDefault());
    window.seek(0);
    return true;
  })();
})();
