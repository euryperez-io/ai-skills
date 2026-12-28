#!/usr/bin/env python3
"""Measures the pace of a finished video: the stretches where nothing new comes on screen, and what its first 2 seconds say.

Usage: uv run -q --python 3.11 --with numpy --with rapidocr-onnxruntime python check-pace.py <video.mp4>
         --topic "word,other word" [--words words.json] [--speed S] [--gap 2] [--out <folder>] | --no-opening

A zone of the frame (60 px of the canvas) is new when it looks like nothing that same zone showed in the 2 s before: a
cut or a card that comes in is; a face that talks, a loop, a slow zoom or the next subtitle in its place hardly is. There
is a change when what is new in 0.3 s reaches 8% of the frame. Each stretch of --gap seconds or more between two changes
is read with OCR, because a still screen has two very different reasons:
  read   the text that has just come in, in letters of 36 px or more, needs that time: 0.3 s a word, 0.5 s to find it and
         1 s to look at what it goes with. The closing can stay 2 s more than its text takes to read. It is not a fault.
  EMPTY  there is nothing left to read, and the viewer waits.
With a person on camera, who already moves and talks, use --gap 3.

The first 2 seconds pass when one of the words of --topic (what the video is about, as the viewer would say it) is read
in letters of 60 px or more, or is said, before they end. --words is the word-level transcript, a list of
{"word", "start", "end"} or a cut.json, and --speed is the one final-encode.sh applied after it.

It measures change, not interest: look at every stretch it marks before touching it. --out keeps a frame of each one.
Exit code 0 no empty stretch and a clear opening; 1 something is marked; 2 something could not be read.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

import numpy as np

FPS, W, H, STEP = 10, 108, 192, 6            # 1/10 of the canvas, in zones of 60 px
MEMORY = 2                                   # seconds a zone is remembered
DIFFERENT, CHANGE = 20, 0.08                 # under 20 levels there are only shadows and grain
READ, FIND, SPARE, CLOSING = 0.3, 0.5, 1, 2
LEAST, TITLE = 36, 60                        # px of the canvas: what is smaller is not there to be read


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def words_in(lines):
    return re.findall(r"[^\W_]{2,}|\d", plain(" ".join(lines)))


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
    return [(a / FPS, b / FPS) for a, b in zip(marks, marks[1:]) if (b - a) / FPS >= gap]


def judge(start, end, last, before, after):
    """("read" or "EMPTY", why) of a stretch, from the words on screen before it and in it."""
    left = list(before)
    new = [w for w in after if not (w in left and not left.remove(w))]
    needs = FIND + READ * len(new)
    if last and after:
        needs = FIND + READ * len(after)
        if end - start <= needs + CLOSING:
            return "read", f"the closing, with {len(after)} words to read"
        return "EMPTY", f"the closing has {len(after)} words, which take {needs:.1f} s, and nothing else happens"
    if new and end - start <= needs + SPARE:
        return "read", f"{len(new)} words have just come in, and they take {needs:.1f} s"
    return "EMPTY", f"{len(new)} new words, which take {needs:.1f} s" if new else "nothing new to read"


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
    ap.add_argument("--out")
    args = ap.parse_args()
    topic = [plain(w.strip()) for w in args.topic.split(",") if w.strip()]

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
    done = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", args.video, "-an", "-vf", f"fps={FPS},scale={W}:{H}:flags=area,format=rgb24", "-f", "rawvideo", "-"], capture_output=True)
    if done.returncode or len(done.stdout) < W * H * 3 * FPS * 2:
        stop(f"{args.video} cannot be read, or lasts less than 2 s: {done.stderr.decode(errors='replace')[-300:]}")
    new = news_of(np.frombuffer(done.stdout, np.uint8).reshape(-1, H, W, 3))
    lasts, bad, engine = len(new) / FPS, False, []

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(args.out or temp)
        folder.mkdir(parents=True, exist_ok=True)

        def text_at(t, name):
            """[(line, height in px of a canvas 1080 wide)] that can be read at a second of the video."""
            if not engine:
                from rapidocr_onnxruntime import RapidOCR
                engine.append(RapidOCR())
            path = folder / f"{name}.png"
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", args.video, "-frames:v", "1", "-vf", "scale=1080:-2", str(path)], check=True)
            found, _ = engine[0](str(path))
            return [(line, round(max(p[1] for p in box) - min(p[1] for p in box))) for box, line, sure in found or [] if float(sure) > 0.6]

        try:
            found = stretches_of(new, args.gap)
            print(f"{Path(args.video).name}: {lasts:.1f} s, {len(found)} stretches of {args.gap:g} s or more with nothing new")
            for a, b in found:
                before = words_in(line for line, h in text_at(max(0, a - MEMORY), "before") if h >= LEAST) if a else []
                after = words_in(line for line, h in text_at(min(a + 0.5, (a + b) / 2), f"stretch-{a:04.1f}-{b:04.1f}") if h >= LEAST)
                kind, why = judge(a, b, b >= lasts - 0.15, before, after)
                bad |= kind == "EMPTY"
                print(f"{kind:5} {a:5.1f}-{b:.1f} s ({b - a:.1f} s): {why}")
            print("new per second, % of the frame:", " ".join(f"{new[k:k + FPS].sum() * 100:.0f}" for k in range(0, len(new), FPS)))
            if not args.no_opening:
                seen = {t: text_at(t, f"opening-{t}") for t in (0, 0.5, 1, 1.5, 1.9)}
                for t, lines in seen.items():
                    print(f"  {t:3} s on screen: " + (" / ".join(f"{line} ({h} px)" for line, h in lines) or "nothing to read"))
                names = lambda text: next((w for w in topic if re.search(rf"\b{re.escape(w)}", plain(text))), None)
                shown = next(((t, names(line)) for t, lines in seen.items() for line, h in lines if h >= TITLE and names(line)), None)
                heard = next(((t, names(word)) for word, t in said if t < 2 and names(word)), None)
                print("ok   " if shown or heard else "LATE ", "first 2 seconds: the topic", f'is read from {shown[0]} s ("{shown[1]}")' if shown else f"is not read in letters of {TITLE} px",
                      f'and is said at {heard[0]:.1f} s ("{heard[1]}")' if heard else "and is not said" if said else "(no --words: what is said was not looked at)")
                bad |= not (shown or heard)
        except (subprocess.CalledProcessError, ImportError) as e:
            stop(e)
        (folder / "before.png").unlink(missing_ok=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
