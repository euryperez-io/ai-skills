// before-after: a lit curtain goes from one real clip to another of the same thing and stops halfway. Placed by scripts/effects.py.
(window.effects = window.effects || {})["before-after"] = function (id, p, tl) {
  const root = document.getElementById(id), clips = [...root.querySelectorAll("video")];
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
  const px = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, `${v}px`]));
  const {start: a, end: b, leave, box, screen, names, sweep, settle} = p;
  root.style.setProperty("--fx-weight", p.weight);
  root.style.setProperty("--fx-weight-text", p.weightText);
  root.style.perspectiveOrigin = `${box.left + box.width / 2}px ${box.top + box.height / 2}px`;
  const rig = add(root, "rig", px(box));
  add(rig, "cast", {transform: "translate3d(10px,44px,-60px)"});
  for (let z = p.depth; z > 0; z -= 3) add(rig, "thick", {background: `color-mix(in srgb,var(--mid) ${Math.round(70 - 34 * z / p.depth)}%,#000)`, transform: `translateZ(${-z}px)`});
  add(rig, "frame", {});
  const glass = add(rig, "screen", {...px(screen), transform: "translateZ(1px)"});
  const sides = ["first", "second"].map((cls, i) => {
    const side = add(glass, "side", {});
    // The clip is the project's own file, only cropped.
    Object.assign(clips[i].style, px(p.crops[i]));
    side.append(clips[i]);
    const n = names[i], plate = add(side, `name ${cls}`, px(n.plate));
    add(plate, "line", {left: `${n.left}px`, top: `${n.top}px`, fontSize: `${n.size}px`}, n.text).dataset.read = "names";
    return side;
  });
  const sheen = add(add(glass, "shine", {}), "glass", {});
  add(rig, "line small", {left: `${p.source.left}px`, top: `${p.source.top}px`, fontSize: `${p.source.size}px`, transform: "translateZ(1px)"}, p.source.text).dataset.read = "source";

  // The curtain: a rail of light with its grip, and the shadow it leaves on both clips.
  const w = screen.width, h = screen.height, grip = 88;
  const dark = add(glass, "shadow", {left: "-60px", top: 0, height: `${h}px`});
  const curtain = add(rig, "", {left: `${screen.left}px`, top: `${screen.top}px`, width: 0, height: `${h}px`, transformStyle: "preserve-3d"});
  add(curtain, "bar", {left: "-6px", top: "-12px", height: `${h + 24}px`, transform: "translateZ(16px)"});
  const knob = add(curtain, "knob", {left: `${-grip / 2}px`, top: `${h * p.grip - grip / 2}px`, width: `${grip}px`, height: `${grip}px`, transform: "translateZ(28px)"});
  const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg"), arrows = document.createElementNS(NS, "path");
  svg.setAttribute("viewBox", "0 0 88 88");
  Object.assign(svg.style, {left: 0, top: 0, width: `${grip}px`, height: `${grip}px`});
  arrows.setAttribute("d", "M32 28L17 44L32 60M56 28L71 44L56 60");
  svg.append(arrows);
  knob.append(svg);

  const go = (from, to, at, time, ease, first) => {
    const more = {duration: time, ease, immediateRender: !!first};
    tl.fromTo(sides[1], {clipPath: `inset(0% 0% 0% ${from}%)`}, {clipPath: `inset(0% 0% 0% ${to}%)`, ...more}, at);
    tl.fromTo([curtain, dark], {x: w * from / 100}, {x: w * to / 100, ...more}, at);
  };
  go(100, p.far, sweep, settle.from - sweep, "power2.inOut", true);
  go(p.far, 50, settle.from, settle.until - settle.from, "back.out(1.1)");
  tl.fromTo([curtain, dark], {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, sweep - 0.12);
  tl.fromTo(rig, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, a);
  tl.fromTo(rig, {y: 260, z: -420, rotationX: -34}, {y: 0, z: 0, rotationX: 0, duration: 0.4, ease: "back.out(1.15)"}, a);
  tl.fromTo(rig, {rotationY: -4}, {rotationY: 3, duration: b - a, ease: "sine.inOut"}, a);
  tl.fromTo(sheen, {left: "-40%"}, {left: "130%", duration: b - a, ease: "none"}, a);
  if (b > leave) tl.fromTo(root, {opacity: 1}, {opacity: 0, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
};
