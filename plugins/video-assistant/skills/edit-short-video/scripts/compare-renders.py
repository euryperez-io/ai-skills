#!/usr/bin/env python3
"""Tells whether the final render still is what the user approved in the review render.

Usage: uv run -q --python 3.11 --with numpy python compare-renders.py <review.mp4> <final.mp4> [--threshold 0.75]

Compares the length, the picture (SSIM of every 40 px tile, in 10 frames per second) and the level of the audio every half
second. A different encode does not count; a text, a graphic or a cut that moved does. Prints only "Equal" when they
match; otherwise, each stretch that changed with its times and the area of the 1080x1920 canvas: tell the user only then.
Exit code 0 equal, 1 something changed, 2 a file could not be read.
"""
import argparse
import subprocess
import sys

import numpy as np

W, H, RATE, TILE = 324, 576, 10, 12          # compared at 0.3 of the canvas: a tile is 40 px of it
MIN_TILES = 2                                # changed tiles that make a frame different (one alone is noise)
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
    raw = run("ffmpeg", "-nostdin", "-v", "error", "-i", path, "-an", "-vf", f"fps={RATE},scale={W}:{H}:flags=area,format=gray", "-f", "rawvideo", "-")
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W)


def levels(path):
    """RMS level in dB of every half second of the audio."""
    a = np.frombuffer(run("ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"), np.float32)
    a = a[:len(a) // 4000 * 4000].reshape(-1, 4000)
    return 20 * np.log10(np.sqrt((a.astype(np.float64) ** 2).mean(axis=1)) + 1e-4)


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


a, b = frames(args.review), frames(args.final)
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
bad = score < args.threshold
for first, last in stretches(bad.sum(axis=(1, 2)) >= MIN_TILES, 1 / RATE):
    rows, cols = np.where(bad[first:last + 1].any(axis=0))
    px = TILE * 1080 // W
    changes.append(f"picture, {first / RATE:.1f} to {(last + 1) / RATE:.1f} s: x {cols.min() * px} to {(cols.max() + 1) * px}, "
                   f"y {rows.min() * px} to {(rows.max() + 1) * px}")
la, lb = levels(args.review), levels(args.final)
m = min(len(la), len(lb))
for first, last in stretches((np.abs(la[:m] - lb[:m]) > 2) & (np.maximum(la[:m], lb[:m]) > -50), 0.5):
    changes.append(f"audio, {first / 2:.1f} to {(last + 1) / 2:.1f} s: up to {np.abs(la[:m] - lb[:m])[first:last + 1].max():.1f} dB apart")
print("\n".join(["The final render is not what was approved:"] + ["- " + c for c in changes]) if changes else "Equal")
sys.exit(1 if changes else 0)
