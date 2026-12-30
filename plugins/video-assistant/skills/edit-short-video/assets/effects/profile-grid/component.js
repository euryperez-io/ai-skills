// profile-grid: the real covers of a profile on a wall, the last one dropping into its place, and the call on a plate. Placed by scripts/effects.py.
(window.effects = window.effects || {})["profile-grid"] = function (id, p, tl) {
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
  const {start: a, end: b, leave, land, plate} = p, full = p.covers === "frame", pictures = [...root.querySelectorAll("img")];
  const at = r => ({left: `${r.x}px`, top: `${r.y}px`, width: `${r.w}px`, height: `${r.h}px`});
  root.style.setProperty("--fx-weight", p.weight);
  if (full) {
    root.classList.add("full");
    add(root, "lamp", {left: "-20%", top: `${p.eye.y - 900}px`});
  }
  root.style.perspectiveOrigin = `${p.eye.x}px ${p.eye.y}px`;
  const rig = add(root, "rig", {transformOrigin: `${p.eye.x}px ${p.eye.y}px`});
  const wall = add(rig, "wall", {});
  const slot = add(wall, "slot", at(p.wall[0])), lit = add(slot, "lit", {});

  const cards = p.wall.map((r, i) => {
    const card = add(wall, "card", at(r));
    const under = add(card, "under", {transform: "translate3d(5px,16px,-14px)"});
    for (let z = 10; z > 0; z -= 2) add(card, "side", {transform: `translateZ(${-z}px)`});
    const face = add(card, "face", {});
    face.append(pictures[i]);
    add(card, "rim", {transform: "translateZ(0.5px)"});
    return {card, under, face};
  });
  const last = cards[0], sheen = add(last.face, "sheen", {}), ring = add(last.card, "ring", {transform: "translateZ(1px)"});

  tl.fromTo(rig, {rotationY: -7, rotationX: 5}, {rotationY: 3, rotationX: 1, duration: b - a, ease: "sine.inOut"}, a);
  if (full) tl.fromTo(wall, {y: -p.scroll}, {y: 0, duration: land - a - 0.1, ease: "power3.out"}, a);
  else {
    tl.fromTo(slot, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.2}, a);
    cards.slice(1).forEach(({card}, i) => {
      tl.fromTo(card, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, a + 0.06 * i);
      tl.fromTo(card, {rotationX: -60 * p.side, z: -320, y: 150 * p.side}, {rotationX: 0, z: 0, y: 0, duration: 0.4, ease: "back.out(1.2)"}, a + 0.06 * i);
    });
  }
  // The place of the last cover waits lit; the cover drops into it from the viewer's side and the wall gives way.
  tl.fromTo(lit, {opacity: 0.35}, {opacity: 1, duration: land - 0.24 - a, ease: "sine.inOut"}, a);
  tl.fromTo(last.card, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, land - 0.24);
  tl.fromTo(last.card, {z: 520, rotationZ: -9, rotationX: 24, y: -60}, {z: 16, rotationZ: 0, rotationX: 0, y: 0, duration: 0.24, ease: "power2.in"}, land - 0.24);
  tl.fromTo(last.under, {opacity: 0.1}, {opacity: 0.6, duration: 0.24, ease: "power2.in"}, land - 0.24);
  tl.fromTo(sheen, {left: "-50%"}, {left: "140%", duration: 0.8, ease: "power1.inOut"}, land + 0.02);
  tl.fromTo(ring, {opacity: 0}, {opacity: 1, duration: 0.12}, land - 0.12);
  tl.fromTo(wall, {z: 0}, {z: -34, duration: 0.07, ease: "power2.out", immediateRender: false}, land);
  tl.fromTo(wall, {z: -34}, {z: 0, duration: 0.34, ease: "back.out(2)", immediateRender: false}, land + 0.07);

  if (full) {
    // The row under the call goes dark when the call comes up, so that nothing is half read around it.
    add(root, "fade", {top: `${plate.y - 190}px`});
    tl.fromTo(add(root, "hush", {top: `${plate.y - 100}px`}), {opacity: 0}, {opacity: 1, duration: 0.3, ease: "power1.out"}, p.at);
  }
  const base = add(root, "rig", {transformOrigin: `540px ${plate.y + plate.h / 2}px`});
  const slab = add(base, "slab", at(plate));
  add(slab, "under", {transform: "translate3d(8px,26px,-24px)"});
  for (let z = 22; z > 0; z -= 2) add(slab, "edge", {transform: `translateZ(${-z}px)`});
  const light = add(add(slab, "front", {}), "sheen", {});
  for (const l of plate.lines) add(slab, "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${plate.size}px`, transform: "translateZ(1px)"}, l.text).dataset.read = "call";
  tl.fromTo(base, {rotationY: -4}, {rotationY: 4, duration: b - p.at, ease: "sine.inOut"}, p.at);
  tl.fromTo(slab, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, p.at);
  tl.fromTo(slab, {rotationX: -70, z: -300, y: 170}, {rotationX: 0, z: 0, y: 0, duration: 0.4, ease: "back.out(1.4)"}, p.at);
  tl.fromTo(light, {left: "-30%"}, {left: "130%", duration: 0.9, ease: "power1.inOut"}, p.at + 0.3);
  if (b > leave) tl.fromTo(root, {opacity: 1, y: 0}, {opacity: 0, y: 60 * p.side, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
