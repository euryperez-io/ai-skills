// color-punch: the brand's color floods the room, the speaker stays in black and white and a giant word stands behind. Placed by scripts/effects.py.
(window.effects = window.effects || {})["color-punch"] = function (id, p, tl) {
  const back = document.getElementById(id), front = document.getElementById(`${id}-front`), speaker = document.getElementById(p.cutout);
  const add = (parent, cls, css, text) => {
    const el = document.createElement("div");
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
  const {start: a, end: b, settle, leave, head: h} = p;
  for (const root of [back, front]) root.style.setProperty("--fx-weight", p.weight);
  back.style.setProperty("--fx-ink", `var(${p.ink})`);
  const midY = (p.lines[0].top + p.lines.at(-1).top + p.size) / 2;
  back.style.perspectiveOrigin = `540px ${midY - 200}px`;

  const room = add(back, "room", {});
  add(room, "flood", {background: "color-mix(in srgb,var(--accent) 84%,transparent)"});
  add(room, "flood", {background: `radial-gradient(900px 900px at ${h.x}px ${h.y}px,rgba(255,255,255,.26),transparent 70%),linear-gradient(180deg,transparent 45%,rgba(0,0,0,.42))`});
  const rig = add(back, "rig", {transformOrigin: `540px ${midY}px`});
  const line = (cls, l, css) => add(rig, `line ${cls}`, {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${p.size}px`, ...css}, l.text);
  for (const l of p.lines) {
    line("shade", l, {transform: `translate3d(${p.size * 0.06}px,${p.size * 0.12}px,-80px) scale(1.02)`});
    for (let i = p.depth; i > 0; i -= 2)
      line("edge", l, {color: `color-mix(in srgb,var(--accent) ${Math.round(88 - 24 * i / p.depth)}%,#000)`, transform: `translate3d(0,${i * 0.25}px,${-i}px)`});
  }
  for (const l of p.lines) line("face", l, {}).dataset.read = "word";

  const strips = p.strips.map((s, i) => {
    const el = add(front, "strip", {left: `${s.x}px`, top: `${s.y}px`, width: `${s.w}px`, height: `${s.h}px`});
    add(el, "cast", {transform: "translate3d(8px,26px,-40px)"});
    for (let z = 18; z > 0; z -= 2) add(el, "thick", {background: `color-mix(in srgb,var(--accent) ${Math.round(66 - z)}%,#000)`, transform: `translateZ(${-z}px)`});
    const sheen = add(add(el, "front", {}), "sheen", {});
    add(el, "line", {left: `${s.left}px`, top: `${s.top}px`, fontSize: `${s.size}px`, transform: "translateZ(1px)"}, s.text).dataset.read = `line-${i}`;
    return {el, sheen, ...s};
  });

  // The color comes out of the speaker as a wave, and takes the color out of them.
  const wave = r => `circle(${r}px at ${h.x}px ${h.y}px)`;
  const own = getComputedStyle(speaker).filter, before = own === "none" ? "" : `${own} `;
  const color = `${before}grayscale(0) contrast(1)`, gray = `${before}grayscale(1) contrast(${p.contrast})`;
  tl.fromTo(room, {clipPath: wave(h.r * 0.8)}, {clipPath: wave(2000), duration: 0.28, ease: "power2.in"}, a);
  tl.fromTo(speaker, {filter: color}, {filter: gray, duration: 0.12, ease: "none", immediateRender: false}, a);
  tl.fromTo(rig, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.06}, a + 0.1);
  tl.fromTo(rig, {z: -1500, y: 240, rotationX: -24}, {z: 0, y: 0, rotationX: 0, duration: settle - a - 0.1, ease: "back.out(1.3)"}, a + 0.1);
  tl.fromTo(rig, {rotationY: -4}, {rotationY: 3, duration: b - a, ease: "sine.inOut"}, a);
  for (const s of strips) {
    tl.fromTo(s.el, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.04}, s.at - 0.2);
    tl.fromTo(s.el, {x: 900 * s.from, z: 160, rotationY: 38 * s.from, rotationZ: 1.4 * s.from}, {x: 0, z: 0, rotationY: 0, rotationZ: 1.4 * s.from, duration: 0.2, ease: "power3.out"}, s.at - 0.2);
    tl.fromTo(s.el, {x: 0}, {x: -12 * s.from, duration: b - s.at, ease: "none", immediateRender: false}, s.at);
    tl.fromTo(s.sheen, {left: "-50%"}, {left: "130%", duration: 0.7, ease: "power1.inOut"}, s.at - 0.05);
  }
  if (b > leave) {
    const out = b - leave;
    strips.forEach(s => tl.fromTo(s.el, {y: 0, autoAlpha: 1}, {y: 60, autoAlpha: 0, duration: out * 0.7, ease: "power2.in", immediateRender: false}, leave));
    tl.fromTo(rig, {autoAlpha: 1, z: 0}, {autoAlpha: 0, z: -900, duration: out * 0.8, ease: "power2.in", immediateRender: false}, leave);
    tl.fromTo(room, {clipPath: wave(1500)}, {clipPath: wave(0), duration: out, ease: "power2.out", immediateRender: false}, leave);
    tl.fromTo(speaker, {filter: gray}, {filter: color, duration: out, ease: "none", immediateRender: false}, leave);
  }
};
