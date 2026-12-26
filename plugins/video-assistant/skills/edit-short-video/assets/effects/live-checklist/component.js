// live-checklist: solid rows with an empty socket, and a mark that drops into each one when it is said. Placed by scripts/effects.py.
(window.effects = window.effects || {})["live-checklist"] = function (id, p, tl) {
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
  const {start: a, end: b, socket: s} = p;
  const margin = p.size * 0.42;
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-round", `${Math.round(p.size * 0.42)}px`);
  root.style.setProperty("--fx-hole", `${margin + s / 2}px`);
  root.style.perspectiveOrigin = `540px ${p.eye}px`;
  const rig = add(root, "rig", {transformOrigin: `${p.center.x}px ${p.center.y}px`});

  const rows = p.rows.map((r, i) => {
    const el = add(rig, "row", {left: `${p.x}px`, top: `${r.y}px`, width: `${p.w}px`, height: `${r.h}px`});
    add(el, "cast", {transform: "translate3d(10px,30px,-40px)"});
    for (let z = p.depth; z > 0; z -= 2)
      add(el, "thick", {background: `color-mix(in srgb,var(--mid) ${Math.round(66 - 34 * z / p.depth)}%,#000)`, transform: `translateZ(${-z}px)`});
    const front = add(el, "front", {});
    const lit = add(front, "lit", {}), sheen = add(front, "sheen", {});
    add(front, "rim", {});
    const place = {left: `${margin}px`, top: `${(r.h - s) / 2}px`, width: `${s}px`, height: `${s}px`};
    add(el, "hole", {...place, transform: "translateZ(1px)"});
    const ring = add(el, "ring", {...place, transform: "translateZ(3px)"});
    const tick = add(el, "tick", place);
    for (let z = 10; z > 0; z -= 2) add(tick, "", {background: "color-mix(in srgb,var(--accent) 48%,#000)", transform: `translateZ(${-z}px)`});
    add(tick, "coin", {});
    const mark = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    mark.setAttribute("viewBox", "0 0 100 100");
    path.setAttribute("d", "M27 53 L44 69 L74 34");
    path.setAttribute("pathLength", "1");
    path.setAttribute("stroke-dasharray", "1 2");
    mark.append(path);
    tick.append(mark);
    for (const l of r.lines) {
      const line = add(el, "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${p.size}px`, transform: "translateZ(1px)"}, l.text);
      line.dataset.read = `step-${i}`;
    }
    return {el, lit, sheen, ring, tick, path, at: r.at};
  });

  tl.fromTo(rig, {rotationY: -7, rotationX: 4}, {rotationY: 5, rotationX: 1.5, duration: b - a, ease: "sine.inOut"}, a);
  rows.forEach((r, i) => {
    const on = a + 0.07 * i;
    tl.fromTo(r.el, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, on);
    tl.fromTo(r.el, {rotationX: -64 * p.side, z: -360, y: 170 * p.side}, {rotationX: 0, z: 0, y: 0, duration: 0.42, ease: "back.out(1.2)"}, on);
    // The mark falls from the viewer's side and the row gives way under it.
    tl.fromTo(r.tick, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, r.at - 0.18);
    tl.fromTo(r.tick, {z: 380, rotationY: -80, rotationZ: -30}, {z: 9, rotationY: 0, rotationZ: 0, duration: 0.18, ease: "power2.in"}, r.at - 0.18);
    tl.fromTo(r.path, {strokeDashoffset: 1}, {strokeDashoffset: 0, duration: 0.2, ease: "power2.out"}, r.at - 0.02);
    tl.fromTo(r.lit, {opacity: 0}, {opacity: 1, duration: 0.16, ease: "power2.out"}, r.at);
    tl.fromTo(r.ring, {opacity: 0}, {opacity: 0.9, duration: 0.02}, r.at);
    tl.fromTo(r.ring, {scale: 0.9, opacity: 0.9}, {scale: 1.75, opacity: 0, duration: 0.38, ease: "power2.out", immediateRender: false}, r.at + 0.02);
    tl.fromTo(r.el, {z: 0, rotationY: 0}, {z: -46, rotationY: -5, duration: 0.07, ease: "power2.out", immediateRender: false}, r.at);
    tl.fromTo(r.el, {z: -46, rotationY: -5}, {z: 0, rotationY: 0, duration: 0.34, ease: "back.out(2)", immediateRender: false}, r.at + 0.07);
    tl.fromTo(r.sheen, {left: "-50%"}, {left: "130%", duration: 0.7, ease: "power1.inOut"}, r.at + 0.02);
  });
  // What goes 900 px away shrinks toward the vanishing point, and the face is on that way: this keeps it over its own center.
  const still = {x: (p.center.x - 540) * 900 / 1500, y: (p.center.y - p.eye) * 900 / 1500};
  if (b > p.leave) {
    tl.fromTo(rig, {x: 0, y: 0, z: 0}, {x: still.x, y: still.y + 50 * p.side, z: -900, duration: b - p.leave, ease: "power3.in", immediateRender: false}, p.leave);
    tl.fromTo(root, {opacity: 1}, {opacity: 0, duration: (b - p.leave) * 0.6, ease: "power2.in", immediateRender: false}, p.leave + (b - p.leave) * 0.4);
  }
};
