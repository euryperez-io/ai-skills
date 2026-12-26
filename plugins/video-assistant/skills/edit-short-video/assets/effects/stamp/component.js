// stamp: a stamp comes down on an idea, hits it, and lifts to leave its verdict in ink. Placed by scripts/effects.py.
(window.effects = window.effects || {})["stamp"] = function (id, p, tl) {
  const root = document.getElementById(id);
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
  const {start: a, end: b, hit, leave, card, mark: m} = p;
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-ink", p.tone === "accent" ? "var(--accent)" : "var(--light)");
  root.style.setProperty("--fx-cut", p.tone === "accent" ? "var(--on-accent)" : "var(--bg)");
  root.style.setProperty("--fx-out", `${Math.round(m.size * 0.1)}px`);
  root.style.setProperty("--fx-in", `${Math.max(4, Math.round(m.size * 0.055))}px`);
  root.style.perspectiveOrigin = `540px ${p.eye}px`;
  const rig = add(root, "rig", {transformOrigin: `${p.center.x}px ${p.center.y}px`});

  let paper, sheen;
  if (card) {
    paper = add(rig, "card", {left: `${card.x}px`, top: `${card.y}px`, width: `${card.w}px`, height: `${card.h}px`});
    add(paper, "cast", {transform: "translate3d(12px,38px,-60px)"});
    for (let z = p.depth; z > 0; z -= 2)
      add(paper, "thick", {background: `color-mix(in srgb,var(--light) ${Math.round(70 - 30 * z / p.depth)}%,#000)`, transform: `translateZ(${-z}px)`});
    sheen = add(add(paper, "front", {}), "sheen", {});
    for (const l of card.lines) add(paper, "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${card.size}px`, transform: "translateZ(1px)"}, l.text).dataset.read = "subject";
  }
  // The ink stays on the paper and moves with it.
  const on = paper || rig, box = {left: `${m.x - (card ? card.x : 0)}px`, top: `${m.y - (card ? card.y : 0)}px`, width: `${m.w}px`, height: `${m.h}px`};
  const ring = add(on, "ring", {...box, transform: `translateZ(2px) rotate(${p.tilt}deg)`});
  const mark = add(on, "mark", {...box, transform: `translateZ(3px) rotate(${p.tilt}deg)`});
  add(mark, "press", {inset: "2px -4px -12px 2px", opacity: 0.55});
  // Specks where the ink did not take, always the same ones: tiny, on the plate and never on the letters.
  const worn = Array.from({length: 26}, (_, n) => {
    const x = (n * 61.8 + 7) % 100, y = n % 2 ? (n * 38.2) % 26 : 74 + (n * 23.6) % 26, r = m.size * (0.008 + 0.0035 * (n * 7 % 5));
    return `radial-gradient(ellipse ${(r * 2.4).toFixed(1)}px ${r.toFixed(1)}px at ${x.toFixed(1)}% ${y.toFixed(1)}%,transparent 60%,#000 100%)`;
  }).join(",");
  add(mark, "ink", {maskImage: worn, maskComposite: "intersect"});
  add(mark, "line", {left: `${m.line.left}px`, top: `${m.line.top}px`, fontSize: `${m.size}px`}, m.line.text).dataset.read = "mark";

  // The tool: a block with its handle, seen from the hand that holds it.
  const grow = 16, knob = m.h * 0.66;
  const tool = add(rig, "tool", {left: `${m.x - grow}px`, top: `${m.y - grow}px`, width: `${m.w + 2 * grow}px`, height: `${m.h + 2 * grow}px`});
  add(tool, "cast", {opacity: 0.7, transform: "translate3d(16px,40px,-6px)"});
  for (let z = 0; z < 44; z += 4) add(tool, "side", {background: `color-mix(in srgb,var(--mid) ${40 + z}%,#000)`, transform: `translateZ(${z}px)`});
  add(tool, "top", {transform: "translateZ(44px)"});
  const at = {left: `${(m.w + 2 * grow - knob) / 2}px`, top: `${(m.h + 2 * grow - knob) / 2}px`, width: `${knob}px`, height: `${knob}px`};
  for (let z = 48; z < 150; z += 6) add(tool, "knob", {...at, background: `color-mix(in srgb,var(--fx-ink) ${30 + (z - 48) / 4}%,#000)`, transform: `translateZ(${z}px) scale(${0.62 + 0.38 * (z - 48) / 102})`});
  add(tool, "cap", {...at, transform: "translateZ(150px)"});

  tl.fromTo(rig, {rotationY: -5, rotationX: 3}, {rotationY: 4, rotationX: 1, duration: b - a, ease: "sine.inOut"}, a);
  if (card) {
    tl.fromTo(paper, {rotationX: -64 * p.side, z: -400, y: 160 * p.side}, {rotationX: 0, z: 0, y: 0, duration: 0.42, ease: "back.out(1.2)"}, a);
    tl.fromTo(paper, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, a);
    tl.fromTo(sheen, {left: "-50%"}, {left: "130%", duration: 0.8, ease: "power1.inOut"}, a + 0.25);
    tl.fromTo(paper, {z: 0, rotationX: 0}, {z: -70, rotationX: -7 * p.side, duration: 0.06, ease: "power2.out", immediateRender: false}, hit);
    tl.fromTo(paper, {z: -70, rotationX: -7 * p.side}, {z: 0, rotationX: 0, duration: 0.3, ease: "back.out(1.8)", immediateRender: false}, hit + 0.06);
  }
  tl.fromTo(tool, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.01}, hit - 0.24);
  tl.fromTo(tool, {x: 60, y: p.away * p.side, z: 330, rotationX: 40 * p.side, rotationZ: p.tilt + 10}, {x: 0, y: 0, z: 0, rotationX: 0, rotationZ: p.tilt, duration: 0.24, ease: "power3.in"}, hit - 0.24);
  tl.fromTo(tool, {x: 0, y: 0, z: 0, rotationX: 0}, {x: 40, y: p.away * p.side, z: 380, rotationX: 46 * p.side, duration: 0.22, ease: "power2.in", immediateRender: false}, hit + 0.07);
  tl.fromTo(tool, {autoAlpha: 1}, {autoAlpha: 0, duration: 0.01, immediateRender: false}, hit + 0.29);
  tl.fromTo(mark, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.01}, hit);
  tl.fromTo(mark, {scale: 0.93}, {scale: 1, duration: 0.3, ease: "back.out(2.4)"}, hit + 0.06);
  tl.fromTo(ring, {opacity: 0}, {opacity: 0.9, duration: 0.01}, hit);
  tl.fromTo(ring, {scale: 1, opacity: 0.9}, {scaleX: 1.16, scaleY: 1.42, opacity: 0, duration: 0.34, ease: "power2.out", immediateRender: false}, hit + 0.01);
  if (b > leave) tl.fromTo(root, {opacity: 1}, {opacity: 0, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
