#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["numpy", "pillow", "scipy", "mediapipe<0.10.22", "uharfbuzz", "fonttools", "brotli"]
# ///
"""Checks the effects of a project on the frames the video will have, not on their numbers.

Usage: uv run -q check-effect.py <project> [--only <id>]... [--sheet <image.jpg>] [--jobs N]

It takes frames of the whole composition and of versions of it that isolate one thing, and an effect fails when:
- covered: something hides a letter the person has to read (for a word behind the head, more of it than its record allows);
- cut: a letter is cut by the edge of the frame, of a box or of a mask, or is not where it was measured, which means the
  browser drew another font;
- face: the effect covers the speaker's face or hair, unless it takes the whole frame; a soft shadow on them is not covering;
- contrast: a letter does not stand out from what surrounds it: 3 to 1 in large text (24 px bold on a phone, 48 px here)
  and 4.5 to 1 in the rest; the brand's text on its accent passes with the contrast the brand gives it, and it is said;
- zones: a letter to read falls where the app puts its own (outside x 60-1020 and y 210-1400, or in the button column);
- logo: a logo did not load or has the color of its card;
- stroke: the pen's mark is not drawn or cannot be seen over what it crosses;
- clip: one of the two clips of a comparison did not load;
- scale: the columns of a chart are not proportional to their figures from zero;
- cutout: the speaker's cutout jumps, leaves out part of the head or does not match the camera;
- edited: the effect was changed by hand, or effects.json was changed and not placed again.
--sheet writes the frames of every effect with its result, to be looked at: passing does not make an effect good.
Exit code 0 when all pass, 1 when one fails, 2 when something could not be read.
"""
import argparse
import json
import math
import re
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import effects
from effect_scene import (BUTTONS, H, HIDE, LIBRARY, SAFE, W, Faces, Problem, Project, contrast, inject, luminance,
                          records, silhouette, GREEN, only)

LEVELS = (0, 64, 128, 192, 255)
COLORS = [(r, g, b) for r in LEVELS for g in LEVELS for b in LEVELS if max(r, g, b) >= 128 and max(r, g, b) - min(r, g, b) >= 128]
# In an order in which no letter's color is a darker shade of one of its neighbors', as the soft edges of that neighbor are.
COLORS = [COLORS[n * 23 % len(COLORS)] for n in range(len(COLORS))]

# Every letter to read in a flat color of its own, without light, shadow or filters.
PAINT = """
const counts = {};
for (const layer of document.querySelectorAll("[data-effect]")) {
  const own = layer.dataset.part || layer.id;                  // an effect with two layers keeps counting in the second
  let n = counts[own] || 0;
  for (const line of layer.querySelectorAll("[data-read]")) {
    line.style.setProperty("background-image", "none", "important");
    line.style.setProperty("text-shadow", "none", "important");
    for (const l of line.querySelectorAll(".l")) if (l.textContent.trim()) {
      const c = `rgb(${COLORS[n % COLORS.length].join(",")})`;
      l.style.setProperty("color", c, "important");
      l.style.setProperty("-webkit-text-fill-color", c, "important");
      n++;
    }
  }
  counts[own] = n;
}"""
# Only those letters, on black: what they would look like with nothing over them.
ALONE = "[data-effect]{background:#000!important;box-shadow:none!important}[data-part]{background:transparent!important}[data-effect] *{visibility:hidden!important;filter:none!important;mix-blend-mode:normal!important}" \
        "[data-effect] [data-read],[data-effect] [data-read] *{visibility:visible!important}html,body{background:#000!important}"
FLAT = "[data-effect] *{filter:none!important}"
LOOSE = "*{overflow:visible!important;clip-path:none!important;mask:none!important;-webkit-mask:none!important}"
# The render runs the timeline to its end and back before its first frame: a tween that takes its start from what it finds
# then leaves its element hidden in the video, and not in a frame taken on its own.
REHEARSE = 'window.__timelines["main"].progress(1).progress(0);'
BARS = "[data-effect] *{visibility:hidden!important}[data-effect] [data-bar]{visibility:visible!important;background:#0f0!important;box-shadow:none!important}" \
       "html,body{background:#000!important}"


def placed(project):
    """{id: (effect, parameters)} as they are in the page."""
    out = {}
    for name, effect, data in re.findall(r'<div id="([\w-]+)" class="clip fx-[\w-]+" data-effect="([\w-]+)"[^>]*>(?:<video[^>]*></video>)*</div>(?=.*?<script type="application/json" id="\1-values">(.*?)</script>)',
                                         project.html, flags=re.S):
        out[name] = (effect, json.loads(data))
    return out


def letters_of(effect, p):
    """[(group, text, size, baseline)] in the order the component writes them, which is the order of their colors."""
    if effect == "word-behind":
        return [("behind", l["text"], p["size"], l) for l in p["lines"]]
    if effect == "strike-replace":
        return [(k, l["text"], p[k]["size"], l) for k in ("old", "new") for l in p[k]["lines"]]
    if "texts" in p:
        return [(x["group"], x["text"], x["size"], x) for x in p["texts"]]
    rows = [("title", l["text"], p["title"]["size"], l) for l in p["title"]["lines"]]
    rows += [("source", l["text"], p["source"]["size"], l) for l in p["source"]["lines"]]
    for i, bar in enumerate(p["bars"]):
        rows += [(f"label-{i}", l["text"], bar["label"]["size"], l) for l in bar["label"]["lines"]]
        rows.append((f"value-{i}", bar["figure"]["text"], bar["figure"]["size"], bar["figure"]))
    return rows


def letters(effect, p, fonts):
    out = []
    for line, (group, text, size, row) in enumerate(letters_of(effect, p)):
        plain = row["font"] == "text" if "font" in row else group == "source" or group.startswith("label")
        ink, lean = fonts[plain].ink(text), math.sin(math.radians(row.get("tilt") or 0))
        for c in text:
            if c.strip():
                own = fonts[plain].ink(c)
                code = len(out) % len(COLORS)
                out.append({"char": c, "group": group, "line": line, "text": text, "size": size, "baseline": row["baseline"], "wide": (ink[2] - ink[0]) * size, "own": (own[2] - own[0]) * size,
                            "lean": (own[1] + own[3]) * size * abs(lean), "accent": effect == "strike-replace" and group == "new" or row.get("on") == "accent",
                            "code": code, "color": COLORS[code]})
    return out


def codes(shot):
    """For each pixel, the number of the color in COLORS it is painted in, or -1."""
    level = np.rint(shot / 64).astype(np.int16)
    exact = (np.abs(shot.astype(np.int16) - np.minimum(level * 64, 255)) <= 6).all(axis=2)
    table = np.full(125, -1, np.int16)
    for n, c in enumerate(COLORS):
        r, g, b = (LEVELS.index(v) for v in c)
        table[r * 25 + g * 5 + b] = n
    return np.where(exact, table[level[..., 0] * 25 + level[..., 1] * 5 + level[..., 2]], -1)


def find(coded, letter):
    """(rows, columns, mask) of a letter: its color near its line, without the stray pixels of soft edges."""
    top = max(0, int(letter["baseline"] - 1.35 * letter["size"] - 24))
    zone = coded[top:int(letter["baseline"] + 0.55 * letter["size"] + 24)] == letter["code"]
    label, n = ndimage.label(zone, np.ones((3, 3)))
    if not n:
        return None
    sizes, found = np.bincount(label.ravel())[1:], ndimage.find_objects(label)
    body = found[int(sizes.argmax())]
    near = lambda part: all(max(p.start - b.stop, b.start - p.stop) < 0.3 * letter["size"] for p, b in zip(part, body))      # a tilde, a dot
    keep = [i for i, (n, part) in enumerate(zip(sizes, found), 1) if n >= max(6, sizes.max() * 0.04) and near(part)]
    parts = [found[i - 1] for i in keep]
    y0, y1 = min(p[0].start for p in parts), max(p[0].stop for p in parts)
    x0, x1 = min(p[1].start for p in parts), max(p[1].stop for p in parts)
    return top + y0, top + y1, x0, x1, np.isin(label[y0:y1, x0:x1], keep)


def check_text(effect, p, times, frames, brand, fonts, problems, notes):
    said = set()

    def fail(kind, letter, t, text):
        key = (kind, letter["line"])
        if key not in said:
            said.add(key)
            problems.append(f'{kind}: at {t:.2f} s, the "{letter["char"]}" of "{letter["text"]}" {text}')
    listed, worst = letters(effect, p, fonts), {}
    for t in times["read"]:
        reading = [l for l in listed if (w := p["read"].get(l["group"]) or p["read"].get("*")) and w["from"] - 0.02 <= t <= w["until"] + 0.02]
        if not reading:
            continue
        painted, real = frames["painted"][t], frames["real"][t]
        alone, loose = codes(frames["alone"][t]), codes(frames["loose"][t])
        ink = frames["alone"][t].max(axis=2) > 40
        lines = {}
        for letter in reading:
            window = p["read"].get(letter["group"]) or p["read"]["*"]
            free, mine = find(loose, letter), find(alone, letter)
            if not free:
                fail("cut", letter, t, "is not in the frame")
                continue
            y0, y1, x0, x1, shape = free
            left = mine[4].sum() / shape.sum() if mine else 0
            if left < 0.985 or y0 <= 0 or y1 >= H or x0 <= 0 or x1 >= W:
                fail("cut", letter, t, f"loses {max(0, 1 - left):.0%} of its shape" if left < 0.985 else "touches the edge of the frame")
                continue
            y0, y1, x0, x1, shape = mine
            lines.setdefault(letter["line"], []).append((x0, x1, y1, letter))
            seen = (np.abs(painted[y0:y1, x0:x1].astype(np.int16) - letter["color"]).max(axis=2) <= 28) & shape
            share = seen.sum() / shape.sum()
            if share < window["visible"]:
                fail("covered", letter, t, f"is hidden {1 - share:.0%} (it can be up to {1 - window['visible']:.0%})")
            if x0 < SAFE[0] - 4 or x1 > SAFE[2] + 4 or y0 < SAFE[1] - 4 or y1 > SAFE[3] + 4:
                fail("zones", letter, t, f"is at x {x0}-{x1}, y {y0}-{y1}, outside what the app leaves free (x {SAFE[0]}-{SAFE[2]}, y {SAFE[1]}-{SAFE[3]})")
            elif x1 > BUTTONS[0] and y1 > BUTTONS[1]:
                fail("zones", letter, t, "is under the app's buttons")
            if not seen.any():
                continue
            m = 12
            box = slice(max(0, y0 - m), y1 + m), slice(max(0, x0 - m), x1 + m)
            whole = np.zeros(ink[box].shape, bool)
            whole[y0 - box[0].start:y1 - box[0].start, x0 - box[1].start:x1 - box[1].start] = shape
            around = ndimage.binary_dilation(whole, iterations=9) & ~ndimage.binary_dilation(ink[box], iterations=3)
            if not around.any():
                continue
            face, ring = np.median(luminance(real[y0:y1, x0:x1][seen])), luminance(real[box][around])
            ratio = float(np.percentile(contrast(face, ring), 25))
            needed = 3 if letter["size"] >= 48 else 4.5
            if letter["accent"] and brand < 3.6:
                needed = 0.8 * brand
                notes.add(f"the brand's text on its accent has a contrast of {brand:.1f}: it passes because the brand sets it, in letters of {letter['size']} px")
            worst[letter["group"]] = min(worst.get(letter["group"], 99), ratio)
            if ratio < needed:
                fail("contrast", letter, t, f"has a contrast of {ratio:.1f} with what surrounds it, and needs {needed:.1f}")
        for found in lines.values():
            letter = found[0][3]
            wide, high = max(f[1] for f in found) - min(f[0] for f in found), np.median([f[2] for f in found])
            whole = sum(l["line"] == letter["line"] for l in reading) == len(found)
            scale = wide / letter["wide"]
            drift = sum(max(0, max(gap := f[1] - f[0] - f[3]["own"] * scale, -gap) - 2.5 - f[3]["lean"]) for f in found) / sum(f[3]["own"] for f in found)      # 0.01 with the font it was measured in
            if whole and (abs(scale - 1) > 0.05 and abs(wide - letter["wide"]) > 10 or drift > 0.03) or abs(high - letter["baseline"]) > 0.16 * letter["size"] + 12:
                fail("cut", letter, t, "is not as wide or as high as it was measured: the browser is drawing another font")
    return min(worst.values(), default=0)


def gray(shot, contrast=1):
    """What the browser draws with grayscale(1) contrast(contrast)."""
    level = (shot @ np.array([0.2126, 0.7152, 0.0722]) - 127.5) * contrast + 127.5
    return np.repeat(np.clip(level, 0, 255).astype(np.uint8)[..., None], 3, axis=2)


def check_face(p, behind, times, frames, faces, problems):
    if p.get("covers") == "frame":
        return
    for t in times["all"]:
        plain, real = frames["plain"][t], frames["real"][t]
        found = faces.boxes(plain)
        if not found:
            continue
        body = silhouette(frames["body"][t]) if t in frames.get("body", {}) else faces.people(plain)
        x0, top, x1, chin = effects.head(found[0], body)
        zone = np.zeros((H, W), bool)
        zone[top:chin, x0:x1] = body[top:chin, x0:x1]
        if behind:                                              # the soft edge of the cutout lets the new background through
            zone = ndimage.binary_erosion(zone, iterations=5)
        if p.get("speaker") == "gray":                          # an effect that takes the color out of the speaker: what is left has to be them
            full = p["start"] + 0.3 <= t <= p["leave"]
            if full and np.ptp(real.astype(np.int16), axis=2)[zone].mean() > 12:
                problems.append(f"face: at {t:.2f} s the speaker should be in black and white and is not")
                return
            plain, real = gray(plain, p["contrast"] if full else 1), gray(real)
        left = (real + 4.0) / (plain + 4.0)                         # what is left of each channel: a soft shadow takes as much from all
        shadow = (left.min(axis=2) > 0.55) & (left.max(axis=2) < 1.02) & (np.ptp(left, axis=2) < 0.14)
        changed = (np.abs(real.astype(np.int16) - plain).max(axis=2) > 26) & zone & ~shadow
        share = changed.sum() / max(1, zone.sum())
        if share > 0.002:
            problems.append(f"face: at {t:.2f} s it covers {share:.1%} of the speaker's face or hair")
            return


def check_bars(p, shot, problems):
    heights = []
    for bar in p["bars"]:
        middle = round(p["box"]["x"] + bar["x"] + p["barWidth"] / 2)
        column = shot[:, middle, 1] > 200
        heights.append(int(column.sum()))
    tallest = max(range(len(heights)), key=lambda i: p["bars"][i]["value"])
    for bar, height in zip(p["bars"], heights):
        right = heights[tallest] * bar["value"] / p["bars"][tallest]["value"]
        if abs(height - right) > max(2, 0.01 * heights[tallest]):
            problems.append(f'scale: the column of {bar["figure"]["text"]} is {height} px tall and its figure asks for {right:.0f}')


def check_marks(p, times, frames, problems):
    """A logo that did not load, or that has the color of its card, cannot be seen."""
    for mark, card in zip(p["marks"], p["cards"]):
        t = min(times["read"], key=lambda t: abs(t - (p["linked"] + p["leave"]) / 2))
        area = luminance(frames["real"][t][mark["y"]:mark["y"] + mark["h"], mark["x"]:mark["x"] + mark["w"]])
        stands = contrast(area, np.median(luminance(frames["real"][t][mark["y"] - 8:mark["y"] - 3, mark["x"]:mark["x"] + mark["w"]]))) >= 2
        if stands.mean() < 0.03:
            problems.append(f'logo: the one of {mark["name"]} cannot be seen on its {card["base"]} card: use the other "base", or the version of the logo made for it')


def check_stroke(p, times, frames, problems):
    """The ink has to be seen over what it crosses, and what it marks has to be as clear as before."""
    x, y, w, h = p["marks"]["on"]
    points = np.array([q[:2] for s in p["strokes"] for q in s["points"]])
    rows, cols = points.round().astype(int).T[::-1].clip(0, [[H - 1], [W - 1]])
    for t in [t for t in times["all"] if p["marks"]["from"] <= t <= p["leave"]]:
        plain, real = frames["plain"][t].astype(np.int16), frames["real"][t].astype(np.int16)
        away = np.abs(real - plain).max(axis=2)
        if (away[rows, cols] > 40).mean() < 0.85:
            problems.append(f"stroke: at {t:.2f} s only {(away[rows, cols] > 40).mean():.0%} of the mark can be seen")
            return
        inside = away[y + 2:y + h - 2, x + 2:x + w - 2] > 40
        if inside.mean() > 0.03:
            problems.append(f"covered: at {t:.2f} s the mark hides {inside.mean():.0%} of what it points at")
            return


def check_clips(p, times, frames, problems):
    """Both clips have to be there: one that did not load leaves its half in black."""
    t, box, screen = times["read"][-1], p["box"], p["screen"]
    x, y, w, h = (round(n) for n in (box["left"] + screen["left"], box["top"] + screen["top"], screen["width"], screen["height"]))
    for name, x0 in (("first", x + 30), ("second", x + w // 2 + 60)):
        half = frames["real"][t][y + 30:y + h - 130, x0:x0 + w // 2 - 90]
        if half.std() < 6:
            problems.append(f"clip: the {name} one cannot be seen at {t:.2f} s: its half is a flat color")


def sheet(path, rows):
    cells = []
    for name, shots, problems in rows:
        images = [Image.fromarray(s).resize((270, 480)) for s in shots]
        line = Image.new("RGB", (270 * 8, 480 + 34), (20, 20, 20))
        for i, image in enumerate(images[:8]):
            line.paste(image, (270 * i, 34))
        ImageDraw.Draw(line).text((8, 6), f"{name}: " + ("passes" if not problems else "; ".join(problems))[:230], fill=(120, 230, 140) if not problems else (255, 120, 110), font_size=18)
        cells.append(np.asarray(line))
    Image.fromarray(np.concatenate(cells)).save(path, quality=88)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--sheet")
    ap.add_argument("--jobs", type=int, default=2, help="browsers at the same time")
    args = ap.parse_args()
    project, library = Project(args.project), records()
    entries = {e.get("id"): e for e in effects.entries_of(project)}
    here = placed(project)
    missing = [n for n in args.only if n not in here]
    if missing:
        raise Problem(f"{', '.join(missing)} is not placed in {project.index}")
    here = {n: v for n, v in here.items() if not args.only or n in args.only}
    if not here:
        raise Problem(f"{project.index} has no effects: place them with effects.py")

    fonts = [project.font("--font-display", 700), project.font("--font-text", 600)]
    brand = float(contrast(luminance(project.color("--on-accent")), luminance(project.color("--accent"))))

    times, want = {}, {k: set() for k in ("real", "plain", "painted", "alone", "loose", "body", "bars")}
    for name, (effect, p) in here.items():
        read = set()
        for window in p["read"].values():
            a, b = window["from"] + 1 / project.fps, window["until"] - 1 / project.fps
            read |= {project.frame(t) for t in ((a, (a + b) / 2, b) if b - a > 0.5 else (a, b))}
        every = {project.frame(t) for t in np.linspace(p["start"], p["end"] - 1 / project.fps, 3 if p.get("covers") == "frame" else max(8, round((p["end"] - p["start"]) / 0.4)))}
        times[name] = {"read": sorted(read), "all": sorted(read | every)}
        want["real"] |= read | every
        for kind in ("painted", "alone", "loose"):
            want[kind] |= read
        if p.get("covers") != "frame":
            want["plain"] |= read | every
            if project.layers(p)[1]:
                want["body"] |= read | every
        if effect == "real-chart":
            want["bars"].add(max(read))
    cutouts = sorted({c.attrs["id"] for _, p in here.values() if (c := project.layers(p)[1]) and c.attrs.get("id")})
    colors = REHEARSE + f"const COLORS={json.dumps(COLORS)};"
    pages = {"real": inject(project.html, js=REHEARSE), "plain": project.clean, "painted": inject(project.html, FLAT, colors + PAINT),
             "alone": inject(project.html, HIDE + ALONE, colors + PAINT + hide_rest()), "loose": inject(project.html, HIDE + ALONE + LOOSE, colors + PAINT + hide_rest()),
             "body": inject(project.clean, GREEN, only(cutouts)), "bars": inject(project.html, HIDE + BARS, REHEARSE + hide_rest())}
    frames = project.shoot({k: (pages[k], want[k]) for k in pages if want[k]}, args.jobs)
    faces = Faces()

    rows, bad = [], 0
    for name, (effect, p) in here.items():
        problems, notes = [], set()
        entry = entries.get(name)
        if entry is None or entry.get("effect") != effect or [project.frame(entry[k]) for k in ("start", "end")] != [p["start"], p["end"]] \
                or effects.stamp(p) != p.get("stamp") or effects.asked(entry) != p.get("asked"):
            problems.append("edited: what is in index.html is not what effects.py wrote for this effects.json: place it again")
        for ext in ("js", "css"):
            copy = project.dir / f"assets/effects/{effect}.{ext}"
            if not copy.is_file() or copy.read_bytes() != (LIBRARY / effect / f"component.{ext}").read_bytes():
                problems.append(f"edited: {copy.relative_to(project.dir)} is not the plugin's component: place the effects again")
        least = check_text(effect, p, times[name], frames, brand, fonts, problems, notes)
        check_face(p, library[effect]["layer"] != "front", times[name], frames, faces, problems)
        if effect == "real-chart":
            check_bars(p, frames["bars"][max(times[name]["read"])], problems)
        if effect == "marker":
            check_stroke(p, times[name], frames, problems)
        if effect == "before-after":
            check_clips(p, times[name], frames, problems)
        if effect == "logo-link":
            check_marks(p, times[name], frames, problems)
        if library[effect]["layer"] != "front":
            problems += [f"cutout: {x}" for x in effects.cutout_of(project, p, frames, faces, times[name]["read"] or times[name]["all"])]
        shown = times[name]["all"]
        rows.append((name, [frames["real"][shown[round(i)]] for i in np.linspace(0, len(shown) - 1, min(8, len(shown)))], problems))
        print(f"{'FAIL' if problems else 'ok  '} {name} ({effect})" + (f": lowest contrast {least:.1f}" if least and not problems else ""))
        for text in problems:
            print(f"     {text}")
        for text in sorted(notes):
            print(f"     note: {text}")
        if problems:
            bad += 1
            print("     instead: " + "; ".join(library[effect]["alternatives"]))
    if args.sheet:
        sheet(args.sheet, rows)
        print(f"frames in {args.sheet}: look at them, a result that passes can still be ugly")
    print(f"{len(here) - bad} of {len(here)} effects pass")
    return 1 if bad else 0


def hide_rest():
    """Script that leaves on screen only the effects and what holds them."""
    return """
    { const root = document.querySelector('[data-composition-id="main"]'), kept = new Set();
      for (const e of document.querySelectorAll("[data-effect]")) { for (let n = e; n; n = n.parentElement) kept.add(n); }
      for (const n of root.querySelectorAll("*")) if (!kept.has(n) && !n.closest("[data-effect]")) n.classList.add("fx-hide"); else if (!n.closest("[data-effect]")) n.classList.add("fx-path");
      root.classList.add("fx-path"); }"""


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as e:
        print(f"check-effect: {e}", file=sys.stderr)
        sys.exit(2)
