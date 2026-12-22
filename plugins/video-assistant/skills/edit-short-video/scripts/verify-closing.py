#!/usr/bin/env python3
"""Checks the brand's closing in a render: its mark in its box and its sound in the mix.

Usage: uv run -q --python 3.11 --with numpy python verify-closing.py <render.mp4> [--speed S] [--at SECONDS] [--measure]

Reads `closing` in the workspace's video-assistant.json: `box` ([x, y, width, height] on the 1080x1920 canvas) and `sound`.
- Box: on the last frame (or on --at), everything that stands out from the background within 90 px around the box is
  measured: it has to fill the box, 12 px of tolerance per side. A bigger mark is cut or misplaced; a smaller one, incomplete.
- Sound: the file is searched in the last seconds of the audio, at --speed (the one final-encode.sh applied, 1 by default).
With --measure it only prints the box of what stands out in the frame of an approved render, to write it in `closing.box`.
Exit code 0 passes or nothing is configured, 1 a check fails, 2 the render could not be read.
"""
import argparse
import subprocess
import sys

import numpy as np

from edit_workspace import workspace

TOLERANCE, AROUND, CONTRAST, RATE = 12, 90, 40, 8000
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("render")
ap.add_argument("--speed", type=float, default=1)
ap.add_argument("--at", type=float)
ap.add_argument("--measure", action="store_true")
args = ap.parse_args()
closing = getattr(workspace, "CONFIG", {}).get("closing") or {}
box = [0, 0, 1080, 1920] if args.measure else closing.get("box")
if box is not None and (len(box) != 4 or box[2] <= 0 or box[3] <= 0):
    sys.exit("verify-closing: the box is [x, y, width, height] on the 1080x1920 canvas")


def run(*cmd):
    done = subprocess.run(cmd, capture_output=True)
    if done.returncode or not done.stdout:
        print(f"verify-closing: {done.stderr.decode(errors='replace').strip()[-300:] or 'nothing could be read'}", file=sys.stderr)
        sys.exit(2)
    return done.stdout


def audio(path, *options):
    raw = run("ffmpeg", "-nostdin", "-v", "error", *options, "-i", path, "-vn", "-af", f"atempo={args.speed if path != args.render else 1}",
              "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-")
    return np.frombuffer(raw, np.float32).astype(np.float64)


failed = False
if box is None and not closing.get("sound"):
    print("No closing.box or closing.sound in video-assistant.json: nothing to check")
if box is not None:
    seek = ["-ss", str(args.at)] if args.at is not None else ["-sseof", "-1"]
    raw = run("ffmpeg", "-nostdin", "-v", "error", *seek, "-i", args.render, "-an", "-vf", "scale=1080:1920,format=rgb24", "-f", "rawvideo", "-")
    size = 1080 * 1920 * 3
    shots = np.frombuffer(raw[:len(raw) // size * size], np.uint8).reshape(-1, 1920, 1080, 3)
    frame = shots[0 if args.at is not None else -1].astype(np.int16)
    x, y, w, h = (round(n) for n in box)
    x0, y0, x1, y1 = max(0, x - AROUND), max(0, y - AROUND), min(1080, x + w + AROUND), min(1920, y + h + AROUND)
    area = frame[y0:y1, x0:x1]
    ring = np.concatenate([area[:8].reshape(-1, 3), area[-8:].reshape(-1, 3), area[:, :8].reshape(-1, 3), area[:, -8:].reshape(-1, 3)])
    mark = np.abs(area - np.median(ring, axis=0)).max(axis=2) > CONTRAST
    rows, cols = np.where(mark.sum(axis=1) > 2)[0], np.where(mark.sum(axis=0) > 2)[0]
    if not len(rows) or not len(cols):
        print(f"FAIL the closing's mark is not in the frame: nothing stands out around x {x}, y {y}")
        failed = True
    else:
        found = [int(x0 + cols[0]), int(y0 + rows[0]), int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1)]
        off = [found[0] - x, found[1] - y, found[0] + found[2] - x - w, found[1] + found[3] - y - h]
        if args.measure:
            print(f'"box": {found}')
            sys.exit(0)
        ok = max(map(abs, off)) <= TOLERANCE
        failed |= not ok
        print(f"{'ok  ' if ok else 'FAIL'} mark at {found}, box {[x, y, w, h]}" +
              ("" if ok else f": off by {off} px (left, top, right, bottom)"))
if closing.get("sound"):
    sound = audio(str(workspace.ROOT / closing["sound"]))
    tail = audio(args.render, "-sseof", f"-{len(sound) / RATE + 10:.2f}")
    n = len(sound) + len(tail)
    corr = np.fft.irfft(np.fft.rfft(tail, n) * np.conj(np.fft.rfft(sound, n)), n)[:max(1, len(tail) - len(sound) // 2)]
    energy = np.concatenate([[0], np.cumsum(tail ** 2)])
    ends = np.minimum(np.arange(len(corr)) + len(sound), len(tail))
    peak = np.abs(corr) / (np.sqrt((energy[ends] - energy[:len(corr)]) * (sound ** 2).sum()) + 1e-9)
    ok = peak.max() >= 0.3
    failed |= not ok
    print(f"{'ok  ' if ok else 'FAIL'} closing sound " + (f"in the mix (match {peak.max():.2f})" if ok else
          f"not found at the end of the render (best match {peak.max():.2f}): it is missing, covered or at another --speed"))
sys.exit(1 if failed else 0)
