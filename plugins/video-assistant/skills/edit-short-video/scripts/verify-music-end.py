#!/usr/bin/env python3
"""Checks that the music reaches the end of a video: it falls little by little and dies on the last frame.

Usage: uv run -q --python 3.11 --with numpy python verify-music-end.py <exported.mp4 | bed.wav> [--from SECONDS] [--speed S]

It measures the sound from --from to the end (the last 2 s by default). --from is where the last word ends, in the time
of the file: a voice inside the stretch hides the music and reads as a jump. Every level is compared with the loudest
0.6 s of the first half of the stretch, so a quiet bed under a voice is judged like a loud one. It fails when
- the sound ends before the picture, or there is a silence before the last 0.15 s,
- the level jumps up or down: two neighboring stretches of 0.6 s that differ in all the bands of the sound at once (a
  beat moves some of them, a change of volume moves them all); going down, only when a step describes those levels
  better than a slope, because a last note that dies away also falls a lot in 0.6 s; under the brand's sound
  (`closing.sound` in video-assistant.json, searched at --speed, the one final-encode.sh applied) nothing is compared,
- the end is cut: the last half second has not gone down, or the last frame still sounds.
The limits come from real tracks with a beat, faded over 2 and 3 s. A song that stops or enters by itself in the
stretch fails too: listen to it, and take another part of the song. A jump up of less than about 12 dB, or down of
less than about 18, can pass, and a stretch under 1.2 s is too short to look for jumps. Run it on the music bed too,
where no voice covers anything. Exit code 0 passes, 1 fails, 2 the file could not be read.
"""
import argparse
import subprocess
import sys

import numpy as np

from edit_workspace import workspace

RATE, HOP = 16000, 800                               # samples per second, samples per step (0.05 s)
WINDOW, GAP = 12, 3                                  # steps of a compared stretch (0.6 s) and of a silence (0.15 s)
SILENCE, RISE, DROP, FALL, LAST = 55, 9, 17, 8, 22   # dB: silence, jump up, jump down, last half second, last frame
BANDS = 60, 200, 400, 800, 1600, 3200, 7500          # Hz


def stop(why):
    print(f"verify-music-end: {why}", file=sys.stderr)
    sys.exit(2)


def audio(path, speed=1.0):
    done = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-vn", "-af", f"atempo={speed}", "-ac", "1", "-ar", str(RATE),
                           "-f", "f32le", "-"], capture_output=True)
    if done.returncode or not done.stdout:
        stop(done.stderr.decode(errors="replace").strip()[-300:] or f"no sound could be read in {path}")
    return np.frombuffer(done.stdout, np.float32).astype(np.float64)


def find(sound, tail):
    """Where the brand's sound starts and ends in the tail, in seconds, or None when it is not there."""
    n = len(sound) + len(tail)
    match = np.abs(np.fft.irfft(np.fft.rfft(tail, n) * np.conj(np.fft.rfft(sound, n)), n)[:len(tail)])
    at = int(match.argmax())
    here = tail[at:at + len(sound)]
    if match[at] < 0.3 * np.sqrt((here ** 2).sum() * (sound ** 2).sum()) + 1e-9:
        return None
    return at / RATE, (at + len(sound)) / RATE


def bands(steps):
    """Power of each band in each step; a band without music (40 dB under the loudest) does not count."""
    power = np.abs(np.fft.rfft(steps * np.hanning(HOP))) ** 2 / HOP ** 2
    hertz = np.fft.rfftfreq(HOP, 1 / RATE)
    each = np.stack([power[:, (hertz >= low) & (hertz < high)].sum(1) for low, high in zip(BANDS, BANDS[1:])])
    return each[each.mean(1) >= each.mean(1).max() / 1e4] + 1e-13


def level(power):
    """Mean of the bands over a stretch of steps, in dB."""
    return (10 * np.log10(power.mean(1))).mean()


def step_down(levels):
    """Whether the levels of a stretch are a step and not a slope: which of the two explains more of their variance."""
    count, levels = len(levels), levels - levels.mean()
    slope = np.arange(count) - (count - 1) / 2
    step = max(levels[:k].sum() ** 2 * count / k / (count - k) for k in range(GAP, count - GAP + 1))
    return step > (slope @ levels) ** 2 / (slope @ slope)


def judge(tail, start, mark=None):
    """What fails in the tail, whose length is a whole number of steps, and its line of figures."""
    steps = tail.reshape(-1, HOP)
    count, power, whole = len(steps), bands(steps), (steps ** 2).mean(1)
    fails, notes, at = [], [], lambda step: f"{start + step * HOP / RATE:.2f} s"

    def clear(step, size):
        return not mark or (step + size) * HOP / RATE <= mark[0] or step * HOP / RATE >= mark[1]

    size = min(WINDOW, count // 3)
    first = max((k for k in range(count // 2 - size + 1) if clear(k, size)), key=lambda k: level(power[:, k:k + size]), default=0)
    opening = level(power[:, first:first + size])
    loud = 10 * np.log10(whole[first:first + size].mean() + 1e-12)
    quiet = [k for k in range(count - GAP - GAP + 1) if 10 * np.log10(whole[k:k + GAP].mean() + 1e-12) < loud - SILENCE]
    if quiet:
        fails.append(f"silence at {at(quiet[0])}, before the end")
    if count >= 2 * WINDOW:
        # what comes after a silence starts is not compared: its fall and the return of the music are the same failure
        jumps = [(level(power[:, k:k + WINDOW]) - level(power[:, k - WINDOW:k]), k) for k in range(WINDOW, (quiet or [count])[0] - WINDOW + 1)
                 if clear(k - WINDOW, 2 * WINDOW)]
        levels = 10 * np.log10(power).mean(0)
        up = max(jumps, default=(0, 0))
        down = min((jump for jump in jumps if step_down(levels[jump[1] - WINDOW:jump[1] + WINDOW])), default=(0, 0))
        if up[0] > RISE:
            fails.append(f"the level rises {up[0]:.0f} dB at {at(up[1])}")
        if down[0] < -DROP:
            fails.append(f"the level falls {-down[0]:.0f} dB at once at {at(down[1])}")
    else:
        notes.append(f"note: {count * HOP / RATE:.1f} s are too few to look for jumps: check the music bed too")
    close = min(10, count // 4)
    closes, last = opening - level(power[:, -close:]), opening - level(power[:, -1:])
    part = min(1, count * HOP / RATE / 2)            # a stretch under 2 s starts with the fade already down
    if last < LAST * part or closes < FALL * part and clear(count - close, close):
        fails.append(f"the end is cut, not faded: {closes:.0f} dB under the start in the last {close * HOP / RATE:.1f} s, {last:.0f} on the last frame")
    return fails, notes + [f"{at(0)[:-2]} to {at(count)}: from {loud:.0f} dBFS to {last:.0f} dB under it on the last frame"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--from", dest="start", type=float)
    ap.add_argument("--speed", type=float, default=1)
    args = ap.parse_args()
    sound = audio(args.file)
    heard = len(sound) / RATE
    video = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries", "stream=duration", "-of", "csv=p=0", args.file],
                           capture_output=True, text=True).stdout.strip().strip(",")
    end = float(video) if video and video != "N/A" else heard
    start = args.start if args.start is not None else max(0, end - 2)
    if not 0 <= start <= end - 0.5:
        stop(f"--from has to leave at least 0.5 s before the end ({end:.2f} s)")
    sound = np.pad(sound, (0, max(0, round(end * RATE) - len(sound))))[:round(end * RATE)]
    # Whole steps counted from the end, so that the last one is the last frame
    tail = sound[-(round((end - start) * RATE) // HOP * HOP):]
    closing = (getattr(workspace, "CONFIG", {}).get("closing") or {}).get("sound")
    mark = find(audio(str(workspace.ROOT / closing), args.speed), tail) if closing else None
    fails, notes = judge(tail, end - len(tail) / RATE, mark)
    if heard < end - 0.1:
        fails.insert(0, f"the sound ends at {heard:.2f} s and the picture at {end:.2f} s")
    if closing and not mark:
        notes.insert(0, "note: closing.sound was not found in this stretch (verify-closing.py checks it)")
    print("\n".join([f"FAIL {why}" for why in fails] + notes))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
