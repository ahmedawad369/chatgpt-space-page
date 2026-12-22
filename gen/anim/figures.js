/* figures.js - reusable vector illustrations (person, chair, arm + cuff, icons).
 * Every builder creates its DOM once and returns handles; animation is done by calling the returned setters with time.
 * Medical content is limited to what SPEC.md allows (seated, back supported, feet flat, bare supported upper arm,
 * cuff middle at heart level). Figures are faceless and neutral. */
'use strict';
(function () {
  const C = L.C;
  const F = (window.F = {});
  const el = L.el, g = L.g;

  /* ---------------------------------------------------------------------------------------------------------
   * Seated person, side view facing right. Figure-local units: origin on the floor under the hip, y up is negative.
   * ~4.2 px per cm: seat top y=-192, hip y~-219, shoulder y~-420, head centre y~-508, head top y~-552.
   * ------------------------------------------------------------------------------------------------------- */
  F.person = (parent, id, pal) => {
    const root = g(parent);
    const grad = (n, a, b, dir) => L.grad(id + n, [[0, a], [1, b]], dir === 'v' ? { x1: 0, y1: 0, x2: 0, y2: 1 } : { x1: 0, y1: 0, x2: 1, y2: 0 });
    const gWood = grad('wood', C.woodL, C.wood), gWoodD = grad('woodd', C.wood, C.woodD);
    const gShirt = L.grad(id + 'shirt', [[0, pal.shirtD], [0.55, pal.shirt], [1, pal.shirtL]], { x1: 0, y1: 0, x2: 1, y2: 0 });
    const gPants = grad('pants', pal.pantsL, pal.pants, 'v');
    const gSkin = L.grad(id + 'skin', [[0, C.skinL], [1, C.skin]], { x1: 0.2, y1: 0, x2: 0.8, y2: 1 });
    const gPantsFar = grad('pantsf', pal.pants, pal.pantsD, 'v');

    /* chair back parts (behind the person) */
    const chairBack = g(root);
    el('rect', { x: -64, y: -172, width: 16, height: 172, rx: 6, fill: gWoodD }, chairBack);               // rear leg
    el('rect', { x: -66, y: -86, width: 218, height: 9, rx: 4, fill: C.woodD, opacity: 0.55 }, chairBack);    // stretcher
    const backrest = g(chairBack, { transform: 'translate(-80 -300) rotate(-4)' });
    el('rect', { x: -13, y: -126, width: 26, height: 256, rx: 13, fill: gWood }, backrest);
    el('rect', { x: -13, y: -126, width: 9, height: 256, rx: 4.5, fill: '#fff', opacity: 0.16 }, backrest);
    el('rect', { x: -13, y: -126, width: 26, height: 30, rx: 13, fill: C.goldL, opacity: 0.25 }, backrest);
    el('ellipse', { cx: 0, cy: 0, rx: 70, ry: 10, fill: '#000', opacity: 0, }, backrest);

    /* far leg (darker, offset forward so both feet are visible and clearly NOT crossed) */
    const farLeg = g(root, { opacity: 1 });
    el('rect', { x: -40, y: -246, width: 252, height: 54, rx: 26, fill: gPantsFar }, farLeg);
    const farShin = g(farLeg);
    el('rect', { x: 186, y: -232, width: 44, height: 214, rx: 21, fill: gPantsFar }, farShin);
    const farShoe = g(farLeg);
    F._shoe(farShoe, 30, pal, true);

    /* seat + front chair leg */
    const seat = g(root);
    el('rect', { x: 112, y: -170, width: 16, height: 170, rx: 6, fill: gWood }, seat);
    el('rect', { x: -86, y: -196, width: 246, height: 30, rx: 15, fill: gWood }, seat);
    el('rect', { x: -78, y: -194, width: 230, height: 7, rx: 3.5, fill: '#fff', opacity: 0.22 }, seat);
    el('rect', { x: -86, y: -176, width: 246, height: 10, rx: 5, fill: C.woodD, opacity: 0.35 }, seat);

    /* near leg */
    const nearLeg = g(root);
    el('rect', { x: -56, y: -246, width: 252, height: 54, rx: 26, fill: gPants }, nearLeg);
    el('rect', { x: -40, y: -243, width: 200, height: 8, rx: 4, fill: '#fff', opacity: 0.14 }, nearLeg);
    const nearShin = g(nearLeg);
    el('rect', { x: 160, y: -232, width: 46, height: 214, rx: 22, fill: gPants }, nearShin);
    el('rect', { x: 166, y: -214, width: 10, height: 170, rx: 5, fill: '#fff', opacity: 0.13 }, nearShin);
    const nearShoe = g(nearLeg);
    F._shoe(nearShoe, 0, pal, false);

    const upper = g(root);
    /* torso */
    const torso = g(upper);
    const torsoPath = 'M -58 -196 C -52 -240 -53 -300 -58 -350 C -62 -386 -58 -418 -44 -430 C -20 -441 12 -441 32 -430 C 46 -420 52 -392 48 -366 C 45 -330 46 -300 42 -280 C 40 -250 42 -222 38 -196 Z';
    el('path', { d: torsoPath, fill: gShirt }, torso);
    el('path', { d: 'M -58 -196 C -52 -240 -53 -300 -58 -350 C -62 -386 -58 -418 -44 -430 L -44 -430 C -50 -380 -44 -330 -46 -290 C -48 -250 -46 -224 -48 -196 Z', fill: pal.shirtD, opacity: 0.45 }, torso);
    el('path', { d: 'M 38 -196 C 42 -222 40 -250 42 -280 C 46 -300 45 -330 48 -366', fill: 'none', stroke: '#fff', 'stroke-opacity': 0.2, 'stroke-width': 5, 'stroke-linecap': 'round' }, torso);
    // hem / belt shadow
    el('path', { d: 'M -56 -204 C -20 -198 10 -198 38 -204 L 38 -196 L -58 -196 Z', fill: pal.shirtD, opacity: 0.5 }, torso);

    /* neck + head (faceless profile) */
    const head = g(upper);
    el('path', { d: 'M -10 -424 L 24 -424 C 24 -446 22 -460 20 -472 L -4 -472 C -8 -458 -10 -442 -10 -424 Z', fill: C.skinD }, head);
    const skull = g(head);
    el('ellipse', { cx: 14, cy: -508, rx: 45, ry: 47, fill: gSkin }, skull);
    el('path', { d: 'M 52 -514 C 66 -508 70 -500 62 -494 C 58 -492 54 -492 52 -494 Z', fill: C.skin }, skull);             // nose hint
    el('path', { d: 'M 40 -472 C 50 -474 58 -480 56 -486 C 50 -466 28 -462 14 -462 Z', fill: C.skinD, opacity: 0.35 }, skull);  // jaw shade
    el('ellipse', { cx: 2, cy: -504, rx: 8, ry: 12, fill: C.skinD }, skull);                                              // ear
    el('path', { d: 'M -32 -498 C -40 -546 -2 -568 36 -556 C 54 -550 58 -534 56 -520 C 44 -534 28 -532 18 -522 C 12 -512 10 -500 4 -490 C -12 -484 -28 -486 -32 -498 Z', fill: C.hair }, skull);
    el('path', { d: 'M -20 -534 C -6 -552 18 -558 38 -552', fill: 'none', stroke: C.hairL, 'stroke-width': 5, 'stroke-linecap': 'round', opacity: 0.8 }, skull);

    /* arm slot sits above the lap + torso, below nothing (arm is the nearest limb) */
    const armSlot = g(upper);

    /* soft floor shadow, drawn first by caller if wanted */
    return { root, chairBack, backrest, farLeg, farShoe, farShin, seat, torso, nearLeg, nearShoe, nearShin, head, skull, armSlot, upper };
  };

  F._shoe = (parent, dx, pal, far) => {
    const gg = g(parent, { transform: 'translate(' + dx + ' 0)' });
    const fill = far ? pal.shoeD : pal.shoe;
    el('path', { d: 'M 152 -38 C 152 -48 160 -52 172 -52 L 202 -52 C 216 -50 228 -42 242 -38 C 260 -34 272 -28 274 -16 C 275 -6 272 0 264 0 L 156 0 C 150 0 148 -4 149 -10 Z', fill }, gg);
    el('path', { d: 'M 172 -52 L 202 -52 L 204 -34 L 170 -34 Z', fill: '#000', opacity: far ? 0.1 : 0.12 }, gg);
    el('path', { d: 'M 198 -38 L 236 -30', stroke: far ? pal.soleD : pal.sole, 'stroke-width': 3, 'stroke-linecap': 'round', opacity: 0.9 }, gg);
    el('path', { d: 'M 204 -30 L 244 -22', stroke: far ? pal.soleD : pal.sole, 'stroke-width': 3, 'stroke-linecap': 'round', opacity: 0.9 }, gg);
    el('rect', { x: 147, y: -9, width: 130, height: 9, rx: 4.5, fill: far ? pal.soleD : pal.sole }, gg);
    return gg;
  };

  /* ---------------------------------------------------------------------------------------------------------
   * Arm with optional upper-arm cuff. Shoulder joint S fixed, upper arm length LEN at angle theta (deg below horizontal),
   * forearm horizontal to the right. cuff sits at 55% of the upper arm (centre = "middle of the cuff").
   * ------------------------------------------------------------------------------------------------------- */
  F.arm = (parent, id, o) => {
    const S = o.S, LEN = o.len || 150, FA = o.fore || 128;
    const TU = o.tu || 46, TFo = o.tf || 40, ku = TU / 46, kf = TFo / 40;      // upper-arm / forearm thickness (px) and their shading scale
    const root = g(parent);
    const col = o.tint || { skin: C.skin, skinL: C.skinL, skinD: C.skinD };
    const upper = g(root), fore = g(root), hand = g(root);
    const hoseG = o.cuff ? g(root) : null;
    const mk = (parentG, w, c) => el('line', { 'stroke-width': w, stroke: c, 'stroke-linecap': 'round', fill: 'none' }, parentG);
    const uBase = mk(upper, TU, col.skin), uShade = mk(upper, 18 * ku, col.skinD), uHi = mk(upper, 10 * ku, col.skinL);
    uShade.setAttribute('opacity', 0.5); uHi.setAttribute('opacity', 0.55);
    const elbow = el('circle', { r: TU * 0.457, fill: col.skin }, fore);
    const fBase = mk(fore, TFo, col.skin), fShade = mk(fore, 16 * kf, col.skinD), fHi = mk(fore, 9 * kf, col.skinL);
    fShade.setAttribute('opacity', 0.5); fHi.setAttribute('opacity', 0.55);
    // hand (palm down, resting)
    const handG = g(hand);
    el('path', { d: 'M -6 -17 C 12 -20 28 -22 42 -20 C 56 -18 62 -10 62 -3 C 62 6 56 14 46 17 C 32 21 14 20 -6 17 Z', fill: col.skin }, handG);
    for (let k = 0; k < 3; k++) el('path', { d: 'M ' + (44 + k * 1.5) + ' ' + (-12 + k * 8) + ' L ' + (60 - k * 1.5) + ' ' + (-9 + k * 8), fill: 'none', stroke: col.skinD, 'stroke-width': 2.2, 'stroke-linecap': 'round', opacity: 0.55 }, handG);
    el('path', { d: 'M 16 14 C 30 16 44 14 52 8', fill: 'none', stroke: col.skinD, 'stroke-width': 3, 'stroke-linecap': 'round', opacity: 0.55 }, handG);
    el('path', { d: 'M 22 -14 C 34 -16 46 -13 54 -6', fill: 'none', stroke: col.skinL, 'stroke-width': 3, 'stroke-linecap': 'round', opacity: 0.7 }, handG);
    let cuffG = null, cuffRect = null, hose = null, hoseHi = null;
    if (o.cuff) {
      cuffG = g(root);
      const cs = o.cuffStops || [[0, '#3C6168'], [0.5, '#2D4D55'], [1, '#203A41']];
      const cg = L.grad(id + 'cuff', cs, { x1: 0, y1: 0, x2: 0, y2: 1 });
      // axis along the arm = local x; across = local y
      cuffRect = el('rect', { x: -35, y: -31, width: 70, height: 62, rx: 10, fill: cg }, cuffG);
      el('rect', { x: -35, y: -31, width: 70, height: 13, rx: 8, fill: '#fff', opacity: 0.14 }, cuffG);
      el('rect', { x: -35, y: 20, width: 70, height: 11, rx: 6, fill: '#000', opacity: 0.22 }, cuffG);
      el('rect', { x: -27, y: -11, width: 40, height: 22, rx: 5, fill: '#6F8F93', opacity: 0.9 }, cuffG);      // velcro pad
      for (let k = 0; k < 4; k++) el('line', { x1: -22 + k * 9, y1: -9, x2: -22 + k * 9, y2: 9, stroke: '#4F6E73', 'stroke-width': 2, 'stroke-linecap': 'round' }, cuffG);
      el('line', { x1: 0, y1: -31, x2: 0, y2: 31, stroke: C.goldL, 'stroke-width': 3, 'stroke-dasharray': '7 5', 'stroke-linecap': 'round' }, cuffG);  // middle of the cuff
      el('circle', { cx: 0, cy: 0, r: 7, fill: C.gold, stroke: C.goldLL, 'stroke-width': 2 }, cuffG);
      hose = el('path', { fill: 'none', stroke: C.ink2, 'stroke-width': 8, 'stroke-linecap': 'round' }, hoseG);
      hoseHi = el('path', { fill: 'none', stroke: '#7FA5A5', 'stroke-width': 2.5, 'stroke-linecap': 'round', opacity: 0.7 }, hoseG);
    }
    const sleeve = o.sleeve ? g(root) : null;
    if (sleeve) {
      sleeve.__dome = el('circle', { r: 28 * ku, fill: o.sleeve }, sleeve);
      sleeve.__sl = el('line', { 'stroke-width': 56 * ku, stroke: o.sleeve, 'stroke-linecap': 'butt' }, sleeve);
      sleeve.__sl2 = el('line', { 'stroke-width': 56 * ku, stroke: o.sleeveShade || '#000', 'stroke-linecap': 'butt', opacity: 0.18 }, sleeve);
    }
    const api = { root, S, LEN, FA };
    api.set = (theta, extra) => {
      extra = extra || {};
      const th = theta * Math.PI / 180, c = Math.cos(th), s = Math.sin(th);
      const E = { x: S.x + LEN * c, y: S.y + LEN * s };
      const Hd = { x: E.x + FA, y: E.y };
      const M = { x: S.x + LEN * 0.55 * c, y: S.y + LEN * 0.55 * s };
      const nx = -s, ny = c;   // perpendicular (points down/back of the arm)
      const setL = (e, x1, y1, x2, y2) => { L.attr(e, 'x1', L.r2(x1)); L.attr(e, 'y1', L.r2(y1)); L.attr(e, 'x2', L.r2(x2)); L.attr(e, 'y2', L.r2(y2)); };
      setL(uBase, S.x, S.y, E.x, E.y);
      setL(uShade, S.x + nx * 13 * ku, S.y + ny * 13 * ku, E.x + nx * 13 * ku, E.y + ny * 13 * ku);
      setL(uHi, S.x - nx * 12 * ku, S.y - ny * 12 * ku, E.x - nx * 12 * ku, E.y - ny * 12 * ku);
      L.attr(elbow, 'cx', L.r2(E.x)); L.attr(elbow, 'cy', L.r2(E.y));
      setL(fBase, E.x, E.y, Hd.x, Hd.y);
      setL(fShade, E.x, E.y + 11 * kf, Hd.x, Hd.y + 11 * kf);
      setL(fHi, E.x + 4, E.y - 11 * kf, Hd.x, Hd.y - 11 * kf);
      L.tf(handG, Hd.x - 6, Hd.y, kf, kf, 0);
      if (sleeve) {
        const fr = o.sleeveFrac || 0.24;
        L.attr(sleeve.__dome, 'cx', L.r2(S.x - 2)); L.attr(sleeve.__dome, 'cy', L.r2(S.y - 2));
        setL(sleeve.__sl, S.x - 2, S.y - 2, S.x + (E.x - S.x) * fr, S.y + (E.y - S.y) * fr);
        setL(sleeve.__sl2, S.x + (E.x - S.x) * (fr - 0.03), S.y + (E.y - S.y) * (fr - 0.03), S.x + (E.x - S.x) * fr, S.y + (E.y - S.y) * fr);
      }
      if (cuffG) {
        L.tf(cuffG, M.x, M.y, 1, 1, theta);
        if (o.device) {
          // hose from the lower edge of the cuff curving to the device
          const sx = M.x - nx * 30 + c * 8, sy = M.y - ny * 30 + s * 8, d = o.device;
          const dd = 'M ' + L.r2(sx) + ' ' + L.r2(sy) + ' C ' + L.r2(sx + 50) + ' ' + L.r2(sy - 70) + ' ' + L.r2(d.x - 110) + ' ' + L.r2(Math.min(sy, d.y) - 90) + ' ' + L.r2(d.x) + ' ' + L.r2(d.y);
          L.attr(hose, 'd', dd); L.attr(hoseHi, 'd', dd);
        }
      }
      api.E = E; api.M = M; api.H = Hd;
      return api;
    };
    return api;
  };

  /* simple heart glyph centred at 0,0 (~56 px wide) */
  F.heart = (parent, id, size) => {
    const gg = g(parent);
    const gr = L.grad(id + 'h', [[0, '#F27B77'], [1, '#C93F3E']], { x1: 0.2, y1: 0, x2: 0.8, y2: 1 });
    const inner = g(gg);
    el('path', { d: 'M 0 -9 C -3 -28 -31 -27 -31 -6 C -31 14 -9 25 0 35 C 9 25 31 14 31 -6 C 31 -27 3 -28 0 -9 Z', fill: gr }, inner);
    el('path', { d: 'M -22 -10 C -22 -19 -14 -22 -8 -19', fill: 'none', stroke: '#fff', 'stroke-width': 4, 'stroke-linecap': 'round', opacity: 0.55 }, inner);
    gg.__inner = inner;
    L.tf(gg, 0, 0, size / 62, size / 62);
    return { g: gg, inner, size };
  };

  /* ---- prohibition sign: ring + slash that draw themselves in (p: 0..1) ---- */
  F.noSign = (parent, r, sw, col) => {
    col = col || C.red;
    const gg = g(parent);
    const disc = el('circle', { r, fill: col, 'fill-opacity': 0.1 }, gg);
    const glow = el('circle', { r, fill: 'none', stroke: col, 'stroke-width': sw + 10, 'stroke-opacity': 0.16 }, gg);
    const ring = el('circle', { r, fill: 'none', stroke: col, 'stroke-width': sw, 'stroke-linecap': 'round', transform: 'rotate(-90)' }, gg);
    const k = r * 0.7071;
    const bar = el('line', { x1: -k, y1: -k, x2: k, y2: k, stroke: col, 'stroke-width': sw, 'stroke-linecap': 'round' }, gg);
    const lr = 2 * Math.PI * r, lb = 2 * k * 1.4142;
    return {
      g: gg,
      set(p) {
        L.show(gg, p > 0.001);
        L.draw(ring, L.eOut3(L.seg(p, 0, 0.6)), lr);
        L.draw(bar, L.eOut3(L.seg(p, 0.5, 0.5)), lb);
        L.op(disc, L.seg(p, 0.45, 0.5));
        L.op(glow, L.seg(p, 0.2, 0.6));
      }
    };
  };

  /* green check badge (disc + tick drawing itself) */
  F.checkBadge = (parent, r, col) => {
    col = col || C.green;
    const gg = g(parent);
    const ring = el('circle', { r: r + 10, fill: 'none', stroke: col, 'stroke-width': 4, opacity: 0 }, gg);
    const disc = el('circle', { r, fill: col }, gg);
    el('circle', { r: r - 4, fill: 'none', stroke: '#fff', 'stroke-opacity': 0.35, 'stroke-width': 2 }, gg);
    const tick = el('path', { d: 'M ' + (-r * 0.42) + ' ' + (r * 0.02) + ' L ' + (-r * 0.1) + ' ' + (r * 0.34) + ' L ' + (r * 0.48) + ' ' + (-r * 0.32), fill: 'none', stroke: '#fff', 'stroke-width': r * 0.2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, gg);
    const len = r * 1.25;
    return {
      g: gg,
      set(p, t) {          // p: 0..1 entrance, t: seconds since entrance (for ring ping)
        L.show(gg, p > 0.001);
        const sc = L.spring(L.seg(p, 0, 0.7));
        L.tf(gg, 0, 0, sc, sc);
        L.draw(tick, L.eOut3(L.seg(p, 0.35, 0.65)), len * 1.15);
        const ping = L.seg(t || 0, 0, 0.7);
        L.op(ring, (1 - ping) * (p > 0.2 ? 0.8 : 0));
        L.attr(ring, 'r', L.r2(r + 4 + ping * 26));
      }
    };
  };

  /* ---- wavy rising wisp (steam / smoke), pure function of t ---- */
  F.wisp = (parent, col, w) => {
    const p = el('path', { fill: 'none', stroke: col, 'stroke-width': w, 'stroke-linecap': 'round', opacity: 0.8 }, parent);
    return {
      el: p,
      set(t, x0, y0, h, amp, phase, op) {
        let d = '';
        const n = 12;
        for (let i = 0; i <= n; i++) {
          const f = i / n;
          const y = y0 - f * h;
          const x = x0 + Math.sin(f * 5.2 + t * 2.6 + phase) * amp * (0.35 + f);
          d += (i ? ' L ' : 'M ') + L.r2(x) + ' ' + L.r2(y);
        }
        L.attr(p, 'd', d);
        L.op(p, op);
      }
    };
  };

  /* ---- icons ---- */
  F.coffee = (parent) => {
    const gg = g(parent);
    const cupG = L.grad('cupG', [[0, '#FFFFFF'], [0.6, '#F2ECDA'], [1, '#D8CFB4']], { x1: 0, y1: 0, x2: 1, y2: 0.3 });
    el('ellipse', { cx: 0, cy: 66, rx: 82, ry: 15, fill: '#000', opacity: 0.12 }, gg);
    el('ellipse', { cx: 0, cy: 60, rx: 80, ry: 15, fill: '#E3D9BC' }, gg);
    el('ellipse', { cx: 0, cy: 56, rx: 74, ry: 12, fill: '#F6EFD9' }, gg);
    // handle
    el('path', { d: 'M 50 -14 C 96 -20 96 38 44 34', fill: 'none', stroke: '#F2ECDA', 'stroke-width': 13, 'stroke-linecap': 'round' }, gg);
    el('path', { d: 'M 50 -14 C 96 -20 96 38 44 34', fill: 'none', stroke: '#CFC5A6', 'stroke-width': 3, 'stroke-linecap': 'round', opacity: 0.8, transform: 'translate(2 4)' }, gg);
    // body
    el('path', { d: 'M -56 -34 L 56 -34 C 57 22 40 60 0 60 C -40 60 -57 22 -56 -34 Z', fill: cupG }, gg);
    el('path', { d: 'M -44 -22 C -44 14 -34 44 -12 52', fill: 'none', stroke: '#fff', 'stroke-width': 6, 'stroke-linecap': 'round', opacity: 0.8 }, gg);
    el('path', { d: 'M -56 -6 L 56 -6', stroke: C.gold, 'stroke-width': 7, opacity: 0.9, 'stroke-linecap': 'round', 'clip-path': '' }, gg);
    // coffee surface
    el('ellipse', { cx: 0, cy: -34, rx: 56, ry: 14, fill: '#EDE5CE' }, gg);
    el('ellipse', { cx: 0, cy: -32, rx: 47, ry: 10.5, fill: '#4B2D18' }, gg);
    el('ellipse', { cx: -10, cy: -34, rx: 22, ry: 4.5, fill: '#7A4B2A', opacity: 0.8 }, gg);
    const wisps = [F.wisp(gg, '#9DB1AA', 7), F.wisp(gg, '#9DB1AA', 7), F.wisp(gg, '#9DB1AA', 6)];
    return {
      g: gg,
      idle(t) {
        wisps[0].set(t, -22, -52, 62, 7, 0.0, 0.75 * (0.6 + 0.4 * Math.sin(t * 2.1)));
        wisps[1].set(t, 2, -52, 74, 8, 1.9, 0.85);
        wisps[2].set(t, 26, -52, 58, 6, 3.7, 0.7 * (0.6 + 0.4 * Math.sin(t * 2.4 + 1)));
      }
    };
  };

  F.cigarette = (parent) => {
    // a lit cigarette resting on an ashtray: white paper, tan filter, grey ash, glowing ember and rising smoke (reads as a cigarette, not a match)
    const gg = g(parent);
    const trayG = L.grad('trayG', [[0, '#DCE5E1'], [1, '#93A59F']], { x1: 0, y1: 0, x2: 0, y2: 1 });
    const paper = L.grad('cigG', [[0, '#FFFFFF'], [0.55, '#F6F1E3'], [1, '#CFC6A9']], { x1: 0, y1: 0, x2: 0, y2: 1 });
    const filt = L.grad('cigF', [[0, '#EDB765'], [1, '#C4812F']], { x1: 0, y1: 0, x2: 0, y2: 1 });
    const emb = L.grad('cigE', [[0, '#FFD08A'], [0.5, '#FF7A3C'], [1, '#D53E1E']], { type: 'radial', cx: 0.5, cy: 0.5, r: 0.5 });
    el('ellipse', { cx: 0, cy: 70, rx: 96, ry: 15, fill: '#000', opacity: 0.12 }, gg);
    el('path', { d: 'M -90 44 C -90 68 -50 78 0 78 C 50 78 90 68 90 44 Z', fill: trayG }, gg);
    el('ellipse', { cx: 0, cy: 44, rx: 90, ry: 21, fill: '#EAF0ED' }, gg);
    el('ellipse', { cx: 0, cy: 46, rx: 72, ry: 14, fill: '#7F918B' }, gg);
    el('ellipse', { cx: 0, cy: 48, rx: 56, ry: 8, fill: '#5E706B', opacity: 0.7 }, gg);
    const rot = g(gg, { transform: 'translate(-2 15) rotate(-16)' });
    el('rect', { x: -86, y: 11, width: 176, height: 7, rx: 3.5, fill: '#000', opacity: 0.14 }, rot);
    el('rect', { x: -38, y: -13, width: 112, height: 26, rx: 5, fill: paper }, rot);                         // paper
    el('rect', { x: -38, y: -13, width: 112, height: 8, rx: 4, fill: '#fff', opacity: 0.55 }, rot);
    el('rect', { x: -86, y: -13, width: 50, height: 26, rx: 9, fill: filt }, rot);                           // filter
    el('rect', { x: -86, y: -13, width: 50, height: 8, rx: 4, fill: '#fff', opacity: 0.28 }, rot);
    for (let i = 0; i < 9; i++) el('circle', { cx: -78 + (i % 5) * 9 + (i > 4 ? 4 : 0), cy: i > 4 ? 6 : -4, r: 1.7, fill: '#9A5F1D', opacity: 0.55 }, rot);
    el('rect', { x: -38, y: -13, width: 5, height: 26, fill: C.gold, opacity: 0.9 }, rot);                    // tipping band
    el('path', { d: 'M 74 -13 L 86 -10 L 90 -4 L 86 2 L 91 8 L 85 13 L 74 13 Z', fill: '#8E9893' }, rot);      // ash
    el('path', { d: 'M 76 -9 L 84 -7 L 86 -2 L 80 2 L 84 9 L 76 10 Z', fill: '#B7C0BC', opacity: 0.8 }, rot);
    const emberG = el('circle', { cx: 92, cy: 0, r: 17, fill: '#FF8A4C', opacity: 0.35 }, rot);
    const ember = el('circle', { cx: 92, cy: 0, r: 8, fill: emb }, rot);
    const wisps = [F.wisp(gg, '#B8C6C1', 8), F.wisp(gg, '#B8C6C1', 7)];
    return {
      g: gg,
      idle(t) {
        const k = 0.7 + 0.3 * Math.sin(t * 5.3);
        L.attr(ember, 'r', L.r2(7 + k * 2.4)); L.op(emberG, 0.25 + 0.2 * k);
        const ex = 88, ey = -14;
        wisps[0].set(t, ex, ey, 74, 9, 0, 0.9);
        wisps[1].set(t, ex + 6, ey, 62, 8, 2.6, 0.75 * (0.65 + 0.35 * Math.sin(t * 2.2)));
      }
    };
  };

  F.shoeIcon = (parent) => {
    const gg = g(parent);
    const up = L.grad('shoeUp', [[0, '#1E8A66'], [1, '#0F4C3A']], { x1: 0, y1: 0, x2: 0, y2: 1 });
    const speed = [];
    for (let i = 0; i < 3; i++) speed.push(el('line', { y1: -6 + i * 18, y2: -6 + i * 18, stroke: '#9CB9AE', 'stroke-width': 5, 'stroke-linecap': 'round', opacity: 0.8 }, gg));
    const sh = g(gg, { transform: 'translate(8 -2)' });
    el('ellipse', { cx: 2, cy: 46, rx: 84, ry: 9, fill: '#000', opacity: 0.12 }, sh);
    // upper
    el('path', { d: 'M -76 26 L -80 -6 C -82 -26 -70 -40 -52 -44 L -30 -42 C -22 -38 -14 -24 0 -17 C 16 -11 38 -8 58 5 C 76 14 84 20 84 26 Z', fill: up }, sh);
    el('path', { d: 'M -50 -44 L -30 -42 C -24 -38 -18 -30 -12 -24 L -26 -14 C -36 -26 -46 -34 -50 -44 Z', fill: '#0A3B2D' }, sh);        // collar
    el('path', { d: 'M -78 6 C -60 -4 -34 -4 -10 -10 C 4 -6 14 -2 26 2 L 10 20 C -10 14 -44 14 -76 20 Z', fill: C.gold, opacity: 0.95 }, sh);       // stripe
    el('path', { d: 'M 40 -2 C 60 6 74 14 82 22 L 56 26 C 50 14 44 6 40 -2 Z', fill: '#fff', opacity: 0.13 }, sh);                                  // toe highlight
    for (let i = 0; i < 4; i++) el('line', { x1: -22 + i * 11, y1: -24 + i * 4.6, x2: -10 + i * 11, y2: -10 + i * 4.6, stroke: '#F6F1E3', 'stroke-width': 4.5, 'stroke-linecap': 'round' }, sh);
    // sole
    el('path', { d: 'M -84 24 L 86 24 C 92 24 94 32 92 38 C 90 44 84 46 78 46 L -72 46 C -84 46 -90 36 -84 24 Z', fill: '#FBF7EA' }, sh);
    el('path', { d: 'M -84 24 L 86 24 L 88 31 L -86 31 Z', fill: C.goldL }, sh);
    el('path', { d: 'M -76 40 L 74 40', stroke: '#CFC6A9', 'stroke-width': 3, 'stroke-linecap': 'round' }, sh);
    return {
      g: gg,
      idle(t) {
        speed.forEach((l, i) => {
          const f = ((t * 1.7 + i * 0.37) % 1);
          const x1 = -96 - f * 34, x2 = x1 - 28 + f * 8;
          L.attr(l, 'x1', L.r2(x1)); L.attr(l, 'x2', L.r2(x2));
          L.op(l, Math.sin(f * Math.PI) * 0.85);
        });
        L.tf(sh, 8, -2 - Math.abs(Math.sin(t * 5)) * 3, 1, 1, Math.sin(t * 5) * 1.2);
      }
    };
  };

  /* ---- clock face that sweeps 30 minutes (half a turn) ---- */
  F.clock = (parent, r) => {
    const gg = g(parent);
    el('circle', { r: r + 8, cy: 8, fill: '#000', opacity: 0.1 }, gg);
    el('circle', { r: r + 9, fill: C.goldD }, gg);
    el('circle', { r: r + 5, fill: C.gold }, gg);
    el('circle', { r: r - 2, fill: '#FFFDF6' }, gg);
    el('circle', { r: r - 2, fill: 'none', stroke: C.gold, 'stroke-width': 2, opacity: 0.4 }, gg);
    const wedge = el('path', { fill: C.goldL, opacity: 0.85 }, gg);
    const wedgeEdge = el('path', { fill: 'none', stroke: C.gold, 'stroke-width': 5, 'stroke-linecap': 'round' }, gg);
    for (let i = 0; i < 12; i++) {
      const a = i * Math.PI / 6, big = i % 3 === 0;
      el('line', { x1: Math.sin(a) * (r - 8), y1: -Math.cos(a) * (r - 8), x2: Math.sin(a) * (r - (big ? 24 : 17)), y2: -Math.cos(a) * (r - (big ? 24 : 17)), stroke: C.ink, 'stroke-width': big ? 4.5 : 2.5, 'stroke-linecap': 'round', opacity: big ? 0.9 : 0.6 }, gg);
    }
    const hand = el('line', { x1: 0, y1: 12, x2: 0, y2: -(r - 24), stroke: C.ink, 'stroke-width': 6, 'stroke-linecap': 'round' }, gg);
    el('circle', { r: 9, fill: C.ink }, gg);
    el('circle', { r: 4, fill: C.goldL }, gg);
    return {
      g: gg,
      set(p) {                     // p: 0..1 of the 30-minute half turn
        const a = Math.PI * p;
        const R = r - 14;
        const x = Math.sin(a) * R, y = -Math.cos(a) * R;
        L.attr(wedge, 'd', p < 0.002 ? 'M 0 0' : 'M 0 0 L 0 ' + (-R) + ' A ' + R + ' ' + R + ' 0 ' + (a > Math.PI ? 1 : 0) + ' 1 ' + L.r2(x) + ' ' + L.r2(y) + ' Z');
        L.attr(wedgeEdge, 'd', p < 0.002 ? 'M 0 0' : 'M 0 ' + (-R) + ' A ' + R + ' ' + R + ' 0 ' + (a > Math.PI ? 1 : 0) + ' 1 ' + L.r2(x) + ' ' + L.r2(y));
        L.tf(hand, 0, 0, 1, 1, p * 180);
      }
    };
  };

  /* stopwatch (1:00 timer): ring that fills, hand that sweeps a full turn */
  F.stopwatch = (parent, r) => {
    const gg = g(parent);
    el('circle', { r: r + 6, cy: 7, fill: '#000', opacity: 0.12 }, gg);
    el('rect', { x: -9, y: -r - 20, width: 18, height: 16, rx: 5, fill: C.goldD }, gg);
    el('rect', { x: -16, y: -r - 26, width: 32, height: 9, rx: 4.5, fill: C.gold }, gg);
    el('circle', { r: r + 6, fill: C.goldD }, gg);
    el('circle', { r: r + 3, fill: C.gold }, gg);
    el('circle', { r: r - 3, fill: '#FFFDF6' }, gg);
    const arc = el('path', { fill: 'none', stroke: C.goldL, 'stroke-width': r * 0.2, 'stroke-linecap': 'butt' }, gg);
    for (let i = 0; i < 12; i++) {
      const a = i * Math.PI / 6;
      el('line', { x1: Math.sin(a) * (r - 8), y1: -Math.cos(a) * (r - 8), x2: Math.sin(a) * (r - 14), y2: -Math.cos(a) * (r - 14), stroke: C.ink, 'stroke-width': 2.5, 'stroke-linecap': 'round', opacity: 0.7 }, gg);
    }
    const hand = el('line', { x1: 0, y1: 6, x2: 0, y2: -(r - 14), stroke: C.red, 'stroke-width': 4, 'stroke-linecap': 'round' }, gg);
    el('circle', { r: 5, fill: C.ink }, gg);
    return {
      g: gg,
      set(p) {
        const a = Math.PI * 2 * L.clamp(p), R = r - 3 - r * 0.1;
        L.attr(arc, 'd', p < 0.004 ? 'M 0 ' + (-R) : 'M 0 ' + (-R) + ' A ' + R + ' ' + R + ' 0 ' + (a > Math.PI ? 1 : 0) + ' 1 ' + L.r2(Math.sin(a) * R) + ' ' + L.r2(-Math.cos(a) * R));
        L.tf(hand, 0, 0, 1, 1, p * 360);
      }
    };
  };

  /* pencil: tip at (0,0), body goes up-right at -40 deg */
  F.pencil = (parent) => {
    const gg = g(parent);
    const rot = g(gg, { transform: 'rotate(-42)' });
    const body = L.grad('pencilG', [[0, '#F0D173'], [0.5, '#D4AF37'], [1, '#A8851F']], { x1: 0, y1: 0, x2: 0, y2: 1 });
    el('path', { d: 'M 0 0 L 40 -11 L 40 11 Z', fill: '#EBCFA0' }, rot);
    el('path', { d: 'M 0 0 L 40 -11 L 40 -2 Z', fill: '#fff', opacity: 0.25 }, rot);
    el('path', { d: 'M 0 0 L 12 -3.3 L 12 3.3 Z', fill: C.ink }, rot);
    el('rect', { x: 40, y: -11, width: 150, height: 22, fill: body }, rot);
    el('rect', { x: 40, y: -11, width: 150, height: 6, fill: '#fff', opacity: 0.28 }, rot);
    el('rect', { x: 40, y: 4, width: 150, height: 7, fill: '#000', opacity: 0.18 }, rot);
    el('rect', { x: 190, y: -11, width: 22, height: 22, fill: '#BFC9C6' }, rot);
    for (let i = 0; i < 3; i++) el('line', { x1: 195 + i * 6, y1: -11, x2: 195 + i * 6, y2: 11, stroke: '#8FA09B', 'stroke-width': 1.6 }, rot);
    el('rect', { x: 212, y: -11, width: 26, height: 22, rx: 8, fill: '#E88A86' }, rot);
    el('rect', { x: 212, y: -11, width: 26, height: 7, rx: 3.5, fill: '#fff', opacity: 0.3 }, rot);
    return { g: gg };
  };

  /* bookmark ("save") glyph centred at 0,0 */
  F.bookmark = (parent, w, h) => {
    const gg = g(parent);
    const gold = L.grad('bmG', [[0, '#F6E3A1'], [0.45, '#E8C766'], [1, '#B8941F']], { x1: 0, y1: 0, x2: 0.7, y2: 1 });
    const d = (ins) => {
      const x = w / 2 - ins, top = -h / 2 + ins, r = 26 - ins * 0.5, bot = h / 2 - ins, notch = bot - h * 0.24;
      return 'M ' + (-x) + ' ' + (top + r) + ' Q ' + (-x) + ' ' + top + ' ' + (-x + r) + ' ' + top + ' L ' + (x - r) + ' ' + top + ' Q ' + x + ' ' + top + ' ' + x + ' ' + (top + r) + ' L ' + x + ' ' + bot + ' L 0 ' + notch + ' L ' + (-x) + ' ' + bot + ' Z';
    };
    el('path', { d: d(0), fill: '#000', opacity: 0.25, transform: 'translate(0 14)' }, gg);
    const body = el('path', { d: d(0), fill: gold }, gg);
    const inset = el('path', { d: d(20), fill: 'none', stroke: '#FFF6D0', 'stroke-width': 5, 'stroke-linejoin': 'round', opacity: 0.85 }, gg);
    const shade = el('path', { d: d(0), fill: '#7C6112', opacity: 0.0 }, gg);
    // glint
    const glintClip = el('clipPath', { id: 'bmClip' }, L.defs);
    el('path', { d: d(0) }, glintClip);
    const glintG = g(gg, { 'clip-path': 'url(#bmClip)' });
    const glint = el('rect', { x: -30, y: -h, width: 46, height: h * 2, fill: '#fff', opacity: 0.55, transform: 'rotate(20)' }, glintG);
    return { g: gg, body, inset, glint, w, h };
  };

  /* soft ground shadow */
  F.groundShadow = (parent, cx, cy, rx, ry, op) => {
    const gr = L.grad('gs' + Math.round(rx) + Math.round(ry), [[0, '#000', op], [1, '#000', 0]], { type: 'radial', cx: 0.5, cy: 0.5, r: 0.5 });
    return el('ellipse', { cx, cy, rx, ry, fill: gr }, parent);
  };
})();
