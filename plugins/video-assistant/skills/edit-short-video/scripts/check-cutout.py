#!/usr/bin/env python3
"""Measures how far the edge of a cutout jumps from one frame to the next: ears, hair and glasses that come and go.

Usage: uv run -q --python 3.11 --with numpy python check-cutout.py <cutout.webm> [--box x,y,w,h] [--max 6]

Each pair of consecutive masks is aligned first, so the movement of the head does not count, and what is left between
the two is the jump: the side, in pixels of the 1080-wide canvas, of the widest square that fits in it. By default it
measures the head, from the top of the person down a quarter of the frame; --box, in pixels of the cutout and at least
16 each side, measures another area (hands move too much for this check). It prints the frames that fail, to be looked at. A fast turn of the
head can fail with a good mask: look at it before cutting again.
Exit code 0 passes, 1 a jump is above --max or a frame has no person, 2 the cutout could not be read.
"""
import argparse
import subprocess
import sys

import numpy as np

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("cutout")
ap.add_argument("--box", help="x,y,w,h")
ap.add_argument("--max", type=float, default=6)
args = ap.parse_args()


def stop(why):
    print(f"check-cutout: {why}", file=sys.stderr)
    sys.exit(2)


def probe():
    done = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,codec_name",
                           "-of", "default=nw=1", args.cutout], capture_output=True, text=True)
    info = dict(line.split("=", 1) for line in done.stdout.split())
    if done.returncode or "width" not in info:
        stop(done.stderr.strip()[-300:] or "no video stream")
    num, den = info["r_frame_rate"].split("/")
    return int(info["width"]), int(info["height"]), float(num) / float(den), info["codec_name"]


def masks(w, h, codec):
    # ffmpeg's own VP8 and VP9 decoders drop the alpha of a WebM
    decoder = {"vp9": ["-c:v", "libvpx-vp9"], "vp8": ["-c:v", "libvpx"]}.get(codec, [])
    run = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", *decoder, "-i", args.cutout, "-vf", "alphaextract,format=gray",
                            "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    while len(raw := run.stdout.read(w * h)) == w * h:
        yield np.frombuffer(raw, np.uint8).reshape(h, w) >= 128
    said = run.stderr.read().decode(errors="replace").strip()
    if run.wait():
        stop(said[-300:] or "the alpha could not be read")


def overlap(a, b, dy, dx):
    """The parts of a and b that share the canvas when b is moved by (dy, dx)."""
    h, w = a.shape
    return (a[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)],
            b[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)])


def difference(a, b):
    """What changes between two masks once the movement of the person is taken out."""
    dy = dx = 0
    for step, reach in ((8, 6), (4, 2), (2, 2), (1, 2)):
        small_a, small_b = a[::step, ::step], b[::step, ::step]
        y0, x0 = round(dy / step), round(dx / step)
        around = [(y, x) for y in range(y0 - reach, y0 + reach + 1) for x in range(x0 - reach, x0 + reach + 1)
                  if abs(y) < small_a.shape[0] // 2 and abs(x) < small_a.shape[1] // 2]
        y, x = min(around, key=lambda at: (np.logical_xor(*overlap(small_a, small_b, *at)).mean(), abs(at[0]) + abs(at[1])))
        dy, dx = y * step, x * step
    return np.logical_xor(*overlap(a, b, dy, dx))


def widest(area):
    """Side of the widest square that fits whole in the area."""
    total = np.pad(area.astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    low, high = 0, min(area.shape)
    while low < high:
        n = (low + high + 1) // 2
        inside = total[n:, n:] - total[:-n, n:] - total[n:, :-n] + total[:-n, :-n]
        low, high = (n, high) if (inside == n * n).any() else (low, n - 1)
    return low


w, h, fps, codec = probe()
try:
    box = [int(n) for n in args.box.split(",")] if args.box else None
except ValueError:
    box = []
if box is not None and (len(box) != 4 or min(box) < 0 or min(box[2:]) < 16 or box[0] + box[2] > w or box[1] + box[3] > h):
    stop(f"--box is x,y,w,h inside the {w}x{h} cutout, 16 px or more each side")
count, before, jumps, empty = 0, None, [], []
for mask in masks(w, h, codec):
    zone = mask[box[1]:box[1] + box[3], box[0]:box[0] + box[2]] if box else mask
    rows = np.flatnonzero(zone.any(axis=1))
    if not len(rows):
        empty.append(count)
    elif before is not None:
        a, b = before[0], zone
        if not box:
            y = max(0, min(before[1], rows[0]) - 40)
            a, b = a[y:y + h // 4 + 40], b[y:y + h // 4 + 40]
        jumps.append((widest(difference(a, b)) * 1080 / w, count))
    before = (zone, rows[0]) if len(rows) else None
    count += 1
if not count:
    stop("no frames could be decoded")
bad = [(px, n) for px, n in jumps if px > args.max]
for n in empty[:20]:
    print(f"FAIL frame {n} ({n / fps:.2f} s): nobody in the cutout")
for px, n in bad[:20]:
    print(f"FAIL frame {n} ({n / fps:.2f} s): the edge jumps {px:.0f} px")
if len(bad) + len(empty) > 20:
    print(f"... {len(bad) + len(empty)} frames fail in all")
print(f"{count} frames, widest jump {max((px for px, _ in jumps), default=0):.0f} px, limit {args.max:g}")
sys.exit(1 if bad or empty else 0)
