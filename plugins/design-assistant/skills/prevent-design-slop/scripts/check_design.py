#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["playwright>=1.41"]
# ///
"""Measure a page or an HTML piece: defects (reliable) and hints (counts to judge by eye).

It only warns. Exit codes: 0 it ran, 1 defects found with --strict, 2 it could not run.

  check_design.py https://example.com --shots shots
  check_design.py slide.html --viewport 1080x1350 --min-text 36
  check_design.py http://localhost:3000 --stall "**/api/**" --shots shots
"""
import argparse
import base64
import json
import os
import pathlib
import re
import sys

LIMIT_HEIGHT = 30000

# Runs before the page's own code: layout shifts and what moves.
WATCH = r"""
(() => {
  const w = window.__pds = {cls: 0, shifts: [], moves: {}, seen: new WeakSet()};
  const name = e => e && e.tagName ? e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className.trim() ? '.' + e.className.trim().split(/\s+/)[0] : '') : '?';
  try {
    new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) {
      w.cls += e.value;
      w.shifts.push([e.value, (e.sources || []).slice(0, 2).map(s => name(s.node))]);
    } }).observe({type: 'layout-shift', buffered: true});
  } catch (_) {}
  const add = (e, key, loop) => {
    if (!(e.target instanceof Element) || w.seen.has(e.target)) return;
    w.seen.add(e.target);
    const m = w.moves[key] = w.moves[key] || {n: 0, loop, who: []};
    m.n++; if (m.who.length < 3) m.who.push(name(e.target));
  };
  document.addEventListener('animationstart', e => {
    const c = getComputedStyle(e.target, e.pseudoElement || null);
    add(e, `${e.animationName}, ${c.animationDuration}, ${c.animationTimingFunction}`, c.animationIterationCount.includes('infinite'));
  }, true);
  document.addEventListener('transitionrun', e => {
    if (!['opacity', 'transform', 'translate'].includes(e.propertyName)) return;
    const c = getComputedStyle(e.target);
    add(e, `transition, ${c.transitionDuration.split(',')[0]}, ${c.transitionTimingFunction.split(/,(?![^(]*\))/)[0]}`, false);
  }, true);
})();
"""

SCAN = r"""
(opt) => {
  const out = {texts: [], hints: [], families: {}, colors: {}, images: [], placeholder: [], overflow: null, invisible: 0};
  const W = document.documentElement.clientWidth;
  const ignored = e => opt.ignore.some(s => { try { return e.closest(s); } catch (_) { return false; } });
  const sel = e => { const c = typeof e.className === 'string' ? e.className.trim().split(/\s+/).filter(Boolean).slice(0, 2) : [];
    return e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + c.map(x => '.' + x).join(''); };
  const short = (s, n = 60) => { s = s.replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
  const all = []; (function walk(root) { for (const e of root.querySelectorAll('*')) { all.push(e); if (e.shadowRoot) walk(e.shadowRoot); } })(document);
  const up = e => e.parentElement || (e.getRootNode() instanceof ShadowRoot ? e.getRootNode().host : null);
  const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', {willReadFrequently: true}); const memo = {};
  const rgba = c => { if (memo[c]) return memo[c]; cx.clearRect(0, 0, 1, 1); cx.fillStyle = 'rgba(0,0,0,0)'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data; return memo[c] = [d[0], d[1], d[2], d[3] / 255]; };
  const hex = c => '#' + c.slice(0, 3).map(v => v.toString(16).padStart(2, '0')).join('').toUpperCase();
  const CS = new Map(); const cs = e => { let c = CS.get(e); if (!c) CS.set(e, c = getComputedStyle(e)); return c; };
  const shown = e => { if (!e.checkVisibility({visibilityProperty: true})) return false;
    for (let p = e; p && p !== document.body; p = up(p)) { const c = cs(p), r = p.getBoundingClientRect();
      if (c.overflow !== 'visible' && c.display !== 'inline' && (r.width <= 1 || r.height <= 1)) return false;
      if (/inset\((50|100)%/.test(c.clipPath) || /rect\((0|1)px[, ]+(0|1)px[, ]+(0|1)px/.test(c.clip)) return false; }
    return true; };
  const fade = e => { let o = 1; for (let p = e; p; p = up(p)) o *= +cs(p).opacity; return o; };
  const crop = (e, r) => { let [x0, y0, x1, y1] = r;
    for (let p = up(e); p && p !== document.body && p !== document.documentElement; p = up(p)) { const c = cs(p);
      if (c.overflowX !== 'visible' || c.overflowY !== 'visible') { const q = p.getBoundingClientRect(); x0 = Math.max(x0, q.left); x1 = Math.min(x1, q.right); y0 = Math.max(y0, q.top); y1 = Math.min(y1, q.bottom); }
      if (c.position === 'fixed') break; }
    return [x0, y0, x1, y1]; };
  const paints = c => rgba(c.backgroundColor)[3] > 0.02 || c.backgroundImage !== 'none';
  const borders = c => ['Top', 'Right', 'Bottom', 'Left'].map(s => c['border' + s + 'Style'] === 'none' || rgba(c['border' + s + 'Color'])[3] < 0.02 ? 0 : parseFloat(c['border' + s + 'Width']));
  const count = (o, k, e) => { const v = o[k] = o[k] || {n: 0, at: []}; v.n++; if (v.at.length < 3) v.at.push(e); };

  // Text
  const T = [];
  for (const e of all) {
    if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|TITLE|OPTION)$/.test(e.tagName) || ignored(e)) continue;
    const nodes = [...e.childNodes].filter(n => n.nodeType === 3 && n.nodeValue.trim()); if (!nodes.length || !shown(e)) continue;
    const text = nodes.map(n => n.nodeValue).join(' ').replace(/\s+/g, ' ').trim(), c = cs(e), o = fade(e);
    if (o < 0.05) { out.invisible++; continue; }
    const range = document.createRange(), rects = [];
    for (const n of nodes) { range.selectNodeContents(n); for (const r of range.getClientRects()) { if (r.width < 1 || r.height < 1) continue;
      const k = crop(e, [r.left, r.top, r.right, r.bottom]); if ((k[2] - k[0]) * (k[3] - k[1]) > 0.3 * r.width * r.height && k[2] > k[0] && k[3] > k[1]) rects.push([k[0] + scrollX, k[1] + scrollY, k[2] - k[0], k[3] - k[1]]); } }
    if (!rects.length) continue;
    let scale = 1; const b = e.getBoundingClientRect(), svg = e instanceof SVGElement;
    if (svg) { const m = e.getScreenCTM && e.getScreenCTM(); if (m) scale = Math.hypot(m.a, m.b); }
    else { let h = e; while (h && !h.offsetWidth) h = up(h); if (h) { const q = h.getBoundingClientRect(); const s = q.width / h.offsetWidth; if (s > 0 && Math.abs(s - 1) > 0.02) scale = s; } }
    const ink = rgba(svg ? c.fill : c.webkitTextFillColor), size = parseFloat(c.fontSize) * scale, weight = +c.fontWeight || 400;
    const family = c.fontFamily.split(',')[0].replace(/["']/g, '').trim();
    const t = {i: T.length, text: short(text), size: Math.round(size * 10) / 10, weight, family, ink, fade: o, rects, at: sel(e),
      off: !!e.closest(':disabled,[aria-disabled=true]'), clip: c.backgroundClip === 'text' || c.webkitBackgroundClip === 'text' || ink[3] < 0.02,
      blend: c.mixBlendMode !== 'normal', shadow: c.textShadow !== 'none'};
    T.push(t); Object.defineProperty(t, 'el', {value: e, enumerable: false}); Object.defineProperty(t, 'box', {value: b, enumerable: false}); Object.defineProperty(t, 'full', {value: text, enumerable: false});
    count(out.families, family, sel(e)); if (ink[3] > 0.99 && o > 0.99) count(out.colors, hex(ink), sel(e));
  }
  window.__pdsText = T.map(t => t.el); out.texts = T;
  window.__pdsFace = {}; for (const t of T) { const k = `${t.family}|${t.weight}|${cs(t.el).fontStyle}`; if (!(k in window.__pdsFace)) window.__pdsFace[k] = t.i; }
  out.faces = window.__pdsFace;
  out.declared = [...document.fonts].map(f => [f.family.replace(/["']/g, ''), f.status]);

  // Boxes
  const B = [];
  for (const e of all) { if (!(e instanceof HTMLElement) || ignored(e) || e === document.body) continue; const c = cs(e); const bw = borders(c);
    if (!paints(c) && !bw.some(Boolean) && c.boxShadow === 'none') continue; const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || !shown(e) || fade(e) < 0.05) continue;
    B.push({e, c, r, bw, radius: Math.min(parseFloat(c.borderTopLeftRadius) || 0, r.height / 2)});
    const bg = rgba(c.backgroundColor); if (bg[3] > 0.99) count(out.colors, hex(bg), sel(e)); for (const [i, s] of ['Top', 'Right', 'Bottom', 'Left'].entries()) if (bw[i]) { const k = rgba(c['border' + s + 'Color']); if (k[3] > 0.99) { count(out.colors, hex(k), sel(e)); break; } } }
  const boxed = new Map(B.map(b => [b.e, b]));
  const hint = (id, n, note, at) => out.hints.push({id, n, note, at: (at || []).slice(0, 6)});

  // eyebrow
  const sizes = T.map(t => t.size).sort((a, b) => a - b), mid = sizes[sizes.length >> 1] || 16;
  const heads = []; const seenHead = new Set();
  for (const t of T) { const h = t.el.closest('h1,h2,h3,h4,[role=heading]'); if (h) { if (!seenHead.has(h)) { seenHead.add(h); heads.push({t, el: h, text: h.innerText || t.full, box: h.getBoundingClientRect(), size: Math.max(t.size, 1)}); } }
    else if (t.size >= 1.6 * mid && t.size >= 24 && t.full.length > 8 && t.full.length <= 140) heads.push({t, el: t.el, text: t.full, box: t.box, size: t.size}); }
  const label = t => { const c = cs(t.el), L = t.full.replace(/[^\p{L}]/gu, ''); const p = boxed.get(t.el) || boxed.get(up(t.el));
    const pill = !!p && p.r.height <= 48 && p.radius >= p.r.height / 2 - 1;
    return {pill, on: pill || (L.length > 2 && (c.textTransform === 'uppercase' || L === L.toUpperCase() && L !== L.toLowerCase())) || parseFloat(c.letterSpacing) > 0.04 * parseFloat(c.fontSize) || /mono/i.test(c.fontFamily.split(',')[0])}; };
  const words = s => new Set((s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').match(/\p{L}{4,}/gu) || []).map(w => w.slice(0, 5)));
  const brows = [];
  for (const h of heads) { const near = T.filter(t => t.el !== h.el && !h.el.contains(t.el) && !t.el.closest('h1,h2,h3,h4,button') && t.full.length <= 48 && t.size <= 0.75 * h.size && t.box.bottom <= h.box.top + 2 && h.box.top - t.box.bottom <= Math.max(36, h.size) && t.box.left < h.box.right && t.box.right > h.box.left)
      .sort((a, b) => b.box.bottom - a.box.bottom)[0]; if (!near) continue; const l = label(near); if (!l.on) continue;
    const a = words(near.full), b = words(h.text); const rep = [...a].some(w => b.has(w)); brows.push({s: `${rep ? 'REPEATS ' : ''}"${short(near.full, 32)}" over "${short(h.text, 44)}"`, rep, pillH1: l.pill && h.el.tagName === 'H1'}); }
  if (brows.length) hint('eyebrow', brows.length, `label over ${brows.length} of ${heads.length} headings; ${brows.filter(b => b.rep).length} share a word with theirs`, brows.sort((a, b) => b.rep - a.rep).map(b => b.s));
  if (brows.some(b => b.pillH1)) hint('landing-recipe', 1, 'pill over the main headline', []);

  // cards, icon tiles, badges
  const kids = new Map(); for (const b of B) { const p = up(b.e); if (p) { if (!kids.has(p)) kids.set(p, []); kids.get(p).push(b); } }
  // One wrapper per item, as in <li><div class="card">, still counts as siblings.
  for (const b of B) { const p = up(b.e), g = p && up(p); if (g && p.children.length === 1 && !boxed.has(p)) { if (!kids.has(g)) kids.set(g, []); kids.get(g).push(b); } }
  const cards = []; for (const [p, list] of kids) { const c = list.filter(b => b.radius >= 4 && b.r.width >= 120 && b.r.height >= 72 && !/^(TR|TD|TH|BUTTON|INPUT|IMG|VIDEO)$/.test(b.e.tagName) && b.e.innerText.trim());
    const same = c.filter(b => Math.abs(b.r.width - c[0].r.width) < 0.06 * c[0].r.width && b.radius === c[0].radius); if (same.length >= 3) cards.push([same.length, `${same.length} × ${sel(same[0].e)}`]); }
  if (cards.length) hint('cards', cards.length, `groups of three or more equal boxes, ${cards.reduce((a, c) => a + c[0], 0)} boxes in all`, cards.sort((a, b) => b[0] - a[0]).map(c => c[1]));
  const tiles = {}; for (const b of B) { const s = b.r.width; if (s < 24 || s > 80 || Math.abs(s - b.r.height) > 2 || b.radius < 3 || b.e.closest('a,button,label,nav') || b.e.innerText.trim().length > 2 || !(b.e.querySelector('svg,img,i') || /\p{Extended_Pictographic}/u.test(b.e.innerText))) continue; (tiles[Math.round(s)] = tiles[Math.round(s)] || []).push(b.e); }
  for (const [s, l] of Object.entries(tiles)) if (l.length >= 3) hint('icon-tile', l.length, `icons in the same ${s} px square`, [sel(l[0])]);
  const badge = e => B.find(b => b.e !== e && e.contains(b.e) && b.r.height <= 36 && b.radius >= 4 && b.r.width < 0.5 * e.getBoundingClientRect().width && !b.e.closest('a,button') && b.e.innerText.trim() && b.e.innerText.trim().length <= 24);
  for (const e of all) { if (!/^(TBODY|UL|OL|DIV|SECTION)$/.test(e.tagName) || e.children.length < 4 || ignored(e)) continue; const rows = [...e.children].filter(r => r.getBoundingClientRect().height > 0 && r.getBoundingClientRect().height < 160); if (rows.length < 4 || rows.some(r => r.tagName !== rows[0].tagName)) continue;
    const found = rows.map(badge); if (found.every(Boolean)) { const by = {}; found.forEach(b => { const k = b.e.innerText.trim(); by[k] = (by[k] || 0) + 1; }); if (Object.keys(by).length < found.length) hint('badge-everywhere', rows.length, 'every row carries a badge', Object.entries(by).map(([k, n]) => `"${k}" × ${n}`)); } }

  // false-sequence
  let run = []; const runs = []; const num = s => { const m = s.match(/^(?:step|paso|passo|etapa|étape|schritt|nº|#)?\s*0?(\d)\s*[.):]?$/i); return m ? +m[1] : null; };
  for (const t of T) { if (t.el.closest('nav,button,table,ol,[aria-label*=pagin i]')) continue; const n = num(t.full); if (n === null) continue; if (n === run.length + 1) run.push(t); else { if (run.length >= 3) runs.push(run); run = n === 1 ? [t] : []; } }
  if (run.length >= 3) runs.push(run);
  for (const r of runs) hint('false-sequence', r.length, 'numbered items: does their order matter?', r.map(t => { let p = up(t.el); while (p && short(p.innerText || '').length <= t.full.length + 2) p = up(p); return p ? short(p.innerText, 48) : t.full; }));

  // side-stripe
  const stripes = []; for (const b of B) { const e = b.e; if (b.r.height < 36 || b.r.width < 60 || e.closest('blockquote,[role=alert],[role=status],[aria-current],[aria-selected=true]')) continue; const [t, r, d, l] = b.bw; const m = Math.max(l, r);
    if (m >= 3 && m <= 10 && Math.min(l, r) < m && Math.max(t, d) < m) { stripes.push(sel(e)); continue; }
    if (![...e.children].some(k => { const q = k.getBoundingClientRect(); return q.width >= 2 && q.width <= 8 && q.height >= 0.8 * b.r.height && (Math.abs(q.left - b.r.left) < 3 || Math.abs(q.right - b.r.right) < 3) && paints(cs(k)); }) &&
        !['::before', '::after'].some(x => { const c = getComputedStyle(e, x), w = parseFloat(c.width); return c.content !== 'none' && c.position === 'absolute' && w >= 2 && w <= 8 && parseFloat(c.height) >= 0.8 * b.r.height && paints(c); })) continue; stripes.push(sel(e)); }
  if (stripes.length) hint('side-stripe', stripes.length, 'boxes with a colored bar on one side', [...new Set(stripes)]);

  // glow and gradients
  const orbs = B.filter(b => { const m = (b.c.filter + b.c.backdropFilter).match(/blur\(([\d.]+)px/); return m && +m[1] >= 24 && b.c.filter !== 'none'; });
  const halo = B.filter(b => { const m = b.c.boxShadow.match(/(rgba?\([^)]+\)|color\([^)]+\)) 0px 0px ([\d.]+)px/); if (!m || +m[2] < 16) return false; const k = rgba(m[1]); return k[3] > 0.05 && Math.max(k[0], k[1], k[2]) - Math.min(k[0], k[1], k[2]) > 40; });
  const grads = B.filter(b => /gradient/.test(b.c.backgroundImage)); const inked = T.filter(t => t.clip && /gradient/.test(cs(t.el).backgroundImage));
  if (orbs.length + halo.length) hint('glow', orbs.length + halo.length, `${orbs.length} blurred shapes, ${halo.length} colored halos`, [...orbs, ...halo].map(b => sel(b.e)));
  if (grads.length >= 3 || inked.length) hint('default-palette', grads.length, `gradient backgrounds, and ${inked.length} texts filled with a gradient`, [...inked.map(t => `"${t.text}"`), ...grads.map(b => sel(b.e))]);
  const dots = B.filter(b => b.r.width >= 4 && b.r.width <= 12 && Math.abs(b.r.width - b.r.height) < 1 && b.radius >= b.r.width / 2 - 1 && !b.e.closest('button,[role=tablist],nav') && !b.e.innerText.trim());
  if (dots.length >= 3) hint('punctuation', dots.length, 'small dots: does each one mean a state?', [...new Set(dots.map(b => sel(b.e)))]);

  // Writing
  const flat = document.body.innerText.replace(/\s+/g, ' ');
  const mold = [/\b(?:it|this|that)(?:['’]s| is) not (?:just |only |about )?[^.?!]{2,70}[.,;:—–-]+\s*(?:it|this|that)(?:['’]s| is)\b[^.?!]{0,40}/gi, /\byou don['’]t need [^.?!]{2,70}[.,;:—–-]+\s*you need\b[^.?!]{0,40}/gi, /\bnot just [^.?!]{2,60}, but\b[^.?!]{0,40}/gi,
    /(?<!\p{L})no (es|son|se trata de|necesitas|quieres|tienes que) (?:solo |sólo )?[^.?!]{2,80}[.,;:—–-]+\s*(?:\1|sino)(?!\p{L})[^.?!]{0,40}/giu].flatMap(r => flat.match(r) || []);
  if (mold.length) hint('not-x-but-y', mold.length, '"not X, but Y" sentences', mold.map(s => `"${short(s, 90)}"`));

  // Unfinished content
  const filler = /lorem ipsum|dolor sit amet|\{\{[^}]*\}\}|\[object Object\]|\b(your|tu|su) (text|headline|title|logo|texto|título|titular) (here|aquí)\b|\b(TODO|TBD|FIXME)\b(?=[:\s]|$)|^(undefined|NaN|null)$/;
  for (const t of T) if (filler.test(t.full) || /lorem ipsum/i.test(t.full)) out.placeholder.push(`"${t.text}" ${t.at}`);
  const fake = T.filter(t => /\b(John|Jane) Doe\b|\bAcme\b|\bFulan[oa] de Tal\b/i.test(t.full)); if (fake.length) hint('empty-proof', fake.length, 'stock names: is this proof real?', fake.map(t => `"${t.text}"`));
  for (const e of all) if (e.tagName === 'IMG' && !ignored(e) && shown(e)) { const s = e.currentSrc || e.src; if (e.complete && s && !e.naturalWidth && !/\.svg/.test(s)) out.images.push(`broken: ${short(e.getAttribute('src') || s, 80)}`); else if (/placehold\.|placeholder\.com|picsum\.photos|dummyimage|placekitten/.test(s)) out.images.push(`placeholder: ${short(s, 80)}`); }

  // Horizontal overflow
  const wide = document.documentElement.scrollWidth - W;
  if (wide > 1 && cs(document.documentElement).overflowX !== 'hidden') { const who = all.filter(e => { const r = e.getBoundingClientRect(); return r.width && r.right > W + 1 && shown(e) && crop(e, [r.left, r.top, r.right, r.bottom])[2] > W + 1; }); out.overflow = {px: wide, at: [...new Set(who.filter(e => !who.some(k => k !== e && e.contains(k))).map(sel))].slice(0, 4)}; }
  return out;
}
"""

# Contrast against the pixels each letter really covers: the ones that change when its ink is removed.
PIXELS = r"""
async ([a, b, y0, texts]) => {
  const load = async s => { const i = new Image(); i.src = 'data:image/png;base64,' + s; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d', {willReadFrequently: true}); x.drawImage(i, 0, 0); return x.getImageData(0, 0, c.width, c.height); };
  const [A, B] = await Promise.all([load(a), load(b)]); const L = Array.from({length: 256}, (_, v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  const lum = (r, g, b) => 0.2126 * L[r] + 0.7152 * L[g] + 0.0722 * L[b];
  return texts.map(t => { const v = [], on = [0, 0, 0], k = t.ink[3] * t.fade; for (const [x, y, w, h] of t.rects) for (let j = Math.max(0, Math.floor(y - y0)); j < Math.min(A.height, y - y0 + h); j++) for (let i = Math.max(0, Math.floor(x)); i < Math.min(A.width, x + w); i++) {
      const p = (j * A.width + i) * 4, r = B.data[p], g = B.data[p + 1], u = B.data[p + 2]; if (Math.abs(A.data[p] - r) + Math.abs(A.data[p + 1] - g) + Math.abs(A.data[p + 2] - u) < 10) continue;
      const m = (c, d) => Math.round(c * k + d * (1 - k)), l1 = lum(m(t.ink[0], r), m(t.ink[1], g), m(t.ink[2], u)), l2 = lum(r, g, u); v.push((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)); on[0] += r; on[1] += g; on[2] += u; }
    v.sort((p, q) => p - q); return {i: t.i, n: v.length, mid: v[v.length >> 1] || 0, low: v[Math.floor(v.length * 0.1)] || 0, on: on.map(c => c / (v.length || 1))}; });
}
"""

NO_INK = """*,*::before,*::after,::placeholder{-webkit-text-fill-color:transparent!important;text-shadow:none!important;
text-decoration-color:transparent!important;-webkit-text-stroke-color:transparent!important;transition:none!important}
svg text,svg tspan{fill:transparent!important;stroke:transparent!important}"""

# Fonts of the system or without a file of their own: not loading them is not a failure.
SYSTEM = re.compile(r"^(-apple-system|blinkmacsystemfont|system-ui|ui-.*|segoe ui.*|sf .*|helvetica.*|arial.*|times.*|georgia|courier.*|"
                    r"verdana|tahoma|trebuchet ms|menlo|monaco|consolas|serif|sans-serif|monospace|cursive|fantasy|math|emoji|"
                    r"apple color emoji|noto color emoji|liberation .*|dejavu .*)$", re.I)
DEFAULTS = re.compile(r"^(inter|roboto|geist|space grotesk|poppins|montserrat|open sans|lato|dm sans|plus jakarta sans|manrope|"
                      r"instrument serif|playfair display|fraunces|cormorant.*|jetbrains mono|system-ui)( variable)?$", re.I)
NO_SCROLL_WAIT = 120


def fail(message):
    print(f"check_design: {message}", file=sys.stderr)
    raise SystemExit(2)


def exemptions(path):
    base = {"allow": [], "fonts": [], "colors": [], "min_text_px": None, "contrast": [], "ignore": []}
    if not path:
        return base
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as error:
        fail(f"cannot read the exemptions file: {error}")
    block = re.search(r"^```json\s*\n(.*?)^```", text, re.S | re.M)
    if not block:
        return base
    try:
        data = json.loads(block.group(1))
    except ValueError as error:
        fail(f"the json block of {path} is not valid: {error}")
    unknown = sorted(set(data) - set(base))
    if unknown:
        fail(f"unknown keys in {path}: {', '.join(unknown)}. Valid: {', '.join(base)}")
    base.update(data)
    for pair in base["contrast"]:
        if not {"text", "min"} <= set(pair) <= {"text", "on", "min", "size"}:
            fail(f'each "contrast" entry in {path} needs "text" and "min", and may have "on" and "size"')
    return base


def rgb(color):
    return tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))


def accepted(text, item, rules):
    """A color pair the brand uses knowing that its contrast is low."""
    def near(a, b, margin):
        return max(abs(x - y) for x, y in zip(a, b)) <= margin
    return any(near(text["ink"], rgb(pair["text"]), 2) and item["mid"] >= pair["min"] and text["size"] >= pair.get("size", 0)
               and ("on" not in pair or near(item["on"], rgb(pair["on"]), 40)) for pair in rules["contrast"])


def address(target):
    if re.match(r"^(https?|file)://", target):
        return target
    name, mark, query = target.partition("?")
    path = pathlib.Path(name).resolve()
    if not path.is_file():
        fail(f"{name} is neither an address nor a file")
    return path.as_uri() + mark + query


def settle(page):
    try:
        page.wait_for_load_state("networkidle", timeout=4000)
    except Exception:
        pass
    page.evaluate("Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 3000))]).then(() => 1)")
    page.wait_for_timeout(400)


def rendered_fonts(page, scan):
    """The font each face is really drawn with, asked to the browser."""
    declared = {}
    for family, status in scan["declared"]:
        declared.setdefault(family.lower(), set()).add(status)
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    cdp.send("DOM.getDocument", {"depth": 0})
    problems = []
    for face, index in scan["faces"].items():
        family, weight, style = face.rsplit("|", 2)
        if SYSTEM.match(family):
            continue
        handle = cdp.send("Runtime.evaluate", {"expression": f"window.__pdsText[{index}]"})["result"].get("objectId")
        if not handle:
            continue
        node = cdp.send("DOM.requestNode", {"objectId": handle})["nodeId"]
        used = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
        if not used:
            continue
        main = max(used, key=lambda font: font["glyphCount"])
        if family.lower() not in declared:
            problems.append(f"{family} is never loaded: only visitors who have it installed see it (here it draws {main['familyName']})")
        elif not any(font["isCustomFont"] for font in used):
            problems.append(f"{family} {weight} {style} did not load: {main['familyName']} is drawn instead")
    cdp.detach()
    return sorted(set(problems))


def tiles(page, height, width, view_height):
    top, step = 0, view_height * 2
    while top < height:
        yield top, {"x": 0, "y": top, "width": width, "height": min(step, height - top)}
        top += step


def measure(page, helper, scan, shots, prefix, view):
    width, view_height = view
    height = min(page.evaluate("document.documentElement.scrollHeight"), LIMIT_HEIGHT)
    result = {}
    for number, (top, clip) in enumerate(tiles(page, height, width, view_height), 1):
        seen = page.screenshot(full_page=True, clip=clip)
        if shots:
            (shots / f"{prefix}-{number:02d}.png").write_bytes(seen)
        inside = [text for text in scan["texts"]
                  if top <= text["rects"][0][1] + text["rects"][0][3] / 2 < top + clip["height"]]
        if not inside:
            continue
        bare = page.screenshot(full_page=True, clip=clip, style=NO_INK)
        lean = [{key: text[key] for key in ("i", "ink", "fade", "rects")} for text in inside]
        pixels = helper.evaluate(PIXELS, [base64.b64encode(seen).decode(), base64.b64encode(bare).decode(), top, lean])
        result.update({item["i"]: item for item in pixels})
    return result


def group(items, limit=5):
    lines = items[:limit]
    return lines + ([f"… and {len(items) - limit} more"] if len(items) > limit else [])


def review(browser, helper, url, view, options, rules, shots, prefix):
    context = browser.new_context(viewport={"width": view[0], "height": view[1]}, bypass_csp=True,
                                  ignore_https_errors=options.ignore_https_errors)
    page = context.new_page()
    page.add_init_script(WATCH)
    missing = set()

    def lost(request):
        if request.resource_type in ("stylesheet", "font"):
            missing.add(request.url[:90])
    page.on("requestfailed", lost)
    page.on("response", lambda response: lost(response.request) if response.status >= 400 else None)
    try:
        page.goto(url, wait_until="load", timeout=45000)
    except Exception as error:
        fail(f"cannot open {url}: {str(error).splitlines()[0]}")
    settle(page)
    shift = page.evaluate("({cls: __pds.cls, who: __pds.shifts.sort((a, b) => b[0] - a[0]).slice(0, 3).flatMap(s => s[1])})")
    # Walk the page so that lazy images and scroll reveals are in place.
    page.evaluate("""async wait => { const step = innerHeight * 0.8, end = Math.min(document.documentElement.scrollHeight, 30000);
        for (let y = 0; y < end; y += step) { scrollTo({top: y, behavior: 'instant'}); await new Promise(r => setTimeout(r, wait)); }
        scrollTo({top: 0, behavior: 'instant'}); }""", NO_SCROLL_WAIT)
    page.wait_for_timeout(500)
    page.evaluate("document.getAnimations().forEach(a => { try { a.finish(); } catch (_) { a.pause(); } })")
    scan = page.evaluate(SCAN, {"ignore": rules["ignore"]})
    fonts = rendered_fonts(page, scan)
    pixels = measure(page, helper, scan, shots, prefix, view)
    moves = page.evaluate("__pds.moves")
    context.close()

    minimum = options.min_text or rules["min_text_px"] or 12
    defects, notes = [], []

    def defect(kind, items, note=""):
        if items:
            defects.append({"id": kind, "n": len(items), "note": note, "at": items})

    drawn = [text for text in scan["texts"] if text["clip"] or pixels.get(text["i"], {}).get("n", 0) >= 8]
    small = [text for text in drawn if text["size"] < minimum - 0.05]
    defect("small-text", [f'{text["size"]:g} px "{text["text"]}" {text["at"]}' for text in sorted(small, key=lambda t: t["size"])],
           f"below {minimum:g} px")
    low, partly, unsure = [], [], 0
    for text in drawn:
        if text["clip"] or text["blend"]:
            unsure += 1
            continue
        if text["off"]:
            continue
        need = 3 if text["size"] >= 24 or (text["size"] >= 18.66 and text["weight"] >= 700) else 4.5
        item = pixels[text["i"]]
        if accepted(text, item, rules):
            continue
        line = f'{item["mid"]:.1f}:1, needs {need:g} "{text["text"]}" {text["at"]}'
        if item["mid"] < need - 0.05:
            low.append((item["mid"], line + (" (its shadow is not counted)" if text["shadow"] else "")))
        elif item["low"] < need - 0.05:
            partly.append(f'{item["low"]:.1f}:1 in its worst part "{text["text"]}" {text["at"]}')
    defect("low-contrast", [line for _, line in sorted(low)], "measured on the pixels behind the letters")
    lost_fonts = f"could not be fetched from here: {', '.join(sorted(missing)[:3])}" if missing else ""
    if url.startswith("file:") and not options.trust_local_files and any(name.startswith("file:") for name in missing):
        lost_fonts = "a local page reads its own fonts only with --trust-local-files"
    defect("font-not-loaded", fonts, lost_fonts)
    if rules["fonts"]:
        allowed = {name.lower() for name in rules["fonts"]}
        defect("font-off-list", [f'{name}: {use["n"]} texts, {", ".join(use["at"])}' for name, use in scan["families"].items()
                                 if name.lower() not in allowed])
    if rules["colors"]:
        known = [rgb(color) for color in rules["colors"]]
        strange = []
        for color, use in sorted(scan["colors"].items(), key=lambda pair: -pair[1]["n"]):
            if all(max(abs(a - b) for a, b in zip(rgb(color), other)) > 2 for other in known):
                strange.append(f'{color}: {use["n"]} uses, {", ".join(use["at"])}')
        defect("color-off-list", strange)
    defect("placeholder-text", scan["placeholder"])
    defect("image", scan["images"])
    if scan["overflow"]:
        defect("horizontal-overflow", scan["overflow"]["at"] or ["?"], f'the page is {scan["overflow"]["px"]} px wider than the screen')
    if url.startswith("file:"):
        notes.append("layout shift, which a local file does not show as visitors get it")
    elif shift["cls"] > 0.1:
        defect("layout-shift", shift["who"] or ["?"], f'CLS {shift["cls"]:.2f} while loading, limit 0.1')

    hints = scan["hints"]
    if partly:
        hints.append({"id": "uneven-contrast", "n": len(partly), "note": "readable on average, not in every part", "at": partly})
    usual = [f'{name}: {use["n"]} texts' for name, use in scan["families"].items() if DEFAULTS.match(name)]
    if usual:
        hints.append({"id": "default-font", "n": len(usual), "note": "did the brand choose it?", "at": usual})
    once = {key: move for key, move in moves.items() if not move["loop"]}
    total = sum(move["n"] for move in once.values())
    for key, move in once.items():
        if move["n"] >= 5 and move["n"] >= 0.6 * total:
            hints.append({"id": "same-entrance", "n": move["n"], "note": f"of {total} moving elements enter the same way: {key}", "at": move["who"]})
    loops = {key: move for key, move in moves.items() if move["loop"]}
    if loops:
        hints.append({"id": "idle-motion", "n": sum(move["n"] for move in loops.values()), "note": "never stop moving",
                      "at": [f'{key}: {", ".join(move["who"])}' for key, move in loops.items()]})
    if unsure:
        notes.append(f"contrast of {unsure} texts drawn with a gradient, an outline or a blend mode")
    if scan["invisible"]:
        notes.append(f'{scan["invisible"]} texts that stayed invisible after scrolling')
    for hint in hints:
        hint["allowed"] = hint["id"] in rules["allow"]
    return {"viewport": f"{view[0]}x{view[1]}", "defects": defects, "hints": hints, "not_measured": notes}


def special_states(browser, url, view, options, shots, prefix):
    """The page while its data has not arrived and without its fonts."""
    found = {}
    for name, wanted in (("loading", bool(options.stall)), ("no-fonts", bool(shots))):
        if not wanted:
            continue
        context = browser.new_context(viewport={"width": view[0], "height": view[1]}, ignore_https_errors=options.ignore_https_errors)
        page = context.new_page()
        held = []
        if name == "loading":
            page.route(options.stall, lambda route: held.append(route.request.url))
        else:
            page.route("**/*", lambda route: route.abort() if route.request.resource_type == "font" else route.continue_())
        try:
            page.goto(url, wait_until="domcontentloaded" if name == "loading" else "load", timeout=30000)
        except Exception:
            pass
        page.wait_for_timeout(2500 if name == "loading" else 800)
        if shots:
            page.screenshot(path=str(shots / f"{prefix}-{name}.png"))
        if name == "loading":
            found = {"held": len(held), "text": re.sub(r"\s*\n\s*", " | ", page.evaluate("document.body.innerText").strip())[:900]}
        context.close()
    return found


def show(report):
    print(f"\n{report['target']}")
    for view in report["views"]:
        print(f"\n  Defects at {view['viewport']}")
        for item in view["defects"]:
            print(f"    {item['id']}  {item['n']}" + (f"  ({item['note']})" if item["note"] else ""))
            for line in group(item["at"]):
                print(f"        {line}")
        if not view["defects"]:
            print("    none")
    last = report["views"][-1]
    print(f"\n  Hints at {last['viewport']}: only counts. Look at the page and decide")
    for allowed in (False, True):
        for item in (hint for hint in last["hints"] if hint["allowed"] is allowed):
            print(f"    {item['id']}  {item['n']}  {item['note']}" + ("  [allowed by the project]" if allowed else ""))
            for line in group(item["at"], 2 if allowed else 5):
                print(f"        {line}")
    if not last["hints"]:
        print("    none")
    if report["loading"]:
        print(f"\n  With {report['loading']['held']} requests held, the page says:\n    {report['loading']['text'] or '(nothing)'}")
        if not report["loading"]["held"]:
            print("    No request matched --stall: check the pattern")
    notes = sorted({note for view in report["views"] for note in view["not_measured"]})
    print("\n  Not measured: " + "; ".join(notes + ["text inside images, canvas or CSS content", "motion made by scripts"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("targets", nargs="+", metavar="URL_OR_FILE")
    parser.add_argument("--exemptions", metavar="FILE", help="the project's design-exemptions.md")
    parser.add_argument("--viewport", action="append", metavar="WxH", help="repeatable; default 390x844 and 1440x900")
    parser.add_argument("--min-text", type=float, metavar="PX", help="smallest text allowed; default 12")
    parser.add_argument("--shots", metavar="DIR", help="save what it saw, one image per two screens")
    parser.add_argument("--stall", metavar="GLOB", help='hold the requests that match, such as "**/api/**", to see the page while it loads')
    parser.add_argument("--browser", metavar="PATH", help="your own Chromium or Chrome")
    parser.add_argument("--trust-local-files", action="store_true",
                        help="let a local page read other local files, such as its fonts; only for pages you trust")
    parser.add_argument("--ignore-https-errors", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--strict", action="store_true", help="exit with 1 if there are defects")
    options = parser.parse_args()
    rules = exemptions(options.exemptions)
    urls = [address(target) for target in options.targets]
    views = []
    for text in options.viewport or ["390x844", "1440x900"]:
        if not re.match(r"^\d+x\d+$", text):
            fail(f"{text} is not a size such as 390x844")
        views.append(tuple(map(int, text.split("x"))))
    shots = pathlib.Path(options.shots) if options.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        fail("Playwright is missing. Run it with `uv run`, or `pip install playwright`")
    reports = []
    with sync_playwright() as play:
        launch = {"args": ["--allow-file-access-from-files"] if options.trust_local_files else []}
        if options.browser:
            launch["executable_path"] = options.browser
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        if proxy:
            launch["proxy"] = {"server": proxy, "bypass": "localhost,127.0.0.1"}
        try:
            browser = play.chromium.launch(**launch)
        except Exception as error:
            fail(f"cannot start the browser. Run `playwright install chromium` or pass --browser PATH.\n{str(error).splitlines()[0]}")
        helper = browser.new_page()
        for number, url in enumerate(urls, 1):
            name = lambda view: f"{number:02d}-{view[0]}" if len(urls) > 1 else str(view[0])
            reports.append({
                "target": options.targets[number - 1],
                "views": [review(browser, helper, url, view, options, rules, shots, name(view)) for view in views],
                "loading": special_states(browser, url, views[0], options, shots, name(views[0])),
            })
        browser.close()
    if options.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        for report in reports:
            show(report)
        if shots:
            print(f"\n  Images in {shots}")
    if options.strict and any(view["defects"] for report in reports for view in report["views"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
