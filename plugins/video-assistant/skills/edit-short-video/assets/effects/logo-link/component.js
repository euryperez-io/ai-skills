// logo-link: the logos of two or more brands arrive as solid cards around the speaker and a lit cable joins them behind the head. Placed by scripts/effects.py.
(window.effects = window.effects || {})["logo-link"] = function (id, p, tl) {
  const back = document.getElementById(id), front = document.getElementById(`${id}-front`);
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
  const {start: a, end: b, linked, leave, w} = p;
  for (const root of [back, front]) root.style.setProperty("--fx-weight", p.weight);
  front.style.perspectiveOrigin = `${p.head.x}px ${p.head.y}px`;
  const dim = add(back, "dim", {background: `radial-gradient(900px 900px at ${p.head.x}px ${p.head.y}px,rgba(var(--bg-rgb),.28),rgba(var(--bg-rgb),.62))`});

  // The cable goes from card to card, behind the speaker, and hangs a little.
  const from = p.cards.map(c => [c.x + w / 2, c.y + w * 0.46]);
  const route = from.map(([x, y], i) => i ? `Q${(from[i - 1][0] + x) / 2} ${Math.max(from[i - 1][1], y) + 46} ${x} ${y}` : `M${x} ${y}`).join(" ");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 1080 1920");
  back.append(svg);
  const cable = ["halo", "cord", "core", "shine", "pulse"].map(cls => {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("class", cls);
    path.setAttribute("d", route);
    path.setAttribute("pathLength", "100");
    path.setAttribute("stroke-dasharray", cls === "pulse" ? "5 200" : "100 200");
    svg.append(path);
    return path;
  });
  const pulse = cable.pop();

  const files = [...front.querySelectorAll("img")];
  const cards = p.cards.map((c, i) => {
    const el = add(front, `card ${c.base}`, {left: `${c.x}px`, top: `${c.y}px`, width: `${w}px`, height: `${p.h}px`});
    const side = c.base === "light" ? "color-mix(in srgb,var(--light) 74%,#000)" : "color-mix(in srgb,var(--mid) 70%,#000)";
    add(el, "cast", {transform: "translate3d(12px,34px,-50px)"});
    for (let z = p.depth; z > 0; z -= 2) add(el, "thick", {background: `color-mix(in srgb,${side} ${Math.round(100 - 45 * z / p.depth)}%,#000)`, transform: `translateZ(${-z}px)`});
    add(el, "front", {});
    // The logo is the brand's own file: nothing tints it and no light goes over it.
    const mark = p.marks[i], logo = files[i];
    Object.assign(logo.style, {left: `${mark.x - c.x}px`, top: `${mark.y - c.y}px`, width: `${mark.w}px`, height: `${mark.h}px`, transform: "translateZ(1px)"});
    el.append(logo);
    add(el, "line", {left: `${c.left}px`, top: `${c.top}px`, fontSize: `${p.size}px`, transform: "translateZ(1px)"}, c.text).dataset.read = `name-${i}`;
    return {el, ...c};
  });

  tl.fromTo(dim, {opacity: 0}, {opacity: 1, duration: 0.35, ease: "power2.out"}, a);
  cards.forEach((c, i) => {
    const out = c.side || 0, up = out ? 0 : -1;
    tl.fromTo(c.el, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.05}, c.at - 0.3);
    tl.fromTo(c.el, {x: 420 * out, y: 300 * up, z: -300, rotationY: 70 * out, rotationX: 60 * up}, {x: 0, y: 0, z: 0, rotationY: -9 * out, rotationX: 0, duration: 0.42, ease: "back.out(1.3)"}, c.at - 0.3);
    tl.fromTo(c.el, {rotationY: -9 * out}, {rotationY: 7 * out, duration: b - c.at - 0.12, ease: "sine.inOut", immediateRender: false}, c.at + 0.12);
    // The cable pulls each card towards the speaker when it catches it.
    const caught = linked - 0.32 + 0.32 * i / (cards.length - 1);
    tl.fromTo(c.el, {x: 0, z: 0}, {x: -16 * out, z: 50, duration: 0.09, ease: "power2.out", immediateRender: false}, Math.max(caught, c.at + 0.13));
    tl.fromTo(c.el, {x: -16 * out, z: 50}, {x: 0, z: 0, duration: 0.3, ease: "back.out(2)", immediateRender: false}, Math.max(caught, c.at + 0.13) + 0.09);
  });
  tl.fromTo(cable, {strokeDashoffset: 100.5}, {strokeDashoffset: 0, duration: 0.34, ease: "power1.inOut"}, linked - 0.34);
  tl.fromTo(svg, {autoAlpha: 0}, {autoAlpha: 1, duration: 0.02}, linked - 0.34);
  tl.fromTo(pulse, {strokeDashoffset: 6}, {strokeDashoffset: -101, duration: 0.7, ease: "power1.inOut"}, linked + 0.05);
  if (b - linked > 1.9) tl.fromTo(pulse, {strokeDashoffset: 6}, {strokeDashoffset: -101, duration: 0.8, ease: "power1.inOut", immediateRender: false}, linked + 1);
  if (b > leave) {
    tl.fromTo([dim, svg], {opacity: 1}, {opacity: 0, duration: b - leave, ease: "power2.in", immediateRender: false}, leave);
    cards.forEach(c => tl.fromTo(c.el, {autoAlpha: 1, y: 0, z: 0}, {autoAlpha: 0, y: -40, z: -500, duration: b - leave, ease: "power3.in", immediateRender: false}, leave));
  }
};
