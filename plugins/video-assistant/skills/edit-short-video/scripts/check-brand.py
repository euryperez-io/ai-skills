#!/usr/bin/env python3
"""Checks that the sounds, logos and colors of a piece are not the ones of another brand.

Usage: uv run -q --python 3.11 --with numpy python check-brand.py <piece or project> [<file or folder> ...]

The brands come from what each workspace declares in the "identity" of its video-assistant.json, never from this script:
  "identity": {"name": "Crumb Theory", "sounds": ["media/audio/brand"], "logos": ["brand-guide/assets/logo"],
               "colors": ["#E76D34"], "others": ["../other-brand", {"name": "…", "sounds": […], "logos": […], "colors": […]}]}
sounds and logos are files or folders, from the root of their workspace or from ~; colors are the ones that identify the brand.
others lists the brands the piece must not be mistaken for: folders of other workspaces, whose own identity is read there
(with * for several: "~/brands/*"), or an identity written in place. One with the name of this workspace's brand is skipped.

It reads the page of the piece (edit/project/) with its styles and scripts, every sound and image they name, and the
files or folders given after it, such as the cover or an effects library. A piece about another brand names it in the
header of piece.md ("- Brands: Name, Name"), and what belongs to that brand is then expected.

A sound is another brand's when it is the same recording or plays the same notes in the same rhythm, also with another
timbre. A logo, when its drawing is the same, in any color. A color, when the eye takes it for one of the other brand's
and it is not one of this one's (grays belong to nobody). It does not find the same tune in another key, a logo inside a
bigger picture, nor a vector logo against a bitmap: declare both forms.
Exit code 0 nothing of another brand; 1 something is; 2 a brand or a file could not be read.
"""
import argparse
import glob
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys

for threads in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(threads, "1")      # many small products: more threads only wait for each other
import numpy as np

from edit_workspace import workspace

AUDIO, IMAGE = (".wav", ".mp3", ".m4a", ".ogg", ".flac"), (".png", ".jpg", ".jpeg", ".webp", ".svg")
RATE, SECONDS = 16000, 4                     # a brand's sound is short: its first seconds decide
SAME_WAVE, SAME_NOTES = 0.9, 0.8             # the same notes in another timbre give 0.88 or more; other tunes, under 0.6
SAME_DRAWING = 0.93
SAME_COLOR, GRAY = 8, 12                     # distance and chroma in CIELAB
problems, unread = [], []


def stop(message):
    print(f"check-brand: {message}", file=sys.stderr)
    sys.exit(2)


def decode(path, *args):
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), *args, "-"], capture_output=True).stdout


# ---------- sounds ----------
def sound(path):
    x = np.frombuffer(decode(path, "-t", str(SECONDS), "-ac", "1", "-ar", str(RATE), "-f", "f32le"), np.float32)
    if not len(x) or not np.abs(x).max():
        return None
    loud = np.where(np.abs(x) > np.abs(x).max() * .01)[0]
    x = x[loud[0]:loud[-1] + 1]
    size, hop, fine = 2048, 320, 8192
    padded = np.pad(x, (size // 2, size))
    frames = np.stack([padded[i:i + size] for i in range(0, len(padded) - size, hop)]) * np.hanning(size)
    power, hz = np.abs(np.fft.rfft(frames, fine, axis=1)), np.fft.rfftfreq(fine, 1 / RATE)
    note = np.round(12 * np.log2(np.maximum(hz, 1) / 200)).astype(int)      # semitones above 200 Hz: a thud has no notes
    played = np.stack([power[:, note == n].max(1) for n in range(12 * 4 + 7) if (note == n).any()], 1)
    top = np.sort(played ** 2, 1)[:, -4:].sum()
    tuned = top > .7 * (played ** 2).sum() and (power[:, hz > 200] ** 2).sum() > .3 * (power ** 2).sum()
    return x, played if tuned else None


def same_wave(a, b):
    """Correlation of the shorter one with the stretch of the longer one that matches it best."""
    a, b = sorted((a, b), key=len)
    if len(a) < .2 * len(b):
        return 0
    n = 2 ** int(np.ceil(np.log2(len(a) + len(b))))
    c = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)[:len(b) - len(a) + 1]
    k = int(np.argmax(np.abs(c)))
    return abs(float(c[k])) / (np.linalg.norm(a) * np.linalg.norm(b[k:k + len(a)]) + 1e-9)


def same_notes(a, b):
    a, b = sorted((a, b), key=len)
    both, inside = a @ b.T, np.concatenate([[0], np.cumsum((b * b).sum(1))])
    n, m, best = len(a), len(b), 0
    for o in range(-(n // 2), m - n // 2):
        there = np.sqrt(inside[min(o + n, m)] - inside[max(o, 0)])
        best = max(best, np.trace(both, offset=o) / (np.linalg.norm(a) * max(there, .7 * np.sqrt(inside[-1])) + 1e-9))
    return best


def sounds_alike(a, b):
    if same_wave(a[0], b[0]) >= SAME_WAVE:
        return "it is the same recording"
    if a[1] is not None and b[1] is not None and same_notes(a[1], b[1]) >= SAME_NOTES:
        return "it plays the same notes in the same rhythm"


# ---------- logos ----------
def paths_of(svg):
    """The outlines of a vector drawing, as written, without spaces: the ones long enough to belong to one drawing only."""
    return {re.sub(r"[\s,]+", " ", d).strip() for d in re.findall(r"""\bd=["']([^"']{60,})["']""", svg)}


def drawing(path):
    if path.suffix.lower() == ".svg":
        return paths_of(path.read_text(encoding="utf-8", errors="replace")) or None
    raw = decode(path, "-frames:v", "1", "-vf", "scale=256:256:force_original_aspect_ratio=decrease,format=rgba", "-c:v", "pam", "-f", "image2pipe")
    head, _, body = raw.partition(b"ENDHDR\n")
    size = {k: int(v) for k, v in re.findall(rb"(WIDTH|HEIGHT) (\d+)", head)}
    if len(size) < 2 or len(body) < size[b"WIDTH"] * size[b"HEIGHT"] * 4:
        return None
    image = np.frombuffer(body, np.uint8, size[b"WIDTH"] * size[b"HEIGHT"] * 4).reshape(size[b"HEIGHT"], size[b"WIDTH"], 4).astype(float)
    ink = image[..., 3] if image[..., 3].min() < 128 else np.abs(image[..., :3] - image[0, 0, :3]).max(2)
    rows, cols = np.where((ink > .3 * ink.max()).any(1))[0], np.where((ink > .3 * ink.max()).any(0))[0]
    if ink.max() < 20 or len(rows) < 8 or len(cols) < 8:
        return None
    ink = ink[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    pick = lambda n: np.linspace(0, n - 1, 48).round().astype(int)
    small = ink[np.ix_(pick(ink.shape[0]), pick(ink.shape[1]))]
    return (small - small.mean()) / (np.linalg.norm(small - small.mean()) + 1e-9), ink.shape[1] / ink.shape[0]


def draws_alike(a, b):
    if isinstance(a, set) or isinstance(b, set):
        return isinstance(a, set) and isinstance(b, set) and bool(a & b)
    return abs(np.log(a[1] / b[1])) < .1 and float((a[0] * b[0]).sum()) >= SAME_DRAWING


# ---------- colors ----------
def rgb(value):
    if m := re.fullmatch(r"#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", value.strip()):
        h = m[1] if len(m[1]) > 4 else "".join(c * 2 for c in m[1])
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    if m := re.match(r"rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)", value.strip()):
        return tuple(min(int(v), 255) for v in m.groups())


def lab(color):
    c = np.array(color) / 255
    c = np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
    x = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]) @ c / [.9505, 1, 1.089]
    f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def near(a, b):
    return np.linalg.norm(lab(a) - lab(b)) < SAME_COLOR


# ---------- brands ----------
def files_in(root, entries, kinds):
    found = []
    for entry in entries or []:
        path = root / Path(entry).expanduser()
        if not path.exists():
            unread.append(f"{path} does not exist")
        found += [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.suffix.lower() in kinds)
    return found


def brand(identity, root):
    colors = [rgb(c) for c in identity.get("colors") or []]
    if not identity.get("name") or None in colors:
        stop(f'the identity of {root} needs a "name", and its colors as #RRGGBB')
    return {"name": identity["name"], "colors": colors, "sounds": files_in(root, identity.get("sounds"), AUDIO),
            "logos": files_in(root, identity.get("logos"), IMAGE)}


def declared(root):
    file = root / "video-assistant.json"
    try:
        return json.loads(file.read_text(encoding="utf-8")).get("identity") if file.is_file() else None
    except ValueError as e:
        stop(f"{file}: {e}")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("piece")
ap.add_argument("files", nargs="*")
args = ap.parse_args()
root = Path(workspace.ROOT)
own = declared(root)
if not own or not own.get("others"):
    print('check-brand: nothing to compare with: "identity" in video-assistant.json names no "others"')
    sys.exit(0)
piece = Path(args.piece).resolve()
if not piece.is_dir():
    stop(f"folder not found: {piece}")

mine, others = brand(own, root), {}
for entry in own["others"]:
    if isinstance(entry, dict):
        found = [(root, entry)]
    else:
        folders = [Path(f).resolve() for f in sorted(glob.glob(str(root / Path(entry).expanduser())))]
        found = [(f, identity) for f in folders if (identity := declared(f))]
        if not found:
            unread.append(f'{entry}: nothing there declares an "identity" in video-assistant.json, or it is not on this computer')
    for folder, identity in found:
        if identity.get("name", "").casefold() != mine["name"].casefold():
            others.setdefault(identity.get("name", "").casefold(), brand(identity, folder))

# ---------- the piece ----------
record = next((f for f in (piece / workspace.name("piece.md"), piece.parent.parent / workspace.name("piece.md")) if f.is_file()), None)
label = workspace.field("Brands") if hasattr(workspace, "field") else "Brands"
line = re.search(rf"^- {re.escape(label)}:(.*)$", record.read_text(encoding="utf-8") if record else "", re.M)
about = {b.strip().casefold() for b in line[1].split(",")} if line else set()
expected = [b["name"] for key, b in others.items() if key in about]
others = [b for key, b in others.items() if key not in about]

project = piece / workspace.name("edit") / workspace.name("project")
project = project if project.is_dir() else piece
pages = [p for p in project.rglob("*") if p.suffix in (".html", ".css", ".js", ".json") and "node_modules" not in p.parts
         and p.stat().st_size < 3e6]
used, colors, outlines = set(), {}, {}
for page in pages:
    text = html.unescape(page.read_text(encoding="utf-8", errors="replace"))
    for name in re.findall(r"""["'(]([^"'()<>\n]+\.(?:wav|mp3|m4a|ogg|flac|png|jpe?g|webp|svg))(?:[?#][^"')]*)?["')]""", text, re.I):
        used.update(f.resolve() for f in (page.parent / name, project / name) if f.is_file())
    if page.suffix in (".html", ".css"):
        outlines[page] = paths_of(text)
        for value in re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", text):
            if rgb(value):
                colors.setdefault(rgb(value), (value, page))
for given in map(Path, args.files):
    if not given.exists():
        stop(f"not found: {given}")
    used.update(f.resolve() for f in ([given] if given.is_file() else given.rglob("*")) if f.suffix.lower() in AUDIO + IMAGE)


def read(files, reader):
    out = {}
    for f in files:
        out[f] = reader(f)
        if out[f] is None and reader is sound:
            unread.append(f"{f}: no sound could be read")
    return {f: v for f, v in out.items() if v is not None}


show = lambda f: os.path.relpath(f, root)
heard, seen = read((f for f in used if f.suffix.lower() in AUDIO), sound), read((f for f in used if f.suffix.lower() in IMAGE), drawing)
own_colors = mine["colors"] + [c for c in map(rgb, map(str, (getattr(workspace, "CONFIG", {}).get("colors") or {}).values())) if c]
for other in others:
    for theirs, data in read(other["sounds"], sound).items():
        for f, now in heard.items():
            if why := sounds_alike(now, data):
                problems.append(f"{show(f)} sounds like {other['name']} ({theirs.name}): {why}")
    for theirs, data in read(other["logos"], drawing).items():
        problems += [f"{show(f)} is the logo of {other['name']} ({theirs.name})" for f, now in seen.items() if draws_alike(now, data)]
        problems += [f"{show(page)} draws the logo of {other['name']} ({theirs.name})" for page, now in outlines.items()
                     if isinstance(data, set) and now & data]
    for color, (value, page) in colors.items():
        if np.hypot(*lab(color)[1:]) > GRAY and any(near(color, c) for c in other["colors"]) and not any(near(color, c) for c in own_colors):
            problems.append(f"{value} in {show(page)} is a color of {other['name']}")

for text in dict.fromkeys(problems):
    print(f"FAIL {text}")
for text in dict.fromkeys(unread):
    print(f"UNREAD {text}")
if problems:
    print(f'replace them with the ones of {mine["name"]}; if the piece is about that brand, name it in piece.md ("- {label}: …")')
elif not unread:
    print(f"ok   {len(heard)} sounds, {len(seen)} images and {len(colors)} colors, none of another brand "
          f"({', '.join(b['name'] for b in others) or 'none to compare with'}" + (f"; the piece is about {', '.join(expected)}" if expected else "") + ")")
sys.exit(1 if problems else 2 if unread else 0)
