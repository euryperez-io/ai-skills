// real-chart: figures as lit columns on a floor, their fronts drawn to scale from zero, with the source on screen. Placed by scripts/effects.py.
(window.effects = window.effects || {})["real-chart"] = function (id, p, tl) {
  const root = document.getElementById(id);
  const add = (parent, tag, cls, css, text) => {
    const el = document.createElement(tag);
    el.className = cls;
    Object.assign(el.style, css);
    if (text !== undefined) for (const c of text) {
      const l = document.createElement("span");
      l.className = "l";
      l.textContent = c;
      el.append(l);
    }
    parent.append(el);
    return el;
  };
  const px = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, typeof v === "number" ? `${v}px` : v]));
  const {w, h} = p.box, D = p.depth, main = p.bars[p.highlight];
  Object.assign(root.style, px({left: p.box.x, top: p.box.y, width: w, height: h}));
  if (p.window) root.classList.add("window");
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-text-weight", p.textWeight);
  const mainX = main.x + p.barWidth / 2, base = p.base;

  // One continuous studio backdrop: the floor only adds the light and the shadows on it, so there is no horizon line.
  add(root, "div", "abs", {inset: "0", background: `radial-gradient(${w * 0.8}px ${h * 0.46}px at ${mainX}px ${base - main.h * 0.55}px,color-mix(in srgb,var(--mid) 84%,var(--bg)),color-mix(in srgb,var(--mid) 66%,var(--bg)) 46%,transparent),linear-gradient(180deg,var(--bg),color-mix(in srgb,var(--mid) 60%,var(--bg)) 62%,var(--bg))`});
  const stage = add(root, "div", "stage", {perspective: "1500px"});
  const plane = add(stage, "div", "stage", {transformStyle: "preserve-3d"});
  const floor = add(plane, "div", "floor", px({left: -w, top: base, width: 3 * w, height: 1980, transformOrigin: "50% 0", transform: `translateZ(600px) rotateX(-90deg)`,
    background: `radial-gradient(${w * 0.95}px 620px at ${w + mainX}px 640px,color-mix(in srgb,var(--mid) 86%,var(--bg)),color-mix(in srgb,var(--mid) 60%,transparent) 52%,transparent)`}));
  const glow = add(plane, "div", "abs", px({left: main.x - 260, top: base - 1, width: p.barWidth + 520, height: 760, transformOrigin: "50% 0", transform: "translateZ(330px) rotateX(-90deg)",
    background: "radial-gradient(closest-side,rgba(var(--accent-rgb),.6),rgba(var(--accent-rgb),.16) 55%,transparent)"}));

  const cols = p.bars.map((b, i) => {
    const c = i === p.highlight ? "var(--accent)" : "color-mix(in srgb,var(--light) 86%,var(--mid))";
    const el = add(plane, "div", "col", px({left: b.x, top: base - b.h, width: p.barWidth, height: b.h}));
    const part = (css, read) => { const f = add(el, "i", "", px(css)); if (read) f.dataset.bar = b.value; return f; };
    const shadow = add(plane, "div", "abs", px({left: b.x + p.barWidth * 0.15, top: base - 1, width: p.barWidth * 2.1, height: D * 1.7, transformOrigin: "0 0", transform: `translateZ(${D * 0.32}px) rotateX(-90deg)`,
      background: "radial-gradient(closest-side,rgba(0,0,0,.72),rgba(0,0,0,.3) 60%,transparent)"}));
    plane.insertBefore(shadow, el);
    part({left: "100%", bottom: 0, width: D, height: "100%", transformOrigin: "0 0", transform: "rotateY(90deg)", background: `linear-gradient(180deg,color-mix(in srgb,${c} 60%,#000),color-mix(in srgb,${c} 26%,#000))`});
    part({left: -D, bottom: 0, width: D, height: "100%", transformOrigin: "100% 0", transform: "rotateY(-90deg)", background: `linear-gradient(180deg,color-mix(in srgb,${c} 78%,#000),color-mix(in srgb,${c} 38%,#000))`});
    part({left: 0, top: -D, width: "100%", height: D, transformOrigin: "50% 100%", transform: "rotateX(90deg)", background: `linear-gradient(0deg,color-mix(in srgb,${c} 58%,#fff),color-mix(in srgb,${c} 88%,#fff))`});
    part({left: 0, top: "100%", width: "100%", height: Math.min(b.h, 130), background: `linear-gradient(180deg,color-mix(in srgb,${c} 46%,transparent),transparent)`, opacity: "0.4"});
    part({left: 0, bottom: 0, width: "100%", height: "100%", boxShadow: "inset 3px 3px 0 rgba(255,255,255,.4)",
      background: `linear-gradient(98deg,rgba(255,255,255,.34),transparent 38%),linear-gradient(180deg,color-mix(in srgb,${c} 84%,#fff),${c} 40%,color-mix(in srgb,${c} 66%,#000))`}, true);
    return {el, shadow};
  });
  const beam = add(root, "div", "abs beam", px({left: mainX - 330, top: -60, width: 660, height: base + 120, transformOrigin: "50% 100%", transform: "rotate(-7deg)"}));
  add(beam, "i", "", {clipPath: "polygon(42% 0,58% 0,88% 100%,12% 100%)"});

  const text = (group, cls, l, size, from) => {
    const el = add(root, "div", `line ${cls}`, px({left: l.left, top: l.top, fontSize: size}), l.text);
    el.dataset.read = group;
    el.dataset.readFrom = from;
    return el;
  };
  const {start: a, end: b} = p;
  const show = (el, at, y) => tl.fromTo(el, {autoAlpha: 0, y}, {autoAlpha: 1, y: 0, duration: 0.3, ease: "power3.out"}, at);
  p.title.lines.forEach((l, i) => show(text("title", "show", l, p.title.size, a + 0.6), a + 0.1 + i * 0.08, 34));
  p.source.lines.forEach(l => show(text("source", "plain", l, p.source.size, a + 0.9), a + 0.5, 14));
  p.bars.forEach((bar, i) => {
    const {el, shadow} = cols[i];
    bar.label.lines.forEach(l => show(text(`label-${i}`, "plain", l, bar.label.size, bar.at + 0.35), bar.at - 0.05, 18));
    tl.fromTo([el, shadow], {autoAlpha: 0}, {autoAlpha: 1, duration: 0.04}, bar.at);
    tl.fromTo(el, {scaleY: 0.001}, {scaleY: 1, duration: p.grow, ease: "power3.out"}, bar.at);
    tl.fromTo(shadow, {scaleX: 0.2}, {scaleX: 1, duration: p.grow, ease: "power3.out"}, bar.at);
    show(text(`value-${i}`, "show", bar.figure, bar.figure.size, bar.at + p.grow + 0.2), bar.at + p.grow - 0.15, 46);
  });
  const lit = p.bars[p.highlight].at;
  tl.fromTo(floor, {opacity: 0.35}, {opacity: 1, duration: 0.6, ease: "power2.out"}, a);
  tl.fromTo(beam, {opacity: 0}, {opacity: 1, duration: 0.45, ease: "power2.out"}, lit);
  tl.fromTo(glow, {opacity: 0}, {opacity: 1, duration: 0.6, ease: "power2.out"}, lit + 0.15);
  // The camera travels sideways by moving the vanishing point: the fronts stay parallel to the screen, so their heights stay true.
  tl.fromTo(stage, {perspectiveOrigin: `${w * 0.1}px ${p.eye}px`}, {perspectiveOrigin: `${w * 0.78}px ${p.eye}px`, duration: b - a, ease: "sine.out"}, a);
};
