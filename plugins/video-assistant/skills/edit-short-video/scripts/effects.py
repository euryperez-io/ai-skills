#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["numpy", "pillow", "scipy", "mediapipe<0.10.22", "uharfbuzz", "fonttools", "brotli", "skia-pathops"]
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
"cut": true says that the shot is cut right at its end: the effect stays whole until there instead of leaving by itself.
"z" sets the z-index of the layer in a project that uses them; an effect with a layer behind the speaker and another in
front takes both: [behind, front].

It copies the component to assets/effects/ of the project and writes, between comments with the id, a layer and its
parameters. Never edit those by hand: change effects.json and place them again. Then check them with check-effect.py.

The effects are the plugin's (assets/effects/) and the workspace's own (paths.effects), which win with the same id.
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
from html import escape
from pathlib import Path

import numpy as np
from PIL import Image

from effect_frames import FRAMES, join
from effect_scene import (BUTTONS, GREEN, H, HIDE, LIBRARY, READ, SAFE, SCRIPTS, W, Faces, Problem, Project, clip_info,
                          contrast, figure, head, homes, inject, luminance, only, own_code, records, silhouette, splits, window)
from text_sizes import least_size, least_sizes, steps

GRID = 4                       # masks are compared at a quarter of the size
FULL = (60, 236, 1020, BUTTONS[1] - 10)         # where a block goes when its effect takes the whole frame
TALL = (W - BUTTONS[0] + 12, 236, BUTTONS[0] - 12, SAFE[3] - 10)        # or beside the app's buttons, if it is narrow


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
        elif rule["type"] == "steps":
            takes, extra = {"text", "at"} if rule.get("timed") else {"text"}, {"note"} if "note" in rule else set()
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} texts')
            for step in value:
                if not isinstance(step, dict) or not takes <= set(step) <= {"text", "at"} | extra or not number(step.get("at", 0)):
                    raise Problem(f'each one of "{name}" is {{"text": text, "at": second of the video{", " + chr(34) + "note" + chr(34) + ": its date or time" if extra else ""}}}, not {json.dumps(step, ensure_ascii=False)}')
            out[name] = [{"text": text_value("text", {"min": 2, "max": rule["chars"]}, s["text"]), "at": s.get("at"),
                          **({"note": text_value("note", {"min": 1, "max": rule["note"]}, s["note"]) if "note" in s else None} if extra else {})} for s in value]
            said = [s["at"] for s in out[name] if s["at"] is not None]
            if said != sorted(said):
                raise Problem(f'the seconds of "{name}" go in order')
        elif rule["type"] == "costs":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} amounts')
            for item in value:
                if not isinstance(item, dict) or not {"text", "amount"} <= set(item) <= {"text", "amount", "at"} or not number(item["amount"]) or not item["amount"] or not number(item.get("at", 0)):
                    raise Problem(f'each one of "{name}" is {{"text": text, "amount": number, "at": second of the video}}, not {json.dumps(item, ensure_ascii=False)}')
            out[name] = [{"text": text_value("text", {"min": 2, "max": rule["chars"]}, x["text"]), "amount": x["amount"], "at": x.get("at")} for x in value]
        elif rule["type"] == "pictures":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"] or not all(isinstance(x, str) and x for x in value):
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} files of the project')
            out[name] = value
        elif rule["type"] == "logos":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} logos')
            for logo in value:
                if not isinstance(logo, dict) or not {"name", "src"} <= set(logo) <= {"name", "src", "base", "at"} or logo.get("base", "light") not in ("light", "dark") or not number(logo.get("at", 0)):
                    raise Problem(f'each logo is {{"name": text, "src": file of the project, "base": "light" or "dark", "at": second}}, not {json.dumps(logo, ensure_ascii=False)}')
            out[name] = [{"name": text_value("name", {"min": 1, "max": 18}, x["name"]), "src": str(x["src"]), "base": x.get("base", "light"), "at": x.get("at")} for x in value]
        elif rule["type"] == "headlines":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} headlines')
            for item in value:
                if not isinstance(item, dict) or not {"text", "source", "date"} <= set(item) <= {"text", "source", "date", "at"} or not number(item.get("at", 0)):
                    raise Problem(f'each headline is {{"text": as it was published, "source": its outlet, "date": its date, "at": second}}, not {json.dumps(item, ensure_ascii=False)}')
            out[name] = [{"text": text_value("text", {"min": 8, "max": rule["chars"]}, x["text"]), "source": text_value("source", {"min": 2, "max": 26}, x["source"]),
                          "date": text_value("date", {"min": 4, "max": 18}, x["date"]), "at": x.get("at")} for x in value]
        elif rule["type"] == "names":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} names')
            out[name] = [text_value(name, {"min": 1, "max": rule["chars"]}, x) for x in value]
            if len({x.casefold() for x in out[name]}) < len(value):
                raise Problem(f'"{name}" has the same name twice')
        elif rule["type"] == "ranked":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} things')
            for item in value:
                if not isinstance(item, dict) or set(item) != {"text", "level", "at"} or not number(item["at"]):
                    raise Problem(f'each one of "{name}" is {{"text": text, "level": its level, "at": second of the video}}, not {json.dumps(item, ensure_ascii=False)}')
            out[name] = [{"text": text_value("text", {"min": 1, "max": rule["chars"]}, x["text"]), "level": str(x["level"]), "at": x["at"]} for x in value]
            if [x["at"] for x in value] != sorted(x["at"] for x in value):
                raise Problem(f'the seconds of "{name}" go in order')
        elif rule["type"] == "clip":
            takes, named = ({"src", "label"}, '"label": text, ') if "chars" in rule else ({"src"}, "")
            if not isinstance(value, dict) or not takes <= set(value) <= takes | {"from", "crop"} or not number(value.get("from", 0)) or value.get("from", 0) < 0 \
                    or "crop" in value and not (isinstance(value["crop"], list) and len(value["crop"]) == 4 and all(map(number, value["crop"])) and min(value["crop"]) >= 0 and min(value["crop"][2:]) > 0):
                raise Problem(f'"{name}" is {{"src": file of the project, {named}"from": second of the clip, "crop": [x, y, width, height] in its pixels}}, not {json.dumps(value, ensure_ascii=False)}')
            out[name] = {"src": str(value["src"]), "from": value.get("from", 0), "crop": value.get("crop"), **({"label": text_value("label", {"min": 2, "max": rule["chars"]}, value["label"])} if "label" in takes else {})}
        elif rule["type"] == "screens":
            if not isinstance(value, list) or not rule["min"] <= len(value) <= rule["max"]:
                raise Problem(f'"{name}" takes from {rule["min"]} to {rule["max"]} screenshots')
            for shot in value:
                if not isinstance(shot, dict) or not {"src"} <= set(shot) <= {"src", "click", "at"} or not number(shot.get("at", 0)) \
                        or "click" in shot and not (isinstance(shot["click"], list) and len(shot["click"]) == 2 and all(map(number, shot["click"]))):
                    raise Problem(f'each screenshot is {{"src": file of the project, "click": [x, y] in its pixels, "at": second of the video}}, not {json.dumps(shot, ensure_ascii=False)}')
            out[name] = [{**shot, "src": str(shot["src"])} for shot in value]
        elif rule["type"] == "area":
            if not isinstance(value, list) or len(value) != 4 or not all(map(number, value)) or min(value[:2]) < 0 or min(value[2:]) <= 0:
                raise Problem(f'"{name}" is [x, y, width, height] in pixels of the screenshot')
            out[name] = value
        elif rule["type"] == "box":
            if not isinstance(value, list) or len(value) != 4 or not all(map(number, value)) or min(value[2:]) < 1 \
                    or value[0] < 0 or value[1] < 0 or value[0] + value[2] > W or value[1] + value[3] > H:
                raise Problem(f'"{name}" is [x, y, width, height] in pixels of the canvas ({W}x{H})')
            out[name] = value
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


def texts_of(record, values):
    """Everything that is written on screen, to look for letters the font does not have."""
    out = []
    for name, rule in record["values"].items():
        value = values[name]
        if rule["type"] == "text" and value:
            out.append(value)
        elif rule["type"] == "names" and value:
            out += value
        elif rule["type"] in ("bars", "steps", "costs", "logos", "ranked") and value:
            out += [(x.get("text") or x.get("label") or x.get("name")) + (x.get("note") or "") for x in value]
        elif rule["type"] == "clip" and value:
            out.append(value.get("label", ""))
        elif rule["type"] == "headlines" and value:
            out += [x[k] for x in value for k in ("text", "source", "date")]
    return "".join(out)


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
        self.hands = faces.hands
        self.heads = [head(f[0], b) if f else None for f, b in zip(self.faces, self.bodies)]
        if sum(h is not None for h in self.heads) * 2 < len(self.heads):
            self.heads = [None] * len(self.heads)                    # a drawing or a texture taken for a face in a frame or two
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


def leaving(project, entry, seconds):
    """When an effect starts to leave the screen: never, if the shot is cut at its end or the piece ends with it."""
    end = entry["end"]
    return end if entry.get("cut") or project.end and end > project.end - 0.05 else end - seconds


def room_light(shot, area=None):
    """How bright the brightest parts of the room are behind the speaker, or behind an area of it."""
    behind = [luminance(c[::GRID, ::GRID][(~m if area is None else area & ~m)[::GRID, ::GRID]]) for c, m in zip(shot.camera_view, shot.bodies)]
    behind = [x for x in behind if len(x)]
    return float(np.percentile(np.concatenate(behind), 92)) if behind else 0.2


def free_zones(shot, place):
    """{name: (left, top, right, bottom)} of the places in front of the shot, clear of the face, of what the piece paints
    and of the app's buttons, where a block can be read."""
    _, top, _, chin = shot.need_head()
    zones = {}
    for name, (y0, y1) in {"below": (chin + 34, SAFE[3]), "above": (SAFE[1], top - 26)}.items():
        if place in ("auto", name) and y1 - y0 > 120:
            first, last = int(y0), int(y1)
            y0, y1 = clear_rows(shot.others, 60, 1020, first, last)
            y0, y1 = y0 + 20 * (y0 > first), y1 - 20 * (y1 < last)          # some air between the block and what the piece has there
            for left, right in ([(150, 930), (60, 930)] if y1 > BUTTONS[1] - 10 else [(60, 1020)]):
                zones[f"{name} {left}"] = (left, y0 + 4, right, y1 - 4)
    return zones


def places(shot, v):
    """{name: (left, top, right, bottom)} where a block can go: the whole frame, the box it is given or what the shot leaves free."""
    if v["place"] == "full":
        return {"full": FULL, "full tall": TALL}
    if v.get("box") is None:
        if shot.head is None:
            raise Problem('there is no speaker to place it around: say in "box" which part of the frame is free, or use "place": "full"')
        return free_zones(shot, v["place"])
    x, y, w, h = v["box"]
    x0, y0, x1, y1 = max(x, SAFE[0]), max(y, SAFE[1]), min(x + w, SAFE[2]), min(y + h, SAFE[3])
    if y1 > BUTTONS[1]:
        x1 = min(x1, BUTTONS[0] - 12)
    if shot.head and x0 < shot.head[2] and x1 > shot.head[0] and y0 < shot.head[3] and y1 > shot.head[1]:
        raise Problem('"box" is over the speaker\'s head: choose a place clear of it')
    return {"box": (x0, y0, x1, y1)}


def seat(name, zone, w, h):
    """The corner of a block in its zone: next to the face over the shot, in the middle of a box or of the frame."""
    left, y0, right, y1 = TALL if name.startswith("full") and w <= TALL[2] - TALL[0] else zone
    near = {"below": y0 + 8, "above": y1 - 12 - h}
    return (left + right - w) / 2, near.get(name.split()[0], (y0 + y1 - h) / 2)


def favor(name, zone):
    """What a zone adds to the size of the letters when two are compared: one in the middle of the frame, one under the chin,
    and on the whole frame the one that leaves the block at its center and not in its top half."""
    return (8 if zone[0] == W - zone[2] else 0) + (4 if name.startswith("below") else 0) + (16 if name == "full tall" else 0)


def row_line(face, text, size, left, top, tall, **more):
    """A line whose capitals fall in the middle of a row of its element, from its left or, below zero, to its right."""
    ink, base = face.ink(text), top + (tall + face.cap * size) / 2
    return {"text": text, "size": size, "left": round(left - ink[0] * size if left >= 0 else -left - ink[2] * size, 1), "top": face.top(base, size), "baseline": round(base, 1), **more}


def shortest(font, text, size, wide, most):
    """The text in as few lines as fit in a width, or None."""
    return next((ls for ls in sorted(splits(text, most), key=lambda ls: (len(ls), max(font.ink(t)[2] for t in ls)))
                 if all((i[2] - i[0]) * size <= wide for i in map(font.ink, ls))), None)


def heights(zones):
    room = {n.split()[0]: z[3] - z[1] for n, z in zones.items()}
    return "free height: " + (", ".join(f"{h} px {n} the head" for n, h in room.items()) or "none")


def plate_block(font, inks, size):
    """(width, height, baselines from the top) of a plate around lines at a size."""
    pad = size * 0.3
    pitch = size * (font.cap * 1.3 + max([0] + [i[1] - font.cap for i in inks[1:]]) + max([0] + [i[3] * 0.7 for i in inks[:-1]]))
    first = pad + max(font.cap, inks[0][1]) * size
    height = first + pitch * (len(inks) - 1) + pad + inks[-1][3] * size * 0.6
    return max(i[2] - i[0] for i in inks) * size + 2.6 * pad, height, [first + pitch * i for i in range(len(inks))]


def largest_plate(font, text, most, wide, tall, sizes):
    """(lines, inks, size, width, height, baselines) at the largest size at which a way of cutting the text fits with its plate."""
    ways = [(ls, [font.ink(t) for t in ls]) for ls in splits(text, most)]
    for size in sizes:
        for lines, inks in ways:
            w, h, baselines = plate_block(font, inks, size)
            if w <= wide and h <= tall:
                return lines, inks, size, w, h, baselines
    return None


def centered(font, lines, inks, size, middle, baselines, x=0, y=0, **more):
    """The rows of a block centered on a line of the element that holds it, which is at (x, y) of the canvas."""
    return [{"text": t, "size": size, "left": round(middle - size * (i[0] + i[2]) / 2, 1), "top": font.top(b, size), "baseline": round(y + b), **more}
            for t, i, b in zip(lines, inks, baselines)]


def behind_head(project, entry, shot, font, text, limits):
    """The largest letters that can be read behind the speaker's head, with the cutout checked where they touch it."""
    _, top, _, _ = shot.need_head()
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
    for lines in splits(text, limits["lines"]):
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
        raise Problem(f'"{text}" does not fit behind the head: there are {max(0, room)} px between the app\'s zone and the head, and with '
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
    return {**best, "baselines": baselines, "y0": y0, "area": area}


# ---------------------------------------------------------------- word-behind

def word_behind(project, entry, record, v, shot):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    settle, leave = a + 0.6, leaving(project, entry, 0.34)
    words = len(v["text"].split())
    need = 0.6 + 0.34 + READ * words + 0.4
    if b - a < need:
        raise Problem(f"it lasts {b - a:.1f} s and needs {need:.1f} s to be read")
    x0, top, x1, chin = shot.need_head()
    font = project.font("--font-display", 700)
    best = behind_head(project, entry, shot, font, v["text"], limits)
    size, y0, baselines = best["size"], best["y0"], best["baselines"]
    room = room_light(shot, best["area"])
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
    font = project.font("--font-display", 700)
    zones = free_zones(shot, v["place"])

    def largest(text, wide, tall, top_size):
        return largest_plate(font, text, limits["lines"], wide, tall, range(top_size, limits["size"][0] - 1, -4))

    best = None
    for name, (left, y0, right, y1) in zones.items():
        wide, tall = (right - left) * 0.95, y1 - y0 - 26           # what the tilt and the thickness take
        old, new = largest(v["old"], wide, tall, 150), largest(v["new"], wide, tall, limits["size"][1])
        if not old or not new:
            continue
        nice = (14 if left == 1080 - right else 0) + (6 if name.startswith("below") else 0)
        # The struck idea stays above the new one only when both keep a good size; otherwise it falls away and leaves the place to it.
        options = [{"stays": False, "scale": 1, "old": old, "new": new, "score": new[2] + 0.3 * old[2] + nice}]
        for size in range(new[2], round(new[2] * 0.7) - 1, -4):
            small = largest(v["new"], wide, tall, size)
            first = largest(v["old"], wide, tall, round(small[2] * 1.15)) if small else None
            scale = min(0.72, (tall - small[4] + 8) / first[4]) if first else 0
            if scale >= 0.45 and scale * first[2] >= 46:
                options.append({"stays": True, "scale": scale, "old": first, "new": small, "score": small[2] + 0.3 * first[2] + 0.75 * scale * first[2] + nice})
        for option in options:
            if best is None or option["score"] > best["score"]:
                best = {**option, "zone": (left, y0, right, y1), "name": name.split()[0]}
    if best is None:
        raise Problem(f'"{v["old"]}" and "{v["new"]}" do not fit in letters of {limits["size"][0]} px without covering the face ({heights(zones)})')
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
    landed, leave = replace + 0.55, leaving(project, entry, 0.3)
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

    title = lines_in(v["title"], show, steps(84 if v["place"] == "full" else 64, least_sizes().sentence, 4), wide, 2)
    source = lines_in(v["source"], plain, (least_size(v["source"]),), wide, 2)
    if not title or not source:
        raise Problem(f'the {"title" if not title else "source"} does not fit in two lines')
    pitch = min(wide / len(bars), 330)
    label_width = pitch - 36
    label = next(([size, [lines_in(x["label"], plain, [size], label_width, 2) for x in bars]] for size in steps(least_sizes().sentence, max(least_size(x["label"]) for x in bars), 2)
                  if all(lines_in(x["label"], plain, [size], label_width, 2) for x in bars)), None)
    if not label:
        longest = max(bars, key=lambda x: plain.ink(x["label"])[2])["label"]
        raise Problem(f'the label "{longest}" does not fit under its column with {len(bars)} columns: shorten it or use fewer columns')
    texts = [figure(x["value"], form) for x in bars]

    def figure_size(text, sizes):
        ink = show.ink(text)
        return next((s for s in sizes if (ink[2] - ink[0]) * s <= pitch - 14), None)
    big = figure_size(texts[light], steps(108, least_sizes().other, 4))
    small = min((figure_size(t, steps(68, least_sizes().other, 4)) or 0 for i, t in enumerate(texts) if i != light), default=0)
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


# ---------------------------------------------------------------- live-checklist

def live_checklist(project, entry, record, v, shot):
    limits, a, b, items = record["limits"], entry["start"], entry["end"], v["items"]
    leave = leaving(project, entry, 0.3)
    shown = [a + 0.42 + 0.07 * i for i in range(len(items))]
    for i, (item, seen) in enumerate(zip(items, shown)):
        if item["at"] < seen + 0.15:
            raise Problem(f'"{item["text"]}" would be ticked at {item["at"]:.2f} s, before it can be seen: from {seen + 0.15:.2f} s on')
        if i and item["at"] - items[i - 1]["at"] < 0.35:
            raise Problem(f'"{item["text"]}" would be ticked {item["at"] - items[i - 1]["at"]:.2f} s after the one before it, and each tick needs 0.35 s')
    if items[-1]["at"] > leave - 0.4:
        raise Problem(f"the last tick is at {items[-1]['at']:.2f} s and the finished list has to be seen: it has to end at {items[-1]['at'] + 0.4 + b - leave:.2f} s or later")
    words = sum(len(x["text"].split()) for x in items)
    if leave - shown[0] < READ * words:
        raise Problem(f"it lasts {b - a:.1f} s and its {words} words need {READ * words + 0.42 + b - leave:.1f} s to be read")
    font = project.font("--font-display", 700)
    zones, best = free_zones(shot, v["place"]), None
    ways = [[(ls, [font.ink(t) for t in ls]) for ls in splits(x["text"], limits["lines"])] for x in items]
    for name, (left, y0, right, y1) in zones.items():
        wide, tall = (right - left) * 0.96, y1 - y0 - 26
        for size in range(limits["size"][1], limits["size"][0] - 1, -2):
            before, after = size * 1.86, size * 0.55                # the socket with its margins, and what is left after the text
            rows = []
            for options in ways:
                fit = [(len(ls), max(i[2] - i[0] for i in inks) * size, ls, inks) for ls, inks in options]
                fit = [x for x in fit if x[1] <= wide - before - after]
                if not fit:
                    break
                n, w, ls, inks = min(fit, key=lambda x: x[:2])
                rows.append((ls, inks, w, *plate_block(font, inks, size)[1:]))
            gap = size * 0.26
            if len(rows) == len(items) and sum(r[3] for r in rows) + gap * (len(rows) - 1) <= tall:
                score = size + (8 if left == 1080 - right else 0) + (4 if name.startswith("below") else 0)
                if best is None or score > best["score"]:
                    best = {"score": score, "size": size, "rows": rows, "gap": gap, "before": before, "zone": (left, y0, right, y1), "name": name.split()[0],
                            "w": max(r[2] for r in rows) + before + after}
                break
    if best is None:
        raise Problem(f"the {len(items)} steps do not fit in letters of {limits['size'][0]} px without covering the face ({heights(zones)})")
    left, y0, right, y1 = best["zone"]
    size, gap, w = best["size"], best["gap"], best["w"]
    total = sum(r[3] for r in best["rows"]) + gap * (len(items) - 1)
    x, y = (left + right - w) / 2, y0 + 8 if best["name"] == "below" else y1 - 18 - total
    rows, texts, read = [], [], {}
    for i, (item, (lines, inks, _, h, baselines)) in enumerate(zip(items, best["rows"])):
        drawn = [{"text": t, "left": round(best["before"] - ink[0] * size, 1), "top": font.top(base, size)} for t, ink, base in zip(lines, inks, baselines)]
        rows.append({"y": round(y, 1), "h": round(h, 1), "at": item["at"], "lines": drawn})
        texts += [{"group": f"step-{i}", "text": t, "size": size, "baseline": round(y + base)} for t, base in zip(lines, baselines)]
        read[f"step-{i}"] = {"from": shown[i], "until": leave, "visible": 0.97}
        y += h + gap
    params = {"weight": font.weight, "size": size, "depth": 22, "x": round(x, 1), "w": round(w, 1), "socket": round(size * 1.02), "rows": rows, "side": 1 if best["name"] == "below" else -1,
              "center": {"x": round((left + right) / 2), "y": round((y0 + y1) / 2)}, "eye": round((y0 + y1) / 2 - 420), "leave": leave, "texts": texts, "read": read}
    return params, f'{len(items)} steps {best["name"]} the head, letters of {size} px'


# ---------------------------------------------------------------- stamp

def ink_stamp(project, entry, record, v, shot):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    if (v["on"] is None) == (v["subject"] is None):
        raise Problem('give either "on", the box of what is already on screen and gets the stamp, or "subject", the idea to write on a card and stamp')
    font, tilt = project.font("--font-display", 700), 4.0
    cos, sin = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    ink = font.ink(v["text"])

    def mark(size):
        """(width, height) of the stamp, and what it takes once tilted."""
        w, h = (ink[2] - ink[0]) * size + 1.15 * size, (max(font.cap, ink[1]) + max(0, ink[3])) * size + 0.95 * size
        return w, h, w * cos + h * sin, h * cos + w * sin
    leave, words, card = leaving(project, entry, 0.2), len(v["text"].split()), None
    if v["on"] is not None:
        bx, by, bw, bh = v["on"]
        x0, y0, x1, y1 = max(bx, SAFE[0]), max(by, SAFE[1]), min(bx + bw, SAFE[2]), min(by + bh, SAFE[3])
        if y1 > BUTTONS[1]:
            x1 = min(x1, BUTTONS[0])
        size = next((s for s in range(limits["size"][1], limits["size"][0] - 1, -2) if mark(s)[2] <= (x1 - x0) * 0.94 and mark(s)[3] <= (y1 - y0) * 0.92), None)
        if not size:
            raise Problem(f'"{v["text"]}" does not fit in letters of {limits["size"][0]} px inside "on", which leaves {max(0, round(x1 - x0))}x{max(0, round(y1 - y0))} px clear of the app: use a shorter word or a larger box')
        w, h, wide, tall = mark(size)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if shot.head and cx - wide / 2 < shot.head[2] and cx + wide / 2 > shot.head[0] and cy - tall / 2 < shot.head[3] and cy + tall / 2 > shot.head[1]:
            raise Problem('the stamp would fall on the speaker\'s head: "on" is the box of a thing on screen, not of a person')
        ready, said, side = a + 0.3, "on what is on screen", -1 if not shot.head or cy < shot.head[1] else 1
    else:
        zones, best = free_zones(shot, v["place"]), None
        for name, (left, y0, right, y1) in zones.items():
            wide, tall = (right - left) * 0.95, y1 - y0 - 26
            for size in range(limits["card"][1], limits["card"][0] - 1, -4):
                found = largest_plate(font, v["subject"], limits["lines"], wide, tall, [size])
                if not found:
                    continue
                s = next((s for s in range(min(limits["size"][1], round(size * 1.5)), limits["size"][0] - 1, -2) if mark(s)[2] <= max(found[3], wide * 0.8) * 0.9), None)
                if not s or found[4] + mark(s)[3] * 0.9 > tall:
                    continue
                score = size + 0.5 * s + (8 if left == 1080 - right else 0) + (4 if name.startswith("below") else 0)
                if best is None or score > best[0]:
                    best = (score, found, s, name.split()[0], (left, y0, right, y1))
        if best is None:
            raise Problem(f'the card with "{v["subject"]}" and its stamp do not fit without covering the face ({heights(zones)})')
        _, (lines, inks, size_c, cw, ch, baselines), size, name, (left, y0, right, y1) = best
        w, h, wide, tall = mark(size)
        cw, cx = max(cw, wide / 0.9), (left + right) / 2
        ch, total = ch + tall * 0.55, ch + tall * 0.9               # the stamp has its own place on the card and hangs over its edge
        cy = y0 + 8 if name == "below" else y1 - 18 - total
        card = {"x": round(cx - cw / 2, 1), "y": round(cy, 1), "w": round(cw, 1), "h": round(ch, 1), "size": size_c,
                "lines": centered(font, lines, inks, size_c, cw / 2, baselines, cx - cw / 2, cy)}
        cy, cx, side = cy + total - tall / 2, cx + (cw - wide) * 0.28, 1 if name == "below" else -1
        ready, said = a + 0.42 + max(0.4, READ * len(v["subject"].split())), f"on a card {name} the head"
    hit = v["at"] if v["at"] is not None else ready
    if hit < ready - 0.001:
        raise Problem(f"the stamp would hit at {hit:.2f} s, before what it judges can be read: from {ready:.2f} s on")
    seen = hit + 0.26
    if leave - seen < READ * words + 0.12:
        raise Problem(f"it ends at {b:.2f} s and the stamp needs until {seen + READ * words + 0.12 + b - leave:.2f} s to be read")
    ty = cy - h / 2 + 0.475 * size + max(font.cap, ink[1]) * size          # baseline, before the tilt
    away = (H - cy if side > 0 else cy) + tall                      # how far the tool goes to leave the frame, without crossing the face
    params = {"weight": font.weight, "tone": v["tone"], "tilt": -tilt, "side": side, "away": round(away), "depth": 24, "hit": hit, "leave": leave, "card": card,
              "center": {"x": round(cx), "y": round(cy)}, "eye": round(cy - 420 * side),
              "mark": {"x": round(cx - w / 2, 1), "y": round(cy - h / 2, 1), "w": round(w, 1), "h": round(h, 1), "size": size,
                       "line": centered(font, [v["text"]], [ink], size, w / 2, [ty - cy + h / 2])[0]},
              "texts": [{"group": "subject", "text": x["text"], "size": card["size"], "baseline": x["baseline"]} for x in (card or {"lines": []})["lines"]]
              + [{"group": "mark", "text": v["text"], "size": size, "baseline": round(ty), "tilt": tilt, "on": "accent" if v["tone"] == "accent" else None}],
              "read": {"mark": {"from": seen, "until": leave, "visible": 0.95}, **({"subject": {"from": a + 0.42, "until": hit - 0.2, "visible": 0.97}} if card else {})}}
    return params, f"{said}, letters of {size} px, it hits at {hit:.2f} s"


# ---------------------------------------------------------------- lights-out

def lights_out(project, entry, record, v, shot):
    limits, a, b = record["limits"], entry["start"], entry["end"]
    leave = leaving(project, entry, 0.35)
    x0, top, x1, chin = shot.need_head()
    tall, middle = chin - top, (x0 + x1) / 2
    room, dark = room_light(shot), luminance(project.color("--bg"))
    dim = next((float(d) for d in np.arange(0.84, 0.95, 0.02) if room * (1 - d) ** 2.2 + dark * d < 0.02), 0.94)
    font, texts, read, lines, where = project.font("--font-display", 700), [], {}, [], None
    if v["text"]:
        on = v["at"] if v["at"] is not None else a + 0.32
        words = len(v["text"].split())
        if on < a + 0.3:
            raise Problem(f"the text would light up at {on:.2f} s, before the room is dark: from {a + 0.3:.2f} s on")
        if leave - on < READ * words:
            raise Problem(f"it ends at {b:.2f} s and the text needs until {on + READ * words + b - leave:.2f} s to be read")
        reason = None
        if v["place"] in ("auto", "behind"):
            try:
                found = behind_head(project, entry, shot, font, v["text"], {"cap": limits["cap"], "lines": 2, "hidden": 0.05})
                size, where, seen = found["size"], "behind", 0.92
                lines = [{"text": t, "left": round(left, 1), "top": font.top(y, size), "baseline": round(y)} for t, left, y in zip(found["lines"], found["lefts"], found["baselines"])]
            except Problem as e:
                reason = e
        if not where and v["place"] in ("auto", "below"):
            best = None
            zones = {n: (l, max(y0, chin + int(tall * 0.12)), r, y1) for n, (l, y0, r, y1) in free_zones(shot, "below").items()}
            for name, (left, y0, right, y1) in zones.items():
                found = largest_plate(font, v["text"], limits["lines"], right - left, y1 - y0, range(limits["size"][1], limits["size"][0] - 1, -2))
                if found and (best is None or found[2] + (10 if left == 1080 - right else 0) > best[0]):
                    best = (found[2] + (10 if left == 1080 - right else 0), found, (left + right) / 2, y0)
            if best:
                _, (parts, inks, size, _, _, baselines), center, y0 = best
                where, seen, lines = "below", 0.97, centered(font, parts, inks, size, center, baselines, 0, y0)
                lines = [{**l, "top": round(l["top"] + y0, 1)} for l in lines]
            else:
                reason = Problem(f'"{v["text"]}" does not fit in letters of {limits["size"][0]} px under the chin ({heights(zones)})')
        if not where:
            raise reason
        texts = [{"group": "lit", "text": l["text"], "size": size, "baseline": l["baseline"]} for l in lines]
        read = {"lit": {"from": on, "until": leave, "visible": seen}}
    params = {"weight": font.weight, "dim": round(dim, 2), "head": {"x": round(middle), "y": round((top + chin) / 2), "w": x1 - x0, "h": tall, "chin": chin},
              "lamp": 1 if middle <= 540 else -1, "leave": leave, "on": read["lit"]["from"] if read else a, "where": where, "size": size if lines else 0,
              "lines": [{k: l[k] for k in ("text", "left", "top")} for l in lines], "texts": texts, "read": read}
    return params, f"room dimmed {dim:.0%}" + (f", text {where} the {'head' if where == 'behind' else 'chin'} in letters of {size} px" if where else ", without text")


# ---------------------------------------------------------------- color-punch

def color_punch(project, entry, record, v, shot):
    limits, a, b, strips = record["limits"], entry["start"], entry["end"], v["lines"] or []
    settle, leave = a + 0.42, leaving(project, entry, 0.24)
    words = len(v["text"].split())
    if leave - settle < READ * words + 0.4:
        raise Problem(f"it lasts {b - a:.1f} s and needs {settle - a + READ * words + 0.4 + b - leave:.1f} s to be read")
    x0, top, x1, chin = shot.need_head()
    font = project.font("--font-display", 700)
    word = behind_head(project, entry, shot, font, v["text"], limits)
    size = word["size"]
    flood = luminance(project.color("--accent"))
    ink = max(("--on-accent", "--bg", "--text"), key=lambda c: contrast(luminance(project.color(c)), flood))
    texts = [{"group": "word", "text": t, "size": size, "baseline": round(y)} for t, y in zip(word["lines"], word["baselines"])]
    read, rows = {"word": {"from": settle, "until": leave, "visible": 1 - limits["hidden"] - 0.03}}, []
    if strips:
        for i, s in enumerate(strips):
            at = s["at"] if s["at"] is not None else (settle + 0.15 if not i else strips[i - 1]["at"] + 0.45)
            s["at"] = at
            if at < settle:
                raise Problem(f'"{s["text"]}" would land at {at:.2f} s, before the word has stopped: from {settle:.2f} s on')
            if i and at - strips[i - 1]["at"] < 0.3:
                raise Problem(f'"{s["text"]}" would land {at - strips[i - 1]["at"]:.2f} s after the one before it, and each one needs 0.3 s')
            if leave - at < READ * len(s["text"].split()) + 0.1:
                raise Problem(f'it ends at {b:.2f} s and "{s["text"]}" needs until {at + READ * len(s["text"].split()) + 0.1 + b - leave:.2f} s to be read')
        inks = [font.ink(s["text"]) for s in strips]

        def block(scale, wide):
            out = []
            for i in inks:
                s = math.floor(scale * min(limits["size"][1], wide * 0.9 / (i[2] - i[0] + 0.9)))
                out.append((s, (i[2] - i[0]) * s + 0.9 * s, (max(font.cap, i[1]) + max(0, i[3]) * 0.6) * s + 0.62 * s))
            return out
        hands, best = np.any([shot.hands(s) for s in shot.scene], axis=0), None
        for clear in (hands, None):                                 # clear of the hands when there is room for it
            others, shot.others = shot.others, shot.others if clear is None else shot.others | clear
            zones = free_zones(shot, "below")
            shot.others = others
            for left, y0, right, y1 in zones.values():
                for scale in np.arange(1, 0.4, -0.04):
                    made = block(scale, right - left)
                    tall = sum(m[2] for m in made) + 14 * (len(made) - 1)
                    if min(m[0] for m in made) < limits["size"][0]:
                        break
                    if tall <= y1 - y0 - 40:
                        score = min(m[0] for m in made) + (8 if left == 1080 - right else 0)
                        if best is None or score > best[0]:
                            best = (score, made, tall, (left, y0, right, y1), clear is None)
                        break
            if best:
                break
        if best is None:
            raise Problem(f"the {len(strips)} lines do not fit under the chin in letters of {limits['size'][0]} px ({heights(zones)}): use fewer or shorter ones")
        _, made, tall, (left, y0, right, y1), over = best
        y = y0 + 20
        for i, (s, ink_s, (letter, w, h)) in enumerate(zip(strips, inks, made)):
            x = (left + right - w) / 2 + (0 if len(made) == 1 else (-1 if i % 2 == 0 else 1) * min(34, (right - left - w) / 2 - 6))
            base = 0.31 * letter + max(font.cap, ink_s[1]) * letter
            rows.append({"x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1), "size": letter, "at": s["at"], "from": -1 if i % 2 == 0 else 1,
                         **centered(font, [s["text"]], [ink_s], letter, w / 2, [base], x, y)[0]})
            texts.append({"group": f"line-{i}", "text": s["text"], "size": letter, "baseline": round(y + base)})
            read[f"line-{i}"] = {"from": s["at"] + 0.02, "until": leave, "visible": 0.97}
            y += h + 14
    params = {"weight": font.weight, "ink": ink, "size": size, "depth": max(14, round(size * 0.1)), "settle": settle, "leave": leave, "speaker": "gray", "contrast": 1.12, "cutout": shot.cutout.attrs["id"],
              "head": {"x": round((x0 + x1) / 2), "y": round((top + chin) / 2), "r": max(80, (chin - top) // 2)},
              "lines": [{"text": t, "left": round(left, 1), "top": font.top(y, size)} for t, left, y in zip(word["lines"], word["lefts"], word["baselines"])],
              "strips": rows, "texts": texts, "read": read}
    return params, f"letters {size * font.cap:.0f} px tall" + (f", {len(rows)} lines of {min(r['size'] for r in rows)} px or more" + (" over the hands" if over else "") if rows else "")


# ---------------------------------------------------------------- logo-link

def logo_link(project, entry, record, v, shot):
    limits, a, b, logos = record["limits"], entry["start"], entry["end"], v["logos"]
    if len({x["name"].casefold() for x in logos}) != len(logos):
        raise Problem("two logos have the same name")
    for x in logos:
        path = (project.dir / x["src"]).resolve()
        if not path.is_relative_to(project.dir) or path.suffix.lower() not in (".svg", ".png", ".webp") or not path.is_file():
            raise Problem(f'the logo of {x["name"]} is not in the project: "{x["src"]}" has to be the brand\'s own file, as svg, png or webp')
    times = []
    for i, x in enumerate(logos):
        at = x["at"] if x["at"] is not None else (a + 0.36 if not i else times[-1] + 0.3)
        if at < a + 0.32 or i and at - times[-1] < 0.2:
            raise Problem(f'the logo of {x["name"]} would arrive at {at:.2f} s: the first one lands {0.32} s after the start or later, and the rest at least 0.2 s apart')
        times.append(at)
    linked, leave = times[-1] + 0.4, leaving(project, entry, 0.3)
    need = max(0.8, READ * sum(len(x["name"].split()) for x in logos) * 0.6)
    if leave - linked < need:
        raise Problem(f"it ends at {b:.2f} s and the logos, once joined, need until {linked + need + b - leave:.2f} s to be seen")
    x0, top, x1, chin = shot.need_head()
    font = project.font("--font-text", 600)
    inks, n, best = [font.ink(x["name"]) for x in logos], len(logos), None      # large cards, but better at the sides of the head than over it
    for w in range(limits["card"][1], limits["card"][0] - 1, -6):
        size = min([limits["name"][1]] + [math.floor((w - 28) / (i[2] - i[0])) for i in inks])
        h = w * 0.98 + size * 0.9
        pitch = (SAFE[2] - SAFE[0] - 20 - w) / max(1, n - 1)
        if size < limits["name"][0] or pitch < w + 18:
            continue
        xs, ys = [SAFE[0] + 10 + pitch * i for i in range(n)], []
        for x in xs:
            for y in range(int((top + chin) / 2 - h * 0.45), SAFE[1] + 12, -8):
                meets = x < x1 + 14 and x + w > x0 - 14 and y + h > top - 14 and y < chin + 14
                if not meets and not shot.others[max(0, y):int(y + h), int(x):int(x + w)].mean() > 0.002 and not (y + h > BUTTONS[1] and x + w > BUTTONS[0]):
                    ys.append(y)
                    break
        if len(ys) == n:
            ys = [min(y, z) for y, z in zip(ys, ys[::-1])]
            score = w + 26 * sum(y + h * 0.4 > top for y in ys)
            if (best is None or score > best[0]) and all(not shot.others[max(0, y):int(y + h), int(x):int(x + w)].mean() > 0.002 for x, y in zip(xs, ys)):
                best = (score, w, h, size, xs, ys)
    if best is None:
        raise Problem(f"{n} logos do not fit around the head in cards of {limits['card'][0]} px with their names in {limits['name'][0]} px: there are {max(0, x0 - SAFE[0])} px at its left, "
                      f"{max(0, SAFE[2] - x1)} px at its right and {max(0, top - SAFE[1])} px above")
    _, w, h, size, xs, ys = best
    cards, texts, read, marks = [], [], {}, []
    for i, (x, y, logo, ink) in enumerate(zip(xs, ys, logos, inks)):
        base = w * 0.86 + size * font.cap + size * 0.28
        pad = w * 0.17
        cards.append({"x": round(x, 1), "y": y, "base": logo["base"], "at": times[i], "side": -1 if x + w / 2 < 540 - 40 else 1 if x + w / 2 > 540 + 40 else 0,
                      **{k: r for k, r in centered(font, [logo["name"]], [ink], size, w / 2, [base])[0].items() if k in ("text", "left", "top")}})
        texts.append({"group": f"name-{i}", "text": logo["name"], "size": size, "baseline": round(y + base), "font": "text"})
        read[f"name-{i}"] = {"from": times[min(i + 1, n - 1)] + 0.14, "until": leave, "visible": 0.97}
        marks.append({"name": logo["name"], "x": round(x + pad), "y": round(y + w * 0.12), "w": round(w - 2 * pad), "h": round(w * 0.66)})
    params = {"weight": font.weight, "w": w, "h": round(h, 1), "size": size, "depth": 24, "cards": cards, "head": {"x": round((x0 + x1) / 2), "y": round((top + chin) / 2)}, "linked": linked, "files": [x["src"] for x in logos],
              "leave": leave, "marks": marks, "texts": texts, "read": read}
    return params, f"{n} cards of {w} px, names of {size} px, joined at {linked:.2f} s"


# ---------------------------------------------------------------- marker

def hand(points, width):
    """A stroke as a hand draws it: [x, y, width] of each point, thinner where the pen lands and leaves, and how far along each one is."""
    steps = np.hypot(*np.diff(np.array(points), axis=0).T)
    along = np.concatenate([[0], np.cumsum(steps)]) / steps.sum()
    widths = width * (0.72 + 0.34 * np.sin(np.pi * np.clip(along * 1.04, 0, 1)) + 0.06 * np.sin(along * 23))
    return {"points": [[round(x, 1), round(y, 1), round(float(w), 1)] for (x, y), w in zip(points, widths)], "along": [round(float(d), 4) for d in along]}


def marker(project, entry, record, v, shot):
    limits, a, b, leave = record["limits"], entry["start"], entry["end"], leaving(project, entry, 0.18)
    x, y, w, h = v["on"]
    least_w, least_h, most_w, most_h = limits["box"]
    if not (least_w <= w <= most_w and least_h <= h <= most_h):
        raise Problem(f'"on" is {w:g}x{h:g} px and the mark takes from {least_w}x{least_h} to {most_w}x{most_h}: give the box of the one thing the voice names')
    cx, cy, width = x + w / 2, y + h / 2, 15 if min(w, h) < 200 else 19
    head = shot.head
    if head and x < head[2] and x + w > head[0] and y < head[3] and y + h > head[1]:
        raise Problem('"on" is over the speaker\'s head: the marker goes on things, never on a person')
    side = 1 if not head or cy > head[3] else -1                 # where the pen comes from: away from the face
    if v["shape"] == "circle":
        rx, ry, power = w / 2 + max(18, w * 0.06), h / 2 + max(22, h * 0.16), 2 / 2.5
        turn = np.radians(np.linspace(-128, 262, 64))
        grow = np.linspace(0.985, 1.07, 64) + 0.012 * np.sin(turn * 2.3)
        raw = [(cx + rx * g * np.sign(np.cos(t)) * abs(np.cos(t)) ** power, cy + ry * g * np.sign(np.sin(t)) * abs(np.sin(t)) ** power) for t, g in zip(turn, grow)]
        strokes = [(raw, 0.5)]
    elif v["shape"] == "underline":
        base, drop = y + h + 16, 20
        first = [(x - 8 + (w + 22) * s, base + 5 * math.sin(s * 3.1) - 5 * s) for s in np.linspace(0, 1, 26)]
        second = [(x + w - 4 - (w * 0.84) * s, base + drop + 4 * math.sin(s * 2.6) - 3 * s) for s in np.linspace(0, 1, 22)]
        strokes = [(first + second, 0.46)]
    else:
        left = cx >= 540                                         # it comes from the side that has more room
        tip = (x - 18, cy) if left else (x + w + 18, cy)
        reach, sign = min(230, max(0, tip[0] - SAFE[0] if left else SAFE[2] - tip[0])), -1 if left else 1
        if reach < 120:
            raise Problem(f'the arrow has {reach:.0f} px at the side of "on" and needs 120: use shape circle or underline')
        tail = (tip[0] + sign * reach, tip[1] + 96 * side)
        bend = (tip[0] + sign * reach * 0.42, tip[1] + 116 * side)
        curve = [((1 - s) ** 2 * tail[0] + 2 * s * (1 - s) * bend[0] + s * s * tip[0], (1 - s) ** 2 * tail[1] + 2 * s * (1 - s) * bend[1] + s * s * tip[1]) for s in np.linspace(0, 1, 30)]
        angle = math.atan2(tip[1] - bend[1], tip[0] - bend[0])
        barb = lambda turn: (tip[0] - 52 * math.cos(angle + turn), tip[1] - 52 * math.sin(angle + turn))
        strokes = [(curve, 0.32), ([tuple(np.array(barb(0.62)) * (1 - s) + np.array(tip) * s) for s in np.linspace(0, 1, 8)]
                                   + [tuple(np.array(tip) * (1 - s) + np.array(barb(-0.62)) * s) for s in np.linspace(0.1, 1, 8)], 0.18)]
    every = np.array([q for points, _ in strokes for q in points])
    x0, y0, x1, y1 = every[:, 0].min() - width / 2, every[:, 1].min() - width / 2, every[:, 0].max() + width / 2, every[:, 1].max() + width / 2
    if x0 < 14 or x1 > W - 14 or y0 < SAFE[1] - 40 or y1 > SAFE[3] + 40 or x1 > BUTTONS[0] + 40 and y1 > BUTTONS[1]:
        raise Problem(f"the stroke would go from {x0:.0f},{y0:.0f} to {x1:.0f},{y1:.0f}, off the frame or under the app: use another shape or move what it marks")
    if head and x0 < head[2] and x1 > head[0] and y0 < head[3] and y1 > head[1]:
        raise Problem("the stroke would touch the speaker's head: use another shape or move what it marks")
    at = v["at"] if v["at"] is not None else a + 0.2
    if at < a + 0.18:
        raise Problem(f"the pen would touch at {at:.2f} s, before it can come in: from {a + 0.18:.2f} s on")
    drawn, out = at, []
    for points, seconds in strokes:
        out.append({**hand(points, width), "at": round(drawn, 3), "duration": seconds})
        drawn += seconds + 0.07
    drawn -= 0.07
    if leave - drawn < 0.5:
        raise Problem(f"it ends at {b:.2f} s and the mark needs until {drawn + 0.5 + b - leave:.2f} s to be seen whole")
    ink = luminance(project.color("--accent" if v["tone"] == "accent" else "--light"))
    around = [luminance(s[min(H - 1, max(0, round(q[1]))), min(W - 1, max(0, round(q[0])))]) for s in shot.scene[::2] for q in every]
    seen = float(np.percentile(contrast(ink, np.array(around)), 20))
    if seen < 1.5:
        raise Problem(f'the {v["tone"]} ink would not be seen over what it crosses (contrast {seen:.1f}): try the other "tone"')
    params = {"tone": v["tone"], "width": width, "side": side, "eye": round(cy - 420 * side), "leave": leave, "strokes": out,
              "marks": {"on": [round(n) for n in v["on"]], "from": round(drawn + 0.3, 3)}, "texts": [], "read": {}}
    return params, f"{v['shape']} of {x1 - x0:.0f}x{y1 - y0:.0f} px, drawn from {at:.2f} to {drawn:.2f} s"


# ---------------------------------------------------------------- tag

def side_zones(shot, place):
    """{name: (left, top, right, bottom)} of the places at each side of the head, clear of the body and of what the piece paints."""
    x0, top, x1, chin = shot.need_head()
    busy, zones = shot.others | np.any(shot.bodies, axis=0), {}
    for name, (left, right) in {"left": (SAFE[0], x0 - 26), "right": (x1 + 26, SAFE[2])}.items():
        if place in ("auto", name) and right - left > 160:
            y0, y1 = clear_rows(busy, left, right, max(SAFE[1], top - 60), min(chin + 60, SAFE[3]))
            if right > BUTTONS[0]:
                y1 = min(y1, BUTTONS[1] - 10)
            if y1 - y0 > 120:
                zones[name] = (left, y0 + 14, right, y1 - 14)
    return zones


def tag(project, entry, record, v, shot):
    limits, a, b, leave = record["limits"], entry["start"], entry["end"], leaving(project, entry, 0.22)
    font, kind = project.font("--font-display", 700), v["kind"]
    tilt = {"tape": -1.2 if v["on"] is not None else -2.2, "paper": 2.4, "price": 3.0}[kind]
    if v["on"] is not None:                                      # stuck on the top edge of the thing it names
        x, y, w, _ = v["on"]
        x0, x1 = max(x, SAFE[0]), min(x + w, SAFE[2])
        taken = np.flatnonzero(shot.others[SAFE[1]:max(SAFE[1], int(y) - 4), int(x0):int(x1)].mean(axis=1) > 0.004)
        zones = {"on": (x0, SAFE[1] + (taken[-1] + 12 if len(taken) else 2), x1, y + 14)}
        if shot.head and zones["on"][3] > shot.head[1] and zones["on"][1] < shot.head[3] and x0 < shot.head[2] and x1 > shot.head[0]:
            raise Problem('the tag would fall on the speaker\'s head: "on" is the box of a thing on screen, not of a person')
    else:
        zones = {**{n.split()[0]: z for n, z in free_zones(shot, v["place"]).items() if z[0] == 1080 - z[2] or n.startswith("below")}, **side_zones(shot, v["place"])}
    cos, sin, best = math.cos(math.radians(tilt)), abs(math.sin(math.radians(tilt))), None
    for name, (left, y0, right, y1) in zones.items():
        for size in range(limits["size"][1], limits["size"][0] - 1, -2):
            nose = size * 1.05 if kind == "price" else 0          # the end of a price tag that has the hole
            string = size * 0.9 if kind == "price" else 26 if kind == "paper" else 0
            found = largest_plate(font, v["text"], limits["lines"], right - left - nose - 10, y1 - y0 - string - 8, [size])
            if not found:
                continue
            w, h = found[3] + nose, found[4]
            if w * cos + h * sin <= right - left and h * cos + w * sin + string <= y1 - y0:
                score = size + (6 if len(found[0]) == 1 else 0) + (4 if name in ("above", "below") else 0)
                if best is None or score > best[0]:
                    best = (score, name, found, nose, string, w, h, (left, y0, right, y1))
                break
    if best is None:
        if v["on"] is not None:
            raise Problem(f'"{v["text"]}" does not fit in letters of {limits["size"][0]} px on the top edge of "on": there are {max(0, round(zones["on"][3] - zones["on"][1]))} px clear over it')
        rooms = ", ".join(f"{z[2] - z[0]:.0f}x{z[3] - z[1]:.0f} px {n}" for n, z in zones.items()) or "none"
        raise Problem(f'"{v["text"]}" does not fit in letters of {limits["size"][0]} px without covering the face or what is on screen (free: {rooms})')
    _, name, (lines, inks, size, _, _, baselines), nose, string, w, h, (left, y0, right, y1) = best
    tall = h * cos + w * sin + string
    middle = (y0 + y1) / 2 if name in ("left", "right") else y0 + tall / 2 + 6 if name == "below" else y1 - tall / 2 - 6
    bx, by = (left + right) / 2 - w / 2, middle + string / 2 - h / 2
    ready, words = a + {"tape": 0.5, "paper": 0.42, "price": 0.62}[kind], len(v["text"].split())
    if leave - ready < READ * words + 0.4:
        raise Problem(f"it lasts {b - a:.1f} s and needs {ready - a + READ * words + 0.4 + b - leave:.1f} s to be read")
    rows = centered(font, lines, inks, size, nose + (w - nose) / 2, baselines, bx, by)
    params = {"weight": font.weight, "kind": kind, "tone": v["tone"], "size": size, "tilt": tilt, "depth": {"tape": 2, "paper": 4, "price": 12}[kind], "ready": ready, "leave": leave,
              "box": {"x": round(bx, 1), "y": round(by, 1), "w": round(w, 1), "h": round(h, 1)}, "nose": round(nose, 1), "away": 1 if name == "below" else -1,
              "pin": {"x": round(bx + nose * 0.55 + size * 0.12, 1), "y": round(by + h / 2 - string - h * 0.42, 1)}, "eye": {"x": round(bx + w / 2), "y": round(by + h / 2)},
              "lines": [{k: l[k] for k in ("text", "left", "top")} for l in rows],
              "texts": [{"group": "tag", "text": l["text"], "size": size, "baseline": l["baseline"], "tilt": tilt, "on": "accent" if v["tone"] == "accent" else None} for l in rows],
              "read": {"tag": {"from": ready + (0.86 if kind == "price" else 0.1), "until": leave, "visible": 0.95}}}
    where = "on the thing it names" if name == "on" else f"{name} the head" if name in ("above", "below") else f"at the {name} of the head"
    return params, f"{kind} {where}, letters of {size} px in {len(lines)} line(s)"


# ---------------------------------------------------------------- before-after

def before_after(project, entry, record, v, shot):
    limits, a, b, leave = record["limits"], entry["start"], entry["end"], leaving(project, entry, 0.25)
    first, second = v["before"], v["after"]
    if (first["src"], first["from"]) == (second["src"], second["from"]):
        raise Problem("both sides are the same clip at the same second: a before and after needs a real clip of each state")
    if first["label"].casefold() == second["label"].casefold():
        raise Problem("both sides have the same name")
    if v["box"] is not None:
        x, y, w, h = v["box"]
        x0, y0, x1, y1 = max(x, 40), max(y, SAFE[1]), min(x + w, W - 40), min(y + h, SAFE[3])
        if shot.head and x0 < shot.head[2] and x1 > shot.head[0] and y0 < shot.head[3] and y1 > shot.head[1]:
            raise Problem('"box" is over the speaker\'s head: choose a place clear of it')
    elif shot.head:
        zones = {n: z for n, z in free_zones(shot, "auto").items() if z[0] == 1080 - z[2]}
        if not zones:
            raise Problem(f"there is no place clear of the speaker ({heights(zones)})")
        x0, y0, x1, y1 = max(zones.values(), key=lambda z: z[3] - z[1])
        y1 = min(y1, y0 + (x1 - x0) * 1.05)
    else:
        x0, y0, x1, y1 = 60, 330, 1020, 1330
    w, h = x1 - x0, y1 - y0
    if w < limits["box"][0] or h < limits["box"][1]:
        raise Problem(f'it has {w:.0f}x{h:.0f} px and needs {limits["box"][0]}x{limits["box"][1]} for the clips to be understood')
    display, small, note, edge = project.font("--font-display", 700), project.font("--font-text", 600), least_size(v["source"]), 14
    reach = (BUTTONS[0] - 12 - x0 if y1 > BUTTONS[1] and x1 > BUTTONS[0] else w - edge - 20)         # the lines end before the app's buttons
    credit = next((ls for ls in sorted(splits(v["source"], 2), key=lambda ls: (len(ls), max(map(len, ls))))
                   if all((i[2] - i[0]) * note <= reach - edge - 20 for i in map(small.ink, ls))), None)
    if not credit:
        raise Problem(f'"{v["source"]}" does not fit in two lines of {reach - edge - 20:.0f} px in letters of {note} px: shorten it')
    band, pitch = max(90, round(note * 1.6)), max(64, round(note * 1.14))
    strip = band + pitch * (len(credit) - 1)                     # under the clips, for whose they are
    sw, sh = w - 2 * edge, h - edge - strip
    crops = []
    for clip in (first, second):
        cw, ch, (x, y, vw, vh) = clip_info(project, clip, b - a)
        scale = max(sw / vw, sh / vh)
        if scale > 2.2:
            raise Problem(f'{clip["src"]} would be enlarged {scale:.1f} times: use a larger crop or a better copy')
        left, top = sw / 2 - (x + vw / 2) * scale, sh / 2 - (y + vh / 2) * scale
        left, top = min(0, max(sw - cw * scale, left)), min(0, max(sh - ch * scale, top))
        crops.append({"left": round(left, 1), "top": round(top, 1), "width": round(cw * scale, 1), "height": round(ch * scale, 1)})
    inks = [display.ink(c["label"]) for c in (first, second)]
    size = next((s for s in range(limits["size"][1], limits["size"][0] - 1, -2) if max(i[2] - i[0] for i in inks) * s + 1.0 * s < sw / 2 - 40), None)
    if not size:
        raise Problem(f'"{first["label"]}" and "{second["label"]}" do not fit in letters of {limits["size"][0]} px, each on its half')
    names, texts, tall = [], [], size * 1.32
    high = x1 > BUTTONS[0] and y0 + edge + sh - 22 > BUTTONS[1]      # the names go up when the app's buttons are over the lower corner
    for n, (clip, i) in enumerate(zip((first, second), inks)):
        wide = (i[2] - i[0]) * size + size * 0.9
        plate = {"left": round(22 if n == 0 else sw - 22 - wide, 1), "top": 22 if high else round(sh - 22 - tall, 1), "width": round(wide, 1), "height": round(tall, 1)}
        base = (tall + display.cap * size) / 2
        names.append({"text": clip["label"], "size": size, "left": round(size * 0.45 - i[0] * size, 1), "top": display.top(base, size), "plate": plate})
        texts.append({"group": "names", "text": clip["label"], "size": size, "baseline": round(y0 + edge + plate["top"] + base), "font": "display", "on": "accent" if n else None})
    source = []
    for n, text in enumerate(credit):
        ink, base = small.ink(text), edge + sh + (band + small.cap * note) / 2 + pitch * n
        source.append({"text": text, "size": note, "left": round(min(w / 2 - (ink[0] + ink[2]) * note / 2, reach - ink[2] * note), 1), "top": small.top(base, note)})
        texts.append({"group": "source", "text": text, "size": note, "baseline": round(y0 + base), "font": "text"})
    # The first state is seen whole, then the second, and the comparison stays until the end.
    room = leave - a - 0.4
    sweep = a + 0.4 + room * 0.16
    turn = sweep + min(0.85, room * 0.32)
    still = turn + 0.42
    if leave - still < 0.6:
        raise Problem(f"it lasts {b - a:.1f} s and both sides are together for {leave - still:.1f} s: it needs 0.6 s, so give it more time")
    params = {"weight": display.weight, "weightText": small.weight, "box": {"left": x0, "top": y0, "width": w, "height": h}, "depth": 24, "far": 7, "grip": 0.5,
              "screen": {"left": edge, "top": edge, "width": w - 2 * edge, "height": round(sh, 1)}, "crops": crops, "names": names, "source": source,
              "sweep": sweep, "settle": {"from": turn, "until": still}, "leave": leave, "clips": [{"src": c["src"], "from": c["from"]} for c in (first, second)],
              "texts": texts, "read": {"names": {"from": still, "until": leave, "visible": 0.97}, "source": {"from": a + 0.45, "until": leave, "visible": 0.97}}}
    return params, f"{w:.0f}x{h:.0f} px, names of {size} px, both sides together from {still:.2f} s"


# ---------------------------------------------------------------- same-word

def same_word(project, entry, record, v, shot):
    limits, a, b, leave = record["limits"], entry["start"], entry["end"], leaving(project, entry, 0.2)
    items, word = v["headlines"], v["word"]
    if len({i["source"].casefold() for i in items}) < len(items):
        raise Problem("two headlines are from the same outlet: the effect says that different ones are talking about it")
    parts = []
    for item in items:
        found = re.search(rf"(?<!\w){re.escape(word)}(?!\w)[,.:;!?»”’']*", item["text"], re.I)
        if not found:
            raise Problem(f'the headline "{item["text"]}" does not have the word "{word}"')
        parts.append((item["text"][:found.start()].strip(), found.group(), item["text"][found.end():].strip()))
    display, small, zones = project.font("--font-display", 700), project.font("--font-text", 600), free_zones(shot, v["place"])
    shapes, best = [display.ink(p[1]) for p in parts], None
    up, down, broad = max(i[1] for i in shapes), max(0, *(i[3] for i in shapes)), max(i[2] - i[0] for i in shapes)

    def rows(text, size, wide):
        """The text in as few lines as fit, as even as they can be."""
        if not text:
            return []
        for most in range(1, limits["lines"] + 1):
            ways = [(max(i[2] - i[0] for i in inks), ls) for ls in splits(text, most) if len(ls) == most for inks in [[display.ink(l) for l in ls]]]
            ways = [x for x in ways if x[0] * size <= wide]
            if ways:
                return min(ways)[1]
        return None

    pad, note = 40, least_sizes().other
    for name, (left, y0, right, y1) in zones.items():
        w = right - left
        for size in range(limits["size"][1], limits["size"][0] - 1, -2):
            before, after = [rows(p[0], size, w - 2 * pad) for p in parts], [rows(p[2], size, w - 2 * pad) for p in parts]
            if None in before or None in after:
                continue
            pitch, most, least = size * 1.14, max(map(len, before)), max(map(len, after))
            top = pad * 0.8 + note * 1.0 + 20                      # where the rule goes, under the outlet and the date
            rest = top + 26 + most * pitch + 6 + 14 + least * pitch + pad * 0.75
            # The word is as large as the room allows: it gives way before the headlines do.
            big = int(min(limits["word"][1], size * 2.3, (w - 2 * pad) / (broad + 0.5), (y1 - y0 - 22 - rest) / (up + down + 0.42)))
            plate = (top + 26 + most * pitch + 6, (up + down + 0.42) * big)
            h = rest + plate[1]
            if big >= limits["word"][0]:
                if best is None or size > best["size"]:
                    best = {"size": size, "big": big, "before": before, "after": after, "pitch": pitch, "most": most, "top": top, "plate": plate, "h": h, "w": w,
                            "name": name.split()[0], "x": left, "y": y0 + 8 if name.startswith("below") else y1 - 14 - h}
                break
    if best is None:
        raise Problem(f'the headlines do not fit in letters of {limits["size"][0]} px without covering the face ({heights(zones)})')
    size, big, w, x, y, (py, ph) = best["size"], best["big"], best["w"], best["x"], best["y"], best["plate"]
    said = [i["at"] for i in items]
    if any(s is not None for s in said):
        if None in said[1:]:
            raise Problem('"at" goes in every headline after the first, or in none')
        when = [a + 0.2] + said[1:]
    else:
        step = min(0.62, (leave - 0.8 - a - 0.2) / (len(items) - 1))
        when = [a + 0.2 + step * i for i in range(len(items))]
    gaps = np.diff([*when, leave])
    if min(gaps[:-1]) < 1 / limits["perSecond"] - 0.002 or gaps[-1] < 0.7:
        need = 0.2 + (len(items) - 1) / limits["perSecond"] + 0.7 + b - leave
        raise Problem(f"{len(items)} headlines need at least {need:.1f} s, with {limits['perSecond']} changes per second at most and the last one still at the end")
    cards, texts, read = [], [], {}
    for n, (item, part, shape) in enumerate(zip(items, parts, shapes)):
        tilt = (-1.0, 0.8, -0.6, 1.1, -0.8, 0.5)[n]
        line = lambda text, font, s, left, base: {"text": text, "size": s, "left": round(left, 1), "top": font.top(base, s), "baseline": round(y + base)}
        outlet, date = small.ink(item["source"]), small.ink(item["date"])
        if (outlet[2] + date[2] - date[0]) * note + 40 > w - 2 * pad:
            raise Problem(f'"{item["source"]}" and "{item["date"]}" do not fit in one line: shorten the date')
        base = pad * 0.8 + small.cap * note
        head = [line(item["source"], small, note, pad - outlet[0] * note, base), line(item["date"], small, note, w - pad - date[2] * note, base)]
        lines = lambda ls, first: [line(t, display, size, w / 2 - size * (i[0] + i[2]) / 2, first + best["pitch"] * k) for k, t in enumerate(ls) for i in [display.ink(t)]]
        over = lines(best["before"][n], py - 20 - display.ink("p")[3] * size * 0.7 - best["pitch"] * (len(best["before"][n]) - 1))
        under = lines(best["after"][n], py + ph + 14 + display.cap * size * 1.12)
        mark = line(part[1], display, big, w / 2 - big * (shape[0] + shape[2]) / 2, py + (0.21 + up) * big)
        cards.append({"at": round(when[n], 3), "tilt": tilt, "head": head, "before": over, "word": mark, "after": under})
        for l, extra in [*((l, {"font": "text"}) for l in head), *((l, {}) for l in over), (mark, {"on": "accent"}), *((l, {}) for l in under)]:
            texts.append({"group": f"card-{n}", "text": l["text"], "size": l["size"], "baseline": l["baseline"], "tilt": tilt, "font": "display", **extra})
        read[f"card-{n}"] = {"from": when[n] + 0.02, "until": (when[n + 1] - 0.12 if n + 1 < len(items) else leave), "visible": 0.97}
    wide = (broad + 0.5) * big
    params = {"weight": display.weight, "weightText": small.weight, "box": {"x": x, "y": round(y, 1), "w": w, "h": round(best["h"], 1)}, "pad": pad, "rule": round(best["top"], 1),
              "mark": {"x": round((w - wide) / 2, 1), "y": round(py, 1), "w": round(wide, 1), "h": round(ph, 1)}, "depth": 6, "drop": 0.1, "away": 1 if best["name"] == "below" else -1,
              "leave": leave, "cards": cards, "texts": texts, "read": read}
    return params, f"{len(items)} headlines {best['name']} the head in letters of {size} px, the word in {big} px, a change every {min(gaps[:-1]):.2f} s"


# ---------------------------------------------------------------- tier list

def tier_list(project, entry, record, v, shot):
    limits, a, b, fly, full = record["limits"], entry["start"], entry["end"], 0.4, v["place"] == "full"
    leave = b if full else leaving(project, entry, 0.25)            # the whole frame comes and goes with a cut
    items, names, ready = v["items"], v["levels"], a + 0.45
    known = [n.casefold() for n in names]
    for item in items:
        if item["level"].casefold() not in known:
            raise Problem(f'"{item["text"]}" goes to the level "{item["level"]}" and the board has {", ".join(names)}')
    if items[0]["at"] < ready:
        raise Problem(f'"{items[0]["text"]}" would fly at {items[0]["at"]:.2f} s, before the board is there: from {ready:.2f} s on')
    for one, two in zip(items, items[1:]):
        if two["at"] - one["at"] < fly - 0.001:
            raise Problem(f'"{two["text"]}" would fly {two["at"] - one["at"]:.2f} s after the one before it, and each one needs {fly:.1f} s to land')
    if items[-1]["at"] + fly > leave - 0.7:
        raise Problem(f"the last one lands at {items[-1]['at'] + fly:.2f} s and the finished board has to be seen: it has to end at {items[-1]['at'] + fly + 0.7 + b - leave:.2f} s or later")
    words = sum(len(t.split()) for t in [v["title"], v["opinion"], *(x["text"] for x in items)])
    if leave - ready < READ * words:
        raise Problem(f"it lasts {b - a:.1f} s and its {words} words need {READ * words + ready - a + b - leave:.1f} s to be read")
    font, best = project.font("--font-display", 700), None
    zones = {"full": (60, 236, 1020, BUTTONS[1] - 10)} if full else free_zones(shot, v["place"])
    ink = {t: font.ink(t) for t in [v["title"], v["opinion"], *names, *(x["text"] for x in items)]}
    broad = lambda t, size: (ink[t][2] - ink[t][0]) * size
    pad, gap, small, head = 26, 10, limits["size"][0], least_size(v["title"])
    top_row = max(60, small + 4, head + 4)                       # the title and the label at its side
    for name, (left, y0, right, y1) in zones.items():
        w = right - left
        tag = broad(v["opinion"], small) + 36
        if broad(v["title"], head) + tag + 30 > w - 2 * pad:
            continue
        for size in range(limits["size"][1], limits["size"][0] - 1, -2):
            row, tile = size * 1.86, max(size * 1.86, max(broad(n, size) for n in names) + size * 0.8)
            used = [sum(broad(x["text"], size) + size * 0.8 + 12 for x in items if x["level"].casefold() == n) + 12 for n in known]
            h = pad + top_row + 14 + len(names) * (row + gap) - gap + pad
            if max(used) <= w - 2 * pad - tile - gap and h + 20 <= y1 - y0:
                score = size + (8 if left == 1080 - right else 0) + (4 if name.startswith("below") else 0)
                if best is None or score > best[0]:
                    best = (score, size, name.split()[0], left, y0 + 8 if name.startswith("below") else y1 - 12 - h, w, h, row, tile, tag)
                break
    if best is None:
        raise Problem(f"the board does not fit in letters of {limits['size'][0]} px" + ("" if full else f" without covering the face ({heights(zones)})"))
    _, size, where, x, y, w, h, row, tile, tag = best
    base = lambda size, tall: tall / 2 + font.cap * size / 2           # capitals in the middle of a box
    line = lambda text, size, left, base: {"text": text, "size": size, "left": round(left - ink[text][0] * size, 1), "top": font.top(base, size)}
    middle = lambda text, size, wide: (wide - broad(text, size)) / 2
    texts, read, first = [], {}, pad + top_row + 14
    texts.append({"group": "title", "text": v["title"], "size": head, "baseline": round(y + pad + base(head, top_row))})
    levels, taken = [], []
    for i, text in enumerate(names):
        top = first + i * (row + gap)
        levels.append({"tile": {"x": pad, "y": round(top, 1), "w": round(tile, 1), "h": round(row, 1)}, "slot": {"x": round(pad + tile + gap, 1), "y": round(top, 1), "w": round(w - 2 * pad - tile - gap, 1), "h": round(row, 1)},
                       "warm": round(100 - 78 * i / (len(names) - 1)), "name": line(text, size, middle(text, size, tile), base(size, row))})
        texts.append({"group": "levels", "text": text, "size": size, "baseline": round(y + top + base(size, row)), **({"on": "accent"} if i == 0 else {})})
        taken.append(pad + tile + gap + 12)
    texts.append({"group": "title", "text": v["opinion"], "size": small, "baseline": round(y + pad + base(small, top_row)), "tilt": 2})
    chips, tall = [], size * 1.5
    for n, item in enumerate(items):
        i = known.index(item["level"].casefold())
        wide = broad(item["text"], size) + size * 0.8
        cx, cy = taken[i], first + i * (row + gap) + (row - tall) / 2
        taken[i] += wide + 12
        start = (w / 2 + (-1) ** n * w * 0.2 - cx - wide / 2, (-tall - 60 if where == "above" else h + 60) - cy)     # from the side away from the face
        chips.append({"x": round(cx, 1), "y": round(cy, 1), "w": round(wide, 1), "h": round(tall, 1), "level": i, "at": item["at"], "group": f"item-{n}", "turn": 16 * (-1) ** n, "push": round(2.4 * (0.5 - (cy + tall / 2) / h) * 2, 2),
                      "from": {"x": round(start[0], 1), "y": round(start[1], 1)}, "line": line(item["text"], size, size * 0.4, base(size, tall))})
        texts.append({"group": f"item-{n}", "text": item["text"], "size": size, "baseline": round(y + cy + base(size, tall))})
        # An item flies over the ones between its side of the board and its level: those are read once the last of them has landed.
        over = [x["at"] for x in items[n + 1:] if (known.index(x["level"].casefold()) - i) * (1 if where == "above" else -1) >= 0]
        read[f"item-{n}"] = {"from": max([item["at"], *over]) + fly + 0.05, "until": leave, "visible": 0.97}
    # And all of them fly over what is written on the board.
    done = items[-1]["at"] + fly + 0.35
    read["title"] = read["levels"] = {"from": done, "until": leave, "visible": 0.97}
    params = {"weight": font.weight, "size": size, "depth": 20, "covers": "frame" if full else "part", "side": -1 if where == "above" else 1, "fly": fly, "ready": ready, "leave": leave,
              "box": {"x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1)}, "eye": {"x": 540, "y": round(y + h / 2)}, "title": line(v["title"], head, pad + 4, pad + base(head, top_row)),
              "label": {"x": round(w - pad - tag, 1), "y": pad, "w": round(tag, 1), "h": top_row, "line": line(v["opinion"], small, 18, base(small, top_row))},
              "levels": levels, "items": chips, "texts": texts, "read": read}
    where = "on the whole frame" if full else f"{where} the head"
    return params, f"{len(items)} things in {len(names)} levels {where}, letters of {size} px"


# ---------------------------------------------------------------- progress-line

def progress_line(project, entry, record, v, shot):
    limits, a, b, stops, full, run = record["limits"], entry["start"], entry["end"], v["stops"], v["place"] == "full", 0.4
    leave, ready = b if full else leaving(project, entry, 0.25), a + 0.45
    if stops[0]["at"] < ready + 0.15:
        raise Problem(f'the light would reach "{stops[0]["text"]}" at {stops[0]["at"]:.2f} s, before the line can be seen: from {ready + 0.15:.2f} s on')
    for one, two in zip(stops, stops[1:]):
        if two["at"] - one["at"] < run - 0.001:
            raise Problem(f'"{two["text"]}" is said {two["at"] - one["at"]:.2f} s after the stop before it, and the light needs {run:.1f} s to reach it')
    count = lambda *texts: sum(len(t.split()) for t in texts if t)
    seen = stops[-1]["at"] + 0.3 + max(0.7, READ * count(stops[-1]["text"], stops[-1]["note"]))
    if seen > leave + 0.001:
        raise Problem(f'the last stop is lit at {stops[-1]["at"]:.2f} s and the finished line has to be seen: it has to end at {seen + b - leave:.2f} s or later')
    words = count(v["title"], *(x for s in stops for x in (s["text"], s["note"])))
    if leave - ready < READ * words:
        raise Problem(f"it lasts {b - a:.1f} s and its {words} words need {READ * words + ready - a + b - leave:.1f} s to be read")
    font, small, best = project.font("--font-display", 700), project.font("--font-text", 600), None
    zones, noted = places(shot, v), any(s["note"] for s in stops)
    low, head = max([limits["size"][0]] + [least_size(s["text"]) for s in stops]), least_size(v["title"]) if v["title"] else 0
    for name, zone in zones.items():
        wide, tall = zone[2] - zone[0], zone[3] - zone[1] - 28
        for axis in ("x", "y"):
            for size in steps(limits["size"][1], low, 2):
                pad, hole, line, note = size * 0.62, max(58, size * 1.05), size * 1.2, max(limits["size"][0], round(size * 0.8))
                title = shortest(font, v["title"], head, wide - 2 * pad, 2) if head else []
                pitch, beside = (wide - 2 * pad) / len(stops), pad + hole + size * 0.5
                room = pitch - size * 0.32 if axis == "x" else wide - beside - pad
                names = [shortest(font, s["text"], size, room, limits["lines"]) for s in stops]
                if title is None or None in names or any((i[2] - i[0]) * note > room for i in (small.ink(s["note"]) for s in stops if s["note"])):
                    continue
                first = pad * 0.8 + len(title) * head * 1.2 + (size * 0.3 if title else 0)
                each = [(note * 1.2 if s["note"] else 0) + len(ls) * line for s, ls in zip(stops, names)]
                if axis == "x":
                    w, h = wide, first + (note * 1.25 if noted else 0) + hole * 1.1 + size * 0.2 + max(map(len, names)) * line + pad * 0.6
                else:
                    span = max((f.ink(t)[2] - f.ink(t)[0]) * k for s, ls in zip(stops, names) for f, t, k in [(font, t, size) for t in ls] + ([(small, s["note"], note)] if s["note"] else []))
                    w = max(beside + span + pad, 2 * pad + max([0] + [(font.ink(t)[2] - font.ink(t)[0]) * head for t in title]))
                    each = [max(e, hole) + size * 0.42 for e in each]
                    h = first + sum(each) + pad * 0.5
                if h <= tall:
                    score = size + favor(name, zone) + (6 if axis == "x" else 0)
                    if best is None or score > best[0]:
                        best = (score, name, zone, axis, size, w, h, pad, hole, line, note, title, names, first, each, pitch, beside)
                    break
    if best is None:
        raise Problem(f"the {len(stops)} stops do not fit in letters of {low} px" + ("" if full or v["box"] else f" without covering the face ({heights(zones)})"))
    _, where, zone, axis, size, w, h, pad, hole, line, note, title, names, first, each, pitch, beside = best
    x, y = seat(where, zone, w, h)
    heading = [row_line(font, t, head, pad, pad * 0.8 + i * head * 1.2, head * 1.2, font="display") for i, t in enumerate(title)]
    texts, read, drawn = [{"group": "title", **{k: t[k] for k in ("text", "size", "font")}, "baseline": round(y + t["baseline"])} for t in heading], {}, []
    if heading:
        read["title"] = {"from": ready + 0.05, "until": leave, "visible": 0.97}
    cross = first + (note * 1.25 if noted else 0) + hole * 0.55 if axis == "x" else pad + hole / 2
    top = first
    for i, (s, ls) in enumerate(zip(stops, names)):
        c = pad + pitch * (i + 0.5) if axis == "x" else top + each[i] / 2
        middle = lambda f, t, k: c - (f.ink(t)[2] - f.ink(t)[0]) * k / 2 if axis == "x" else beside
        start = cross + hole * 0.55 + size * 0.2 if axis == "x" else c - ((note * 1.2 if s["note"] else 0) + len(ls) * line) / 2
        lines = []
        if s["note"]:
            lines.append(row_line(small, s["note"], note, middle(small, s["note"], note), first if axis == "x" else start, note * 1.2, font="text"))
            start += 0 if axis == "x" else note * 1.2
        lines += [row_line(font, t, size, middle(font, t, size), start + n * line, line, font="display") for n, t in enumerate(ls)]
        gap = s["at"] - (stops[i - 1]["at"] if i else ready - 0.15)
        drawn.append({"c": round(c, 1), "at": s["at"], "run": round(min(run, gap), 3), "lines": lines})
        texts += [{"group": f"stop-{i}", **{k: t[k] for k in ("text", "size", "font")}, "baseline": round(y + t["baseline"])} for t in lines]
        read[f"stop-{i}"] = {"from": s["at"] + 0.3, "until": leave, "visible": 0.97}
        top += each[i]
    thick = hole * 0.44
    rail = {"from": round(pad * 0.7 if axis == "x" else first, 1), "to": round(drawn[-1]["c"] + thick / 2, 1), "cross": round(cross, 1), "thick": round(thick, 1), "hole": round(hole, 1)}
    params = {"weight": font.weight, "weightText": small.weight, "covers": "frame" if full else "part", "axis": axis, "depth": 22, "side": -1 if where.startswith("above") else 1, "ready": ready, "leave": leave,
              "box": {"x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1)}, "eye": {"x": 540, "y": round(y + h / 2)}, "rail": rail, "title": heading, "stops": drawn, "texts": texts, "read": read}
    said = {"full": "on the whole frame", "box": "in its box"}.get(where.split()[0], f"{where.split()[0]} the head")
    return params, f'{len(stops)} stops {"side by side" if axis == "x" else "one under another"}, {said}, letters of {size} px'


# ---------------------------------------------------------------- receipt

def receipt(project, entry, record, v, shot):
    limits, a, b, items, form, full, run = record["limits"], entry["start"], entry["end"], v["items"], v["format"], v["place"] == "full", 0.3
    leave, ready, times = b if full else leaving(project, entry, 0.25), a + 0.5, []
    if not (form["prefix"] + form["suffix"]).strip():
        raise Problem('the amounts have no unit: put it in "format", in its prefix ("$") or its suffix (" €")')
    for i, x in enumerate(items):
        at = x["at"] if x["at"] is not None else times[-1] + 0.55 if i else ready + 0.3
        if at < ready + 0.1:
            raise Problem(f'"{x["text"]}" would come out at {at:.2f} s, before the paper can be seen: from {ready + 0.1:.2f} s on')
        if i and at - times[-1] < run + 0.05:
            raise Problem(f'"{x["text"]}" would come out {at - times[-1]:.2f} s after the line before it, and each line needs {run + 0.05:.2f} s')
        times.append(at)
    drop = v["totalAt"] if v["totalAt"] is not None else times[-1] + 0.75
    if drop - times[-1] < 0.62:
        raise Problem(f"the total would drop at {drop:.2f} s and the last line needs 0.62 s before it: from {times[-1] + 0.62:.2f} s on")
    seen = drop + 0.45 + max(0.9, READ * (len(v["total"].split()) + 1))
    if seen > leave + 0.001:
        raise Problem(f"the total drops at {drop:.2f} s and has to be seen: it has to end at {seen + b - leave:.2f} s or later")
    words = sum(len(t.split()) for t in (v["title"], v["source"], v["total"], *(x["text"] for x in items))) + len(items) + 1
    if leave - ready < READ * words:
        raise Problem(f"it lasts {b - a:.1f} s and its {words} words and amounts need {READ * words + ready - a + b - leave:.1f} s to be read")
    font, small, best = project.font("--font-display", 700), project.font("--font-text", 600), None
    minus = "-" if font.missing("\u2212") else "\u2212"
    written = lambda n: (minus if n < 0 else "") + figure(abs(n), form)
    amounts = [written(x["amount"]) for x in items]
    total = round(sum(x["amount"] for x in items), form["decimals"])
    if total <= 0:
        raise Problem(f"the lines add up to {written(total) if total else 0}: a total has to be above zero")
    lost = font.missing("".join(amounts) + written(total))
    if lost:
        raise Problem(f"the display font of the brand does not have {' '.join(lost)}")
    broad = lambda f, text, size: (f.ink(text)[2] - f.ink(text)[0]) * size
    zones, note, bar, roll = places(shot, v), least_size(v["source"]), 44, 44
    for name, zone in zones.items():
        wide, tall = zone[2] - zone[0] - 44, zone[3] - zone[1] - 34
        for size in steps(limits["size"][1], limits["size"][0], 2):
            pad, row, big, head = size * 0.66, size * 1.42, round(size * 1.3), max(least_size(v["title"]), round(size * 1.05))
            title, source = shortest(font, v["title"], head, wide - 2 * pad, 2), shortest(small, v["source"], note, wide - 2 * pad, 3)
            need = max([broad(font, x["text"], size) + broad(font, n, size) + size * 1.3 for x, n in zip(items, amounts)] + [broad(font, v["total"], big) + broad(font, written(total), big) + big * 0.8]) + 2 * pad
            if not title or not source or need > wide:
                continue
            w = max(need, min(wide, 640), *(broad(font, t, head) + 2 * pad for t in title), *(broad(small, t, note) + 2 * pad for t in source))
            first = bar / 2 + pad * 0.6 + len(title) * head * 1.2 + len(source) * note * 1.2 + size * 0.3
            inside = first + size * 0.3 + len(items) * row + size * 0.3 + big * 1.55 + pad * 0.9
            h = bar / 2 + inside + roll / 2
            if h <= tall:
                score = size + favor(name, zone)
                if best is None or score > best[0]:
                    best = (score, name, zone, size, w, h, pad, row, big, head, title, source, first, inside)
                break
    if best is None:
        raise Problem(f"the {len(items)} lines and their total do not fit in letters of {limits['size'][0]} px" + ("" if full or v["box"] else f" without covering the face ({heights(zones)})"))
    _, where, zone, size, w, h, pad, row, big, head, title, source, first, inside = best
    x, y = seat(where, zone, w, h)
    at = bar / 2 + pad * 0.6
    lines = [row_line(font, t, head, pad, at + i * head * 1.2, head * 1.2, font="display", group="title") for i, t in enumerate(title)]
    at += len(title) * head * 1.2
    lines += [row_line(small, t, note, pad, at + i * note * 1.2, note * 1.2, font="text", group="source") for i, t in enumerate(source)]
    texts = [{**{k: t[k] for k in ("group", "text", "size", "font")}, "baseline": round(y + bar / 2 + t["baseline"])} for t in lines]
    read = {g: {"from": ready + 0.05, "until": leave, "visible": 0.97} for g in ("title", "source")}
    at, rows, rolls = first + size * 0.3, [], [{"h": round(first + size * 0.15 + roll / 2, 1)}]
    for i, (item, amount) in enumerate(zip(items, amounts)):
        one, two = row_line(font, item["text"], size, pad, at, row, font="display"), row_line(font, amount, size, pad - w, at, row, font="display")
        # whole dots only, on one grid of 16 px, so none is cut and they line up from row to row
        left, right = 16 * math.ceil((pad + broad(font, item["text"], size) + 12) / 16), 16 * math.floor((w - pad - broad(font, amount, size) - 12) / 16)
        rows.append({"name": one, "amount": two, "dots": {"x": round(left, 1), "y": round(one["baseline"] - 11, 1), "w": round(max(0, right - left), 1), "h": 10}})
        texts += [{"group": f"item-{i}", **{k: t[k] for k in ("text", "size", "font")}, "baseline": round(y + bar / 2 + t["baseline"])} for t in (one, two)]
        at += row
        rolls.append({"h": round(at + roll / 2 + 4, 1), "at": round(times[i] - 0.15, 3), "run": run})
        # The total flies over the last two lines on its way: those are read once it has landed and the paper is still.
        read[f"item-{i}"] = {"from": max(times[i] + 0.2, drop + 0.47 if i >= len(items) - 2 else 0), "until": leave, "visible": 0.97}
    rolls.append({"h": round(inside, 1), "at": round(drop - 0.46, 3), "run": 0.28})
    band = {"x": -12, "y": round(bar / 2 + at + size * 0.3, 1), "w": round(w + 24, 1), "h": round(big * 1.55, 1)}
    band["lines"] = [row_line(font, v["total"], big, pad + 12, 0, band["h"], font="display"), row_line(font, written(total), big, pad + 12 - band["w"], 0, band["h"], font="display")]
    texts += [{"group": "total", **{k: t[k] for k in ("text", "size", "font")}, "baseline": round(y + band["y"] + t["baseline"]), "on": "accent"} for t in band["lines"]]
    read["total"] = {"from": drop + 0.47, "until": leave, "visible": 0.97}
    params = {"weight": font.weight, "weightText": small.weight, "covers": "frame" if full else "part", "side": -1 if where.startswith("above") else 1, "leave": leave,
              "box": {"x": round(x, 1), "y": round(y, 1), "w": round(w, 1), "h": round(h, 1)}, "eye": {"x": 540, "y": round(y + h / 2)}, "pad": round(pad, 1), "bar": bar, "roll": roll, "head": lines,
              "rules": [round(first, 1)], "items": rows, "rolls": rolls, "band": band, "totalAt": drop, "texts": texts, "read": read}
    said = {"full": "on the whole frame", "box": "in its box"}.get(where.split()[0], f"{where.split()[0]} the head")
    return params, f"{len(items)} lines that add up to {written(total)}, {said}, letters of {size} px"


# ---------------------------------------------------------------- profile-grid

def profile_grid(project, entry, record, v, shot):
    import hashlib
    limits, a, b, covers, full, gap = record["limits"], entry["start"], entry["end"], v["covers"], v["place"] == "full", 20
    leave, known = b if full else leaving(project, entry, 0.25), {}
    if full and len(covers) < 6:
        raise Problem(f"there are {len(covers)} covers and the whole frame needs 6 or more: with fewer it looks like an empty profile")
    for src in covers:
        path = (project.dir / src).resolve()
        if not path.is_relative_to(project.dir) or path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp") or not path.is_file():
            raise Problem(f'the cover "{src}" is not in the project: copy the published one there, as png, jpg or webp')
        try:
            with Image.open(path) as image:
                w, h = image.size
        except OSError:
            raise Problem(f'the cover "{src}" is not a picture that can be read') from None
        if h < 1.2 * w:
            raise Problem(f'the cover "{src}" is {w}x{h}: a profile shows them upright, so it needs the vertical one')
        if min(w, h * 0.75) < limits["cover"][1]:
            raise Problem(f'the cover "{src}" is {w}x{h} and would be enlarged: use a copy at least {limits["cover"][1]} px wide')
        same = hashlib.sha256(path.read_bytes()).hexdigest()
        if same in known:
            raise Problem(f'"{src}" and "{known[same]}" are the same picture: each published piece goes once')
        known[same] = src
    given = len(covers)
    covers = covers[:given // 3 * 3] if full else covers         # a gap at the end of the wall takes the eye from the place of the last one
    land = a + (0.95 if full else 0.75)
    at = v["at"] if v["at"] is not None else land + 0.15
    if at < a + 0.75:
        raise Problem(f"the call would come up at {at:.2f} s, before the covers can be seen: from {a + 0.75:.2f} s on")
    land = min(land, at - 0.15)
    seen = at + 0.4 + max(0.9, READ * len(v["text"].split()))
    if seen > leave + 0.001:
        raise Problem(f"the call comes up at {at:.2f} s and has to be read: it has to end at {seen + b - leave:.2f} s or later")
    font, best = project.font("--font-display", 700), None
    if full:
        zones, cw, ch, x0, y0 = {}, 306, 408, 61, 236
        found = largest_plate(font, v["text"], 2, 2 * (BUTTONS[0] - 12 - W // 2), 230, steps(limits["size"][1], limits["size"][0], 2))
        if found:
            best = (0, "full", FULL, found, [(x0 + (cw + gap) * (i % 3), y0 + (ch + gap) * (i // 3)) for i in range(len(covers))], cw, 1165 + (225 - found[4]) / 2)
    else:
        zones = free_zones(shot, v["place"])
        for name, zone in zones.items():
            wide = zone[2] - zone[0]
            for size in steps(limits["size"][1], limits["size"][0], 4):
                found = largest_plate(font, v["text"], 2, wide - 20, zone[3] - zone[1], [size])
                cw = found and min((wide - 2 * gap) / 3, (zone[3] - zone[1] - found[4] - 66) * 0.75, limits["cover"][1])
                if not cw or cw < limits["cover"][0]:
                    continue
                score = cw + size + favor(name, zone)
                if best is None or score > best[0]:
                    n = min(len(covers), int((wide + gap) // (cw + gap)))
                    across, down = n * (cw + gap) - gap, cw / 0.75 + 28 + found[4]
                    x, y = seat(name, zone, across, down + 14)
                    best = (score, name, zone, found, [(x + (cw + gap) * i, y) for i in range(n)], cw, y + cw / 0.75 + 28)
    if best is None:
        raise Problem(f'the call does not fit in letters of {limits["size"][0]} px' + ("" if full else f' with a row of covers of {limits["cover"][0]} px clear of the face ({heights(zones)})'))
    _, where, zone, (lines, inks, size, w, h, baselines), corners, cw, y = best
    middle = W / 2 if full else (zone[0] + zone[2]) / 2
    x, y = middle - w / 2, round(y, 1)
    wall = [{"x": round(cx, 1), "y": round(cy, 1), "w": round(cw, 1), "h": round(cw / 0.75, 1)} for cx, cy in corners]
    rows = math.ceil(len(wall) / 3)
    params = {"weight": font.weight, "covers": "frame" if full else "part", "side": -1 if where.startswith("above") else 1, "leave": leave, "land": land, "at": at, "eye": {"x": 540, "y": round((wall[0]["y"] + y + h) / 2)},
              "wall": wall, "whole": sum(r["y"] + r["h"] < y for r in wall), "scroll": round((408 + gap) * min(1.2, 0.4 * (rows - 1))) if full else 0, "files": covers[:len(wall)],
              "plate": {"x": round(x, 1), "y": y, "w": round(w, 1), "h": round(h, 1), "size": size, "lines": centered(font, lines, inks, size, w / 2, baselines, x, y)},
              "texts": [{"group": "call", "text": t, "size": size, "baseline": round(y + base), "font": "display", "on": "accent"} for t, base in zip(lines, baselines)],
              "read": {"call": {"from": at + 0.42, "until": leave, "visible": 0.97}}}
    said = "on the whole frame" if full else f"{where.split()[0]} the head"
    return params, f"{len(wall)} of {given} covers {said}, the call in letters of {size} px"


PLAN = {"word-behind": word_behind, "strike-replace": strike_replace, "real-chart": real_chart, "live-checklist": live_checklist, "stamp": ink_stamp,
        "lights-out": lights_out, "color-punch": color_punch, "logo-link": logo_link, "marker": marker, "tag": tag, "same-word": same_word,
        "before-after": before_after, "tier-list": tier_list, "progress-line": progress_line, "receipt": receipt, "profile-grid": profile_grid, **FRAMES}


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
    unknown = set(entry) - {"id", "effect", "start", "end", "values", "camera", "cutout", "z", "cut"}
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
    z = entry.get("z")
    if z is not None and not (number(z) or record["layer"] == "around" and isinstance(z, list) and len(z) == 2 and all(map(number, z))):
        raise Problem('"z" is a z-index' + (", or two: [behind the speaker, in front]" if record["layer"] == "around" else ""))
    if entry.get("cut") not in (None, True, False):
        raise Problem('"cut" is true or false')
    values = values_of(record, entry.get("values") or {})
    camera, cutout = project.layers(entry)
    whole = lambda n: n is not None and window(n)[0] <= entry["start"] + 0.02 and window(n)[1] >= entry["end"] - 0.02
    if "camera" in record["needs"] and not whole(camera):
        raise Problem("there is no camera on screen for all of it")
    if "cutout" in record["needs"] and not whole(cutout):
        raise Problem("there is no cutout of the speaker for all of it: make it with cutout.py and mount it over the camera "
                      "(references/hyperframes/cutout.md), or choose an effect that goes in front")
    return record, values


def plan_of(name):
    """The function that places an effect: the one of the workspace's own place.py, or the plugin's."""
    own = own_code(name)
    if own or name in PLAN:
        return own.place if own else PLAN[name]
    raise Problem(f"{homes()[name]} has no place.py, the function that places it")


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
        alone = "covers" in record or values.get("place") == "full"  # the speaker is off screen: there is no shot to measure
        n = 0 if alone else max(4, min(8, math.ceil((entry["end"] - entry["start"]) / 0.6)))
        times[entry["id"]] = [project.frame(t) for t in np.linspace(entry["start"] + 0.1, entry["end"] - 0.1, n)]
        for kind in ("scene", "camera") + (("cutout",) if project.layers(entry)[1] else ()):
            kinds[kind] |= set(times[entry["id"]])
        if record["layer"] != "front":
            kinds["bare"] |= set(times[entry["id"]][::3])
    frames = {}
    if ready:
        cameras = sorted({n.attrs["id"] for e, _, _ in ready for n in project.layers(e) if n and n.attrs.get("id")}, key=lambda i: project.by_id(i).start)
        cutouts = [i for i in cameras if any((c := project.layers(e)[1]) and c.attrs.get("id") == i for e, _, _ in ready)]
        pages = {"scene": project.clean, "camera": inject(project.clean, HIDE, only(cameras, after=True)),
                 "cutout": inject(project.clean, GREEN, only(cutouts)),
                 "bare": inject(project.clean, HIDE + "".join(f"#{i}{{opacity:0!important}}" for i in cutouts), only(cameras, after=True))}
        frames = project.shoot({k: (pages[k], kinds[k]) for k in pages if kinds[k]}, jobs)
        faces = Faces() if any("covers" not in r for _, r, _ in ready) else None
    for entry, record, values in ready:                             # an effect can hand its object to the one that starts where it ends
        for other, after, theirs in ready:
            if other["start"] == entry["end"] and (joined := join((record["id"], values), (after["id"], theirs))):
                entry["joined"], other["after"] = joined, entry["id"]
    blocks = []
    for entry, record, values in ready:
        try:
            shot = "covers" not in record and Shot(project, entry, frames, faces, times[entry["id"]])
            if record["layer"] != "front":
                bad = cutout_problems(project, entry, shot)
                if bad:
                    raise Problem("the cutout is not good enough, make it again (references/hyperframes/cutout.md) or choose another take: " + "; ".join(bad[:3]))
            for token, name in (("--font-display", "display"), ("--font-text", "text")):
                lost = project.font(token, 700).missing(texts_of(record, values))
                if lost:
                    raise Problem(f"the {name} font of the brand does not have {' '.join(lost)}")
            params, said = plan_of(record["id"])(project, entry, record, values, entry.get("joined") if "covers" in record else shot)
            if "covers" in record:
                params["covers"] = record["covers"]
            blocks.append((entry, record, {"start": entry["start"], "end": entry["end"], **params}, shot))
            print(f"ok   {entry['id']} ({record['id']}): {said}")
        except Problem as e:
            failed.append((entry, e))
    write(project, blocks)
    for entry, reason in failed:
        print(f"FAIL {entry.get('id')} ({entry.get('effect')}): {reason}")
        if entry.get("effect") in library:
            print("     instead: " + "; ".join(library[entry["effect"]]["alternatives"]))
    print(f"least size of a text: {least_sizes().sentence} px a sentence, {least_sizes().other} px the rest ({least_sizes().origin})")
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
    for name in used:
        folder.mkdir(parents=True, exist_ok=True)
        for ext in ("css", "js"):
            shutil.copyfile(homes()[name] / f"component.{ext}", folder / f"{name}.{ext}")
    drawn = any("webgl" in record["needs"] for _, record, _, _ in blocks)
    if drawn:
        shutil.copyfile(LIBRARY / "gl.js", folder / "gl.js")
    lower = html.lower()
    ends = {"head": lower.find("</head>"), "body": lower.rfind("</body>")}
    if blocks and min(ends.values()) < 0:
        raise Problem("index.html needs its </head> and </body> tags")
    wrap = lambda name, text: f"<!-- effect:{name} -->{text}<!-- /effect:{name} -->\n"
    if drawn:
        inserts.append((ends["body"], wrap("gl", '<script src="assets/effects/gl.js"></script>')))
    for name in sorted(used):
        inserts.append((ends["head"], wrap(name, f'<link rel="stylesheet" href="assets/effects/{name}.css">')))
        inserts.append((ends["body"], wrap(name, f'<script src="assets/effects/{name}.js"></script>')))
    for n, (entry, record, params, shot) in enumerate(blocks):
        name = entry["id"]
        z = entry.get("z")
        z = z if isinstance(z, list) else [z, z]

        def layer(at, extra, z, track):
            style = f' style="z-index:{int(z)}"' if z is not None else ""
            inserts.append((at, wrap(name, f'<div id="{name}{"-front" if extra else ""}" class="clip fx-{record["id"]}" data-effect="{record["id"]}"{extra} data-start="{params["start"]:g}" '
                                           f'data-duration="{params["end"] - params["start"]:.4g}" data-track-index="{track}"{style}>{files if extra or record["layer"] == "front" else ""}{"" if extra else clips}</div>')))
        # HyperFrames only serves the files it reads in the page: a component cannot ask for one by itself.
        files = "".join(f'<img src="{escape(src)}" alt="">' for src in params.pop("files", []))
        clips = "".join(f'<video id="{name}-clip-{i}" class="clip" src="{escape(c["src"])}" muted playsinline data-start="{params["start"]:g}" data-duration="{params["end"] - params["start"]:.4g}" '
                        f'data-media-start="{c["from"]:g}" data-track-index="{15 + 2 * (n % 5) + i}"></video>' for i, c in enumerate(params.pop("clips", [])))
        if record["layer"] == "front":
            layer(project.root.close, "", z[0], 5 + n % 5)
        else:
            under, over = project.around(shot.camera, shot.cutout)
            layer(under, "", z[0], 5 + n % 5)
            if record["layer"] == "around":
                layer(over, f' data-part="{name}"', z[1], 10 + n % 5)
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
                print(f"{r['id']}: {r['what']}\n  moments: {', '.join(r['moments'])}\n  use: {r['use']}\n" + (f"  offer: {r['offer']}\n" if "offer" in r else "") + f"  avoid: {r['avoid']}\n  at most: {r['limits']['perVideo']} per video"
                      + ("; it takes the whole frame, with no speaker" if "covers" in r else ""))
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
