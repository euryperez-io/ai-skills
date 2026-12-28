#!/usr/bin/env python3
"""Measures the pace of a finished video: the stretches where nothing new comes on screen, and what its first 2 seconds say.

Usage: uv run -q --python 3.11 --with numpy --with rapidocr-onnxruntime python check-pace.py <video.mp4>
         --topic "word,other word" | --no-opening [--gap 2] [--holds <holds.json>] [--words words.json] [--speed S] [--out <folder>]

check-render.sh runs it on every render. What it marks is for whoever edits, who fixes it before anyone sees the video.

A zone of the frame (60 px of the canvas) is new when it looks like nothing that same zone showed in the 2 s before: a
cut or a card that comes in is; a face that talks, a loop, a slow zoom or the next subtitle in its place hardly is. There
is a change when what is new in 0.3 s reaches 8% of the frame. What comes in little by little (a line that is written,
ticks one after another) also counts, for as long as it lasts.
  STILL  --gap seconds or more between two changes, with 1.5 s in which nothing comes in, also when there is text to read:
         it says how many words came in at once, because then the way out is to bring them in one part at a time.
  LONG   the closing stays still for longer than it takes to read it and react: 0.5 s to find it, 0.3 s a word that has
         just come in and 1 s more, from 3 to 4 s. If it needs longer, it has too many words.
--gap is 2, and 5 with a person on camera, who already moves and talks. A stretch that has to be still (a silence, a
gesture, an object to look at) is declared in edit/holds.json, in seconds of the composition, with its reason; "there is
text to read" is not one: [{"start": 12.0, "end": 14.5, "reason": "the silence before the answer"}]

The first 2 seconds pass when one of the words of --topic (what the video is about, as the viewer would say it) is read
in letters of 60 px or more, or is said, before they end. --words is the word-level transcript, a list of
{"word", "start", "end"} or a cut.json, and --speed is the one final-encode.sh applied after it.

It measures change, not interest: look at every stretch it marks before touching it. --out keeps a frame of each one.
Exit code 0 no stretch marked and a clear opening; 1 something is marked; 2 something could not be read.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

FPS, W, H, STEP = 10, 108, 192, 6            # 1/10 of the canvas, in zones of 60 px
MEMORY = 2                                   # seconds a zone is remembered
DIFFERENT, CHANGE = 20, 0.08                 # under 20 levels there are only shadows and grain
SMALL, LASTS, QUIET = 0.005, 3, 1.5          # a small thing that comes in, the frames in a row that make it count, and the
                                             # seconds with none of them that make a stretch still
READ, FIND, REACT = 0.3, 0.5, 1              # seconds: a word, finding the text and doing what it asks
CLOSING = 3, 4                               # the least and the most the closing can stay still
LEAST, TITLE = 44, 60                        # px of the canvas: what is smaller is not there to be read


def news_of(frames):
    """How much of each frame is new, from the pixels of a video of W x H at FPS."""
    cells = frames.reshape(-1, H // STEP, STEP, W // STEP, STEP, 3).astype(np.float32)
    n = len(cells)
    zones = np.concatenate([cells.mean((2, 4)).reshape(n, -1, 3), cells.std((2, 4)).reshape(n, -1, 3)], 2)      # the color and the drawing of each one
    new = np.zeros(n)
    for t in range(1, n):
        new[t] = (np.abs(zones[max(0, t - MEMORY * FPS):t] - zones[t]).max(2).min(0) > DIFFERENT).mean()
    return new


def stretches_of(new, gap):
    """[(start, end)] in seconds, between one change and the next."""
    marks = {0, len(new)}
    for t in range(1, len(new)):
        if new[max(0, t - 2):t + 1].sum() >= CHANGE:
            marks.add(max((k for k in range(max(0, t - 2), t + 1) if new[k] >= CHANGE / 3), default=t))      # the last frame that brings something
    marks = sorted(marks)
    return [(a / FPS, b / FPS) for a, b in zip(marks, marks[1:]) if (b - a) / FPS >= gap and quiet(new[a + 1:b]) >= QUIET]


def quiet(new):
    """The longest time, in seconds, in which nothing comes in, not even little by little."""
    return max(map(len, re.split(f"x{{{LASTS},}}", "".join("x" if amount >= SMALL else "." for amount in new)))) / FPS


def judge(start, end, last, before, after):
    """("STILL", "LONG" or "read", why) of a stretch, from the words on screen before it and in it."""
    left = list(before)
    new = [w for w in after if not (w in left and not left.remove(w))]
    needs = FIND + READ * len(new)
    if last:
        room = min(max(CLOSING[0], needs + REACT), CLOSING[1]) if after else 0
        return ("read" if end - start <= room else "LONG"), f"the closing, with {len(new)} words that have just come in: {room:.1f} s are enough" if after else "the closing has nothing to read"
    return "STILL", f"{len(new)} words came in at once, and they take {needs:.1f} s: bring them in one part at a time" if len(new) > 3 else "nothing to look at but what was already there"


def spoken(path, speed):
    """[(word, second of the video)] of a transcript or of a cut.json."""
    data = json.loads(Path(path).read_text())
    if isinstance(data, dict):
        data = data.get("words") or [w for s in data.get("segments", []) for w in s.get("words", [])]
    out = [(w["word"].strip(), float(w["start"]) / speed) for w in data]
    if not out:
        raise ValueError("it has no words")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--topic", default="")
    ap.add_argument("--no-opening", action="store_true", help="only the pace")
    ap.add_argument("--words")
    ap.add_argument("--speed", type=float, default=1)
    ap.add_argument("--gap", type=float, default=2)
    ap.add_argument("--holds")
    ap.add_argument("--out")
    args = ap.parse_args()
    topic = [w.strip() for w in args.topic.split(",") if w.strip()]

    def stop(message):
        print(f"check-pace: {message}", file=sys.stderr)
        sys.exit(2)

    if args.speed <= 0 or args.gap < 1:
        stop("--speed is above 0 and --gap is 1 or more")
    if not topic and not args.no_opening:
        stop('say what the video is about, --topic "word,other word", or --no-opening to measure only the pace')
    try:
        said = spoken(args.words, args.speed) if args.words else []
    except (OSError, ValueError, KeyError, TypeError) as e:
        stop(f"{args.words} cannot be read: {e}")
    holds = []
    if args.holds:
        try:
            holds = json.loads(Path(args.holds).read_text(encoding="utf-8"))
            for d in holds:
                if not (float(d["start"]) < float(d["end"]) and isinstance(d["reason"], str) and d["reason"].strip()):
                    raise ValueError("each one needs start, a later end and its reason")
        except (OSError, ValueError, KeyError, TypeError) as e:
            stop(f"{args.holds}: {e!r}")
    done = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", args.video, "-an", "-vf", f"fps={FPS},scale={W}:{H}:flags=area,format=rgb24", "-f", "rawvideo", "-"], capture_output=True)
    if done.returncode or len(done.stdout) < W * H * 3 * FPS * 2:
        stop(f"{args.video} cannot be read, or lasts less than 2 s: {done.stderr.decode(errors='replace')[-300:]}")
    new = news_of(np.frombuffer(done.stdout, np.uint8).reshape(-1, H, W, 3))
    try:
        from frame_text import cv2, frames_of, plain, read, words_in
    except ImportError as e:
        stop(e)
    lasts, bad = len(new) / FPS, False
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        for old in Path(args.out).glob("still-*.jpg"):
            old.unlink()

    def text_at(t, name=None):
        """[(line, size in px)] that can be read at a second of the video."""
        frame = next(frames_of(args.video, at=t))
        if args.out and name:
            cv2.imwrite(str(Path(args.out) / f"{name}.jpg"), frame)
        return [(line, size) for line, size, _ in read(frame)]

    def words_at(t, name=None):
        return words_in(" ".join(line for line, size in text_at(t, name) if size >= LEAST))

    try:
        found = stretches_of(new, args.gap)
        print(f"{Path(args.video).name}: {lasts:.1f} s, {len(found)} stretch{'es' * (len(found) != 1)} of {args.gap:g} s or more with nothing new")
        for a, b in found:
            before = words_at(max(0, a - MEMORY)) if a else []
            kind, why = judge(a, b, b >= lasts - 0.15, before, words_at((a + b) / 2, f"still-{a:04.1f}-{b:04.1f}"))
            held = next((d["reason"] for d in holds if float(d["start"]) / args.speed - .3 <= a and b <= float(d["end"]) / args.speed + .3), None)
            bad |= kind != "read" and not held
            print(f"{'ok   ' if held or kind == 'read' else kind.ljust(5)} {a:5.1f}-{b:.1f} s ({b - a:.1f} s): {why}" + (f"; declared: {held}" if held else ""))
        print("new per second, % of the frame:", " ".join(f"{new[k:k + FPS].sum() * 100:.0f}" for k in range(0, len(new), FPS)))
        if not args.no_opening:
            names = lambda text: next((w for w in topic if re.search(rf"\b{re.escape(plain(w))}", plain(text))), None)
            seen = {t: text_at(t, f"opening-{t}") for t in (0, 0.5, 1, 1.5, 1.9)}
            for t, lines in seen.items():
                print(f"  {t:3} s on screen: " + (" / ".join(f"{line} ({size:.0f} px)" for line, size in lines) or "nothing to read"))
            shown = next(((t, names(line)) for t, lines in seen.items() for line, size in lines if size >= TITLE and names(line)), None)
            heard = next(((t, names(word)) for word, t in said if t < 2 and names(word)), None)
            print("ok   " if shown or heard else "LATE ", "first 2 seconds: the topic", f'is read from {shown[0]} s ("{shown[1]}")' if shown else f"is not read in letters of {TITLE} px",
                  f'and is said at {heard[0]:.1f} s ("{heard[1]}")' if heard else "and is not said" if said else "(no --words: what is said was not looked at)")
            bad |= not (shown or heard)
    except (ValueError, StopIteration) as e:
        stop(repr(e))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
