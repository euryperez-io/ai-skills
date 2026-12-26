#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["numpy", "pillow", "mediapipe<0.10.22", "uharfbuzz", "fonttools", "brotli"]
# ///
"""Closed effects for a HyperFrames composition: the piece only gives the values, and the script measures the shot, works
out size, position and times, and writes the effect or says why it does not fit.

Usage: uv run -q effects.py list [--moment <word>]
       uv run -q effects.py show <effect>
       uv run -q effects.py place <project> [--jobs N]
       uv run -q effects.py clear <project>

place reads <project>/effects.json and rewrites the effects of index.html from it, as many times as needed:
{"effects": [
  {"id": "hook-word", "effect": "word-behind", "start": 0.4, "end": 3.2, "values": {"text": "CORREO"}},
  {"id": "myth", "effect": "strike-replace", "start": 12.1, "end": 16.0, "values": {"old": "Reads words", "new": "Reads tokens"}}]}
Times are in seconds of the composition. An entry may also give "camera" and "cutout", the ids of the <video> elements on
screen at that moment; by default the cutout is the one whose id starts with "cut" and the camera the one with the voice.
"z" sets the z-index of the layer in a project that uses them.

It copies the component to assets/effects/ of the project and writes, between comments with the id, a layer and its
parameters. Never edit those by hand: change effects.json and place them again. Then check them with check-effect.py.

An effect that does not fit is not written, and neither is another one in its place: the script says what fails and what
the effect's record proposes instead. Exit code 0 when all are placed, 1 when one does not fit, 2 when something could
not be read.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from effect_scene import (BUTTONS, GREEN, H, HIDE, LIBRARY, SAFE, SCRIPTS, W, Faces, Problem, Project, contrast, head,
                          inject, luminance, only, records, silhouette, splits, window)

GRID = 4                       # masks are compared at a quarter of the size
READ = 0.3                     # seconds a person needs to read a word


# ---------------------------------------------------------------- values

def text_value(name, rule, value):
    if not isinstance(value, str) or not value.strip():
        raise Problem(f'"{name}" has to be a text, not empty')
    import unicodedata
    value = " ".join(unicodedata.normalize("NFC", value).split())
    if not rule["min"] <= len(value) <= rule["max"]:
        raise Problem(f'"{name}" has {len(value)} characters and takes from {rule["min"]} to {rule["max"]}: "{value}"')
    return value


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def values_of(record, given):
    """The values of an entry checked against the record of its effect."""
    unknown = set(given) - set(record["values"])
    if unknown:
        raise Problem(f'{record["id"]} has no value called {", ".join(sorted(unknown))}: it takes {", ".join(record["values"])}')
    out = {}
    for name, rule in record["values"].items():
        value = given.get(name, rule.get("default"))
        if value is None:
            if rule.get("required"):
                raise Problem(f'"{name}" is missing: {rule["help"]}')
            out[name] = None
        elif rule["type"] == "text":
            out[name] = text_value(name, rule, value)
        elif rule["type"] == "choice":
            if value not in rule["options"]:
                raise Problem(f'"{name}" is one of {", ".join(rule["options"])}, not {value!r}')
            out[name] = value
        elif rule["type"] == "bars":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} columns')
            for bar in value:
                if not isinstance(bar, dict) or set(bar) != {"label", "value"} or not number(bar["value"]) or bar["value"] < 0:
                    raise Problem(f'each column is {{"label": text, "value": number from zero up}}, not {json.dumps(bar, ensure_ascii=False)}')
            out[name] = [{"label": text_value("label", {"min": 1, "max": 22}, str(b["label"])), "value": b["value"]} for b in value]
        elif rule["type"] == "format":
            known = {"prefix": "", "suffix": "", "decimals": 0, "thousands": ".", "decimal": ","}
            if not isinstance(value, dict) or set(value) - set(known):
                raise Problem(f'"{name}" takes {", ".join(known)}')
            out[name] = {**known, **value}
            if out[name]["decimals"] not in range(5):
                raise Problem('"decimals" goes from 0 to 4')
        elif not number(value) or rule["type"] == "index" and value != int(value):
            raise Problem(f'"{name}" has to be a number: {rule["help"]}')
        else:
            out[name] = value
    return out


def figure(value, form):
    """The number as it reads on screen; it fails when the format would show a different number."""
    text = f"{value:,.{form['decimals']}f}"
    if abs(float(text.replace(",", "")) - value) > 1e-9 * max(1, abs(value)):
        raise Problem(f'{value} does not fit in {form["decimals"]} decimals: it would read {text}')
    text = text.replace(",", "\0").replace(".", form["decimal"]).replace("\0", form["thousands"])
    return f"{form['prefix']}{text}{form['suffix']}"


# ---------------------------------------------------------------- the shot

class Shot:
    """What is on screen while an effect lasts, measured on frames of the project without its effects."""

    def __init__(self, project, entry, frames, faces, times):
        self.times = times
        self.camera, self.cutout = project.layers(entry)
        self.scene = [frames["scene"][project.frame(t)] for t in times]
        self.camera_view = [frames["camera"][project.frame(t)] for t in times]
        self.faces = [faces.boxes(s) for s in self.scene]
        if self.cutout:
            self.bodies = [silhouette(frames["cutout"][project.frame(t)]) for t in times]
            self.bare = [frames.get("bare", {}).get(project.frame(t)) for t in times]
        else:
            self.bodies = [faces.people(s) for s in self.scene]
        self.people = [faces.people(s) for s in self.camera_view]
        self.heads = [head(f[0], b) if f else None for f, b in zip(self.faces, self.bodies)]
        seen = [h for h in self.heads if h]
        self.head = (min(h[0] for h in seen), min(h[1] for h in seen), max(h[2] for h in seen), max(h[3] for h in seen)) if seen else None
        # what the piece paints over the speaker (subtitles, graphics): the effect cannot cover it nor sit under it
        self.others = np.any([np.zeros((H, W), bool)] + [np.abs(a.astype(np.int16) - b).max(axis=2) > 30 for a, b in zip(self.scene, self.camera_view)], axis=0)

    def need_head(self):
        lost = [t for t, h in zip(self.times, self.heads) if h is None]
        if lost:
            raise Problem(f"no face found at {', '.join(f'{t:.2f}' for t in lost[:4])} s: the effect cannot be placed around the speaker")
        return self.head


def cutout_problems(project, entry, shot):
    """What is wrong with the cutout in the section an effect uses."""
    out = []
    for t, face, body, person in zip(shot.times, shot.faces, shot.bodies, shot.people):
        if not face:
            continue
        x0, y0, x1, y1 = face[0]
        rows, cols = np.ogrid[-1:1:(y1 - y0) * 1j, -1:1:(x1 - x0) * 1j]
        inside = body[y0:y1, x0:x1][rows ** 2 + cols ** 2 <= 0.6].mean()       # its center: the corners of the box are not face
        if inside < 0.97:
            out.append(f"at {t:.2f} s the cutout leaves out {1 - inside:.0%} of the face")
            continue
        up = max(0, y0 - (y1 - y0))
        lost = (person & ~body)[up:y1, x0:x1].sum() / max(1, (y1 - y0) * (x1 - x0))
        if lost > 0.08:
            out.append(f"at {t:.2f} s the cutout leaves out part of the head")
    for t, body, over, bare in zip(shot.times, shot.bodies, shot.camera_view, shot.bare):
        if bare is not None and body.any():
            away = np.abs(over.astype(np.int16) - bare).max(axis=2)[body].mean()
            if away > 14:
                out.append(f"at {t:.2f} s the cutout does not match the camera under it (they differ by {away:.0f} levels): it is out of sync or out of place")
    return out or edge_jumps(project, entry, shot, None, 16)


def edge_jumps(project, entry, shot, box, limit):
    """What check-cutout.py says of the section an effect uses: of the head, or of a box of the canvas."""
    source = shot.cutout.attrs.get("src")
    if not source:
        return []
    begin = max(0, entry["start"] - window(shot.cutout)[0]) + float(shot.cutout.attrs.get("data-media-start") or 0)
    with tempfile.TemporaryDirectory() as folder:
        part = Path(folder) / "part.mov"
        decoder = ["-c:v", "libvpx-vp9"] if source.endswith(".webm") else []
        cut = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *decoder, "-ss", f"{begin:.3f}", "-i", str(project.dir / source),
                              "-t", f"{entry['end'] - entry['start']:.3f}", "-vf", f"scale={W}:{H}", "-an", "-c:v", "qtrle", "-pix_fmt", "argb", str(part)],
                             capture_output=True, text=True)
        if cut.returncode:
            raise Problem(f"the cutout {source} could not be read: {cut.stderr.strip()[-200:]}")
        area = ["--box", ",".join(map(str, box))] if box else []
        done = subprocess.run([sys.executable, str(SCRIPTS / "check-cutout.py"), str(part), "--max", str(limit), *area], capture_output=True, text=True)
    if not done.returncode:
        return []
    return [f"cutout: {line.removeprefix('FAIL ')}" for line in (done.stdout + done.stderr).splitlines() if "FAIL" in line][:3] \
        or [done.stderr.strip()[-200:]]


def cutout_of(project, params, frames, faces, times):
    """The same check of the cutout, for frames taken by check-effect.py."""
    entry = {"start": params["start"], "end": params["end"]}
    _, cutout = project.layers(entry)
    if cutout is None:
        return ["there is no cutout over the effect"]
    out = []
    for t in times:
        found = faces.boxes(frames["plain"][t])
        if found and silhouette(frames["body"][t])[found[0][1]:found[0][3], found[0][0]:found[0][2]].mean() < 0.8:
            out.append(f"at {t:.2f} s it leaves out part of the face")
    return out[:1]


def stamp(params):
    """Tells whether the parameters are the ones this script wrote."""
    import hashlib
    text = json.dumps({k: v for k, v in params.items() if k != "stamp"}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def asked(entry):
    """Tells whether effects.json still asks for the same."""
    import hashlib
    return hashlib.sha256(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]


def clear_rows(mask, x0, x1, top, bottom):
    """The tallest stretch of rows between top and bottom with nothing of the mask between x0 and x1."""
    busy = mask[top:bottom, x0:x1].mean(axis=1) > 0.004
    best, start = (top, top), top
    for y in range(top, bottom + 1):
        if y == bottom or busy[y - top]:
            if y - start > best[1] - best[0]:
                best = (start, y)
            start = y + 1
    return best


def leaving(project, end, seconds):
    """When an effect starts to leave the screen: never, if it ends with the piece, so the last frame still says it."""
    return end if project.end and end > project.end - 0.05 else end - seconds


# ---------------------------------------------------------------- word-behind

def word_behind(project, entry, record, v, shot):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    settle, leave = a + 0.6, leaving(project, b, 0.34)
    words = len(v["text"].split())
    need = 0.6 + 0.34 + READ * words + 0.4
    if b - a < need:
        raise Problem(f"it lasts {b - a:.1f} s and needs {need:.1f} s to be read")
    x0, top, x1, chin = shot.need_head()
    font = project.font("--font-display", 700)
    body = np.any(shot.bodies, axis=0)[::GRID, ::GRID]
    blocked = body | shot.others[::GRID, ::GRID]

    def fits(lines, size, last):
        """(letters hidden, highest ink) with the last baseline at that height."""
        worst, y = 0, last - pitch * (len(lines) - 1)
        for text, left in zip(lines, lefts):
            for _, mask in font.letters(text, size, left, y, GRID):
                area = mask.sum()
                under = mask & blocked
                if area and under.any():
                    band = (y / GRID - np.flatnonzero(under.any(axis=1))[0]) / (font.cap * size / GRID)
                    worst = max(worst, under.sum() / area, 0.5 * band if band > 0.22 else 0)
            y += pitch
        return worst

    best = None
    for lines in splits(v["text"], limits["lines"]):
        inks = [font.ink(line) for line in lines]
        size = min(limits["cap"][1] / font.cap, *(930 / (i[2] - i[0]) for i in inks))
        while size * font.cap >= limits["cap"][0] and (best is None or size > best["size"] * 1.02):
            size = math.floor(size)
            pitch = size * (font.cap * 1.12 + max([0] + [i[1] - font.cap for i in inks[1:]]) + max([0] + [i[3] for i in inks[:-1]]))
            lefts = [540 - size * (i[0] + i[2]) / 2 for i in inks]
            last = math.ceil(SAFE[1] + 4 + size * inks[0][1] + pitch * (len(lines) - 1))
            if fits(lines, size, last) <= limits["hidden"]:
                while last + 6 < 1400 and fits(lines, size, last + 6) <= limits["hidden"]:
                    last += 6
                best = {"size": size, "lines": lines, "lefts": lefts, "last": last, "pitch": pitch, "ink": inks}
                break
            size *= 0.96
    if best is None:
        room = top - SAFE[1]
        raise Problem(f'"{v["text"]}" does not fit behind the head: there are {max(0, room)} px between the app\'s zone and the head, and with '
                      f'that the letters would be under {limits["cap"][0]} px tall or hidden by the head')
    size, last = best["size"], best["last"]
    baselines = [last - best["pitch"] * (len(best["lines"]) - 1 - i) for i in range(len(best["lines"]))]
    y0 = int(baselines[0] - best["ink"][0][1] * size)
    area = np.zeros((H, W), bool)
    area[y0:int(last), int(min(best["lefts"])):int(1080 - min(best["lefts"]))] = True
    # Behind the letters the edge of the cutout is seen against a strong contrast; the rest of the head, only against a darker room.
    x_left = max(0, int(min(best["lefts"])) - 20)
    rough = edge_jumps(project, entry, shot, (x_left, max(0, y0 - 20), W - 2 * x_left, int(last) + 40 - max(0, y0 - 20)), 6)
    if rough:
        raise Problem("the cutout is not good enough where the letters touch the head, make it again (references/hyperframes/cutout.md) or choose another take: " + "; ".join(rough))
    behind = [luminance(c[area & ~m]) for c, m in zip(shot.camera_view, shot.bodies) if (area & ~m).any()]
    room = float(np.percentile(np.concatenate(behind), 92)) if behind else 0.2
    dark, letters = luminance(project.color("--bg")), luminance(project.color("--accent" if v["tone"] == "accent" else "--text"))
    for dim in np.arange(0.3, 0.8, 0.04):
        ratio = contrast(letters, room * (1 - dim) ** 2.2 + dark * dim)
        if ratio >= 4.2:
            break
    else:
        if ratio < 3.2:
            raise Problem(f'the {v["tone"]} letters would have a contrast of {ratio:.1f} over this room: try the other "tone"')
    params = {"tone": v["tone"], "weight": font.weight, "size": size, "depth": max(12, round(size * 0.12)), "dim": round(float(dim), 2),
              "travel": int(min(760, max(360, chin + (chin - top) * 0.5 - y0))), "sway": 5, "settle": settle, "leave": leave,
              "head": {"x": (x0 + x1) // 2, "y": (top + chin) // 2, "r": max(80, (chin - top) // 2)},
              "lines": [{"text": t, "left": round(left, 1), "top": font.top(y, size), "baseline": round(y)}
                        for t, left, y in zip(best["lines"], best["lefts"], baselines)],
              "read": {"behind": {"from": settle, "until": leave, "visible": 1 - limits["hidden"] - 0.03}}}
    return params, f"letters {size * font.cap:.0f} px tall in {len(best['lines'])} line(s), room dimmed {dim:.0%}"


# ---------------------------------------------------------------- strike-replace

def strike_replace(project, entry, record, v, shot):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    if v["old"].casefold() == v["new"].casefold():
        raise Problem('"old" and "new" are the same text')
    x0, top, x1, chin = shot.need_head()
    font = project.font("--font-display", 700)
    zones = {}
    for name, (y0, y1) in {"below": (chin + 34, SAFE[3]), "above": (SAFE[1], top - 26)}.items():
        if v["place"] in ("auto", name) and y1 - y0 > 120:
            y0, y1 = clear_rows(shot.others, 60, 1020, int(y0), int(y1))
            for left, right in ([(150, 930), (60, 930)] if y1 > BUTTONS[1] - 10 else [(60, 1020)]):
                zones[f"{name} {left}"] = (left, y0 + 4, right, y1 - 4)
    old_ways = [(ls, [font.ink(t) for t in ls]) for ls in splits(v["old"], limits["lines"])]
    new_ways = [(ls, [font.ink(t) for t in ls]) for ls in splits(v["new"], limits["lines"])]

    def block(inks, size):
        """(width, height, baselines from the top) of a plate around lines at a size."""
        pad = size * 0.3
        pitch = size * (font.cap * 1.3 + max([0] + [i[1] - font.cap for i in inks[1:]]) + max([0] + [i[3] * 0.7 for i in inks[:-1]]))
        first = pad + max(font.cap, inks[0][1]) * size
        height = first + pitch * (len(inks) - 1) + pad + inks[-1][3] * size * 0.6
        return max(i[2] - i[0] for i in inks) * size + 2.6 * pad, height, [first + pitch * i for i in range(len(inks))]

    def largest(ways, wide, tall, top_size):
        """The largest size at which one of the ways of cutting a text fits, with its plate."""
        for size in range(top_size, limits["size"][0] - 1, -4):
            for lines, inks in ways:
                w, h, baselines = block(inks, size)
                if w <= wide and h <= tall:
                    return lines, inks, size, w, h, baselines
        return None

    best = None
    for name, (left, y0, right, y1) in zones.items():
        wide, tall = (right - left) * 0.95, y1 - y0 - 26           # what the tilt and the thickness take
        old, new = largest(old_ways, wide, tall, 150), largest(new_ways, wide, tall, limits["size"][1])
        if not old or not new:
            continue
        nice = (14 if left == 1080 - right else 0) + (6 if name.startswith("below") else 0)
        # The struck idea stays above the new one only when both keep a good size; otherwise it falls away and leaves the place to it.
        options = [{"stays": False, "scale": 1, "old": old, "new": new, "score": new[2] + 0.3 * old[2] + nice}]
        for size in range(new[2], round(new[2] * 0.7) - 1, -4):
            small = largest(new_ways, wide, tall, size)
            first = largest(old_ways, wide, tall, round(small[2] * 1.15)) if small else None
            scale = min(0.72, (tall - small[4] + 8) / first[4]) if first else 0
            if scale >= 0.45 and scale * first[2] >= 46:
                options.append({"stays": True, "scale": scale, "old": first, "new": small, "score": small[2] + 0.3 * first[2] + 0.75 * scale * first[2] + nice})
        for option in options:
            if best is None or option["score"] > best["score"]:
                best = {**option, "zone": (left, y0, right, y1), "name": name.split()[0]}
    if best is None:
        room = {n.split()[0]: z[3] - z[1] for n, z in zones.items()}
        raise Problem(f'"{v["old"]}" and "{v["new"]}" do not fit in letters of {limits["size"][0]} px without covering the face (free height: '
                      + (", ".join(f"{h} px {n} the head" for n, h in room.items()) or "none") + ")")
    left, y0, right, y1 = best["zone"]
    center = (left + right) / 2
    ow, oh, nh = best["old"][3], best["old"][4], best["new"][4]
    # The plates are as wide as each other so they read as one object that changes.
    ow = nw = max(ow, best["new"][3])
    scale, stays = best["scale"], best["stays"]
    total = oh * scale + nh - 8 if stays else max(oh, nh)
    head_side = y0 + 8 if best["name"] == "below" else y1 - 18 - total
    new_y = head_side + (oh * scale - 8 if stays else (total - nh) / 2)
    old_y = min(max(head_side + (total - oh) / 2, y0 + 4), y1 - 18 - oh)

    def plate(lines, inks, size, w, h, baselines, y):
        rows = []
        for text, ink, base in zip(lines, inks, baselines):
            x = w / 2 - size * (ink[0] + ink[2]) / 2
            rows.append({"text": text, "left": round(x, 1), "top": font.top(base, size), "baseline": round(y + base), "width": round(size * (ink[2] - ink[0])),
                         "strike": round(base - font.cap * size * 0.46, 1)})
        return {"x": round(center - w / 2, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1), "size": size, "lines": rows}

    old = plate(*best["old"][:3], ow, oh, best["old"][5], old_y)
    new = plate(*best["new"][:3], nw, nh, best["new"][5], new_y)
    stroke = 0.24
    read_old, read_new = max(0.5, READ * len(v["old"].split())), max(0.7, READ * len(v["new"].split()) + 0.2)
    strike = v["strike"] if v["strike"] is not None else a + 0.45 + read_old
    if strike < a + 0.45 + read_old - 0.001:
        raise Problem(f"the bar would cross the old idea at {strike:.2f} s, before it can be read: from {a + 0.45 + read_old:.2f} s on")
    replace = strike + stroke * len(old["lines"]) + 0.42
    landed, leave = replace + 0.55, leaving(project, b, 0.3)
    if leave - landed < read_new:
        raise Problem(f"it ends at {b:.2f} s and the new idea needs until {landed + read_new + 0.3:.2f} s to be read")
    params = {"weight": font.weight, "depth": 26, "round": 26, "bar": round(max(12, old["size"] * 0.15)), "eye": round(y0 + (y1 - y0) / 2 - 420),
              "center": {"x": round(center), "y": round((y0 + y1) / 2)}, "stroke": stroke, "side": 1 if best["name"] == "below" else -1, "old": old, "new": new,
              "stays": stays, "back": {"y": round(head_side + oh * scale / 2 - (old_y + oh / 2), 1) if stays else 0, "scale": round(scale, 3)},
              "strike": strike, "replace": replace, "landed": landed, "leave": leave,
              "read": {"old": {"from": a + 0.45, "until": strike, "visible": 0.97}, "new": {"from": landed, "until": leave, "visible": 0.97}}}
    return params, f'{best["name"]} the head, letters of {old["size"]} and {new["size"]} px, the bar crosses at {strike:.2f} s, the old idea {"stays above" if stays else "falls away"}'


# ---------------------------------------------------------------- real-chart

def real_chart(project, entry, record, v, shot):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    bars, form = v["bars"], v["format"]
    top_value = max(x["value"] for x in bars)
    if top_value <= 0:
        raise Problem("all the figures are zero")
    if len({x["label"].casefold() for x in bars}) != len(bars):
        raise Problem("two columns have the same label")
    light = v["highlight"] if v["highlight"] >= 0 else len(bars) + v["highlight"]
    if not 0 <= light < len(bars):
        raise Problem(f'"highlight" is {v["highlight"]} and there are {len(bars)} columns')
    show, plain = project.font("--font-display", 700), project.font("--font-text", 600)

    if v["place"] == "full":
        box, inner, window_ = (0, 0, W, H), (64, 236, 936, 1396), False       # clear of the app's buttons
    else:
        x0, top, x1, chin = shot.need_head()
        y0, y1 = clear_rows(shot.others, 60, 1020, SAFE[1], max(SAFE[1], top - 30))
        if y1 - y0 < 640:
            raise Problem(f'there are {y1 - y0} px free above the head and the chart needs 640: use "place": "full" or a layout with the speaker lower')
        box, inner, window_ = (60, y0, 960, y1 - y0), (48, 44, 912 if y1 < BUTTONS[1] else 876, y1 - y0 - 34), True
    left, y_top, right, y_bottom = inner
    wide = right - left

    def lines_in(text, font, sizes, width, most):
        for size in sizes:
            for lines in sorted(splits(text, most), key=lambda ls: (len(ls), max(map(len, ls)))):
                if all((i[2] - i[0]) * size <= width for i in map(font.ink, lines)):
                    return size, lines
        return None

    def rows(lines, font, size, first, pitch, place):
        out = []
        for n, text in enumerate(lines):
            ink, base = font.ink(text), first + n * pitch
            out.append({"text": text, "left": round(place(ink, size), 1), "top": font.top(base, size), "baseline": round(box[1] + base)})
        return out

    title = lines_in(v["title"], show, range(84 if v["place"] == "full" else 64, 47, -4), wide, 2)
    source = lines_in(v["source"], plain, (38, 36), wide, 2)
    if not title or not source:
        raise Problem(f'the {"title" if not title else "source"} does not fit in two lines')
    pitch = min(wide / len(bars), 330)
    label_width = pitch - 16
    label = next(([size, [lines_in(x["label"], plain, [size], label_width, 2) for x in bars]] for size in range(48, 35, -2)
                  if all(lines_in(x["label"], plain, [size], label_width, 2) for x in bars)), None)
    if not label:
        longest = max(bars, key=lambda x: plain.ink(x["label"])[2])["label"]
        raise Problem(f'the label "{longest}" does not fit under its column with {len(bars)} columns: shorten it or use fewer columns')
    texts = [figure(x["value"], form) for x in bars]

    def figure_size(text, sizes):
        ink = show.ink(text)
        return next((s for s in sizes if (ink[2] - ink[0]) * s <= pitch - 14), None)
    big = figure_size(texts[light], range(108, 43, -4))
    small = min((figure_size(t, range(68, 43, -4)) or 0 for i, t in enumerate(texts) if i != light), default=0)
    if not big or not small:
        raise Problem(f'the figure "{max(texts, key=len)}" does not fit over its column: use a larger unit in the title, or fewer columns')
    small = min(small, big)

    size_t, title_lines = title
    first = y_top + show.cap * size_t
    title_rows = rows(title_lines, show, size_t, first, size_t * 1.08, lambda ink, s: left - ink[0] * s)
    title_end = first + size_t * 1.08 * (len(title_lines) - 1) + size_t * 0.24
    size_s, source_lines = source
    source_first = y_bottom - size_s * 0.28 - size_s * 1.18 * (len(source_lines) - 1)
    source_rows = rows(source_lines, plain, size_s, source_first, size_s * 1.18, lambda ink, s: left - ink[0] * s)
    size_l = label[0]
    most = max(len(x[1]) for x in label[1])
    base = source_first - plain.cap * size_s - 34 - size_l * (0.3 + 1.1 * most) - 24
    bar_width = round(min(190, pitch * 0.6))
    depth = round(bar_width * 0.8)
    tall = base - (title_end + 46 + show.cap * big + 34)
    if tall < 200:
        raise Problem("the title, the labels and the source leave no height for the columns")
    eye = base - tall - 190
    short = min((x["value"] for x in bars if x["value"] > 0))
    if tall * short / top_value < limits["shortest"]:
        raise Problem(f"{figure(short, form)} next to {figure(top_value, form)} would be a column of {tall * short / top_value:.1f} px: "
                      "the difference is too large for columns to scale")
    order = [i for i in range(len(bars)) if i != light] + [light]
    grow = 0.6
    starts = {i: a + 0.35 + n * 0.17 + (0.2 if i == light else 0) for n, i in enumerate(order)}
    x_first = (left + right) / 2 - pitch * len(bars) / 2
    columns = []
    for i, x in enumerate(bars):
        middle, h = x_first + pitch * (i + 0.5), tall * x["value"] / top_value
        size = big if i == light else small
        back = eye + (base - h - eye) * 1500 / (1500 + depth)       # where the far edge of the column's top is seen
        columns.append({"value": x["value"], "x": round(middle - bar_width / 2, 2), "h": round(h, 2), "at": round(starts[i], 3),
                        "label": {"size": size_l, "lines": rows(label[1][i][1], plain, size_l, base + 24 + size_l * 0.9, size_l * 1.1,
                                                                lambda ink, s: middle - s * (ink[0] + ink[2]) / 2)},
                        "figure": {"size": size, **rows([texts[i]], show, size, back - 24, 0, lambda ink, s: middle - s * (ink[0] + ink[2]) / 2)[0]}})
    done = max(starts.values()) + grow + 0.2
    words = sum(len(t.split()) for t in [v["title"], *texts, *(x["label"] for x in bars)])
    need = max(done - a + 0.8, 0.6 + READ * words)
    if b - a < need:
        raise Problem(f"it lasts {b - a:.1f} s and its title, labels and figures need {need:.1f} s to be read")
    params = {"box": dict(zip("xywh", box)), "window": window_, "weight": show.weight, "textWeight": plain.weight, "depth": depth,
              "barWidth": bar_width, "base": round(base, 1), "eye": round(eye, 1), "grow": grow, "highlight": light, "bars": columns,
              "title": {"size": size_t, "lines": title_rows}, "source": {"size": size_s, "lines": source_rows},
              "covers": "frame" if v["place"] == "full" else "part", "scale": round(tall / top_value, 6),
              "read": {"*": {"from": done, "until": b, "visible": 0.97}}}
    return params, f"{len(bars)} columns up to {tall:.0f} px, figures of {small} and {big} px"


PLAN = {"word-behind": word_behind, "strike-replace": strike_replace, "real-chart": real_chart}


# ---------------------------------------------------------------- commands

def entries_of(project):
    path = project.dir / "effects.json"
    if not path.is_file():
        raise Problem(f"{path} does not exist (see --help)")
    try:
        entries = json.loads(path.read_text())["effects"]
        assert isinstance(entries, list) and all(isinstance(e, dict) for e in entries)
    except (ValueError, KeyError, TypeError, AssertionError):
        raise Problem(f'{path} is not {{"effects": [...]}}') from None
    return entries


def check_entry(project, entry, library, seen):
    name = entry.get("id")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise Problem('"id" has to be a short name in lowercase, digits and hyphens')
    if name in seen or project.by_id(name):
        raise Problem(f'the id "{name}" is already used in the project')
    seen.append(name)
    unknown = set(entry) - {"id", "effect", "start", "end", "values", "camera", "cutout", "z"}
    if unknown:
        raise Problem(f'an entry does not take {", ".join(sorted(unknown))}')
    record = library.get(entry.get("effect"))
    if not record:
        raise Problem(f'there is no effect "{entry.get("effect")}": there are {", ".join(library)}')
    if not number(entry.get("start")) or not number(entry.get("end")) or not 0 <= entry["start"] < entry["end"]:
        raise Problem('"start" and "end" are seconds of the composition')
    if project.end and entry["end"] > project.end + 0.01:
        raise Problem(f"it ends at {entry['end']:g} s and the composition at {project.end:g} s")
    entry["start"], entry["end"] = project.frame(entry["start"]), project.frame(entry["end"])
    low, high = record["limits"]["seconds"]
    if not low <= entry["end"] - entry["start"] <= high:
        raise Problem(f"it lasts {entry['end'] - entry['start']:.1f} s and {record['id']} takes from {low} to {high} s")
    values = values_of(record, entry.get("values") or {})
    camera, cutout = project.layers(entry)
    whole = lambda n: n is not None and window(n)[0] <= entry["start"] + 0.02 and window(n)[1] >= entry["end"] - 0.02
    if "camera" in record["needs"] and not whole(camera):
        raise Problem("there is no camera on screen for all of it")
    if "cutout" in record["needs"] and not whole(cutout):
        raise Problem("there is no cutout of the speaker for all of it: make it with cutout.py and mount it over the camera "
                      "(references/hyperframes/cutout.md), or choose an effect that goes in front")
    return record, values


def place(folder, jobs):
    project, library, faces = Project(folder), records(), None
    ready, failed, seen, used = [], [], [], {}
    entries = entries_of(project)
    for entry in entries:
        original = asked(entry)
        try:
            record, values = check_entry(project, entry, library, seen)
            used[record["id"]] = used.get(record["id"], 0) + 1
            if used[record["id"]] > record["limits"]["perVideo"]:
                raise Problem(f'{record["id"]} is already used {record["limits"]["perVideo"]} times in this video, its limit')
            ready.append(({**entry, "asked": original}, record, values))
        except Problem as e:
            failed.append((entry, e))
    times, kinds = {}, {"scene": set(), "camera": set(), "cutout": set(), "bare": set()}
    for entry, record, values in ready:
        alone = values.get("place") == "full"                       # the speaker is off screen: there is no shot to measure
        n = 0 if alone else max(4, min(8, math.ceil((entry["end"] - entry["start"]) / 0.6)))
        times[entry["id"]] = [project.frame(t) for t in np.linspace(entry["start"] + 0.1, entry["end"] - 0.1, n)]
        for kind in ("scene", "camera") + (("cutout",) if project.layers(entry)[1] else ()):
            kinds[kind] |= set(times[entry["id"]])
        if record["layer"] == "behind":
            kinds["bare"] |= set(times[entry["id"]][::3])
    frames = {}
    if ready:
        cameras = sorted({n.attrs["id"] for e, _, _ in ready for n in project.layers(e) if n and n.attrs.get("id")}, key=lambda i: project.by_id(i).start)
        cutouts = [i for i in cameras if any((c := project.layers(e)[1]) and c.attrs.get("id") == i for e, _, _ in ready)]
        pages = {"scene": project.clean, "camera": inject(project.clean, HIDE, only(cameras, after=True)),
                 "cutout": inject(project.clean, GREEN, only(cutouts)),
                 "bare": inject(project.clean, HIDE + "".join(f"#{i}{{opacity:0!important}}" for i in cutouts), only(cameras, after=True))}
        frames = project.shoot({k: (pages[k], kinds[k]) for k in pages if kinds[k]}, jobs)
        faces = Faces()
    blocks = []
    for entry, record, values in ready:
        try:
            shot = Shot(project, entry, frames, faces, times[entry["id"]])
            if record["layer"] == "behind":
                bad = cutout_problems(project, entry, shot)
                if bad:
                    raise Problem("the cutout is not good enough, make it again (references/hyperframes/cutout.md) or choose another take: " + "; ".join(bad[:3]))
            for token, name in (("--font-display", "display"), ("--font-text", "text")):
                lost = project.font(token, 700).missing("".join(str(x) for x in values.values() if isinstance(x, str) and x not in ("auto", "full")))
                if lost:
                    raise Problem(f"the {name} font of the brand does not have {' '.join(lost)}")
            params, said = PLAN[record["id"]](project, entry, record, values, shot)
            blocks.append((entry, record, {"start": entry["start"], "end": entry["end"], **params}, shot))
            print(f"ok   {entry['id']} ({record['id']}): {said}")
        except Problem as e:
            failed.append((entry, e))
    write(project, blocks)
    for entry, reason in failed:
        print(f"FAIL {entry.get('id')} ({entry.get('effect')}): {reason}")
        if entry.get("effect") in library:
            print("     instead: " + "; ".join(library[entry["effect"]]["alternatives"]))
    print(f"{len(blocks)} of {len(entries)} effects placed in {project.index}")
    return 1 if failed else 0


def write(project, blocks):
    """Puts the effects in the page; without any, leaves it as it was before the first one."""
    html, inserts = project.clean, []

    def tidy(value):
        return round(value, 4) if isinstance(value, float) else {k: tidy(x) for k, x in value.items()} if isinstance(value, dict) \
            else [tidy(x) for x in value] if isinstance(value, list) else value
    used = {record["id"] for _, record, _, _ in blocks}
    folder = project.dir / "assets/effects"
    for name in LIBRARY.iterdir():
        for ext in ("css", "js"):
            if name.is_dir() and name.name in used:
                folder.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(name / f"component.{ext}", folder / f"{name.name}.{ext}")
    lower = html.lower()
    ends = {"head": lower.find("</head>"), "body": lower.rfind("</body>")}
    if blocks and min(ends.values()) < 0:
        raise Problem("index.html needs its </head> and </body> tags")
    wrap = lambda name, text: f"<!-- effect:{name} -->{text}<!-- /effect:{name} -->\n"
    for name in sorted(used):
        inserts.append((ends["head"], wrap(name, f'<link rel="stylesheet" href="assets/effects/{name}.css">')))
        inserts.append((ends["body"], wrap(name, f'<script src="assets/effects/{name}.js"></script>')))
    for n, (entry, record, params, shot) in enumerate(blocks):
        name = entry["id"]
        z = f' style="z-index:{int(entry["z"])}"' if entry.get("z") is not None else ""
        layer = (f'<div id="{name}" class="clip fx-{record["id"]}" data-effect="{record["id"]}" data-start="{params["start"]:g}" '
                 f'data-duration="{params["end"] - params["start"]:.4g}" data-track-index="{5 + n % 5}"{z}></div>')
        at = project.behind(shot.camera, shot.cutout) if record["layer"] == "behind" else project.root.close
        inserts.append((at, wrap(name, layer)))
        params = tidy({**params, "asked": entry["asked"]})
        data = json.dumps({**params, "stamp": stamp(params)}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        inserts.append((ends["body"], wrap(name, f'<script type="application/json" id="{name}-values">{data}</script><script>effects["{record["id"]}"]'
                                                 f'("{name}",JSON.parse(document.getElementById("{name}-values").textContent),window.__timelines["main"]);</script>')))
    out, last = [], 0
    for at, text in sorted(inserts, key=lambda i: i[0]):
        out += [html[last:at], text]
        last = at
    project.index.write_text("".join(out) + html[last:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("list").add_argument("--moment")
    sub.add_parser("show").add_argument("effect")
    p = sub.add_parser("place")
    p.add_argument("project")
    p.add_argument("--jobs", type=int, default=2, help="browsers at the same time")
    sub.add_parser("clear").add_argument("project")
    args = ap.parse_args()
    library = records()
    if args.command == "list":
        for r in library.values():
            if not args.moment or any(args.moment.casefold() in m for m in r["moments"]):
                print(f"{r['id']}: {r['what']}\n  moments: {', '.join(r['moments'])}\n  use: {r['use']}\n  avoid: {r['avoid']}")
        return 0
    if args.command == "show":
        if args.effect not in library:
            raise Problem(f'there is no effect "{args.effect}": there are {", ".join(library)}')
        print(json.dumps(library[args.effect], ensure_ascii=False, indent=2))
        return 0
    if args.command == "clear":
        write(Project(args.project), [])
        return 0
    return place(args.project, args.jobs)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as e:
        print(f"effects: {e}", file=sys.stderr)
        sys.exit(2)
