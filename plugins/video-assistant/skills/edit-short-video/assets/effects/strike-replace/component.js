// strike-replace: an idea on a solid plate is struck out and the one that replaces it lands in front. Placed by scripts/effects.py.
(window.effects = window.effects || {})["strike-replace"] = function (id, p, tl) {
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
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-round", `${p.round}px`);
  root.style.perspectiveOrigin = `540px ${p.eye}px`;
  const rig = add(root, "div", "rig", {transformOrigin: `${p.center.x}px ${p.center.y}px`});

  const plate = (cls, s, side, on) => {
    const el = add(rig, "div", `plate ${cls}`, {left: `${s.x}px`, top: `${s.y}px`, width: `${s.w}px`, height: `${s.h}px`});
    add(el, "div", "cast", {transform: "translate3d(14px,44px,-60px)"});
    for (let z = p.depth; z > 0; z -= 2)
      add(el, "div", "thick", {background: `color-mix(in srgb,${side} ${Math.round(74 - 34 * z / p.depth)}%,#000)`, transform: `translateZ(${-z}px)`});
    const front = add(el, "div", "front", {});
    const sheen = add(front, "div", "sheen", {});
    for (const l of s.lines) {
      const line = add(el, "div", "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${s.size}px`, transform: "translateZ(1px)"}, l.text);
      line.dataset.read = cls;
      if (on) line.dataset.on = on;
    }
    return {el, sheen};
  };
  const old = plate("old", p.old, "var(--mid)");
  const bars = p.old.lines.map(l => {
    const bar = add(old.el, "div", "bar", {left: `${l.left - p.bar}px`, top: `${l.strike - p.bar / 2}px`, width: `${l.width + 2 * p.bar}px`, height: `${p.bar}px`, transform: "translateZ(14px)"});
    add(bar, "i", "", {background: "#000", filter: "blur(7px)", opacity: 0.6, transform: "translate3d(5px,13px,-12px)"});
    for (let z = 8; z > 0; z -= 2) add(bar, "i", "", {background: "color-mix(in srgb,var(--accent) 52%,#000)", transform: `translateZ(${-z}px)`});
    add(bar, "i", "", {background: "linear-gradient(180deg,color-mix(in srgb,var(--accent) 55%,#fff),var(--accent) 42%,color-mix(in srgb,var(--accent) 72%,#000))"});
    return bar;
  });
  const next = plate("new", p.new, "var(--accent)", "accent");

  const {start: a, end: b, strike, replace, landed} = p;
  // It comes from the side away from the face (p.side: 1 below the chin, -1 above the head), so it never crosses it.
  const hit = strike + bars.length * p.stroke;
  // What goes 900 px away shrinks toward the vanishing point, and the face is on that way: this keeps it over its own center.
  const still = {x: (p.center.x - 540) * 900 / 1500, y: (p.center.y - p.eye) * 900 / 1500};
  tl.fromTo(rig, {rotationY: -9, rotationX: 5}, {rotationY: 6, rotationX: 2, duration: b - a, ease: "sine.inOut"}, a);
  tl.fromTo(old.el, {rotationX: -68 * p.side, z: -420, y: 150 * p.side}, {rotationX: 0, z: 0, y: 0, duration: 0.45, ease: "back.out(1.25)"}, a);
  tl.fromTo(old.sheen, {left: "-50%"}, {left: "130%", duration: 0.8, ease: "power1.inOut"}, a + 0.25);
  bars.forEach((bar, i) => tl.fromTo(bar, {scaleX: 0, rotation: -1.6}, {scaleX: 1, rotation: -1.6, duration: p.stroke, ease: "power3.in"}, strike + i * p.stroke));
  tl.fromTo(old.el, {rotationZ: 0, rotationX: 0}, {rotationZ: -1.5, rotationX: 9, duration: 0.08, ease: "power2.out", immediateRender: false}, hit);
  tl.fromTo(old.el, {rotationZ: -1.5, rotationX: 9}, {rotationZ: 0, rotationX: 0, duration: 0.26, ease: "back.out(2)", immediateRender: false}, hit + 0.08);
  if (p.stays)
    tl.fromTo(old.el, {y: 0, scale: 1, filter: "brightness(1) saturate(1)"}, {y: p.back.y, scale: p.back.scale, filter: "brightness(.68) saturate(.75)", duration: landed - replace, ease: "power3.inOut", immediateRender: false}, replace);
  else {
    tl.fromTo(old.el, {z: 0, x: 0, y: 0, rotationX: 0, filter: "brightness(1)"}, {z: -900, ...still, rotationX: -80 * p.side, filter: "brightness(.35)", duration: (landed - replace) * 0.75, ease: "power2.in", immediateRender: false}, replace);
    tl.fromTo(old.el, {autoAlpha: 1}, {autoAlpha: 0, duration: 0.12, immediateRender: false}, replace + (landed - replace) * 0.63);
  }
  tl.fromTo(next.el, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, replace);
  tl.fromTo(next.el, {y: 240 * p.side, z: 300, rotationX: 60 * p.side}, {y: 0, z: 0, rotationX: 0, duration: landed - replace, ease: "back.out(1.15)"}, replace);
  tl.fromTo(next.sheen, {left: "-50%"}, {left: "130%", duration: 0.8, ease: "power1.inOut"}, landed - 0.15);
  tl.fromTo(rig, {x: 0, y: 0, z: 0}, {x: still.x, y: still.y + 50 * p.side, z: -900, duration: b - p.leave, ease: "power3.in", immediateRender: false}, p.leave);
  tl.fromTo(root, {opacity: 1}, {opacity: 0, duration: (b - p.leave) * 0.6, ease: "power2.in", immediateRender: false}, p.leave + (b - p.leave) * 0.4);
};
