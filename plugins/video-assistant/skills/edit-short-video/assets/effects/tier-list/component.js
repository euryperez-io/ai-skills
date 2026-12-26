// tier-list: things that fly to their level of a board as they are said, with the label that says it is an opinion. Placed by scripts/effects.py.
(window.effects = window.effects || {})["tier-list"] = function (id, p, tl) {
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
  const {start: a, end: b, leave, box} = p;
  const at = r => ({left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px`});
  const write = (parent, l, group) => {
    add(parent, "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`, transform: "translateZ(1px)"}, l.text).dataset.read = group;
  };
  root.style.setProperty("--fx-weight", p.weight);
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
  const front = add(board, "front", {});
  write(board, p.title, "title");
  const sheen = add(front, "sheen", {});

  const rows = p.levels.map(r => {
    const slot = add(board, "slot", {...at(r.slot), transform: "translateZ(0.5px)"});
    const lit = add(slot, "lit", {inset: 0});
    const level = add(board, "level", {...at(r.tile), transform: "translateZ(1px)",
      background: `linear-gradient(180deg,color-mix(in srgb,var(--accent) ${Math.round(r.warm * 0.88)}%,color-mix(in srgb,var(--mid) 82%,#fff)),color-mix(in srgb,var(--accent) ${r.warm}%,var(--mid)) 40%)`});
    write(level, r.name, "levels");
    return {lit, level};
  });
  const label = add(board, "label", {...at(p.label), transform: "translateZ(12px) rotate(2deg)"});
  add(label, "under", {transform: "translate3d(3px,10px,-9px)", opacity: 0.45});
  for (let z = 4; z > 0; z -= 2) add(label, "side", {transform: `translateZ(${-z}px)`});
  add(label, "body", {});
  write(label, p.label.line, "title");

  tl.fromTo(rig, {rotationY: -6, rotationX: 3}, {rotationY: 4, rotationX: 1, duration: b - a, ease: "sine.inOut"}, a);
  tl.fromTo(board, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, a);
  tl.fromTo(board, {rotationX: -58 * p.side, z: -380, y: 190 * p.side}, {rotationX: 0, z: 0, y: 0, duration: p.ready - a, ease: "back.out(1.15)"}, a);
  tl.fromTo(sheen, {left: "-40%"}, {left: "130%", duration: 1.1, ease: "power1.inOut"}, a + 0.2);

  for (const item of p.items) {
    const chip = add(board, "chip", at(item));
    const under = add(chip, "under", {transform: "translate3d(3px,9px,-7px)"});
    for (let z = 6; z > 0; z -= 2) add(chip, "side", {transform: `translateZ(${-z}px)`});
    add(chip, "body", {});
    write(chip, item.line, item.group);
    const {lit, level} = rows[item.level], from = item.at, to = item.at + p.fly;
    // It comes from outside the board, large and turned, and each axis has its own curve: the way is an arc.
    tl.fromTo(chip, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.06}, from);
    tl.fromTo(chip, {x: item.from.x}, {x: 0, duration: p.fly, ease: "power1.inOut"}, from);
    tl.fromTo(chip, {y: item.from.y, z: 300, rotationZ: item.turn, rotationX: 34 * p.side}, {y: 0, z: 9, rotationZ: 0, rotationX: 0, duration: p.fly, ease: "power3.in"}, from);
    tl.fromTo(under, {opacity: 0.12}, {opacity: 0.6, duration: p.fly, ease: "power3.in"}, from);
    tl.fromTo(lit, {opacity: 0}, {opacity: 1, duration: 0.05, immediateRender: from === p.items.find(x => x.level === item.level).at}, to);
    tl.fromTo(lit, {opacity: 1}, {opacity: 0.35, duration: 0.5, ease: "power2.out", immediateRender: false}, to + 0.05);
    tl.fromTo(level, {z: 1}, {z: 16, duration: 0.09, ease: "power2.out", immediateRender: false}, to);
    tl.fromTo(level, {z: 16}, {z: 1, duration: 0.3, ease: "power2.inOut", immediateRender: false}, to + 0.09);
    tl.fromTo(board, {z: 0, rotationX: 0}, {z: -26, rotationX: item.push, duration: 0.07, ease: "power2.out", immediateRender: false}, to);
    tl.fromTo(board, {z: -26, rotationX: item.push}, {z: 0, rotationX: 0, duration: 0.28, ease: "power2.inOut", immediateRender: false}, to + 0.07);
  }
  if (b > leave) tl.fromTo(root, {opacity: 1, y: 0}, {opacity: 0, y: 60 * p.side, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
