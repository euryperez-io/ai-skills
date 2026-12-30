// receipt: a strip of paper that unrolls line by line and a total, added up by the script, that drops on it. Placed by scripts/effects.py.
(window.effects = window.effects || {})["receipt"] = function (id, p, tl) {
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
  const {start: a, end: b, leave, box, band} = p;
  const at = r => ({left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px`});
  const write = (parent, l, group) => {
    add(parent, l.font === "text" ? "line plain" : "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`, transform: "translateZ(1px)"}, l.text).dataset.read = group;
  };
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-weight-text", p.weightText);
  if (p.covers === "frame") {
    root.classList.add("full");
    add(root, "lamp", {left: "-20%", top: `${p.eye.y - 900}px`});
  }
  root.style.perspectiveOrigin = `${p.eye.x}px ${p.eye.y}px`;
  const rig = add(root, "rig", {transformOrigin: `${p.eye.x}px ${p.eye.y}px`});
  const hang = add(rig, "hang", {...at(box), transformOrigin: "50% 0"});
  const paper = {x: 0, y: p.bar / 2, w: box.w, h: p.rolls[0].h};
  const cast = add(hang, "cast", {...at(paper), transform: "translate3d(16px,30px,-46px)"});
  const strip = add(hang, "strip", at(paper));
  const sheet = add(strip, "sheet", {height: `${box.h}px`});
  for (const l of p.head) write(sheet, l, l.group);
  for (const y of p.rules) add(sheet, "rule", {top: `${y}px`, left: `${p.pad}px`, right: `${p.pad}px`});
  p.items.forEach((item, i) => {
    add(sheet, "dots", at(item.dots));
    write(sheet, item.name, `item-${i}`);
    write(sheet, item.amount, `item-${i}`);
  });
  const roll = add(hang, "roll", {left: "-5px", top: `${paper.y}px`, width: `${box.w + 10}px`, height: `${p.roll}px`});
  add(roll, "under", {transform: "translate3d(4px,16px,-8px)"});
  add(roll, "tube", {});
  const turn = add(add(roll, "wrap", {}), "turn", {});
  const bar = add(hang, "bar", {left: "-18px", top: 0, width: `${box.w + 36}px`, height: `${p.bar}px`});
  for (let z = -10; z <= 14; z += 3) add(bar, z > 11 ? "face" : "side", {transform: `translateZ(${z}px)`});

  tl.fromTo(rig, {rotationY: -6, rotationX: 3}, {rotationY: 4, rotationX: 1, duration: b - a, ease: "sine.inOut"}, a);
  tl.fromTo(hang, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, a);
  tl.fromTo(hang, {rotationX: 62, z: -320, y: 150 * p.side}, {rotationX: 0, z: 0, y: 0, duration: 0.42, ease: "back.out(1.3)"}, a);
  // What is written stays still: the paper opens under it and its roll goes down, thinner each time.
  const far = p.rolls[p.rolls.length - 1].h;
  p.rolls.forEach((r, i) => {
    if (!i) return;
    const h = p.rolls[i - 1].h, move = {duration: r.run, ease: "power2.inOut", immediateRender: i === 1};
    tl.fromTo([strip, cast], {height: h}, {height: r.h, ...move}, r.at);
    tl.fromTo(roll, {y: h - p.roll / 2, scaleY: 1 - 0.3 * h / far}, {y: r.h - p.roll / 2, scaleY: 1 - 0.3 * r.h / far, ...move}, r.at);
    tl.fromTo(turn, {y: -96}, {y: -48, ...move}, r.at);
  });
  const slab = add(hang, "slab", at(band));
  const shade = add(slab, "shade", {transform: "translate3d(5px,14px,-12px)"});
  for (let z = 10; z > 0; z -= 2) add(slab, "edge", {transform: `translateZ(${-z}px)`});
  const sheen = add(add(slab, "front", {}), "sheen", {});
  for (const l of band.lines) write(slab, l, "total");
  const t = p.totalAt;
  tl.fromTo(slab, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, t - 0.16);
  tl.fromTo(slab, {z: 420, rotationZ: -7, rotationX: 26}, {z: 14, rotationZ: 0, rotationX: 0, duration: 0.18, ease: "power2.in"}, t - 0.16);
  tl.fromTo(shade, {opacity: 0.1}, {opacity: 0.62, duration: 0.18, ease: "power2.in"}, t - 0.16);
  tl.fromTo(sheen, {left: "-30%"}, {left: "130%", duration: 0.7, ease: "power1.inOut"}, t + 0.04);
  tl.fromTo(hang, {z: 0, rotationX: 0}, {z: -26, rotationX: -2.2, duration: 0.07, ease: "power2.out", immediateRender: false}, t + 0.02);
  tl.fromTo(hang, {z: -26, rotationX: -2.2}, {z: 0, rotationX: 0, duration: 0.36, ease: "back.out(2)", immediateRender: false}, t + 0.09);
  if (b > leave) tl.fromTo(root, {opacity: 1, y: 0}, {opacity: 0, y: 60 * p.side, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
