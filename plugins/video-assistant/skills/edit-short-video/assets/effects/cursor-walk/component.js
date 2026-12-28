// cursor-walk: a cursor that presses the controls of a real page, shown with its screenshots. Placed by scripts/effects.py.
(window.effects = window.effects || {})["cursor-walk"] = function (id, p, tl) {
  const root = document.getElementById(id), shots = [...root.querySelectorAll("img")], {start: a, end: b, box, bar, scale} = p, NS = "http://www.w3.org/2000/svg";
  root.style.setProperty("--fx-weight", p.weight);
  const add = (parent, cls, css = {}) => { const el = document.createElement("div"); el.className = cls; Object.assign(el.style, css); parent.append(el); return el; };
  const px = o => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, `${v}px`]));
  add(root, "room");
  const win = add(root, "window", px({left: box.x, top: box.y, width: box.w, height: box.h}));
  add(win, "cast", {transform: "translate3d(14px,46px,-60px)"});
  for (let z = 22; z > 0; z -= 3) add(win, "thick", {transform: `translateZ(${-z}px)`});
  const face = add(win, "face");
  [0, 1, 2].forEach(i => add(face, "dot", px({left: 30 + 30 * i, top: bar / 2 - 8})));
  if (p.address) {
    const l = add(face, "line", {...px({left: p.address.left, top: p.address.top}), fontSize: `${p.address.size}px`});
    for (const c of p.address.text) l.append(Object.assign(document.createElement("span"), {className: "l", textContent: c}));
    l.dataset.read = "address";
  }
  const view = add(face, "view", px({left: 0, top: bar, width: box.w, height: box.h - bar})), zoom = add(view, "zoom"), page = add(zoom, "page");
  shots.forEach((img, i) => {
    // The screenshots are the project's own files, only scaled: each one is the page as it was after the click before it.
    img.style.width = `${p.width * scale}px`;
    page.append(img);
    if (i) {
      tl.fromTo(img, {opacity: 0}, {opacity: 1, duration: 0.001, ease: "none"}, p.clicks[i - 1].at + 0.033);
    }
  });
  const shade = add(view, "shade", {opacity: 0});

  const presses = p.clicks.map(c => add(root, "press", {left: `${c.x - 60}px`, top: `${c.y - 60}px`, opacity: 0}));
  const cursor = document.createElementNS(NS, "svg");
  cursor.setAttribute("viewBox", "0 0 44 64");
  const arrow = "M4 3L4 50L15.5 39.5L23 57L31.5 53.4L24 36.5L39.5 36.5Z";
  for (const [cls, move] of [["tail", 7], ["tail", 5], ["tail", 3], ["arrow", 0]]) {
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", arrow);
    path.setAttribute("class", cls);
    path.setAttribute("transform", `translate(${move * 0.6} ${move})`);
    cursor.append(path);
  }
  root.append(cursor);

  tl.fromTo(win, {y: 900, rotationX: 26}, {y: 0, rotationX: 0, duration: 0.55, ease: "power3.out"}, a);
  tl.fromTo(cursor, {opacity: 0}, {opacity: 1, duration: 0.12, ease: "none"}, p.path[0].from);
  p.path.forEach((m, i) => {
    const more = {duration: m.until - m.from, immediateRender: !i};
    tl.fromTo(cursor, {x: m.x0 - 6}, {x: m.x1 - 6, ease: "sine.inOut", ...more}, m.from);
    tl.fromTo(cursor, {y: m.y0 - 5}, {y: m.y1 - 5, ease: "power2.inOut", ...more}, m.from);
    if (m.scroll0 !== m.scroll1) tl.fromTo(page, {y: -m.scroll0}, {y: -m.scroll1, ease: "power2.inOut", ...more, immediateRender: false}, m.from);
  });
  p.clicks.forEach((c, i) => {
    tl.fromTo(cursor, {scale: 1}, {scale: 0.8, duration: 0.07, ease: "none", immediateRender: false}, c.at - 0.07);
    tl.fromTo(cursor, {scale: 0.8}, {scale: 1, duration: 0.14, ease: "power2.out", immediateRender: false}, c.at + 0.01);
    tl.fromTo(presses[i], {scale: 0.25}, {scale: 1.15, duration: 0.36, ease: "power2.out"}, c.at);
    tl.fromTo(presses[i], {opacity: 0.95}, {opacity: 0, duration: 0.36, ease: "power1.in", immediateRender: false}, c.at);
  });
  if (p.focus) {
    const f = p.focus;
    tl.fromTo(zoom, {scale: 1, x: 0, y: 0}, {scale: f.scale, x: f.x, y: f.y, duration: f.until - f.from, ease: "power2.inOut", immediateRender: false}, f.from);
    tl.fromTo(shade, {opacity: 0}, {opacity: 1, duration: f.until - f.from, ease: "power1.inOut"}, f.from);
    tl.fromTo(cursor, {opacity: 1}, {opacity: 0, duration: 0.18, ease: "none", immediateRender: false}, f.from);
  }
};
