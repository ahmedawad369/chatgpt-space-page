/* lib.js - tiny SVG + easing toolkit for the deterministic overlay engine.
 * Everything drawn is a pure function of time: no timers, no CSS transitions, no unseeded random. */
'use strict';
(function () {
  const NS = 'http://www.w3.org/2000/svg';
  const L = (window.L = {});

  /* ---- palette (SPEC "Visual identity") ---- */
  L.C = {
    em0: '#0B3B2E', em1: '#0F4C3A', em2: '#12634B', em3: '#1C8260', em4: '#2FA87A',
    mint: '#DCEBDD', mint2: '#C3DCCD', mint3: '#9CC3B0',
    cream: '#F6F1E3', cream2: '#EDE5CC', cream3: '#DCD0AE', cream4: '#C9BA8E',
    gold: '#D4AF37', goldL: '#E8C766', goldLL: '#F6E3A1', goldD: '#A8851F', goldDD: '#7C6112',
    ink: '#10211C', ink2: '#24403A', ink3: '#4B6A62',
    red: '#D9534F', redL: '#EE8B88', redD: '#B23B38', redBg: '#FBE4E2',
    green: '#3FB37F', greenD: '#2A8A5E', greenL: '#8FDDB9',
    skin: '#D8A27C', skinL: '#E8BE9B', skinD: '#BE8661', skinDD: '#A4704C',
    hair: '#2A1D17', hairL: '#4A372C',
    pants: '#2B4350', pantsL: '#3C5A69', pantsD: '#1E313C',
    wood: '#C99A4B', woodL: '#E2BC73', woodD: '#9C7332',
    steel: '#B7C4C0', steelD: '#8FA09B',
    white: '#FFFFFF'
  };

  /* ---- maths / easing ---- */
  L.clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
  L.lerp = (a, b, t) => a + (b - a) * t;
  L.seg = (t, a, d) => L.clamp((t - a) / d);                 // 0..1 progress of a segment starting at a, lasting d
  L.eOut3 = (x) => 1 - Math.pow(1 - x, 3);
  L.eOut2 = (x) => 1 - (1 - x) * (1 - x);
  L.eIn3 = (x) => x * x * x;
  L.eIn2 = (x) => x * x;
  L.eIO3 = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
  L.eIO2 = (x) => (x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2);
  L.eOutBack = (x, s = 1.70158) => 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2);
  // damped spring 0 -> 1 with a gentle overshoot (x in 0..1); exactly 0 at 0 and ~1 at 1
  L.spring = (x, k = 5.2, w = 9.2) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 - Math.exp(-k * x) * Math.cos(w * x) + (Math.exp(-k) * Math.cos(w)) * x);
  L.pulse = (t, period, phase = 0) => 0.5 - 0.5 * Math.cos(((t + phase) / period) * Math.PI * 2); // 0..1..0 smooth
  L.sin = (t, period, phase = 0) => Math.sin(((t + phase) / period) * Math.PI * 2);
  // tiny seeded PRNG (mulberry32) for deterministic "random" decoration
  L.rng = (seed) => () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const r2 = (n) => Math.round(n * 100) / 100;
  L.r2 = r2;

  /* ---- DOM helpers ---- */
  L.el = (tag, attrs, parent) => {
    const e = document.createElementNS(NS, tag);
    if (attrs) for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  };
  L.g = (parent, attrs) => L.el('g', attrs, parent);
  L.text = (parent, str, attrs) => {
    const e = L.el('text', attrs, parent);
    e.textContent = str;
    return e;
  };
  // transform helper: translate, rotate (deg), scale about an optional pivot
  L.tf = (e, x = 0, y = 0, sx = 1, sy = sx, rot = 0, px = 0, py = 0) => {
    let s = 'translate(' + r2(x + px) + ' ' + r2(y + py) + ')';
    if (rot) s += ' rotate(' + r2(rot) + ')';
    if (sx !== 1 || sy !== 1) s += ' scale(' + r2(sx) + ' ' + r2(sy) + ')';
    if (px || py) s += ' translate(' + r2(-px) + ' ' + r2(-py) + ')';
    const prev = e.__tf;
    if (prev !== s) { e.setAttribute('transform', s); e.__tf = s; }
  };
  L.op = (e, v) => {
    v = L.clamp(v);
    const k = v < 0.003 ? 0 : r2(v);
    if (e.__op === k) return;
    e.__op = k;
    if (k === 0) e.setAttribute('display', 'none');
    else { e.removeAttribute('display'); e.setAttribute('opacity', k); }
  };
  L.attr = (e, name, v) => {
    const key = '__a_' + name;
    if (e[key] === v) return;
    e[key] = v;
    e.setAttribute(name, v);
  };
  L.show = (e, on) => L.attr(e, 'display', on ? 'inline' : 'none');
  // progressive stroke draw: path/line/circle with known length
  L.draw = (e, p, len) => {
    len = len || e.__len || (e.__len = e.getTotalLength());
    p = L.clamp(p);
    L.attr(e, 'display', p <= 0.001 ? 'none' : 'inline');   // avoids round-cap dots at zero length
    L.attr(e, 'stroke-dasharray', r2(len) + ' ' + r2(len + 2));
    L.attr(e, 'stroke-dashoffset', r2(len * (1 - p)));
  };

  /* ---- defs: gradients and filters (global, referenced by id) ---- */
  L.defs = null;
  L.grad = (id, stops, o) => {
    o = o || {};
    const lin = o.type !== 'radial';
    const g = L.el(lin ? 'linearGradient' : 'radialGradient', Object.assign({ id }, lin ? { x1: o.x1 ?? 0, y1: o.y1 ?? 0, x2: o.x2 ?? 0, y2: o.y2 ?? 1 } : { cx: o.cx ?? 0.5, cy: o.cy ?? 0.5, r: o.r ?? 0.5, fx: o.fx ?? (o.cx ?? 0.5), fy: o.fy ?? (o.cy ?? 0.5) }), L.defs);
    stops.forEach(([off, col, a]) => L.el('stop', { offset: off, 'stop-color': col, 'stop-opacity': a ?? 1 }, g));
    return 'url(#' + id + ')';
  };
  L.shadow = (id, dy, blur, op, col) => {
    const f = L.el('filter', { id, x: '-30%', y: '-30%', width: '160%', height: '170%', 'color-interpolation-filters': 'sRGB' }, L.defs);
    L.el('feDropShadow', { dx: 0, dy, stdDeviation: blur, 'flood-color': col || '#04150F', 'flood-opacity': op }, f);
    return 'url(#' + id + ')';
  };
  L.blur = (id, blur) => {
    const f = L.el('filter', { id, x: '-50%', y: '-50%', width: '200%', height: '200%' }, L.defs);
    L.el('feGaussianBlur', { stdDeviation: blur }, f);
    return 'url(#' + id + ')';
  };

  /* ---- text measuring (canvas, after fonts are loaded) ---- */
  const mctx = document.createElement('canvas').getContext('2d');
  L.measure = (str, size, weight = 800, spacing = 0) => {
    mctx.font = weight + ' ' + size + 'px Inter, "Noto Sans Arabic", sans-serif';
    return mctx.measureText(str).width + spacing * str.length;
  };

  /* Label with per-word staggered reveal. markup: lines split by "|", *gold* spans.
   * returns {g, words:[{el,x,y,w}], update(lt, t0, stagger)} */
  L.label = (parent, markup, o) => {
    const size = o.size, weight = o.weight || 800, lh = o.lineH || size * 1.14;
    const g = L.g(parent);
    const words = [];
    const lines = markup.split('|');
    const sp = L.measure(' ', size, weight);
    lines.forEach((line, li) => {
      // runs of {text, hl}; a "word" is a space-delimited run of characters that may mix highlighted and plain parts
      const toks = [];
      let cur = null;
      line.split('*').forEach((seg, si) => {
        const hl = si % 2 === 1;
        let buf = '';
        const flush = () => { if (buf) { (cur = cur || []).push({ t: buf, hl }); buf = ''; } };
        for (const ch of seg) {
          if (ch === ' ') { flush(); if (cur) { toks.push(cur); cur = null; } } else buf += ch;
        }
        flush();
      });
      if (cur) toks.push(cur);
      let total = 0;
      toks.forEach((runs) => { runs.str = runs.map((r) => r.t).join(''); runs.mw = L.measure(runs.str, size, weight, o.spacing || 0); total += runs.mw; });
      total += sp * (toks.length - 1);
      let x = (o.align === 'start' ? o.cx : o.cx - total / 2);
      toks.forEach((runs) => {
        const y = o.y + li * lh;
        const e = L.el('text', { x: r2(x), y: r2(y), 'font-size': size, 'font-weight': weight, 'letter-spacing': o.spacing || 0 }, g);
        runs.forEach((r) => {
          const ts = L.el('tspan', { fill: r.hl ? (o.hl || L.C.goldL) : (o.fill || L.C.cream) }, e);
          ts.textContent = r.t;
        });
        if (o.stroke) { e.setAttribute('stroke', o.stroke); e.setAttribute('stroke-width', o.strokeW || 0); e.setAttribute('paint-order', 'stroke'); e.setAttribute('stroke-linejoin', 'round'); }
        words.push({ el: e, x, y, w: runs.mw, line: li });
        x += runs.mw + sp;
      });
    });
    const upd = (lt, t0, stagger, rise, dur) => {
      rise = rise === undefined ? 22 : rise;
      words.forEach((w, i) => {
        const p = L.eOut3(L.seg(lt, t0 + i * (stagger === undefined ? 0.07 : stagger), dur || 0.38));
        L.op(w.el, p);
        L.tf(w.el, 0, (1 - p) * rise);
      });
    };
    return { g, words, update: upd, lines: lines.length };
  };

  L.ready = null;
})();
