"""The effects of the catalog that take the whole frame: with no speaker on screen there is no shot to measure, and each
function works out sizes, places and times from the values, the brand's fonts and the project's own files.
effects.py calls them; an effect that ends on the frame where another starts can hand it an object (JOINS)."""
import math

import numpy as np
from PIL import Image

from effect_scene import BUTTONS, H, READ, SAFE, W, Problem, clip_info, figure, splits
from text_sizes import least_size, least_sizes, raised

LOW = 2 * 540 - BUTTONS[0], BUTTONS[0]          # the columns where a centered text can go beside the app's buttons
COIN = {"x": 540, "y": 960, "r": 390}           # what a figure leaves for the parts to come out of
SUN = {"x": 540, "y": 690, "r": 360}
RING = 21


# ---------------------------------------------------------------- text

def count(*texts):
    return sum(len(t.split()) for t in texts if t)


def lasting(entry, need, why):
    if entry["end"] - entry["start"] < need - 0.001:
        raise Problem(f"it lasts {entry['end'] - entry['start']:.1f} s and needs {need:.1f} s {why}")


def moment(name, value, default, low, high, why):
    """A second of the video given by the entry, or the one that fits."""
    if low > high + 0.001:
        raise Problem(f"it is {low - high:.1f} s too short: {why}")
    at = min(max(default, low), high) if value is None else value
    if not low - 0.001 <= at <= high + 0.001:
        raise Problem(f'"{name}" is {at:.2f} s and has to be between {low:.2f} and {high:.2f} s: {why}')
    return round(at, 3)


def ways(font, text, most):
    """The ways of cutting a text, the most even first, each with the ink of its lines."""
    out = [(lines, [font.ink(t) for t in lines]) for lines in splits(text, most)]
    return sorted(out, key=lambda w: max(i[2] - i[0] for i in w[1]))


def stacked(inks, size):
    """(baselines from the top, height) of lines one under the other."""
    pitch = size * max([1.08] + [a[3] + b[1] + 0.1 for a, b in zip(inks, inks[1:])])
    first = inks[0][1] * size
    return [first + pitch * i for i in range(len(inks))], first + pitch * (len(inks) - 1) + inks[-1][3] * size


def largest(font, text, most, sizes, fits):
    """(lines, inks, size, baselines, height) at the first size at which fits(boxes, height) says yes; a box is (half width, top, bottom)."""
    options = ways(font, text, most)
    for size in sizes:
        for lines, inks in options:
            baselines, height = stacked(inks, size)
            if fits([((i[2] - i[0]) * size / 2, b - i[1] * size, b + i[3] * size) for i, b in zip(inks, baselines)], height):
                return lines, inks, size, baselines, height
    return None


def within(wide, tall):
    return lambda boxes, height: height <= tall and all(2 * b[0] <= wide for b in boxes)


def down(sizes, step=4):
    return range(int(sizes[1]), int(sizes[0]) - 1, -step)


def line(face, text, size, base, group, middle=None, left=None, **more):
    """A row to read, centered on a column or from a margin, as the components write it."""
    ink = face.ink(text)
    left = middle - size * (ink[0] + ink[2]) / 2 if left is None else left - size * ink[0]
    return {"text": text, "size": size, "left": round(left, 1), "top": face.top(base, size), "baseline": round(base), "group": group, **more}


def lines_at(face, block, y, group, middle=540, left=None, **more):
    lines, _, size, baselines, _ = block
    return [line(face, t, size, y + b, group, middle=None if left is not None else middle, left=left, **more) for t, b in zip(lines, baselines)]


# ---------------------------------------------------------------- text on a ribbon

def text_ribbon(project, entry, record, v, joined):
    limits, a, b, names = record["limits"], entry["start"], entry["end"], v["lines"]
    font, n = project.font("--font-display", 700), len(names)
    camera, radius, near = 2200, 470, 2200 / (2200 - 470)             # near: how much larger what is closest to the camera looks
    step = min(372, 966 / (n - 1))                                   # between a turn and the next one, on screen
    first = 786 - step * (n - 1) / 2
    tail, wind = -2.6, 1.4
    head = 2 * math.pi * ((H - first) / step + 1)
    arrives = lambda i: a + wind * (1 - (1 - (2 * math.pi * i + 1.25 - tail) / (head - tail)) ** (1 / 3))
    start = arrives(n - 1) + 0.05
    lasting(entry, start - a + READ * count(*names) + 0.2, "for its phrases to be read")
    # What can be read on each turn, along the ribbon: the edges turn away, and the low ones have the app's buttons at their right.
    right = [round(radius * (1.0 if first + step * i + 110 < BUTTONS[1] else 0.80)) for i in range(n)]
    left = round(radius * 1.0)
    for size in down((limits["size"][0] / near, limits["size"][1] / near), 2):
        wide = [(font.ink(t)[2] - font.ink(t)[0]) * size for t in names]
        slack = min(left + r - w for r, w in zip(right, wide))
        if slack >= 60:
            break
    else:
        raise Problem(f"a phrase does not fit on its turn in letters of {limits['size'][0]} px")
    band, gap = round(min(size * 1.85, step / near * 0.72)), round(size * 1.3)
    rows = []
    for text, w, r in zip(names, wide, right):
        ink = font.ink(text)
        if w + gap > 2000:
            raise Problem(f'"{text}" is too long for a turn')
        rows.append({"d": font.outline(text, size, -ink[0] * size, band / 2 + font.cap * size / 2), "w": round(w, 1), "shift": round((left - r) / 2, 1)})
    lasts = b - arrives(0)
    params = {"rows": rows, "radius": radius, "travel": camera, "band": band, "gap": gap, "dot": round(size * 0.11, 1), "first": round(960 + (first - 960) / near, 1), "pitch": round(step / near, 1),
              "tail": tail, "head": round(head, 3), "wind": wind, "speed": round(min(120, slack / lasts), 1), "middle": round((arrives(0) + b) / 2, 3), "texts": [], "read": {},
              "drawn": {"lines": {"from": round(start, 3), "until": b, "size": round(size * near), "area": round(sum(font.area(t) for t in names) * (size * near) ** 2)}}}
    return params, f"{n} turns with letters of {size * near:.0f} px"


# ---------------------------------------------------------------- a word that bursts into ink

def ink_burst(project, entry, record, v, joined):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    font = project.font("--font-display", 700)
    ink = font.ink(v["word"])
    size = int(min(limits["word"][1], 900 / (ink[2] - ink[0]), 330 / (ink[1] + ink[3])))
    if size < limits["word"][0]:
        raise Problem(f'"{v["word"]}" would be in letters of {size} px and the word that bursts needs {limits["word"][0]}')
    reply = largest(font, v["reply"], 2, down(limits["size"]), within(780, 330))
    if not reply:
        raise Problem(f'"{v["reply"]}" does not fit in the stain in letters of {limits["size"][0]} px')
    center, words = 800, count(v["setup"], v["word"])
    ready = a + 0.4
    burst = moment("at", v["at"], ready + max(0.5, READ * words) + 0.3, ready + READ * words + 0.26, b - 0.62 - max(0.5, READ * count(v["reply"])), "the word has to be read before it bursts, and the reply after")
    swell, shown = burst - 0.26, burst + 0.3
    base = 240 + (ink[1] - ink[3]) * size / 2
    setup = []
    if v["setup"]:
        block = largest(font, v["setup"], 2, down(raised((64, 92))), within(900, 190))
        if not block:
            raise Problem(f'"{v["setup"]}" does not fit over the word')
        setup = lines_at(font, block, center - (ink[1] + ink[3]) * size / 2 - 64 - block[4], "setup")
    wide = max(i[2] - i[0] for i in reply[1]) * reply[2]
    texts = [*setup, *lines_at(font, reply, center - reply[4] / 2, "reply")]
    read = {"reply": {"from": shown + 0.42, "until": b, "visible": 0.97}, **({"setup": {"from": a + 0.34, "until": burst - 0.06, "visible": 0.97}} if setup else {})}
    params = {"weight": font.weight, "center": center, "word": font.outline(v["word"], size, 540 - size * (ink[0] + ink[2]) / 2, base), "stain": [round(max(320, wide / 2 + 70)), round(max(180, reply[4] / 2 + 80))],
              "burst": burst, "swell": round(swell, 3), "shown": round(shown, 3), "setup": setup, "reply": texts[len(setup):], "texts": texts, "read": read,
              "drawn": {"word": {"from": ready, "until": round(swell, 3), "size": size, "area": round(font.area(v["word"]) * size ** 2)}}}
    return params, f'"{v["word"]}" in {size} px bursts at {burst:.2f} s, the reply in {reply[2]} px'


# ---------------------------------------------------------------- neon sign

def neon_sign(project, entry, record, v, joined):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    font = project.font("--font-display", 700)
    rows = []
    for text, tall in ((v["text"], 330 if v["second"] else 460), (v["second"], 330)):
        if text:
            ink = font.ink(text)
            size = int(min(limits["size"][1], 760 / (ink[2] - ink[0]), tall / (ink[1] + ink[3])))
            if size < limits["size"][0]:
                raise Problem(f'"{text}" would be in letters of {size} px and tubes need {limits["size"][0]}')
            rows.append((text, size, ink, (ink[1] + ink[3]) * size))
    tube = max(6, min(10, round(0.042 * min(r[1] for r in rows))))       # a thick tube closes the holes of small letters
    lit = a + 0.35
    if len(rows) == 2:
        at = moment("at", v["at"], max(lit + 1.2, a + 1.55), lit + 1.2, b - 0.3 - READ * count(v["second"]), "the second line lights up when the first one is lit, a second later at least")
    else:
        at = moment("at", v["at"], lit + 0.2, a + 0.3, b - 0.3 - READ * count(v["text"]), "the name has to be read once it is lit")
        lit = at - 0.2
    pad, between = 92, 74
    tall = sum(r[3] for r in rows) + between * (len(rows) - 1)
    wide = max((r[2][2] - r[2][0]) * r[1] for r in rows)
    top = 690 - tall / 2
    frame = {"x": round(540 - wide / 2 - pad), "y": round(top - pad), "w": round(wide + 2 * pad), "h": round(tall + 2 * pad)}
    paths, y = [], top
    for text, size, ink, high in rows:
        paths.append(font.outline(text, size, 540 - size * (ink[0] + ink[2]) / 2, y + ink[1] * size))
        y += high + between
    # One stumble and then it stays on: never more than two flashes in a second.
    catch = lambda t: [[round(t - 0.2, 3), 0.55], [round(t - 0.11, 3), 0.12], [round(t, 3), 1]]
    share = lambda r: font.edge(r[0]) * r[1] * tube
    first = {"from": round(lit + 0.26, 3), "until": b if len(rows) == 1 else round(at - 0.24, 3), "size": rows[0][1], "area": round(share(rows[0]))}
    both = {"both": {"from": round(at + 0.06, 3), "until": b, "size": min(r[1] for r in rows), "area": round(sum(map(share, rows)))}} if len(rows) == 2 else {}
    params = {"first": paths[0], "last": paths[1] if len(rows) == 2 else None, "frame": frame, "tube": tube, "ground": max(1330, frame["y"] + frame["h"] + 200),
              "lit": {"first": catch(lit + 0.2), "last": catch(at) if len(rows) == 2 else [[b + 1, 0]], "frame": [[round(lit + 0.2, 3), 0.9]]}, "texts": [], "read": {}, "drawn": {"first": first, **both}}
    return params, f"letters of {' and '.join(str(r[1]) for r in rows)} px, all lit at {at:.2f} s"


# ---------------------------------------------------------------- eclipse

def eclipse(project, entry, record, v, joined):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    font, r = project.font("--font-display", 700), SUN["r"] - 34
    inside = lambda boxes, height: all(math.hypot(half, max(abs(top - height / 2), abs(bottom - height / 2))) <= r for half, top, bottom in boxes)
    text = largest(font, v["text"], 3, down(limits["size"]), inside)
    if not text:
        raise Problem(f'"{v["text"]}" does not fit in the shadow in letters of {limits["size"][0]} px')
    top = SUN["y"] + SUN["r"] + 86
    under = largest(font, v["below"], 2, down((limits["size"][0], min(100, text[2]))), within(LOW[1] - LOW[0], SAFE[3] - top)) if v["below"] else None
    if v["below"] and not under:
        raise Problem(f'"{v["below"]}" does not fit under the sun in letters of {limits["size"][0]} px')
    out = 0.62 if joined else 0
    at = moment("at", v["at"], a + 1.2, a + 0.8, b - out - 0.45 - READ * count(v["text"], v["below"]), "the sun has to be covered with time left to read")
    said = at + 0.05
    texts, read = lines_at(font, text, SUN["y"] - text[4] / 2, "text", at=round(said, 3)), {"text": {"from": said + 0.4, "until": b - out - 0.02, "visible": 0.97}}
    if under:
        then = moment("then", v["then"], said + 0.3 + READ * count(v["text"]), said, b - out - 0.4 - READ * count(v["below"]), '"below" comes after the first text and has to be read')
        texts += lines_at(font, under, top, "below", at=then)
        read["below"] = {"from": then + 0.4, "until": b - out - 0.02, "visible": 0.97}
    params = {"weight": font.weight, "sun": SUN, "at": at, "turn": round(b - out + 0.16, 3) if joined else None, "ring": RING, "lines": texts, "texts": texts, "read": read}
    return params, f"the sun is covered at {at:.2f} s, letters of {text[2]} px" + (", and its ring becomes the figure that follows" if joined else "")


# ---------------------------------------------------------------- a video inside a word

def word_window(project, entry, record, v, joined):
    from scipy import ndimage
    limits, a, b, through = record["limits"], entry["start"], entry["end"], v["leave"] == "through"
    font, hold, out = project.font("--font-display", 700), 0.3, 0.9
    ink = font.ink(v["word"])
    size = int(min(limits["word"][1], 960 / (ink[2] - ink[0]), 800 / (ink[1] + ink[3])))
    if size < limits["word"][0]:
        raise Problem(f'"{v["word"]}" would be in letters of {size} px and they need {limits["word"][0]} to show a clip')
    tall = (ink[1] + ink[3]) * size
    lines = largest(font, v["line"], 2, down(limits["size"]), within(LOW[1] - LOW[0], 210)) if v["line"] else None
    if v["line"] and not lines:
        raise Problem(f'"{v["line"]}" does not fit under the word in letters of {limits["size"][0]} px')
    whole = tall + (76 + lines[4] if lines else 0)
    top = min(max(SAFE[1] + 40, 820 - whole / 2), BUTTONS[1] - 10 - tall)
    left, base = 540 - size * (ink[0] + ink[2]) / 2, top + ink[1] * size
    ready, gone = a + hold + out, 0.75 if through else 0
    lasting(entry, hold + out + gone + 0.2 + max(0.7, READ * count(v["word"], v["line"])), "for the camera to go out, be read and go back in" if through else "to be read")
    # The camera goes in where the letters leave more room: the center of the widest circle inside one of them.
    shape = np.any([m for _, m in font.letters(v["word"], size, left, base, scale=2)], axis=0)
    room = ndimage.distance_transform_edt(shape) * 2
    row, col = np.unravel_index(int(room.argmax()), room.shape)
    if room[row, col] < 28:
        raise Problem(f'the strokes of "{v["word"]}" are {2 * room[row, col]:.0f} px wide at most: the clip would not be recognized')
    w, h, (x, y, cw, ch) = clip_info(project, v["clip"], b - a)
    k = max(W / cw, H / ch)
    if k > 1.5:
        raise Problem(f'the part of {v["clip"]["src"]} that is seen is {cw:g}x{ch:g} and it fills the whole frame: it would be enlarged {k:.1f} times')
    place = lambda size, middle, full: min(0, max(full - size * k, full / 2 - middle * k))
    texts = lines_at(font, lines, top + tall + 76, "line") if lines else []
    params = {"weight": font.weight, "plate": v["plate"], "word": font.outline(v["word"], size, left, base), "cut": {"text": v["word"], "size": size, "left": round(left, 1), "baseline": round(base)}, "wall": max(8, round(size * 0.022)),
              "clip": {"width": round(w * k, 1), "height": round(h * k, 1), "left": round(place(w, x + cw / 2, W), 1), "top": round(place(h, y + ch / 2, H), 1)},
              "door": {"x": int(col * 2 + 1), "y": int(row * 2 + 1), "scale": round(1130 / room[row, col], 2)}, "hold": hold, "out": out, "shown": round(ready - 0.15, 3), "in": round(b - gone, 3) if through else b + 1,
              "lines": texts, "texts": texts, "read": {"line": {"from": ready + 0.32, "until": b - gone - 0.02, "visible": 0.97}} if lines else {},
              "word_read": {"from": round(ready, 3), "until": round(b - gone, 3)}, "clips": [{"src": v["clip"]["src"], "from": v["clip"]["from"]}]}
    return params, f'"{v["word"]}" in letters of {size} px' + (f", the line in {lines[2]} px" if lines else "")


# ---------------------------------------------------------------- a percentage that fills the screen

def share(r, y):
    """The part of the frame that a disc centered on its width covers."""
    rows = np.arange(0.5, H) - y
    return float(2 * np.minimum(W / 2, np.sqrt(np.maximum(0, r * r - rows ** 2))).sum() / (W * H))


def disc_of(percent, y):
    low, high = 0, 1500
    for _ in range(50):
        r = (low + high) / 2
        low, high = (r, high) if share(r, y) < percent / 100 else (low, r)
    return {"x": 540, "y": y, "r": round(low, 2)}


def on_coin(font, digits, suffix, r):
    """(digits, sign) as they are read in a coin: each one where it falls in the whole row."""
    ink = font.ink(digits + suffix)
    size = int(min(260, 1.56 * r / (ink[2] - ink[0])))
    base, origin, sign = COIN["y"] + font.cap * size / 2, 540 - size * (ink[0] + ink[2]) / 2, suffix.strip()
    x = next(x for at, x, _ in font.shape(digits + suffix)[0] if at == len(digits + suffix) - len(suffix.lstrip()))
    return line(font, digits, size, base, "", left=origin + size * font.ink(digits)[0]), line(font, sign, size, base, "", left=origin + size * (x + font.ink(sign)[0]))


def centers(font, row):
    ink = font.ink(row["text"])
    middle = row["size"] * (ink[0] + ink[2]) / 2
    return middle, row["left"] + middle, row["top"] + row["size"] / 2


def flight(font, row, to):
    """What moves and scales a row, around the middle of its letters, to where another one is."""
    _, x0, y0 = centers(font, row)
    _, x1, y1 = centers(font, to)
    return {"x": round(x1 - x0, 1), "y": round(y1 - y0, 1), "scale": round(to["size"] / row["size"], 4)}


def full_figure(project, entry, record, v, joined):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    if not limits["value"][0] <= v["value"] <= limits["value"][1]:
        raise Problem(f'{v["value"]:g} % is out of what this effect can show, from {limits["value"][0]} to {limits["value"][1]}')
    plain = {**v["format"], "prefix": "", "suffix": ""}
    font, small, digits = project.font("--font-display", 700), project.font("--font-text", 600), figure(v["value"], plain)
    disc = disc_of(v["value"], 960 if v["value"] >= 80 else 810)
    ink, sign = font.ink(digits), font.ink("%")
    holds = lambda x0, y0, x1, y1: SAFE[0] <= x0 and x1 <= SAFE[2] and SAFE[1] <= y0 and y1 <= SAFE[3] and (x1 <= BUTTONS[0] or y1 <= BUTTONS[1]) \
        and max(math.hypot(x - 540, y - disc["y"]) for x in (x0, x1) for y in (y0, y1)) <= disc["r"] - 26

    credit = least_size(v["source"])

    def grand():
        """The digits as wide as the frame, and under them the sign with what it means at its side."""
        size = int(min(900 / (ink[2] - ink[0]), 540 / font.cap))
        s = int(230 / (sign[1] + sign[3]))
        x0 = 100 + (sign[2] - sign[0]) * s + 56
        label = largest(font, v["label"], 3, down(limits["size"]), within(LOW[1] - x0, 300))
        source = largest(small, v["source"], 2, (credit,), within(LOW[1] - x0, 130))
        if not label or not source:
            return None
        side = label[4] + 36 + source[4]
        tall = font.cap * size + 84 + max(230, side)
        y = (SAFE[1] + SAFE[3] - tall) / 2 + 10
        under = y + font.cap * size + 84
        rows = [line(font, digits, size, y + font.cap * size, "figure", middle=540, on="accent"), line(font, "%", s, under + sign[1] * s, "sign", left=100, on="accent"),
                *lines_at(font, label, under, "label", left=x0, on="accent", font="display"), *lines_at(small, source, under + label[4] + 36, "source", left=x0, on="accent", font="text")]
        return size, rows

    def centered():
        """All of it in the middle of the disc, one row under the other."""
        wide, best = ink[2] - ink[0] + 0.05 + sign[2] - sign[0], None
        for size in range(460, 159, -12):
            for letters in down((limits["size"][0], min(limits["size"][1], size // 3)), 6):
                for lines, inks in ways(font, v["label"], 3):
                    label = (lines, inks, letters, *stacked(inks, letters))
                    for lines2, inks2 in ways(small, v["source"], 2):
                        source = (lines2, inks2, credit, *stacked(inks2, credit))
                        tall = font.cap * size + 58 + label[4] + 38 + source[4]
                        y = disc["y"] - tall / 2 - 0.04 * size
                        left = 540 - wide * size / 2
                        rows = [line(font, digits, size, y + font.cap * size, "figure", left=left, on="accent"), line(font, "%", size, y + font.cap * size, "sign", left=left + (ink[2] - ink[0] + 0.05) * size, on="accent"),
                                *lines_at(font, label, y + font.cap * size + 58, "label", on="accent", font="display"), *lines_at(small, source, y + tall - source[4], "source", on="accent", font="text")]
                        if all(map(fits, rows)) and (best is None or size + 2.2 * letters > best[0]):
                            best = size + 2.2 * letters, size, rows
        return best and best[1:]

    def fits(row):
        i = (small if row.get("font") == "text" else font).ink(row["text"])
        base = row["top"] - font_of(row).top(0, row["size"])
        return holds(row["left"] + i[0] * row["size"], base - i[1] * row["size"], row["left"] + i[2] * row["size"], base + i[3] * row["size"])

    font_of = lambda row: small if row.get("font") == "text" else font
    found = grand()
    if not found or not all(map(fits, found[1])):
        found = centered()
    if not found:
        raise Problem("the figure, its label and its source do not fit inside the disc of that percentage")
    size, rows = found
    full, out = a + 1.2, 0.62 if joined else 0
    label_at, source_at = full + 0.12, full + 0.2 + READ * count(v["label"])
    lasting(entry, source_at - a + 0.3 + READ * count(v["source"]) + out, "for the figure, what it means and its source to be read")
    until = b - out - (0.18 if joined else 0.02)
    for row in rows:
        row["at"] = round({"label": label_at, "source": source_at}.get(row["group"], full), 3)
        row["middle"] = round(centers(font_of(row), row)[0], 1)
    rows[0]["axis"] = round(rows[0]["left"] + font.shape(digits)[1] * size / 2, 1)
    whole = [figure(round(v["value"] * i / 30, plain["decimals"]), plain) for i in range(30)] + [digits]
    params = {"weight": font.weight, "weightText": small.weight, "value": v["value"], "disc": disc, "full": round(full, 3), "steps": whole, "digits": rows[0], "sign": rows[1], "lines": rows[2:], "turn": round(b - out, 3) if joined else None,
              "from": {"r": SUN["r"] + RING, "inner": SUN["r"] - RING, "y": SUN["y"]} if entry.get("after") else {"r": 0, "inner": 0, "y": disc["y"]}, "texts": rows,
              "read": {g: {"from": t, "until": until, "visible": 0.97} for g, t in (("figure", full + 0.04), ("sign", full + 0.34), ("label", label_at + 0.34), ("source", source_at + 0.34))}}
    if joined:
        numbers, mark = on_coin(font, digits, joined["suffix"], COIN["r"])
        old = {**mark, **line(font, "%", mark["size"], COIN["y"] + font.cap * mark["size"] / 2, "", middle=centers(font, mark)[1])}
        coin = params["coin"] = {**COIN, "digits": flight(font, rows[0], numbers), "sign": flight(font, rows[1], old), "attached": None}
        params["read"]["figure"]["until"] = b - out - 0.02
        if rows[1]["size"] == rows[0]["size"]:
            params["read"]["sign"]["until"] = b - out - 0.02
        else:
            # A sign under the digits would cross them on its way to their side: it goes out and comes back already beside them.
            grown = 1 / coin["digits"]["scale"]
            (_, xs, ys), (_, xd, yd), (_, x0, y0), (_, x1, y1) = (centers(font, row) for row in (rows[1], rows[0], numbers, old))
            coin["attached"] = {"x": round(xd + (x1 - x0) * grown - xs, 1), "y": round(yd + (y1 - y0) * grown - ys, 1), "scale": round(coin["sign"]["scale"] * grown, 4)}
    return params, f"the disc covers {share(disc['r'], disc['y']):.1%} of the frame, digits of {size} px" + (", and it becomes the coin that follows" if joined else "")


# ---------------------------------------------------------------- a total that is shared out

def total_of(values):
    """(total, digits, prefix, suffix) of what is shared out: a whole total is read without decimals."""
    form = values["format"]
    whole = sum(round(p["value"] * 10 ** form["decimals"]) for p in values["parts"]) / 10 ** form["decimals"]
    digits = figure(whole, {**form, "prefix": "", "suffix": "", "decimals": 0 if whole == int(whole) else form["decimals"]})
    return whole, digits, form["prefix"], form["suffix"]


def share_out(project, entry, record, v, joined):
    limits, a, b, parts = record["limits"], entry["start"], entry["end"], v["parts"]
    n = len(parts)
    if any(p["value"] <= 0 for p in parts):
        raise Problem("a part with nothing in it is not a part")
    chosen = int(v["highlight"]) % n if -n <= v["highlight"] < n else None
    if chosen is None:
        raise Problem(f'"highlight" is the position of a part, from 0 to {n - 1}')
    total, digits, before, after = total_of(v)
    font, small = project.font("--font-display", 700), project.font("--font-text", 600)
    amounts = [figure(p["value"], v["format"]) for p in parts]
    title = largest(font, v["title"], 1, down(raised((56, 84))), within(960, 110))
    if not title:
        raise Problem(f'"{v["title"]}" does not fit over the coin')
    written = f"{before}{digits}{after}"
    y = SAFE[1] + 50
    head = lines_at(font, title, y, "title")
    ink = font.ink(written)
    high = int(min(150, 900 / (ink[2] - ink[0])))
    above = line(font, written, high, y + title[4] + 40 + font.cap * high, "above", middle=540)
    # The parts keep the scale of the coin when there is room: the area of each one is its share.
    top = y + title[4] + 40 + font.cap * high + 64
    grid = {2: [[0, 1]], 3: [[0, 1], [2]], 4: [[0, 1], [2, 3]]}[n]
    raw = [math.sqrt(p["value"] / total) for p in parts]
    name = next((s for s in down(limits["name"], 2) if all((small.ink(p["label"])[2] - small.ink(p["label"])[0]) * s <= 440 for p in parts)), None)
    if not name:
        raise Problem(f"a name does not fit under its coin in letters of {limits['name'][0]} px")
    foot = 22 + name * 1.05
    wide = max(sum(2 * raw[i] for i in row) for row in grid)
    unit = min(COIN["r"], (SAFE[3] - top - (foot + 26) * len(grid) + 26) / sum(2 * max(raw[i] for i in row) for row in grid), (LOW[1] - LOW[0] - 40) / wide)
    size = limits["size"][1]
    for r, text in zip(raw, amounts):
        i = font.ink(text)
        size = min(size, 1.66 * r * unit / math.hypot(i[2] - i[0], font.cap))
    if size < limits["size"][0]:
        least = min(range(n), key=lambda i: raw[i])
        raise Problem(f'{amounts[least]} does not fit in its coin, which is {2 * raw[least] * unit:.0f} px wide to be at the scale of the others')
    size, spots = int(size), {}
    y = top + max(0, (SAFE[3] - top - sum(2 * max(raw[i] for i in row) * unit + foot + 26 for row in grid) + 26) / 2)
    for row in grid:
        tall, free = max(raw[i] for i in row) * unit, LOW[1] - LOW[0] - sum(2 * raw[i] * unit for i in row)
        gap = min(90, free / max(1, len(row) - 1)) if len(row) > 1 else 0
        x = 540 - (sum(2 * raw[i] * unit for i in row) + gap * (len(row) - 1)) / 2
        for i in row:
            r = raw[i] * unit
            spots[i] = (x + r, y + 2 * tall - r, r)             # all of them stand on the same line, over their names
            x += 2 * r + gap
        row_names = [(small.ink(parts[i]["label"])[2] - small.ink(parts[i]["label"])[0]) * name for i in row]
        if len(row) > 1 and (row_names[0] + row_names[1]) / 2 + 24 > spots[row[1]][0] - spots[row[0]][0]:
            raise Problem(f'"{parts[row[0]]["label"]}" and "{parts[row[1]]["label"]}" would touch under their coins')
        y += 2 * tall + foot + 26
    # Each part leaves the coin on the side where its place is.
    order = [0, 1, 3, 2] if n == 4 else list(range(n))
    sweep = [360 * p["value"] / total for p in parts]
    middle, at = {}, 0
    for i in order:
        middle[i] = at + sweep[i] / 2
        at += sweep[i]
    way = {i: math.degrees(math.atan2(spots[i][1] - COIN["y"], spots[i][0] - COIN["x"])) for i in spots}
    turn = min(range(0, 360, 3), key=lambda s: sum(1 - math.cos(math.radians(middle[i] + s - way[i])) for i in spots))
    arrives = bool(entry.get("after"))
    seen = a + (0.62 if arrives else 0.46)
    split = moment("at", v["at"], seen + max(0.5, READ * count(v["title"], written)), seen + 0.4, b - 0.9 - READ * (n + count(*(p["label"] for p in parts))), "the total has to be read before it splits, and the parts after")
    apart = split + 0.8
    ink = font.ink(written)
    scale = int(min(260, 1.56 * COIN["r"] / (ink[2] - ink[0])))
    whole = line(font, written, scale, COIN["y"] + font.cap * scale / 2, "total", middle=540, on="accent")
    whole = {**whole, "middle": round(centers(font, whole)[0], 1), "to": flight(font, whole, above)}
    above["middle"] = round(centers(font, above)[0], 1)
    shown = split + 0.62
    rows = []
    for i, (p, text) in enumerate(zip(parts, amounts)):
        x, y, r = spots[i]
        main = {"on": "accent"} if i == chosen else {}
        amount = line(font, text, size, y + font.cap * size / 2, f"part-{i}", middle=x, **main)
        label = line(small, p["label"], name, y + r + 22 + small.cap * name, f"part-{i}", middle=x, font="text")
        rows.append({"value": p["value"], "middle": round(middle[i] + turn, 2), "sweep": round(sweep[i], 3), "x": round(x, 1), "y": round(y, 1), "r": round(r, 2), "at": round(shown + 0.06 * i, 3),
                     "amount": {**amount, "middle": round(centers(font, amount)[0], 1)}, "name": {**label, "middle": round(centers(small, label)[0], 1)}})
    for row in head:
        row["middle"] = round(centers(font, row)[0], 1)
    texts = [*head, whole, above, *(row[k] for row in rows for k in ("amount", "name"))]
    read = {"title": {"from": a + (0.6 if arrives else 0.42), "until": b, "visible": 0.97}, "total": {"from": seen + 0.04, "until": split - 0.02, "visible": 0.97}, "above": {"from": split + 0.54, "until": b, "visible": 0.97},
            **{f"part-{i}": {"from": rows[i]["at"] + 0.42, "until": b, "visible": 0.97} for i in range(n)}}
    params = {"weight": font.weight, "weightText": small.weight, "coin": COIN, "split": split, "apart": round(apart, 3), "highlight": chosen, "parts": rows, "title": head, "total": whole, "above": above, "arrives": None, "texts": texts, "read": read}
    if arrives:
        numbers, mark = on_coin(font, digits, after, COIN["r"])
        old = line(font, "%", mark["size"], COIN["y"] + font.cap * mark["size"] / 2, "", middle=centers(font, mark)[1])
        params["arrives"] = {k: {**row, "middle": round(centers(font, row)[0], 1)} for k, row in (("digits", numbers), ("old", old), ("sign", mark))}
        params["arrives"]["until"] = round(seen, 3)
    return params, f"{n} parts at scale, the amounts in {size} px, it splits at {split:.2f} s"


# ---------------------------------------------------------------- a cursor that uses the page

def cursor_walk(project, entry, record, v, joined):
    limits, a, b, screens = record["limits"], entry["start"], entry["end"], v["screens"]
    shots = []
    for s in screens:
        path = project.dir / s["src"]
        if not path.is_file():
            raise Problem(f'{s["src"]} is not in the project: copy the screenshot into its assets/ first')
        try:
            shots.append(np.asarray(Image.open(path).convert("RGB")))
        except OSError:
            raise Problem(f'{s["src"]} is not an image that can be read') from None
    height, width = shots[0].shape[:2]
    for s, shot in zip(screens, shots):
        if shot.shape[1] != width:
            raise Problem(f'{s["src"]} is {shot.shape[1]} px wide and the first one {width}: take all of them in the same window')
    if width > height * 1.1:
        raise Problem(f"the screenshots are {width}x{height}: a page that wide cannot be read on a phone, take them with the window as narrow as a phone")
    if width < 900:
        raise Problem(f"the screenshots are {width} px wide and the window takes 980: take them at two or three pixels per point")
    clicks = screens[:-1]
    if screens[-1].get("click") or any(not s.get("click") or s.get("at") is None for s in clicks):
        raise Problem('every screenshot but the last one has its "click" and its "at"; the last one is how the page ends')
    times = [s["at"] for s in clicks]
    if times[0] < a + 0.9:
        raise Problem(f"the first click is at {times[0]:.2f} s and the window and the cursor need until {a + 0.9:.2f} s to arrive")
    for one, two in zip(times, times[1:]):
        if two - one < limits["gap"] - 0.001:
            raise Problem(f"the clicks at {one:.2f} and {two:.2f} s are too close: the cursor needs {limits['gap']} s between two")
    for i, (one, two) in enumerate(zip(shots, shots[1:])):
        rows = min(len(one), len(two))
        if one.shape == two.shape and (np.abs(one[:rows].astype(np.int16) - two[:rows]).max(axis=2) > 24).sum() < 60:
            raise Problem(f'{screens[i]["src"]} and {screens[i + 1]["src"]} are the same: a click that changes nothing proves nothing')
    font = project.font("--font-text", 600)
    x, y, w, bar = 50, 250, 980, 92
    scale = w / width
    tall = min(H + 40 - y - bar, min(len(s) for s in shots) * scale)
    if tall < 520:
        raise Problem(f"the screenshots are {width}x{height} and leave the window {tall:.0f} px tall: take a taller part of the page")
    view = min(tall, SAFE[3] - y - bar)                                     # what the app leaves in sight
    most = max(0, min(len(s) for s in shots) * scale - tall)
    points, scroll, path = [], 0, []
    for s in clicks:
        px, py = s["click"][0] * scale, s["click"][1] * scale
        if not (0 <= px <= w and 0 <= py <= height * scale):
            raise Problem(f'the click {s["click"]} is out of {s["src"]}, which is {width}x{height}')
        if not 0.1 * view <= py - scroll <= 0.74 * view:
            scroll = min(most, max(0, py - 0.42 * view))
        if py - scroll > view - 30 or x + px > BUTTONS[0] and y + bar + py - scroll > BUTTONS[1]:
            raise Problem(f'the click {s["click"]} of {s["src"]} falls where the app has its own buttons or texts: take the screenshots with the page further down')
        points.append((x + px, y + bar + py - scroll, scroll))
    last = (x + 0.78 * w, 1290, 0)
    for n, (at, point) in enumerate(zip(times, points)):
        begins = a + 0.36 if n == 0 else times[n - 1] + 0.16
        path.append({"from": round(max(begins, at - 0.85), 3), "until": round(at - 0.09, 3), "x0": round(last[0], 1), "y0": round(last[1], 1), "x1": round(point[0], 1), "y1": round(point[1], 1), "scroll0": round(last[2], 1), "scroll1": round(point[2], 1)})
        last = point
    focus, ends = None, times[-1] + 0.7
    if v["focus"]:
        fx, fy, fw, fh = (n * scale for n in v["focus"])
        if fx + fw > w + 1 or fy + fh > len(shots[-1]) * scale + 1:
            raise Problem(f'"focus" goes out of {screens[-1]["src"]}, which is {width}x{len(shots[-1])}')
        k = min(880 / fw, 620 / fh, 1.25 / scale if scale < 1 else 1.25)
        if k < 1.08:
            raise Problem('"focus" is almost the whole page: give a smaller part of it, or none')
        middle = 0.5 * (y + bar + 60 + 1040) - y - bar
        gx = min(0, max(w - k * w, w / 2 - k * (fx + fw / 2)))
        focus = {"scale": round(k, 3), "x": round(gx, 1), "y": round(min(k * scroll, middle - k * (fy + fh / 2 - scroll)), 1), "from": round(times[-1] + 0.3, 3), "until": round(times[-1] + 0.9, 3)}
        ends = focus["until"] + 0.8
    if b < ends - 0.001:
        raise Problem(f"it ends at {b:.2f} s and what the last click did has to be seen until {ends:.2f} s")
    address, texts, read = None, [], {}
    if v["address"]:
        size = least_sizes().other
        address = line(font, v["address"], size, y + bar / 2 + font.cap * size / 2, "address", left=x + 132, font="text")
        if (font.ink(v["address"])[2] - font.ink(v["address"])[0]) * size > w - 132 - 40:
            raise Problem(f'"{v["address"]}" does not fit in the bar of the window')
        texts, read = [address], {"address": {"from": a + 0.62, "until": b, "visible": 0.97}}
        address = {**address, "left": round(address["left"] - x, 1), "top": round(address["top"] - y, 1)}
    params = {"weight": font.weight, "box": {"x": x, "y": y, "w": w, "h": round(tall + bar)}, "bar": bar, "scale": round(scale, 5), "width": width, "clicks": [{"x": round(p[0], 1), "y": round(p[1], 1), "at": t} for p, t in zip(points, times)],
              "path": path, "focus": focus, "address": address, "texts": texts, "read": read, "files": [s["src"] for s in screens]}
    return params, f"{len(clicks)} clicks on a window of {w} px, the page at {scale:.0%} of its screenshots"


FRAMES = {"text-ribbon": text_ribbon, "ink-burst": ink_burst, "neon-sign": neon_sign, "eclipse": eclipse, "word-window": word_window,
          "full-figure": full_figure, "share-out": share_out, "cursor-walk": cursor_walk}


def join(one, two):
    """What an effect hands to the one that starts on its last frame, or None: ((id, values), (id, values))."""
    (first, values), (second, after) = one, two
    if (first, second) == ("eclipse", "full-figure"):
        return {"ring": True}
    if (first, second) == ("full-figure", "share-out"):
        _, digits, before, suffix = total_of(after)
        if suffix.strip() and not before and digits == figure(values["value"], {**values["format"], "prefix": "", "suffix": ""}):
            return {"suffix": suffix}
    return None
