// full-figure: a disc that covers the share of the frame its percentage says, with the figure counting inside. Placed by scripts/effects.py.
(window.effects = window.effects || {})["full-figure"] = function (id, p, tl) {
  const root = document.getElementById(id), NS = "http://www.w3.org/2000/svg", {start: a, end: b, disc, turn} = p;
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-weight-text", p.weightText);
  const div = (cls, css) => { const el = document.createElement("div"); el.className = cls; Object.assign(el.style, css); root.append(el); return el; };
  const make = (parent, tag, set) => { const el = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(set)) el.setAttribute(k, v); parent.append(el); return el; };
  const room = div("room", {}), svg = make(root, "svg", {viewBox: "0 0 1080 1920"});
  const glow = make(make(svg, "defs", {}), "radialGradient", {id: `${id}-light`, cx: 0.34, cy: 0.26, r: 0.85});
  [[0, "near"], [0.45, "half"], [1, "far"]].forEach(([offset, cls]) => make(glow, "stop", {offset, class: cls}));
  const casts = [1, 2, 3, 4, 5].map(() => make(svg, "path", {class: "cast"})), body = make(svg, "path", {"fill-rule": "evenodd", fill: `url(#${id}-light)`});
  body.dataset.bar = p.value;
  const circle = (x, y, r) => `M${x - r} ${y}A${r} ${r} 0 1 1 ${x + r} ${y}A${r} ${r} 0 1 1 ${x - r} ${y}Z`;

  const write = (l, cls, css) => {
    const el = div(`line ${cls}`, {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`, ...css});
    for (const c of l.text) el.append(Object.assign(document.createElement("span"), {className: "l", textContent: c}));
    el.dataset.read = l.group;
    return el;
  };
  // While it counts, another element shows the way there: the figure to read is written once and never changes.
  const {digits, sign} = p, figure = write(digits, "figure", {}), mark = write(sign, "sign", {}), count = div("line count", {left: `${digits.axis - 600}px`, top: `${digits.top}px`, fontSize: `${digits.size}px`});
  const texts = p.lines.map(l => write(l, l.font === "text" ? "plain" : "label", {}));

  const now = {t: a}, part = (x, y, t) => Math.min(1, Math.max(0, (t - x) / (y - x))), both = k => k < 0.5 ? 2 * k * k : 1 - (2 - 2 * k) ** 2 / 2;
  const draw = () => {
    const t = now.t, k = 1 - (1 - part(a, p.full, t)) ** 3, g = both(part(a, p.full, t)), e = turn ? both(part(turn, b - 0.04, t)) : 0, from = p.from;
    let r = from.r + (disc.r - from.r) * g, y = from.y + (disc.y - from.y) * g;
    if (turn) [r, y] = [r + (p.coin.r - r) * e, y + (p.coin.y - y) * e];
    const hole = from.inner * (1 - both(part(a, a + 0.34, t)));
    body.setAttribute("d", r < 0.5 ? "" : circle(disc.x, y, r) + (hole > 1 ? circle(disc.x, y, hole) : ""));
    casts.forEach((c, i) => c.setAttribute("d", r < 0.5 || hole > 1 ? "" : circle(disc.x + 4 * (i + 1), y + 9 * (i + 1), r + 3 * i)));
    count.textContent = p.steps[Math.min(p.steps.length - 1, Math.floor(k * p.steps.length))];
  };
  tl.fromTo(now, {t: a}, {t: b, duration: b - a, ease: "none", onUpdate: () => draw()}, a);
  draw();
  const middle = `${digits.middle}px ${digits.size * 0.5}px`;
  tl.fromTo(count, {opacity: 0, scale: 0.34}, {opacity: 1, scale: 1, duration: p.full - a, ease: "power2.inOut", transformOrigin: "600px 50%"}, a);
  tl.fromTo(count, {visibility: "visible"}, {visibility: "hidden", duration: 0.001, ease: "none", immediateRender: false}, p.full);
  tl.fromTo(figure, {opacity: 0}, {opacity: 1, duration: 0.001, ease: "none"}, p.full);
  const show = (el, at, blur) => tl.fromTo(el, {opacity: 0, filter: `blur(${blur}px)`}, {opacity: 1, filter: "blur(0px)", duration: 0.3, ease: "power3.out"}, at);
  show(mark, p.full, 24);
  p.lines.forEach((l, i) => show(texts[i], l.at, 14));
  tl.fromTo(room, {opacity: 0}, {opacity: 1, duration: p.full - a, ease: "power1.out"}, a);
  if (turn) {
    // The figure that has just been read goes with its disc to where the next scene starts.
    const {attached} = p.coin, long = b - 0.04 - turn, goes = attached ? [...texts, mark] : texts;
    if (goes.length) tl.fromTo(goes, {opacity: 1}, {opacity: 0, duration: 0.16, ease: "power2.in", immediateRender: false}, turn - 0.16);
    [[figure, {x: 0, y: 0, scale: 1}, p.coin.digits, middle], [mark, attached || {x: 0, y: 0, scale: 1}, p.coin.sign, `${sign.middle}px ${sign.size * 0.5}px`]].forEach(([el, from, to, transformOrigin]) =>
      tl.fromTo(el, {...from, transformOrigin}, {...to, duration: long, ease: "power1.inOut", transformOrigin, immediateRender: false}, turn));
    if (attached) tl.fromTo(mark, {opacity: 0}, {opacity: 1, duration: long * 0.4, ease: "power1.out", immediateRender: false}, turn + long * 0.55);
  }
};
