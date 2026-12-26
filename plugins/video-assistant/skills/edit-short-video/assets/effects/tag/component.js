// tag: a term, a name or a price written on tape, on a note or on a price tag that swings. Placed by scripts/effects.py.
(window.effects = window.effects || {})["tag"] = function (id, p, tl) {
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
  const {start: a, end: b, leave, kind, box, size, tilt, ready} = p;
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-face", p.tone === "accent" ? "var(--accent)" : "var(--light)");
  root.style.setProperty("--fx-text", p.tone === "accent" ? "var(--on-accent)" : "var(--bg)");
  root.style.perspectiveOrigin = `${p.eye.x}px ${p.eye.y}px`;
  // What the object turns around: the pin of the string, the tape of the note, its own middle.
  const pivot = kind === "price" ? p.pin : {x: box.x + box.w / 2, y: kind === "paper" ? box.y : box.y + box.h / 2};
  const hang = add(root, "hang", {left: `${pivot.x}px`, top: `${pivot.y}px`, width: 0, height: 0});
  const body = add(hang, `body ${kind}`, {left: `${box.x - pivot.x}px`, top: `${box.y - pivot.y}px`, width: `${box.w}px`, height: `${box.h}px`});
  const teeth = 9, tooth = Math.min(12, box.h / teeth), zig = [];
  if (kind === "tape") {
    for (let i = 0; i <= teeth; i++) zig.push(`${i % 2 ? tooth : 0}px ${(100 * i / teeth).toFixed(1)}%`);
    for (let i = teeth; i >= 0; i--) zig.push(`calc(100% - ${i % 2 ? 0 : tooth}px) ${(100 * i / teeth).toFixed(1)}%`);
  }
  const nose = p.nose || 0;
  const shape = {tape: `polygon(${zig.join(",")})`, paper: "polygon(0 0,100% 0,100% calc(100% - 34px),calc(100% - 34px) 100%,0 100%)",
    price: `polygon(${nose * 0.55}px 0,100% 0,100% 100%,${nose * 0.55}px 100%,0 72%,0 28%)`}[kind];
  root.style.setProperty("--fx-shape", shape);
  // Tape is uncovered as the roll goes: everything on it is in one sheet that is cut at its moving edge.
  const sheet = kind === "tape" ? add(body, "", {inset: 0}) : body;
  const cast = add(sheet, "cast", {inset: "8px", transform: `translate3d(${kind === "tape" ? 5 : 16}px,${kind === "tape" ? 10 : 34}px,-40px)`, opacity: kind === "tape" ? 0.4 : 0.55});
  for (let z = p.depth; z > 0; z -= 2) add(sheet, "thick", {transform: `translateZ(${-z}px)`});
  const front = add(sheet, "front", {});
  if (kind === "tape") for (const at of [17, 46, 83]) add(front, "crease", {left: `${at}%`, transform: `rotate(${at % 7 - 3}deg)`});
  const sheen = add(front, "sheen", {});
  if (kind === "paper") {
    // The corner that lifts, and the bit of tape that holds the note.
    add(front, "", {right: 0, bottom: 0, width: "34px", height: "34px", background: "linear-gradient(135deg,color-mix(in srgb,var(--fx-face) 70%,#fff),color-mix(in srgb,var(--fx-face) 62%,#000))", clipPath: "polygon(0 0,100% 0,0 100%)"});
    add(body, "hold", {left: `${box.w / 2 - 74}px`, top: "-22px", width: "148px", height: "44px", transform: "translateZ(2px) rotate(-2deg)"});
  }
  if (kind === "price") {
    const hole = {x: nose * 0.55, y: box.h / 2}, r = nose * 0.17;
    add(body, "hole", {left: `${hole.x - r}px`, top: `${hole.y - r}px`, width: `${2 * r}px`, height: `${2 * r}px`, transform: "translateZ(1px)"});
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const x = hole.x + box.x - pivot.x, y = hole.y + box.y - pivot.y;
    for (const [cls, bend] of [["cord", -16], ["twist", -16], ["cord", 13], ["twist", 13]]) {
      const cord = document.createElementNS("http://www.w3.org/2000/svg", "path");
      cord.setAttribute("class", cls);
      cord.setAttribute("d", `M0 0Q${x / 2 + bend} ${y / 2 + bend} ${x} ${y}`);
      svg.append(cord);
    }
    hang.append(svg);
    add(hang, "pin", {left: "-17px", top: "-17px", width: "34px", height: "34px", transform: "translateZ(8px)"});
  }
  for (const l of p.lines) add(sheet, "line", {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${size}px`, transform: "translateZ(1px)"}, l.text).dataset.read = "tag";

  tl.fromTo(sheen, {left: "-40%"}, {left: "130%", duration: 0.9, ease: "power1.inOut"}, ready);
  if (kind === "tape") {
    // It is pressed on from one end to the other, and the roll goes away with the rest.
    const wide = 58, roll = add(body, "roll", {left: 0, top: "-8px", width: `${wide}px`, height: `${box.h + 16}px`, transform: "translateZ(12px)"});
    tl.fromTo(hang, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.02}, a);
    tl.fromTo(hang, {rotation: tilt}, {rotation: tilt, duration: b - a}, a);
    tl.fromTo(sheet, {clipPath: `inset(-80px ${box.w}px -80px -80px)`}, {clipPath: "inset(-80px 0px -80px -80px)", duration: ready - a - 0.06, ease: "power2.inOut"}, a + 0.02);
    tl.fromTo(sheet, {clipPath: "inset(-80px 0px -80px -80px)"}, {clipPath: "inset(-80px -80px -80px -80px)", duration: 0.01, immediateRender: false}, ready - 0.03);
    tl.fromTo(roll, {x: -wide / 2}, {x: box.w - wide / 2, duration: ready - a - 0.06, ease: "power2.inOut"}, a + 0.02);
    tl.fromTo(roll, {y: 0, opacity: 1}, {y: -160 * p.away, opacity: 0, duration: 0.16, ease: "power2.in", immediateRender: false}, ready - 0.04);
  } else if (kind === "paper") {
    tl.fromTo(hang, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.04}, a);
    tl.fromTo(hang, {z: 520, y: -60, rotationX: 48, rotation: tilt - 13}, {z: 0, y: 0, rotationX: 0, rotation: tilt, duration: ready - a - 0.14, ease: "power3.in"}, a);
    tl.fromTo(hang, {rotationX: 0}, {rotationX: 13, duration: 0.1, ease: "power2.out", immediateRender: false}, ready - 0.14);
    tl.fromTo(hang, {rotationX: 13}, {rotationX: 0, duration: 0.5, ease: "back.out(2)", immediateRender: false}, ready - 0.04);
  } else {
    tl.fromTo(hang, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.04}, a);
    tl.fromTo(hang, {y: -420, z: 160}, {y: 0, z: 0, duration: ready - a - 0.12, ease: "power3.out"}, a);
    // It swings from the pin and comes to rest, always the same way.
    let last = tilt - 24, t = a;
    for (const [to, time] of [[tilt + 11, 0.32], [tilt - 6, 0.36], [tilt + 3, 0.4], [tilt, 0.44]]) {
      tl.fromTo(hang, {rotation: last}, {rotation: to, duration: time, ease: "sine.inOut", immediateRender: t === a}, t);
      last = to;
      t += time;
    }
  }
  tl.fromTo(body, {rotationY: -7}, {rotationY: 6, duration: b - a, ease: "sine.inOut"}, a);
  if (b > leave) tl.fromTo(root, {opacity: 1, y: 0}, {opacity: 0, y: 40 * p.away, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
