#!/usr/bin/env python3
"""Checks that the music reaches the end of a video: it falls little by little and dies on the last frame.

Usage: uv run -q --python 3.11 --with numpy python verify-music-end.py <exported.mp4 | bed.wav> [--from SECONDS] [--speed S]

It measures the sound from --from to the end (the last 2 s by default). --from is where the last word ends, in the time
of the file: a voice inside the stretch hides the music and reads as a level that rises. It fails when
- the sound ends before the picture, or there is a silence before the last 0.15 s,
- the level jumps down (a cut) or rises again; a rise under the brand's sound (`closing.sound` in video-assistant.json,
  searched at --speed, the one final-encode.sh applied) is that sound, not the music,
- the last frame still sounds.
Run it on the music bed too, where no voice covers anything. Exit code 0 passes, 1 fails, 2 the file could not be read.
"""
import argparse
import subprocess
import sys

import numpy as np

from edit_workspace import workspace

RATE, STEP = 16000, 0.05                                # samples per second, seconds per measured step
SILENCE, RISE, DROP, LAST, FALL = -65, 4, 14, -45, 20   # dBFS; dB; dB in 0.2 s; dBFS and dB of the last frame
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("file")
ap.add_argument("--from", dest="start", type=float)
ap.add_argument("--speed", type=float, default=1)
args = ap.parse_args()


def stop(why):
    print(f"verify-music-end: {why}", file=sys.stderr)
    sys.exit(2)


def audio(path, speed=1.0):
    done = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vn", "-af", f"atempo={speed}", "-ac", "1", "-ar", str(RATE),
                           "-f", "f32le", "-"], capture_output=True)
    if done.returncode or not done.stdout:
        stop(done.stderr.decode(errors="replace").strip()[-300:] or f"no sound could be read in {path}")
    return np.frombuffer(done.stdout, np.float32).astype(np.float64)


def level(samples):
    return 10 * np.log10((samples ** 2).mean() + 1e-12)


def find(sound, tail):
    """Where the brand's sound starts and ends in the tail, in seconds, or None when it is not there."""
    n = len(sound) + len(tail)
    match = np.abs(np.fft.irfft(np.fft.rfft(tail, n) * np.conj(np.fft.rfft(sound, n)), n)[:len(tail)])
    at = int(match.argmax())
    here = tail[at:at + len(sound)]
    if match[at] < 0.3 * np.sqrt((here ** 2).sum() * (sound ** 2).sum()) + 1e-9:
        return None
    return at / RATE, (at + len(sound)) / RATE


sound = audio(args.file)
heard = len(sound) / RATE
video = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries", "stream=duration", "-of", "csv=p=0", args.file],
                       capture_output=True, text=True).stdout.strip().strip(",")
end = float(video) if video and video != "N/A" else heard
start = args.start if args.start is not None else max(0, end - 2)
if not 0 <= start <= end - 0.5:
    stop(f"--from has to leave at least 0.5 s before the end ({end:.2f} s)")
fails = []
if heard < end - 0.1:
    fails.append(f"the sound ends at {heard:.2f} s and the picture at {end:.2f} s")
sound = np.pad(sound, (0, max(0, round(end * RATE) - len(sound))))[:round(end * RATE)]
tail = sound[round(start * RATE):]
closing = (getattr(workspace, "CONFIG", {}).get("closing") or {}).get("sound")
mark = find(audio(str(workspace.ROOT / closing), args.speed), tail) if closing else None


def measure(seconds):
    """(time, level) of windows of that length, one every STEP."""
    size, hop = round(seconds * RATE), round(STEP * RATE)
    return [(start + k / RATE, level(tail[k:k + size])) for k in range(0, len(tail) - size + 1, hop)]


quiet = [t for t, db in measure(STEP) if db < SILENCE and t + STEP <= end - 0.15]
if quiet:
    fails.append(f"silence at {quiet[0]:.2f} s, before the end")
# 0.5 s windows smooth out the beat; each one is compared with the lowest before it
wide = measure(0.5)
lowest = wide[0][1]
for t, db in wide:
    if mark and t + 0.5 > start + mark[0] and t < start + mark[1]:
        continue
    if db > lowest + RISE:
        fails.append(f"the level rises {db - lowest:.0f} dB at {t:.2f} s")
        break
    lowest = min(lowest, db)
# a cut: 0.2 s far below the 0.2 s before; the last 0.3 s stay out, where any fade plunges in dB
short = measure(0.2)
for (_, above), (t, db) in zip(short, short[4:]):
    if t + 0.2 <= end - 0.3 and above - db > DROP and not (mark and abs(t - start - mark[1]) < 0.3):
        fails.append(f"the level falls {above - db:.0f} dB at once at {t:.2f} s")
        break
last = level(tail[-round(RATE / 30):])
if last > LAST or last > wide[0][1] - FALL:
    fails.append(f"the last frame still sounds ({last:.0f} dBFS): the music is cut, not faded")
for why in fails:
    print(f"FAIL {why}")
if closing and not mark:
    print("note: closing.sound was not found in this stretch (verify-closing.py checks it)")
print(f"{start:.2f} to {end:.2f} s: from {wide[0][1]:.0f} dBFS to {last:.0f} on the last frame")
sys.exit(1 if fails else 0)
