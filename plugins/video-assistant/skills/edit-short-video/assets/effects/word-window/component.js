// word-window: a real clip plays inside the letters of a word cut in a plate, and the camera goes out and in through one of them. Placed by scripts/effects.py.
(window.effects = window.effects || {})["word-window"] = function (id, p, tl) {
  const root = document.getElementById(id), [clip] = root.querySelectorAll("video"), NS = "http://www.w3.org/2000/svg";
  root.style.setProperty("--fx-weight", p.weight);
  if (p.plate === "light") root.classList.add("light");
  const make = (parent, tag, set) => {
    const el = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(set)) el.setAttribute(k, v);
    parent.append(el);
    return el;
  };
  Object.assign(clip.style, {left: 0, top: 0, width: `${p.clip.width}px`, height: `${p.clip.height}px`});
  const card = document.createElement("div");
  card.className = "card";
  root.append(card);

  // The plate and what gives it thickness: its shadow on the clip, the wall of the cut and the light on its edge.
  const svg = make(card, "svg", {viewBox: "0 0 1080 1920"}), cut = `M-3000-3000H4080V4920H-3000Z${p.word}`;
  const glow = make(make(svg, "defs", {}), "radialGradient", {id: `${id}-light`, gradientUnits: "userSpaceOnUse", cx: 360, cy: 420, r: 1500});
  make(glow, "stop", {offset: 0, class: "near"});
  make(glow, "stop", {offset: 0.75, class: "far"});
  const plate = (cls, x, y) => make(svg, "path", {d: cut, "fill-rule": "evenodd", class: cls, transform: `translate(${x} ${y})`});
  for (let i = 6; i > 0; i--) plate("cast", p.wall * (0.5 + 0.22 * i), p.wall * (1 + 0.5 * i));
  for (let i = p.wall; i > 0; i -= 2) plate("wall", i * 0.45, i);
  plate("edge", 0, 1.6);
  plate("", 0, 0).setAttribute("fill", `url(#${id}-light)`);

  const lines = p.lines.map(l => {
    const el = document.createElement("div");
    el.className = "line";
    Object.assign(el.style, {left: `${l.left}px`, top: `${l.top}px`, fontSize: `${l.size}px`});
    for (const c of l.text) el.append(Object.assign(document.createElement("span"), {className: "l", textContent: c}));
    el.dataset.read = "line";
    card.append(el);
    return el;
  });

  // How deep the camera is in the letter: 0, the whole word; 1, nothing but the clip. Each step multiplies the size, so the speed looks the same all the way.
  const {start: a, end: b, door, clip: c} = p, F = [(540 - door.x * door.scale) / (1 - door.scale), (960 - door.y * door.scale) / (1 - door.scale)], deep = {k: 1};
  const look = () => {
    const s = door.scale ** deep.k, z = 1 + 0.12 * deep.k;
    card.style.transform = `translate(${F[0] * (1 - s)}px,${F[1] * (1 - s)}px) scale(${s})`;
    card.style.visibility = deep.k > 0.999 ? "hidden" : "visible";
    clip.style.transform = `translate(${c.left - (z - 1) * (540 - c.left)}px,${c.top - (z - 1) * (960 - c.top)}px) scale(${z})`;
  };
  tl.fromTo(deep, {k: 1}, {k: 0, duration: p.out, ease: "power2.inOut", onUpdate: look}, a + p.hold);
  lines.forEach((el, i) => tl.fromTo(el, {opacity: 0, y: 26}, {opacity: 1, y: 0, duration: 0.3, ease: "power3.out"}, p.shown + 0.08 * i));
  if (p.in < b) {
    tl.fromTo(deep, {k: 0}, {k: 1, duration: b - 0.04 - p.in, ease: "power2.in", immediateRender: false, onUpdate: look}, p.in);
    if (lines.length) tl.fromTo(lines, {opacity: 1}, {opacity: 0, duration: 0.14, ease: "none", immediateRender: false}, p.in);
  }
  look();
};
