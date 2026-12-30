#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["numpy", "pillow", "scipy", "mediapipe<0.10.22", "uharfbuzz", "fonttools", "brotli", "skia-pathops"]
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
- clip: one of the two clips of a comparison did not load, or a word with a clip inside cannot be told from its plate;
- scale: the columns of a chart, the disc of a percentage or the parts of a total do not measure what their figures say, or
  the light of a line is not at the stop that has just been said;
- cover: a cover of a profile did not load or is not the picture that was given;
- page: a screenshot is not the one that was given after its click;
- cutout: the speaker's cutout jumps, leaves out part of the head or does not match the camera;
- edited: the effect was changed by hand, or effects.json was changed and not placed again;
- whatever the place.py of an effect of the workspace checks by itself.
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
from effect_scene import (BUTTONS, H, HIDE, LIBRARY, SAFE, W, Faces, Problem, Project, contrast, homes, inject, luminance,
                          own_code, records, silhouette, GREEN, only)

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
        "[data-effect] [data-read],[data-effect] [data-read] *,[data-effect] [data-drawn]{visibility:visible!important}html,body{background:#000!important}"
FLAT = "[data-effect] *{filter:none!important}"
LOOSE = "*{overflow:visible!important;clip-path:none!important;mask:none!important;-webkit-mask:none!important}"
# The render runs the timeline to its end and back before its first frame: a tween that takes its start from what it finds
# then leaves its element hidden in the video, and not in a frame taken on its own.
REHEARSE = 'window.__timelines["main"].progress(1).progress(0);'
# Letters painted on a canvas have no elements to color: the effect paints only them, in white.
DRAWN = 'for (const e of document.querySelectorAll("[data-effect]")) e.dataset.alone = "";'
BARS = "[data-effect] *{visibility:hidden!important}[data-effect] [data-bar]{visibility:visible!important;background:#0f0!important;fill:#0f0!important;opacity:1!important;box-shadow:none!important}" \
       "html,body{background:#000!important}"


def placed(project):
    """{id: (effect, parameters)} as they are in the page."""
    out = {}
    for name, effect, data in re.findall(r'<div id="([\w-]+)" class="clip fx-[\w-]+" data-effect="([\w-]+)"[^>]*>(?:<video[^>]*></video>|<img[^>]*>)*</div>(?=.*?<script type="application/json" id="\1-values">(.*?)</script>)',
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


def solid(font, char, size):
    """How wide a letter is without the strokes under 3 px, which leave no pixel in its exact color."""
    mask = font.letters(char, size, 200, 1100, scale=1)[0][1]
    cols = np.nonzero(ndimage.binary_opening(mask, np.ones((3, 3))).any(axis=0))[0]
    return float(np.ptp(cols) + 1) if len(cols) else 0


def letters(effect, p, fonts):
    out, thick = [], {}
    for line, (group, text, size, row) in enumerate(letters_of(effect, p)):
        plain = row["font"] == "text" if "font" in row else group == "source" or group.startswith("label")
        ink, lean = fonts[plain].ink(text), math.sin(math.radians(row.get("tilt") or 0))
        for c in text:
            if c.strip():
                own = fonts[plain].ink(c)
                code, key = len(out) % len(COLORS), (plain, c, size)
                if key not in thick:
                    thick[key] = min(solid(fonts[plain], c, size), (own[2] - own[0]) * size)
                out.append({"char": c, "group": group, "line": line, "text": text, "size": size, "baseline": row["baseline"], "wide": (ink[2] - ink[0]) * size, "own": (own[2] - own[0]) * size, "solid": thick[key],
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
    # The soft edge of another letter can fall on this color, a pixel wide and longer than a dot is large.
    full = np.bincount(label[ndimage.binary_opening(zone, np.ones((3, 3)))], minlength=n + 1)[1:]
    body = found[int((full if full.any() else sizes).argmax())]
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
            thin = sum(f[3]["own"] - f[3]["solid"] for f in (found[0], found[-1]))
            scale = wide / letter["wide"] if wide > letter["wide"] else min(1, (wide + thin) / letter["wide"])
            drift = sum(max(0, max(f[1] - f[0] - f[3]["own"] * scale, f[3]["solid"] * scale - f[1] + f[0]) - 2.5 - f[3]["lean"]) for f in found) / sum(f[3]["own"] for f in found)      # 0.01 with the font it was measured in
            if whole and (abs(scale - 1) > 0.05 and abs(scale - 1) * letter["wide"] > 10 or drift > 0.03) or abs(high - letter["baseline"]) > 0.16 * letter["size"] + 12:
                fail("cut", letter, t, "is not as wide or as high as it was measured: the browser is drawing another font")
    return min(worst.values(), default=0)


def check_drawn(p, times, frames, problems):
    """The same for the letters of a canvas, which are looked at together: all there, inside the safe zone and with contrast."""
    least = []
    for name, w in p.get("drawn", {}).items():
        for t in [t for t in times["read"] if w["from"] - 0.02 <= t <= w["until"] + 0.02]:
            shape, real = frames["alone"][t].min(axis=2) > 128, frames["real"][t]
            share = shape.sum() / w["area"]
            if not 0.6 <= share <= 1.3:
                problems.append(f"cut: at {t:.2f} s the letters painted for \"{name}\" cover {share:.0%} of what they were measured to")
                break
            rows, cols = np.nonzero(shape)
            app = (cols < SAFE[0] - 4) | (cols > SAFE[2] + 4) | (rows < SAFE[1] - 4) | (rows > SAFE[3] + 4) | (cols > BUTTONS[0]) & (rows > BUTTONS[1])
            if app.sum() > 20:
                problems.append(f"zones: at {t:.2f} s part of the letters painted for \"{name}\" is where the app puts its own (x {cols[app].min()}-{cols[app].max()}, y {rows[app].min()}-{rows[app].max()})")
                break
            label, n = ndimage.label(shape)
            around = ndimage.binary_dilation(shape, iterations=3)
            for i, (y, x) in enumerate(ndimage.find_objects(label), 1):
                box = slice(max(0, y.start - 12), y.stop + 12), slice(max(0, x.start - 12), x.stop + 12)
                mine = label[box] == i
                ring = ndimage.binary_dilation(mine, iterations=9) & ~around[box]
                if mine.sum() > 60 and ring.any():
                    least.append((float(np.percentile(contrast(np.median(luminance(real[box][mine])), luminance(real[box][ring])), 25)), t, name, x.start, y.start))
    if least and min(least)[0] < 3:
        ratio, t, name, x, y = min(least)
        problems.append(f"contrast: at {t:.2f} s a letter painted for \"{name}\" at x {x}, y {y} has a contrast of {ratio:.1f} with what surrounds it, and needs 3.0")
    return min(least)[0] if least else 0


def check_window(p, times, frames, fonts, problems):
    """The word is the hole in the plate: its edge has to be seen all around, and the clip has to be there."""
    shape = np.repeat(np.repeat(np.any([m for _, m in fonts[False].letters(p["cut"]["text"], p["cut"]["size"], p["cut"]["left"], p["cut"]["baseline"], scale=2)], axis=0), 2, 0), 2, 1)
    deep = p["wall"] + 6
    inner = ndimage.binary_erosion(shape, iterations=deep)
    inner &= ~ndimage.binary_erosion(inner, iterations=26)
    outer = ndimage.binary_dilation(shape, iterations=22) & ~ndimage.binary_dilation(shape, iterations=4)
    for t in [t for t in times["read"] if p["word_read"]["from"] <= t <= p["word_read"]["until"]]:
        light, seen = luminance(frames["real"][t]), []
        if light[inner].std() < 0.004:
            problems.append(f"clip: at {t:.2f} s nothing can be seen inside the word: the clip did not load or that moment of it is a flat color")
            return
        for y in range(0, H, 60):
            for x in range(0, W, 60):
                box = slice(max(0, y - 30), y + 90), slice(max(0, x - 30), x + 90)
                one, two = light[box][inner[box]], light[box][outer[box]]
                if len(one) > 150 and len(two) > 150:
                    seen.append(contrast(np.median(one), np.median(two)) >= 1.5)
        if np.mean(seen) < 0.75:
            problems.append(f"clip: at {t:.2f} s only {np.mean(seen):.0%} of the outline of the word can be told from its plate: try the other \"plate\" or another moment of the clip")
            return


def check_share(p, shot, problems):
    covered, right = (shot[..., 1] > 200).mean() * 100, p["value"]
    if abs(covered - right) > 0.4:
        problems.append(f"scale: the disc covers {covered:.1f}% of the frame and its figure says {right:g}%")


def check_parts(p, shot, problems):
    label, n = ndimage.label(shot[..., 1] > 200)
    areas = np.bincount(label.ravel())
    mine = [label[round(x["y"]), round(x["x"])] for x in p["parts"]]
    if 0 in mine or len(set(mine)) < len(mine):
        problems.append("scale: the parts are not all there, or two of them touch")
        return
    whole, total = sum(areas[i] for i in mine), sum(x["value"] for x in p["parts"])
    for i, x in zip(mine, p["parts"]):
        if abs(areas[i] / whole - x["value"] / total) > 0.01:
            problems.append(f'scale: the part of {x["amount"]["text"]} takes {areas[i] / whole:.1%} of what is drawn and {x["value"] / total:.1%} of the total')


def check_page(project, p, sources, frames, problems):
    """After each click the window shows the next screenshot, and none of the others."""
    box, scale = p["box"], p["scale"]
    pages = [np.asarray(Image.open(project.dir / s).convert("RGB")).astype(np.int16) for s in sources]
    rows, cols = np.mgrid[box["y"] + p["bar"] + 12:min(H, box["y"] + box["h"]) - 12:2, box["x"] + 12:box["x"] + box["w"] - 12:2]
    for i, (click, move) in enumerate(zip(p["clicks"], p["path"]), 1):
        t = project.frame(click["at"] + 0.1)
        y, x = ((rows - box["y"] - p["bar"] + move["scroll1"]) / scale).astype(int), ((cols - box["x"]) / scale).astype(int)
        there = y < min(map(len, pages)) - 1
        real, right = frames["real"][t][rows[there], cols[there]].astype(np.int16), pages[i][y[there], x[there]]
        far = lambda one, two: np.abs(one - two).max(axis=1)
        strange = far(real, right) > 60
        for other in (page[y[there], x[there]] for page in pages):
            differ = far(other, right) > 60                         # few pixels: a mark, a word, a bar
            if differ.sum() > 20 and (far(real, right) < far(real, other))[differ].mean() < 0.6:
                strange[:] = True
        if strange.mean() > 0.06:
            problems.append(f"page: at {t:.2f} s, after its click, the window does not show {sources[i]}")
            return


def gray(shot, contrast=1):
    """What the browser draws with grayscale(1) contrast(contrast)."""
    level = (shot @ np.array([0.2126, 0.7152, 0.0722]) - 127.5) * contrast + 127.5
    return np.repeat(np.clip(level, 0, 255).astype(np.uint8)[..., None], 3, axis=2)


LOADING = ". If --sheet shows the effect clear of the face, a capture was taken before the camera had loaded: check this effect alone, with --only and --jobs 1, when the computer is less busy"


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
            problems.append(f"face: at {t:.2f} s it covers {share:.1%} of the speaker's face or hair" + (LOADING if share > 0.5 else ""))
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


def check_line(project, p, frames, problems):
    """When a stop is said the light is at it: not before, not past it."""
    flat, corner = p["axis"] == "x", p["box"]["x" if p["axis"] == "x" else "y"]
    for i, stop in enumerate(p["stops"]):
        t = project.frame(stop["at"] + 0.04)
        lit = np.nonzero((frames["bars"][t][..., 1] > 200).any(axis=0 if flat else 1))[0]
        near = min(abs(stop["c"] - other["c"]) for other in p["stops"] if other is not stop)
        if not len(lit) or abs(lit[-1] - corner - stop["c"]) > 0.2 * near:
            problems.append(f"scale: at {t:.2f} s, when stop {i + 1} is said, the light is " + (f"{abs(lit[-1] - corner - stop['c']):.0f} px away from it" if len(lit) else "off"))
            return


def check_covers(project, p, sources, times, frames, problems):
    """Each cover that is seen whole has to be the picture that was given, as the profile crops it."""
    from PIL import ImageOps
    real = Image.fromarray(frames["real"][times["read"][-1]]).convert("L")
    for r, src in list(zip(p["wall"], sources))[:p["whole"]]:
        box = [round(n) for n in (r["x"] + 14, r["y"] + 14, r["x"] + r["w"] - 14, r["y"] + r["h"] - 14)]
        seen = np.asarray(real.crop(box).resize((18, 24), Image.BOX), dtype=float)
        with Image.open(project.dir / src) as picture:
            given = ImageOps.fit(picture.convert("RGBA"), (round(r["w"]), round(r["h"])))
        flat = Image.new("RGBA", given.size, (0, 0, 0, 255))
        flat.alpha_composite(given)
        right = np.asarray(flat.convert("L").crop((14, 14, given.width - 14, given.height - 14)).resize((18, 24), Image.BOX), dtype=float)
        alike = np.corrcoef(seen.ravel(), right.ravel())[0, 1] if min(seen.std(), right.std()) > 2 else float(abs(seen.mean() - right.mean()) < 25)
        if not alike > 0.6:
            problems.append(f"cover: {src} is not what is seen in its place: it did not load, or something is over it")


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
        for window in [*p["read"].values(), *p.get("drawn", {}).values(), *([p["word_read"]] if "word_read" in p else [])]:
            a, b = window["from"] + 1 / project.fps, window["until"] - 1 / project.fps
            read |= {project.frame(t) for t in ((a, (a + b) / 2, b) if b - a > 0.5 else (a, b))}
        every = {project.frame(t) for t in np.linspace(p["start"], p["end"] - 1 / project.fps, 8 if "covers" in library[effect] else 3 if p.get("covers") == "frame" else max(8, round((p["end"] - p["start"]) / 0.4)))}
        times[name] = {"read": sorted(read), "all": sorted(read | every)}
        want["real"] |= read | every
        for kind in ("painted", "alone", "loose"):
            want[kind] |= read
        if p.get("covers") != "frame":
            want["plain"] |= read | every
            if project.layers(p)[1]:
                want["body"] |= read | every
        if effect in ("real-chart", "full-figure", "share-out"):
            want["bars"].add(max(read))
        if effect == "progress-line":
            want["bars"] |= {project.frame(s["at"] + 0.04) for s in p["stops"]}
        if effect == "cursor-walk":
            want["real"] |= {project.frame(c["at"] + 0.1) for c in p["clicks"]}
    cutouts = sorted({c.attrs["id"] for _, p in here.values() if (c := project.layers(p)[1]) and c.attrs.get("id")})
    colors = REHEARSE + f"const COLORS={json.dumps(COLORS)};"
    pages = {"real": inject(project.html, js=REHEARSE), "plain": project.clean, "painted": inject(project.html, FLAT, colors + PAINT),
             "alone": inject(project.html, HIDE + ALONE, colors + DRAWN + PAINT + hide_rest()), "loose": inject(project.html, HIDE + ALONE + LOOSE, colors + PAINT + hide_rest()),
             "body": inject(project.clean, GREEN, only(cutouts)), "bars": inject(project.html, HIDE + BARS, REHEARSE + hide_rest())}
    frames = project.shoot({k: (pages[k], want[k]) for k in pages if want[k]}, args.jobs)
    faces = Faces() if any(p.get("covers") != "frame" for _, p in here.values()) else None

    rows, bad = [], 0
    for name, (effect, p) in here.items():
        problems, notes = [], set()
        entry = entries.get(name)
        if entry is None or entry.get("effect") != effect or [project.frame(entry[k]) for k in ("start", "end")] != [p["start"], p["end"]] \
                or effects.stamp(p) != p.get("stamp") or effects.asked(entry) != p.get("asked"):
            problems.append("edited: what is in index.html is not what effects.py wrote for this effects.json: place it again")
        for copy, own in [(f"{effect}.{ext}", homes()[effect] / f"component.{ext}") for ext in ("js", "css")] + ([("gl.js", LIBRARY / "gl.js")] if "webgl" in library[effect]["needs"] else []):
            copy = project.dir / "assets/effects" / copy
            if not copy.is_file() or copy.read_bytes() != own.read_bytes():
                problems.append(f"edited: {copy.relative_to(project.dir)} is not the component of the catalog: place the effects again")
        least = check_text(effect, p, times[name], frames, brand, fonts, problems, notes)
        if "drawn" in p:
            painted = check_drawn(p, times[name], frames, problems)
            least = min(least or painted, painted)
        check_face(p, library[effect]["layer"] != "front", times[name], frames, faces, problems)
        if effect == "real-chart":
            check_bars(p, frames["bars"][max(times[name]["read"])], problems)
        if effect == "full-figure":
            check_share(p, frames["bars"][max(times[name]["read"])], problems)
        if effect == "share-out":
            check_parts(p, frames["bars"][max(times[name]["read"])], problems)
        if effect == "word-window":
            check_window(p, times[name], frames, fonts, problems)
        if effect == "cursor-walk" and entry:
            check_page(project, p, [s["src"] for s in entry["values"]["screens"]], frames, problems)
        if effect == "marker":
            check_stroke(p, times[name], frames, problems)
        if effect == "before-after":
            check_clips(p, times[name], frames, problems)
        if effect == "progress-line":
            check_line(project, p, frames, problems)
        if effect == "profile-grid" and entry:
            check_covers(project, p, entry["values"]["covers"], times[name], frames, problems)
        if effect == "logo-link":
            check_marks(p, times[name], frames, problems)
        own = own_code(effect)
        if hasattr(own, "check"):
            own.check(project, p, entry, times[name], frames, problems)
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
