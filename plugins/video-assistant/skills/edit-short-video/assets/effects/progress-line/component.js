// progress-line: a light that runs along a groove and lights each stop when it is said. Placed by scripts/effects.py.
(window.effects = window.effects || {})["progress-line"] = function (id, p, tl) {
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
  const {start: a, end: b, leave, box, rail} = p, flat = p.axis === "x";
  const at = r => ({left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px`});
  const along = (from, to, thick) => at(flat ? {x: from, y: rail.cross - thick / 2, w: to - from, h: thick} : {x: rail.cross - thick / 2, y: from, w: thick, h: to - from});
  const round = (c, size) => at({x: (flat ? c : rail.cross) - size / 2, y: (flat ? rail.cross : c) - size / 2, w: size, h: size});
  const write = (parent, l, group) => {
    add(parent, l.font === "text" ? "line note" : "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`, transform: "translateZ(1px)"}, l.text).dataset.read = group;
  };
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-weight-text", p.weightText);
  if (p.covers === "frame") {
    root.classList.add("full");
    add(root, "lamp", {left: "-20%", top: `${p.eye.y - 900}px`});
  }
  root.style.perspectiveOrigin = `${p.eye.x}px ${p.eye.y}px`;
  const rig = add(root, "rig", {transformOrigin: `${p.eye.x}px ${p.eye.y}px`});
  const board = add(rig, "board", at(box));
  add(board, "cast", {transform: "translate3d(10px,32px,-40px)"});
  for (let z = p.depth; z > 0; z -= 2)
    add(board, "thick", {background: `color-mix(in srgb,var(--mid) ${Math.round(64 - 34 * z / p.depth)}%,#000)`, transform: `translateZ(${-z}px)`});
  const sheen = add(add(board, "front", {}), "sheen", {});
  for (const l of p.title) write(board, l, "title");

  add(board, "groove", {...along(rail.from, rail.to, rail.thick), transform: "translateZ(0.5px)"});
  for (const s of p.stops) add(board, "hole", {...round(s.c, rail.hole), transform: "translateZ(0.8px)"});
  const core = rail.thick * 0.56;
  const glow = p.stops.map((s, i) => {
    const el = add(board, "glow", {...along(i ? p.stops[i - 1].c : rail.from + (rail.thick - core) / 2, s.c, core), transformOrigin: flat ? "0 50%" : "50% 0"});
    el.dataset.bar = "";
    return el;
  });
  const spark = add(board, "spark", round(rail.from, rail.thick * 1.5));

  tl.fromTo(rig, {rotationY: -5, rotationX: 3}, {rotationY: 4, rotationX: 1, duration: b - a, ease: "sine.inOut"}, a);
  tl.fromTo(board, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, a);
  tl.fromTo(board, {rotationX: -58 * p.side, z: -360, y: 180 * p.side}, {rotationX: 0, z: 0, y: 0, duration: p.ready - a, ease: "back.out(1.15)"}, a);
  tl.fromTo(sheen, {left: "-40%"}, {left: "130%", duration: 1.1, ease: "power1.inOut"}, a + 0.2);

  const axis = flat ? "x" : "y", scale = flat ? "scaleX" : "scaleY";
  tl.fromTo(spark, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.08}, p.stops[0].at - p.stops[0].run);
  p.stops.forEach((s, i) => {
    const from = s.at - s.run, last = i === p.stops.length - 1;
    // The light arrives at the stop when it is said, never before.
    tl.fromTo(glow[i], {[scale]: 0, z: 1}, {[scale]: 1, z: 1, duration: s.run, ease: "power2.inOut"}, from);
    tl.fromTo(spark, {[axis]: (i ? p.stops[i - 1].c : rail.from) - rail.from, z: 9}, {[axis]: s.c - rail.from, z: 9, duration: s.run, ease: "power2.inOut", immediateRender: !i}, from);
    const stud = add(board, "stud", round(s.c, rail.hole * 0.84));
    for (let z = 10; z > 0; z -= 2) add(stud, "", {background: "color-mix(in srgb,var(--accent) 48%,#000)", transform: `translateZ(${-z}px)`});
    add(stud, last ? "coin last" : "coin", {});
    const ring = add(board, "ring", {...round(s.c, rail.hole), transform: "translateZ(3px)"});
    const name = add(board, "name", {transformOrigin: flat ? `${s.c}px ${rail.cross}px` : `${rail.cross}px ${s.c}px`});
    for (const l of s.lines) write(name, l, `stop-${i}`);
    tl.fromTo(stud, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.03}, s.at - 0.03);
    tl.fromTo(stud, {z: -8, scale: 0.4}, {z: 13, scale: 1, duration: 0.3, ease: "back.out(2.4)"}, s.at - 0.03);
    tl.fromTo(ring, {opacity: 0}, {opacity: 0.9, duration: 0.02}, s.at);
    tl.fromTo(ring, {scale: 0.9, opacity: 0.9}, {scale: last ? 2.4 : 1.8, opacity: 0, duration: 0.42, ease: "power2.out", immediateRender: false}, s.at + 0.02);
    tl.fromTo(name, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.08}, s.at - 0.04);
    tl.fromTo(name, {scale: 0.72, z: -50}, {scale: 1, z: 0, duration: 0.28, ease: "back.out(1.5)"}, s.at - 0.04);
    tl.fromTo(board, {z: 0}, {z: -20, duration: 0.07, ease: "power2.out", immediateRender: false}, s.at);
    tl.fromTo(board, {z: -20}, {z: 0, duration: 0.28, ease: "power2.inOut", immediateRender: false}, s.at + 0.07);
  });
  tl.fromTo(spark, {opacity: 1}, {opacity: 0, duration: 0.25, immediateRender: false}, p.stops[p.stops.length - 1].at + 0.05);
  if (b > leave) tl.fromTo(root, {opacity: 1, y: 0}, {opacity: 0, y: 60 * p.side, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
