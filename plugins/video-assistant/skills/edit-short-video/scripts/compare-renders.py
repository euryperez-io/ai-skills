#!/usr/bin/env python3
"""Tells whether the final render still is what the user approved in the review render.

Usage: uv run -q --python 3.11 --with numpy python compare-renders.py <review.mp4> <final.mp4> [--threshold 0.75]

Compares the length, the picture (SSIM and mean color of every 40 px tile, in 10 frames per second) and the audio every
half second: its level and whether it is the same sound. A different encode does not count; a text, a graphic or a cut that
moved, another color or another sound does. Prints only "Equal" when they match; otherwise, each stretch that changed with
its times and the area of the 1080x1920 canvas: tell the user only then.
Exit code 0 equal, 1 something changed, 2 a file could not be read.
"""
import argparse
import os
import subprocess
import sys
import tempfile

import numpy as np

W, H, RATE, TILE = 324, 576, 10, 12          # compared at 0.3 of the canvas: a tile is 40 px of it
MIN_TILES = 2                                # changed tiles that make a frame different (one alone is noise)
COLOR = 16                                   # levels of 255 between two colors of a tile: a hard encode stays under 14
HALF, LAG = 4000, 400                        # samples at 8 kHz: half a second, and how far two encodes can be offset
SAME_SOUND = 0.8                             # correlation of a half second: a 64 kbps encode keeps 0.97, another sound under 0.3
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("review")
ap.add_argument("final")
ap.add_argument("--threshold", type=float, default=0.75, help="SSIM below which a tile counts as changed")
args = ap.parse_args()


def run(*cmd):
    done = subprocess.run(cmd, capture_output=True)
    if done.returncode or not done.stdout:
        print(f"compare-renders: cannot read {cmd[cmd.index('-i') + 1]}: {done.stderr.decode(errors='replace').strip()[-300:]}", file=sys.stderr)
        sys.exit(2)
    return done.stdout


def frames(path):
    """The frames in gray, for the shapes, and the mean color of each of their tiles."""
    rows, cols = H // TILE, W // TILE
    with tempfile.TemporaryDirectory() as folder:
        small = os.path.join(folder, "colors")
        gray = run("ffmpeg", "-nostdin", "-v", "error", "-i", path, "-filter_complex",
                   f"[0:v:0]fps={RATE},split[a][b];[a]scale={W}:{H}:flags=area,format=gray[gray];"
                   f"[b]scale={cols}:{rows}:flags=area,format=rgb24[colors]",
                   "-map", "[gray]", "-f", "rawvideo", "-", "-map", "[colors]", "-f", "rawvideo", small)
        colors = np.fromfile(small, np.uint8)
    return np.frombuffer(gray, np.uint8).reshape(-1, H, W), colors.reshape(-1, rows, cols, 3).astype(np.int16)


def sound(path):
    raw = run("ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "-")
    return np.frombuffer(raw, np.float32).astype(np.float64)


def levels(a):
    """RMS level in dB of every half second of the audio."""
    return 20 * np.log10(np.sqrt((a[:len(a) // HALF * HALF].reshape(-1, HALF) ** 2).mean(axis=1)) + 1e-4)


def likeness(a, b, halves):
    """Correlation of every half second of a with b, at the offset where they match best."""
    b = np.pad(b, (LAG, LAG + HALF))
    out = []
    for i in range(halves):
        x, y = a[i * HALF:(i + 1) * HALF], b[i * HALF:(i + 1) * HALF + 2 * LAG]
        power = np.convolve(y * y, np.ones(HALF), "valid")
        out.append((np.correlate(y, x, "valid") / np.sqrt((x @ x) * power + 1e-9)).max())
    return np.array(out)


def outside(a, b):
    """How far each color of a is from the ones b has there in the same frame and its neighbors, in levels."""
    near = np.stack([b[np.clip(np.arange(len(b)) + shift, 0, len(b) - 1)] for shift in (-1, 0, 1)])
    return np.maximum(near.min(axis=0) - a, a - near.max(axis=0)).max(axis=-1)


def tiles(x):
    """Means over the tiles, for a stack of frames."""
    return x.reshape(len(x), H // TILE, TILE, W // TILE, TILE).mean(axis=(2, 4))


def ssim(a, b):
    a, b = a.astype(np.float32), b.astype(np.float32)
    ma, mb = tiles(a), tiles(b)
    va, vb, cov = tiles(a * a) - ma * ma, tiles(b * b) - mb * mb, tiles(a * b) - ma * mb
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return (2 * ma * mb + c1) * (2 * cov + c2) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2))


def stretches(flags, step):
    """[(first, last)] of the runs of True, joining the ones less than half a second apart."""
    out = []
    for i in np.where(flags)[0]:
        if out and (i - out[-1][1]) * step <= 0.5:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


(a, color_a), (b, color_b) = frames(args.review), frames(args.final)
changes = []
if abs(len(a) - len(b)) > 1:
    changes.append(f"length: the review lasts {len(a) / RATE:.1f} s and the final {len(b) / RATE:.1f} s")
n = min(len(a), len(b))
a, b = a[:n], b[:n]
score = np.concatenate([ssim(a[i:i + 100], b[i:i + 100]) for i in range(0, n, 100)])
# A cut can fall one sampled frame apart between two encodes: a tile only counts when no neighbor frame matches it either.
for shift in (-1, 1):
    i = np.clip(np.arange(n) + shift, 0, n - 1)
    score = np.maximum(score, np.concatenate([ssim(a[j:j + 100], b[i[j:j + 100]]) for j in range(0, n, 100)]))
moved = score < args.threshold
color_a, color_b = color_a[:n], color_b[:n]
bad = moved | (np.maximum(outside(color_a, color_b), outside(color_b, color_a)) > COLOR)
for first, last in stretches(bad.sum(axis=(1, 2)) >= MIN_TILES, 1 / RATE):
    rows, cols = np.where(bad[first:last + 1].any(axis=0))
    px = TILE * 1080 // W
    what = "picture" if moved[first:last + 1].any() else "color"
    changes.append(f"{what}, {first / RATE:.1f} to {(last + 1) / RATE:.1f} s: x {cols.min() * px} to {(cols.max() + 1) * px}, "
                   f"y {rows.min() * px} to {(rows.max() + 1) * px}")
sa, sb = sound(args.review), sound(args.final)
la, lb = levels(sa), levels(sb)
m = min(len(la), len(lb))
apart, loudest = np.abs(la[:m] - lb[:m]), np.maximum(la[:m], lb[:m])
louder = (apart > 2) & (loudest > -50)
other = (likeness(sa, sb, m) < SAME_SOUND) & (loudest > -40)
for first, last in stretches(louder | other, 0.5):
    what = [f"up to {apart[first:last + 1].max():.1f} dB apart"] if louder[first:last + 1].any() else []
    what += ["another sound"] if other[first:last + 1].any() else []
    changes.append(f"audio, {first / 2:.1f} to {(last + 1) / 2:.1f} s: {', '.join(what)}")
print("\n".join(["The final render is not what was approved:"] + ["- " + c for c in changes]) if changes else "Equal")
sys.exit(1 if changes else 0)
