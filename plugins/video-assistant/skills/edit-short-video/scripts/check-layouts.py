#!/usr/bin/env python3
"""Layout gate: a frame of every section of a render or preview, checked against its layout and laid next to the approved
reference of that layout, before anything is shown to the user.

Usage: uv run -q --python 3.11 --with numpy --with pillow --with "rembg[cpu]" --with "mediapipe<0.10.22" python check-layouts.py <layouts.json> <out_dir>
         [--video <render.mp4>] [--speed S] [--cut <cut.json>|none] [--bg "#081833"] [--references <dir>]...

layouts.json, with times in seconds of the composition (the master's time); --speed S when final-encode.sh sped the video
up by S, so a time t is read at t / S:
{"edge": 1115,                                   # y of the camera card edge; required when a section is "split"
 "sections": [
   {"layout": "split", "start": 0.0, "end": 3.4, "subtitle": false},     # false: the subtitle goes below the face
   {"layout": "scene", "start": 3.4, "end": 8.8},
   {"layout": "full-camera", "start": 17.9, "end": 19.0},
   {"layout": "split", "start": 19.0, "end": 21.5, "subtitle": [270, 758, 540, 96]},   # the subtitle box at the seam
   {"layout": "graphic-only", "start": 48.4, "end": 58.4}]}
Layouts: "split" (graphic on top, the camera card below with the cut-out head over its edge), "full-camera", "graphic-only"
(the creator off screen), "around" (the creator on camera with the visuals around them), "cutout" (the creator cut out over
the brand background or a b-roll) and "scene" (a full-frame scene without the creator: a visual video, an intro, a b-roll
at full screen). A split section declares "subtitle": the box [x, y, w, h] of the subtitle at the seam, or false when the subtitle goes
below the face. A section may give "edge" (its own card edge) and, without --video, "image": a 1080x1920 frame of it
taken with `snapshot` (the visual test), which is checked instead of the video.

With --video the sections must cover the video from 0 to its end with no gap or overlap (a frame of tolerance): a stretch
without a section is a stretch nobody checked. With --cut (the master's cut.json) every section with the creator is split
at each cut of the master, so every take, which has its own cutout, gets its frame; a video with the creator on screen
needs it, or --cut none when it has no cut (the stand-in of visuals built before the recording). A cut closer than 0.4 s
to a section's ends falls inside its change of mode and gets no frame of its own. Each part is checked at its middle.

Automatic checks, on the creator's real silhouette (portrait_masks.py: the workspace's matte command, or the portrait
model on this computer), kept only where a person is (MediaPipe's selfie segmentation), since the portrait model also
marks text, windows and textures of the graphics. The creator's body is that silhouette rising solid from the bottom
edge of the frame, at least 350 px wide. A frame fails if:
- split, full-camera, around and cutout: there is no body (the creator is missing, or sits in a box that does not reach
  the bottom of the frame), or the body starts with a straight cut below the top of the frame (a box or a card edge
  cuts the head);
- split, also: the head does not stick out at least 100 px above the card edge (the cut-out head is missing, misaligned
  or failed, or the edge is not at eyebrow height); a side strip below the edge looks like the strip above it or like
  the --bg color, instead of the take's room (a box narrower than the frame instead of the full-width card); or the
  hair comes closer than 40 px to the declared subtitle box;
- graphic-only: the body is still on screen (the card or the take did not leave), or a head cut flat at the card edge
  floats over the graphic (the cut-out head did not leave with the card).
"scene" gets no automatic check. These checks catch the usual failures, not every one: the frames are still compared by
eye with their references. If the silhouettes cannot be measured, nothing passes.

References: images whose name starts with the layout (split-view.jpg for "split"), from every --references folder (the
piece's approved frames, edit/tests/layouts/approved/) and then from the plugin's assets/layout-references/. With
--references, a missing folder or a layout without its approved frame there is not a pass (exit code 2).
Writes in out_dir: f_<t>.png (every frame at full size), layouts.png (one row per layout, wrapped every six frames: its references, then its frames
with the safe zone in gray, the button column, the y 1400 subtitle floor in yellow, the card edge in orange and the top of
the silhouette in cyan) and layouts.md (every frame with its measurements and result, and the checklist of the review).
Exit code 0 if every frame passes, 1 if one fails, 2 if something could not be read or measured.
"""
import argparse, json, os, subprocess, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import portrait_masks
from edit_workspace import workspace

W, H = 1080, 1920
LAYOUTS = {"split", "full-camera", "graphic-only", "around", "cutout", "scene"}
WITH_CREATOR = {"split", "full-camera", "around", "cutout"}
MIN_HEAD = 100            # px the head sticks out above the card edge, at least
SUBTITLE_AIR = 40         # px between the hair and the subtitle box at the seam
PRESENT = 0.03            # share of the frame the creator covers when on screen
BODY_WIDTH = 350          # px of the creator's body at the bottom edge of the frame, at least
SIDE = 16                # px of the side strips that must show the take below the card edge
SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("layouts")
ap.add_argument("out")
ap.add_argument("--video")
ap.add_argument("--speed", type=float, default=1.0)
ap.add_argument("--cut", help="the master's cut.json, or none for a video without a cut")
ap.add_argument("--bg", help="the brand's dark background color, #RRGGBB")
ap.add_argument("--references", action="append", default=[], help="folder of the piece's approved frames (repeatable)")
a = ap.parse_args()


def stop(msg):
    print(f"check-layouts: {msg}", file=sys.stderr)
    sys.exit(2)


try:
    spec = json.load(open(a.layouts))
    sections = spec["sections"]
except (OSError, ValueError, KeyError) as e:
    stop(f"cannot read the sections of {a.layouts}: {e}")
base = os.path.dirname(os.path.abspath(a.layouts))
os.makedirs(a.out, exist_ok=True)
for s in sections:
    if s.get("layout") not in LAYOUTS:
        stop(f"unknown layout {s.get('layout')!r} (one of {', '.join(sorted(LAYOUTS))})")
    if s["layout"] == "split" and not (s.get("edge") or spec.get("edge")):
        stop("a split section needs the card edge (\"edge\")")
    if s["layout"] == "split" and not (s.get("subtitle") is False or (isinstance(s.get("subtitle"), list) and len(s["subtitle"]) == 4)):
        stop(f"a split section declares \"subtitle\": its box [x, y, w, h] at the seam, or false when it goes below the face: {s}")
    if not a.video and not s.get("image"):
        stop("without --video every section needs its \"image\"")
    if a.video and not (isinstance(s.get("start"), (int, float)) and isinstance(s.get("end"), (int, float)) and s["end"] > s["start"]):
        stop(f"a section needs \"start\" and \"end\" in seconds, with end after start: {s}")
for folder in a.references:
    if not os.path.isdir(folder):
        stop(f"--references {folder} is not a folder: the piece's approved frames are missing")
bg = None
if a.bg:
    h = a.bg.lstrip("#")
    if len(h) != 6:
        stop("--bg is a color as #RRGGBB")
    bg = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)

# ---------- the frames to check ----------

samples = []        # (section, time in the composition or None, image path or None)
if a.video:
    if not os.path.exists(a.video):
        stop(f"file not found: {a.video}")
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.video],
                       capture_output=True, text=True)
    try:
        duration = float(r.stdout.strip()) * a.speed            # in composition time
    except ValueError:
        stop(f"cannot read the duration of {a.video}")
    order = sorted(sections, key=lambda s: s["start"])
    tol = 1.5 / 30 * a.speed
    edges = [0.0] + [x for s in order for x in (s["start"], s["end"])] + [duration]
    for i in range(0, len(edges), 2):
        if abs(edges[i + 1] - edges[i]) > tol:
            stop(f"the sections leave {edges[i]:.2f} to {edges[i + 1]:.2f} s uncovered or overlap there: every stretch needs its section")
    cuts = []
    if not a.cut and any(s["layout"] in WITH_CREATOR for s in sections):
        stop("a video with the creator needs --cut <cut.json>, so every take gets its frame (--cut none when it has no cut)")
    if a.cut and a.cut != "none":
        try:
            cuts = sorted(float(seg["cut"]) for seg in json.load(open(a.cut))["segments"])
        except (OSError, ValueError, KeyError) as e:
            stop(f"cannot read the cuts of {a.cut}: {e}")
    for s in order:
        # a cut closer than 0.4 s to the section's ends falls inside its mode change, which no frame should judge
        marks = [s["start"]] + [c for c in cuts if s["start"] + 0.4 < c < s["end"] - 0.4 and s["layout"] in WITH_CREATOR] + [s["end"]]
        for x0, x1 in zip(marks, marks[1:]):
            n = int(np.ceil((x1 - x0) / 4))          # a frame at least every 4 s
            for k in range(n):
                samples.append((s, round(x0 + (x1 - x0) * (k + 0.5) / n, 3), None))
else:
    for s in sections:
        samples.append((s, s.get("start"), os.path.join(base, s["image"])))

frames = []
for s, t, image in samples:
    if image:
        path = image
    else:
        path = os.path.join(a.out, f"f_{t:07.3f}.png")
        if os.path.exists(path):
            os.remove(path)          # never judge a frame left by an earlier run
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t / a.speed:.3f}", "-i", a.video, "-frames:v", "1", path],
                           capture_output=True, text=True)
        if r.returncode or not os.path.exists(path):
            stop(f"cannot extract the frame at {t} s: {r.stderr.strip()[-300:]}")
    try:
        img = np.asarray(Image.open(path).convert("RGB"))
    except OSError:
        stop(f"cannot read the frame at {t} s ({path})")
    if img.shape[:2] != (H, W):
        stop(f"the frame at {t} s is {img.shape[1]}x{img.shape[0]}, not {W}x{H}")
    frames.append(img)

need = [i for i, (s, _, _) in enumerate(samples) if s["layout"] != "scene"]
try:
    alphas, engine = portrait_masks.silhouettes([frames[i] for i in need], a.out)
except Exception as e:  # a frame that cannot be measured is not a pass
    stop(f"cannot measure the creator's silhouette: {e}")
# the portrait matte also marks text, windows and textures of the graphics as salient: keep only what lies within
# about 24 px of a person
person = [np.asarray(Image.fromarray(((p > 0.5) * 255).astype(np.uint8)).resize((W // 8, H // 8), Image.BILINEAR)
                     .filter(ImageFilter.MaxFilter(7)).resize((W, H), Image.NEAREST)) > 127
          for p in portrait_masks.people([frames[i] for i in need])]
mask = {i: (alphas[k] > 127) & person[k] for k, i in enumerate(need)}

# ---------- measurements ----------


def body(m):
    """The creator's body: the widest group of columns where the silhouette rises solid from the bottom edge of the frame
    (gaps of up to 6 px closed) at least 120 px, if it is at least BODY_WIDTH px wide; None otherwise."""
    c = np.vstack([np.zeros((1, W), int), np.cumsum(m, axis=0)])
    y = np.arange(H)
    up = c[y + 1] - c[np.clip(y - 6, 0, None)]
    down = c[np.clip(y + 7, None, H)] - c[y]
    closed = m | ((up > 0) & (down > 0))
    rev = ~closed[::-1]
    run = np.where(rev.any(axis=0), np.argmax(rev, axis=0), H)
    cols = run >= 120
    best, x = (0, 0, 0), 0
    while x < W:
        if not cols[x]:
            x += 1
            continue
        x0 = last = x
        while x < W and (cols[x] or x - last <= 8):
            last = x if cols[x] else last
            x += 1
        best = max(best, (last - x0 + 1, x0, last + 1))
    if best[0] < BODY_WIDTH:
        return None
    b = np.zeros_like(m)
    for x in range(best[1], best[2]):
        if run[x]:
            b[H - run[x]:, x] = m[H - run[x]:, x]
    return b


def body_top(b):
    """First row with at least 6 px of body, and whether the body starts there with a straight cut."""
    top = int(np.where(b.sum(axis=1) >= 6)[0][0])
    width = lambda y: int(b[min(y, H - 1)].sum())
    near, below = width(top + 2), width(top + 40)
    return top, top > 4 and near >= 150 and near >= 0.8 * below


def floating_head(m, edge):
    """Whether a head cut flat at the card edge floats over the graphic with nothing below it: the cut-out head layer
    that stayed on screen after the card left."""
    best = end = run = 0
    for x in range(W):
        run = run + 1 if m[edge - 4, x] else 0
        if run > best:
            best, end = run, x
    if best < 150:
        return False
    x0, x1 = end - best + 1, end + 1
    return m[edge - 100:edge, x0:x1].mean() >= 0.85 and m[edge + 8:edge + 40, x0:x1].mean() < 0.2


def side_shows_take(img, edge):
    """Whether both side strips below the edge show the take: they must differ from the same strips above the edge and,
    with --bg, from the background color."""
    y0, y1 = min(edge + 150, H - 40), min(edge + 450, H)
    u0, u1 = max(edge - 450, 0), max(edge - 150, 20)
    out = []
    for x0, x1 in ((0, SIDE), (W - SIDE, W)):
        below = img[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
        above = img[u0:u1, x0:x1].reshape(-1, 3).astype(np.float32)
        d_above = float(np.linalg.norm(below.mean(0) - above.mean(0)) + abs(below.std() - above.std()))
        d_bg = float(np.linalg.norm(below.mean(0) - bg)) if bg is not None else None
        ok = d_above >= 18 and (d_bg is None or d_bg >= 20)
        out.append((ok, d_above, d_bg))
    return out


results = []
for i, (s, t, image) in enumerate(samples):
    layout, fails, notes = s["layout"], [], []
    m = mask.get(i)
    b = body(m) if m is not None else None
    area = float(b.mean()) if b is not None else 0.0
    top, flat = body_top(b) if b is not None else (None, False)
    edge = s.get("edge") or spec.get("edge")
    if layout in WITH_CREATOR:
        if b is None and m.mean() >= PRESENT:
            fails.append("the creator's silhouette does not rise from the bottom edge of the frame: a box or a card that "
                         "does not reach the bottom, or the creator is missing")
        elif area < PRESENT:
            fails.append(f"the creator is not on screen ({area:.1%} of the frame): the take or the cutout is missing")
        elif flat:
            fails.append(f"the silhouette starts with a straight cut at y {top}: a box or a card edge cuts the head")
    if layout == "split" and area >= PRESENT:
        head = edge - top
        notes.append(f"head {head} px above the edge")
        if head < MIN_HEAD:
            fails.append(f"the head sticks out {head} px above the edge at y {edge} (at least {MIN_HEAD}): the cut-out head "
                         "is missing, misaligned or failed, or the edge is not at eyebrow height")
        for side, (ok, d_above, d_bg) in zip(("left", "right"), side_shows_take(frames[i], edge)):
            notes.append(f"{side} side {d_above:.0f}" + (f"/{d_bg:.0f}" if d_bg is not None else ""))
            if not ok:
                fails.append(f"below the edge the {side} side shows the background, not the take: the card does not reach "
                             "the side (a box instead of the full-width card)")
        sub = s.get("subtitle")
        if sub and top - (sub[1] + sub[3]) < SUBTITLE_AIR:
            fails.append(f"the hair is {top - (sub[1] + sub[3])} px from the subtitle box (at least {SUBTITLE_AIR})")
    if layout == "graphic-only":
        if b is not None:
            fails.append(f"the creator is still on screen ({area:.1%} of the frame): the card or the take did not leave")
        elif edge and floating_head(m, edge):
            fails.append(f"a head cut flat at y {edge} floats over the graphic: the cut-out head did not leave with the card")
    if m is not None:
        notes.insert(0, f"creator {area:.1%}")
    results.append({"t": t, "layout": layout, "top": top, "edge": edge if layout == "split" else None,
                    "fails": fails, "notes": notes, "path": image or os.path.join(a.out, f"f_{t:07.3f}.png")})

# ---------- sheet and report ----------

CELL_W, CELL_H, PER_ROW = 270, 480, 6


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def cell(img, r=None, title=None):
    im = Image.fromarray(img).copy()
    d = ImageDraw.Draw(im)
    if r is not None:
        d.rectangle([60, 210, 1020, 1680], outline=(170, 170, 170), width=4)
        d.rectangle([945, 1095, 1079, 1850], outline=(120, 120, 120), width=3)
        d.line([0, 1400, W, 1400], fill=(240, 200, 40), width=4)
        if r["edge"]:
            d.line([0, r["edge"], W, r["edge"]], fill=(255, 140, 0), width=5)
        if r["top"] is not None:
            d.line([380, r["top"], 700, r["top"]], fill=(0, 230, 255), width=6)
    im = im.resize((CELL_W, CELL_H))
    d = ImageDraw.Draw(im)
    label = title or f"{r['t']} s  {'FAIL' if r['fails'] else 'pass'}"
    color = (255, 255, 255) if title or not (r and r["fails"]) else (255, 90, 90)
    d.rectangle([0, 0, CELL_W, 28], fill=(0, 0, 0))
    d.text((6, 4), label, fill=color, font=font(18))
    return im


PLUGIN_REFERENCES = os.path.join(SKILL, "assets", "layout-references")


def references(layout):
    """(source, path) of every reference of the layout: the piece's approved frames first, then the plugin's."""
    found = []
    for folder in a.references + [PLUGIN_REFERENCES]:
        if os.path.isdir(folder):
            found += [("plugin" if folder == PLUGIN_REFERENCES else "piece", os.path.join(folder, f))
                      for f in sorted(os.listdir(folder), key=lambda f: (len(f), f))
                      if f.startswith(layout) and f.lower().endswith((".jpg", ".jpeg", ".png"))]
    return found


rows, unreferenced = [], []
for layout in [l for l in ("split", "full-camera", "graphic-only", "around", "cutout", "scene") if any(r["layout"] == l for r in results)]:
    mine = sorted([r for r in results if r["layout"] == layout], key=lambda r: (not r["fails"], r["t"] or 0))
    refs = references(layout)
    cells = [cell(np.asarray(Image.open(p).convert("RGB").resize((W, H))), title=f"{src} reference: {os.path.basename(p)}")
             for src, p in refs]
    if a.references and not any(src == "piece" for src, _ in refs):
        unreferenced.append(layout)
    if not refs:
        blank = np.full((H, W, 3), 40, np.uint8)
        cells.append(cell(blank, title="no approved reference"))
    shots = [cell(frames[results.index(r)], r) for r in mine]
    for k in range(0, len(shots), PER_ROW):          # every frame, its references at the start of every line
        line = cells + shots[k:k + PER_ROW]
        row = Image.new("RGB", (CELL_W * len(line), CELL_H + 34), (20, 20, 20))
        title = f"{layout}: {len(mine)} frames, {sum(1 for r in mine if r['fails'])} failing"
        if len(shots) > PER_ROW:
            title += f" ({k + 1} to {min(k + PER_ROW, len(shots))})"
        ImageDraw.Draw(row).text((6, 6), title, fill=(255, 255, 255), font=font(20))
        for j, c in enumerate(line):
            row.paste(c, (j * CELL_W, 34))
        rows.append(row)
sheet = Image.new("RGB", (max(r.width for r in rows), sum(r.height for r in rows)), (20, 20, 20))
y = 0
for r in rows:
    sheet.paste(r, (0, y))
    y += r.height
sheet.save(os.path.join(a.out, workspace.name("layouts.png")))

failing = [r for r in results if r["fails"]]
with open(os.path.join(a.out, workspace.name("layouts.md")), "w") as f:
    f.write(f"# Layout gate\n\nSource: {a.video or a.layouts} · silhouettes: {engine} · {len(results)} frames, "
            f"{len(failing)} failing\n\n| t (s) | Layout | Result | Measured |\n|---|---|---|---|\n")
    for r in results:
        f.write(f"| {r['t']} | {r['layout']} | {'FAIL: ' + '; '.join(r['fails']) if r['fails'] else 'pass'} | {', '.join(r['notes'])} |\n")
    if unreferenced:
        f.write(f"\nNo approved frame of the piece for: {', '.join(unreferenced)}. The gate does not pass without it.\n")
    f.write("\n## Review, by eye on layouts.png and the full-size frames\n\n")
    for layout in sorted({r["layout"] for r in results}):
        f.write(f"- [ ] {layout}: same structure as its reference (positions, spacing, what sticks out and what is "
                "hidden); the creator whole, not cut by a box; safe zone, button column and subtitle floor clear; "
                "nothing replaced by a substitute\n")

for r in failing:
    print(f"FAIL {r['layout']} at {r['t']} s: " + "; ".join(r["fails"]))
print(f"{len(results)} frames checked ({engine}), {len(failing)} failing; sheet: {os.path.join(a.out, workspace.name('layouts.png'))}")
if failing:
    sys.exit(1)
if unreferenced:
    stop(f"no approved frame of the piece in {', '.join(a.references)} for: {', '.join(unreferenced)}")
sys.exit(0)
