// share-out: a coin with a total that splits into parts drawn to scale, each with its amount and its name. Placed by scripts/effects.py.
(window.effects = window.effects || {})["share-out"] = function (id, p, tl) {
  const root = document.getElementById(id), NS = "http://www.w3.org/2000/svg", {start: a, end: b, coin, split} = p;
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-weight-text", p.weightText);
  const div = (cls, css) => { const el = document.createElement("div"); el.className = cls; Object.assign(el.style, css); root.append(el); return el; };
  const make = (parent, tag, set) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(set)) el.setAttribute(k, v); parent.append(el); return el; };
  div("room", {});
  const svg = make(root, "svg", {viewBox: "0 0 1080 1920"}), defs = make(svg, "defs", {});
  for (const kind of ["main", "rest"]) {
    const glow = make(defs, "radialGradient", {id: `${id}-${kind}`, class: kind, cx: 0.34, cy: 0.26, r: 0.85});
    [[0, "near"], [0.45, "half"], [1, "far"]].forEach(([offset, cls]) => make(glow, "stop", {offset, class: cls}));
  }
  const casts = p.parts.map(() => [1, 2, 3, 4, 5].map(() => make(svg, "path", {class: "cast"})));
  // Each part is painted twice: in the color of the coin it comes from and, over it, in its own.
  const parts = p.parts.map((x, i) => ["main", "rest"].slice(0, i === p.highlight ? 1 : 2).map(kind => {
    const el = make(svg, "path", {fill: `url(#${id}-${kind})`});
    el.dataset.bar = x.value;
    return el;
  }));

  const write = (l, cls) => {
    const el = div(`line ${cls}`, {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`, transformOrigin: `${l.middle}px ${l.size * 0.5}px`});
    for (const c of l.text) el.append(Object.assign(document.createElement("span"), {className: "l", textContent: c}));
    if (l.group) el.dataset.read = l.group;
    return el;
  };
  const wedge = (x, y, r, middle, sweep) => {
    if (sweep > 359.5) return `M${x - r} ${y}A${r} ${r} 0 1 1 ${x + r} ${y}A${r} ${r} 0 1 1 ${x - r} ${y}Z`;
    const [s, e] = [middle - sweep / 2, middle + sweep / 2].map(d => d * Math.PI / 180);
    return `M${x} ${y}L${x + r * Math.cos(s)} ${y + r * Math.sin(s)}A${r} ${r} 0 ${sweep > 180 ? 1 : 0} 1 ${x + r * Math.cos(e)} ${y + r * Math.sin(e)}Z`;
  };
  const now = {t: a}, part = (x, y, t) => Math.min(1, Math.max(0, (t - x) / (y - x))), both = k => k < 0.5 ? 2 * k * k : 1 - (2 - 2 * k) ** 2 / 2;
  const draw = () => {
    const t = now.t, grown = p.arrives ? 1 : 1 + 0.06 * Math.sin(Math.PI * part(a, a + 0.42, t)) - (1 - part(a, a + 0.3, t)) ** 3 * 1, e = both(part(split + 0.16, p.apart, t)), gap = 17 * (1 - (1 - part(split, split + 0.14, t)) ** 3);
    p.parts.forEach((x, i) => {
      const way = x.middle * Math.PI / 180, cx = coin.x + (Math.cos(way) * gap * (1 - e)) + (x.x - coin.x) * e, cy = coin.y + (Math.sin(way) * gap * (1 - e)) + (x.y - coin.y) * e;
      const r = Math.max(0, coin.r * grown + (x.r - coin.r) * e), whole = split >= t, d = r < 0.5 ? "" : wedge(cx, cy, r, x.middle, whole ? x.sweep + 0.3 : x.sweep + (360 - x.sweep) * e);
      parts[i].forEach((el, n) => { el.setAttribute("d", d); if (n) el.setAttribute("opacity", part(split + 0.2, p.apart, t)); });
      casts[i].forEach((el, n) => el.setAttribute("d", r < 0.5 || t < split && i ? "" : t < split ? wedge(cx + 4 * (n + 1), cy + 9 * (n + 1), r + 3 * n, 0, 360) : wedge(cx + 4 * (n + 1), cy + 9 * (n + 1), r + 3 * n, x.middle, x.sweep + (360 - x.sweep) * e)));
    });
  };
  tl.fromTo(now, {t: a}, {t: b, duration: b - a, ease: "none", onUpdate: () => draw()}, a);
  draw();

  const show = (el, at, blur) => tl.fromTo(el, {opacity: 0, filter: `blur(${blur}px)`}, {opacity: 1, filter: "blur(0px)", duration: 0.28, ease: "power3.out"}, at);
  p.title.forEach((l, i) => show(write(l, "title"), a + (p.arrives ? 0.3 : 0.1) + 0.08 * i, 12));
  // The total is read on the coin and then goes up, next to what it is the total of.
  const inside = write(p.total, "on"), above = write(p.above, "");
  tl.fromTo(inside, {x: 0, y: 0, scale: 1}, {x: p.total.to.x, y: p.total.to.y, scale: p.total.to.scale, duration: 0.5, ease: "power3.inOut", immediateRender: false}, split);
  tl.fromTo(inside, {opacity: 1}, {opacity: 0, duration: 0.2, ease: "none", immediateRender: false}, split + 0.3);
  tl.fromTo(above, {opacity: 0}, {opacity: 1, duration: 0.2, ease: "none"}, split + 0.3);
  if (p.arrives) {
    const {digits, old, sign} = p.arrives, [d, o, s] = [digits, old, sign].map(l => write(l, "on"));
    tl.fromTo(inside, {visibility: "hidden"}, {visibility: "visible", duration: 0.001, ease: "none"}, p.arrives.until);
    tl.fromTo([d, s], {visibility: "visible"}, {visibility: "hidden", duration: 0.001, ease: "none", immediateRender: false}, p.arrives.until);
    // Only the sign turns: the same figure is now another thing.
    tl.fromTo(o, {scaleX: 1}, {scaleX: 0, duration: 0.14, ease: "power2.in"}, a + 0.2);
    tl.fromTo(s, {scaleX: 0}, {scaleX: 1, duration: 0.2, ease: "back.out(1.6)"}, a + 0.34);
  } else show(inside, a + 0.16, 18);
  p.parts.forEach((x, i) => {
    show(write(x.amount, i === p.highlight ? "on" : ""), x.at, 10);
    show(write(x.name, "plain"), x.at + 0.1, 10);
  });
};
