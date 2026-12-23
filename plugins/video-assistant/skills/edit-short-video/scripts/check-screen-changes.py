#!/usr/bin/env python3
"""Looks at every change of screen of a finished video and fails when two screens are seen at once (a double image).

Usage: uv run -q --python 3.11 --with numpy python check-screen-changes.py <video.mp4> [--overlaps <overlaps.json>]
         [--speed S] [--sheet <out.png>]

A change of screen is a clean cut or a camera move. A fade between two screens, or a screen that leaves while it turns
transparent, shows both for a few frames, and it reads as a mistake. Every frame of a change is compared with the frames
just before and just after it: when the drawing of one of them is there, only fainter, while other drawing is on screen
too, both screens are being seen. Two frames in a row make a failure; one alone is the blur of a fast move. On a screen
that is mostly empty, what counts is the letters and pictures of the screen that leaves.

A double image the piece asks for (a dissolve the user approved, an intro whose object fades over the shot) is declared
in edit/overlaps.json, in seconds of the composition, with the reason; the default of a template is not a reason:
[{"start": 6.6, "end": 7.0, "reason": "the series intro: the wheel dissolves over the shot"}]
--speed S when final-encode.sh sped the video up by S, so a time t of the composition is read at t / S.
--sheet writes the frames of every double image found, one row each, to look at them.

It does not see an element that fades over another while the rest of the screen stays, nor two screens without drawing
(plain colors): the changes are still looked at frame by frame in the review.
Exit code 0 no double image, or only declared ones; 1 there is one nobody declared; 2 something could not be read.
"""
import argparse
import json
import subprocess
import sys

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

FPS, W, H = 30, 108, 192                     # 1/10 of the canvas: letters are still drawing, noise and grain are not
TILE, STEP = 12, 6                           # a zone is 120 px of the canvas, and one starts every 60
SHIFT = 4                                    # 40 px: how far a screen moves between the two frames compared
NEAR = (1, 2, 4, 7)                          # frames before and after in which the other screen is looked for whole
CHANGE, SPAN = 0.3, 6                        # share of the frame that differs 6 frames before and after: a change of screen
SPARSE, MOST = 0.05, 0.6                     # on a screen that is mostly empty, less of the frame but most of its drawing
SEEN = 0.4                                   # share of the other screen's drawing that shows: a fade gives 0.5 or more,
OTHER, SOME = 0.1, 0.03                      # a cut or a fast move under 0.35; and share of the drawing that is not its:
                                             # in one frame of the run, and in all of them
RUN = 2                                      # frames in a row

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("video")
ap.add_argument("--overlaps")
ap.add_argument("--speed", type=float, default=1)
ap.add_argument("--sheet")
args = ap.parse_args()


def stop(message):
    print(f"check-screen-changes: {message}", file=sys.stderr)
    sys.exit(2)


if args.speed <= 0:
    stop("--speed is a number above 0")
declared = []
if args.overlaps:
    try:
        declared = json.load(open(args.overlaps, encoding="utf-8"))
        for d in declared:
            if not (float(d["start"]) < float(d["end"]) and isinstance(d["reason"], str) and d["reason"].strip()):
                raise ValueError("each one needs start, a later end and its reason")
    except (OSError, ValueError, KeyError, TypeError) as e:
        stop(f"{args.overlaps}: {e!r}")

read = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", args.video, "-an", "-vf",
                       f"fps={FPS},scale={W}:{H}:flags=area,format=rgb24", "-f", "rawvideo", "-"], capture_output=True)
if read.returncode or len(read.stdout) < W * H * 3:
    stop(f"cannot read {args.video}: {read.stderr.decode(errors='replace').strip()[-300:]}")
color = np.frombuffer(read.stdout, np.uint8).reshape(-1, H, W, 3)
gray = color.astype(np.float32).mean(3)
total = len(color)
blocks = color.reshape(total, H // STEP, STEP, W // STEP, STEP, 3).mean((2, 4)).reshape(total, -1, 3)
drawn = gray.reshape(total, H // STEP, STEP, W // STEP, STEP).std((2, 4)).reshape(total, -1) > 4
ROWS, COLS = (H - TILE) // STEP + 1, (W - TILE) // STEP + 1


def zones(image, dy=0, dx=0):
    """Every zone of a frame as a row, without its mean: what is left is its drawing."""
    z = sliding_window_view(image, (TILE, TILE))[dy:dy + H - TILE + 1:STEP, dx:dx + W - TILE + 1:STEP]
    z = z.reshape(ROWS * COLS, TILE * TILE)
    return z - z.mean(1, keepdims=True)


def energy(a, b):
    return np.einsum("ij,ij->i", a, b)


def lettering(image):
    """The zones with drawing in both directions, as letters and photos have; the straight side of a box has it in one."""
    gy, gx = np.gradient(image)
    xx, yy, xy = (sliding_window_view(v, (TILE, TILE))[::STEP, ::STEP].sum((2, 3)).ravel() for v in (gx * gx, gy * gy, gx * gy))
    return xx + yy - np.sqrt((xx - yy) ** 2 + 4 * xy ** 2) > .2 * (xx + yy + 1e-3)


def other_screen(now, power, frame, sparse):
    """Share of a frame's drawing seen fainter in this one, and share of this one's drawing that is not that frame's."""
    padded = np.pad(frame, SHIFT, mode="edge")
    like, amount, drawing = (np.zeros(len(now)) for _ in range(3))
    for dy in range(2 * SHIFT + 1):
        for dx in range(2 * SHIFT + 1):
            z = zones(padded, dy, dx)
            e, both = energy(z, z), energy(z, now)
            r = both / np.sqrt(e * power + 1e-3)
            better = r > like
            like[better], amount[better], drawing[better] = r[better], (both / (e + 1e-3))[better], e[better]
    own, counts = zones(frame), lettering(frame) if sparse else True
    faint = ((drawing > TILE ** 2 * 6 ** 2) & (power > TILE ** 2 * 1.5 ** 2) & (like > .8)
             & (amount > .12) & (amount < .8 * like) & counts)
    whole = ((energy(own, own) > TILE ** 2 * 6 ** 2) & counts).mean()
    here = power > TILE ** 2 * 4 ** 2
    return faint.mean() / max(whole, .05 if sparse else .1), (here & (like < .8)).sum() / max(here.sum(), 1)


def seen_at(t):
    """How much of another screen shows in this frame, and how much of the frame is not that screen."""
    before, after = max(0, t - SPAN), min(total - 1, t + SPAN)
    moved, either = np.abs(blocks[before] - blocks[after]).max(1) > 10, drawn[before] | drawn[after]
    sparse = moved.mean() < CHANGE
    if sparse and (moved.mean() < SPARSE or (moved & either).sum() < MOST * either.sum()):
        return 0, 0
    now = zones(gray[t])
    power, best = energy(now, now), (0, 0)
    for side in (-1,) if sparse else (-1, 1):    # on an empty screen something always comes in: what counts is what stays
        for k in NEAR:
            if not 0 <= t + side * k < total:
                break
            share, rest = other_screen(now, power, gray[t + side * k], sparse)
            if rest >= (SOME if sparse else OTHER):
                best = max(best, (share, rest))
    return best


found, run = [], []
for t in range(1, total):
    share, rest = seen_at(t) if t < total - 1 else (0, 0)
    if share >= SEEN:
        run.append((t, share, rest))
        continue
    if len(run) >= RUN and max(r for _, _, r in run) >= OTHER:
        found.append((run[0][0], run[-1][0], max(s for _, s, _ in run)))
    run = []

failed = 0
for first, last, share in found:
    start, end = first / FPS, (last + 1) / FPS
    reason = next((d["reason"] for d in declared if float(d["start"]) / args.speed - .05 <= start
                   and end <= float(d["end"]) / args.speed + .05), None)
    failed += reason is None
    print(f"{'ok  ' if reason else 'FAIL'} {start:.2f}-{end:.2f} s: two screens at once ({last - first + 1} frames, "
          f"up to {min(share, 1):.0%} of the other one)" + (f"; declared: {reason}" if reason else ""))
if args.sheet and found:
    rows = [np.concatenate([color[min(max(t, 0), total - 1)] for t in np.linspace(a - 3, b + 3, 8).round().astype(int)], 1)
            for a, b, _ in found]
    sheet = np.concatenate(rows).repeat(2, 0).repeat(2, 1)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                    f"{sheet.shape[1]}x{sheet.shape[0]}", "-i", "-", "-frames:v", "1", args.sheet], input=sheet.tobytes(), check=True)
if failed:
    print(f"{failed} double image{'s' * (failed > 1)}: make the change a clean cut or a camera move, or declare in overlaps.json why the piece asks for it")
elif not found:
    print("ok   no double image in any change of screen")
sys.exit(1 if failed else 0)
