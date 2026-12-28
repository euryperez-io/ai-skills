#!/usr/bin/env python3
"""Measures the letters of a finished video, on its frames, and fails when a text is too small to read on a phone.

Usage: uv run -q --python 3.11 --with numpy --with rapidocr-onnxruntime python check-text-size.py <video.mp4 | frame.png...>
         [--allow <small-text.json>] [--speed S] [--out <folder>]

What counts is the size as seen, on a canvas 1080 wide, not the one the composition declares: a card at 80% or a camera
that moves back shrinks its text. The video is read twice a second, and each text counts at the size it keeps for as long
as it takes to read (0.3 s a word, 1 s at least); one that is seen for less than that is not judged. The least it can have
is the one of the workspace: edit.minTextSize in video-assistant.json or, without it, what brand-guide/visual-identity.md
says ("Minimum text size: 60 px"). When it sets none:
  56 px  a sentence: four words or more (figures do not count), on one line or on lines that go together
  48 px  everything else: a label, a name, a figure, a line of code, and the line that says a source, an account or a date
8% under them still passes, which is what the measurement can miss by. The first line says which sizes hold and who sets them.

Every text of the screen counts, also the one of a screenshot or a product. What is there only as part of the thing shown
(the menus around the line that is read) and the small logo of the brand are declared in edit/small-text.json, in seconds of
the composition, with their zone and the reason; "it does not fit" is not one:
[{"start": 12.0, "end": 15.5, "box": [60, 300, 960, 700], "reason": "menus of the real screen; what is read is the marked line"}]
--speed S when final-encode.sh sped the video up by S. A zone with nothing small in it is a mistake, and it is said.
--out keeps a frame of each text that fails, with its box.
Exit code 0 every text can be read; 1 one cannot; 2 something could not be read.
"""
import argparse
import json
import re
import sys
from difflib import SequenceMatcher
from math import ceil
from pathlib import Path
from statistics import median

import numpy as np

from text_sizes import least_size, least_sizes

FPS = 2
MISS = 0.92                                  # the share of the least size that still passes
READ, SHORTEST = 0.3, 1                      # seconds a word, and the least a text counts for


def together(a, b):
    """Two lines of the same text: one under the other, of the same size, with the same edge or center."""
    (_, s, (x, y, w, h)), (_, r, (u, v, o, g)) = a, b
    pitch = abs((v + g / 2) - (y + h / 2))
    return .75 < s / r < 1.33 and .7 * s < pitch < 1.45 * max(s, r) and min(abs(x - u), abs(x + w / 2 - u - o / 2), abs(x + w - u - o)) < s


def judged(lines):
    """[(text, size, box, least size)] of a frame."""
    group = list(range(len(lines)))
    for i in range(len(lines)):
        for j in range(i):
            if together(lines[i], lines[j]):
                group = [group[j] if g == group[i] else g for g in group]
    out = []
    for (text, size, box), g in zip(lines, group):
        if len(re.findall(r"[^\W_]", text)) < 2:
            continue
        whole = [t for (t, _, _), k in sorted(zip(lines, group), key=lambda m: m[0][2][1]) if k == g]
        same = [s for (_, s, _), k in zip(lines, group) if k == g and abs(s / size - 1) < .12]         # its lines are of one size: measured together
        out.append((text, sum(same) / len(same), box, least_size(text, whole)))
    return out


def follow(seen):
    """The same text from frame to frame: [[(frame, text, size, box, least)]], from what was judged in each frame."""
    tracks = []
    for n, texts in enumerate(seen):
        for text, size, box, least in texts:
            def like(track):
                m, old, _, (x, y, w, h), _ = track[-1]
                near = abs(x + w / 2 - box[0] - box[2] / 2) + abs(y + h / 2 - box[1] - box[3] / 2) < 500
                return SequenceMatcher(None, old.lower(), text.lower()).ratio() if 0 < n - m <= FPS and near else 0
            best = max(tracks, key=like, default=None)
            if best is not None and like(best) >= .75:
                best.append((n, text, size, box, least))
            else:
                tracks.append([(n, text, size, box, least)])
    return tracks


def settled(track):
    """(size, least, sample) of a text: the best size it keeps while it is read."""
    words = len(re.findall(r"[^\W_]+", max((s[1] for s in track), key=len)))
    span = min(len(track), ceil(max(SHORTEST, READ * words) * FPS))
    wide = [s[3][2] / len(re.sub(r"\s", "", s[1])) for s in track]             # how wide a letter is tells how the text grows or shrinks
    scale = median(s[2] / w for s, w in zip(track, wide))                     # and all of its frames together, how big it is: a busy one does not count
    size, k = max((median(wide[k:k + span]) * scale, k) for k in range(len(track) - span + 1))
    return size, median(s[4] for s in track), track[k + span // 2]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--allow")
    ap.add_argument("--speed", type=float, default=1)
    ap.add_argument("--out")
    args = ap.parse_args()

    def stop(message):
        print(f"check-text-size: {message}", file=sys.stderr)
        sys.exit(2)

    try:
        rule = least_sizes()
    except (OSError, ValueError) as e:
        stop(e)
    print(f"least size: {rule.sentence} px a sentence, {rule.other} px the rest ({rule.origin})")
    allowed = []
    if args.speed <= 0:
        stop("--speed is a number above 0")
    if args.allow:
        try:
            for d in json.loads(Path(args.allow).read_text(encoding="utf-8")):
                x, y, w, h = map(float, d["box"])
                if not (float(d["start"]) < float(d["end"]) and w > 0 and h > 0 and isinstance(d["reason"], str) and d["reason"].strip()):
                    raise ValueError("each one needs start, a later end, its box [x, y, width, height] and its reason")
                allowed.append({"from": float(d["start"]) / args.speed, "to": float(d["end"]) / args.speed, "box": (x, y, w, h), "reason": d["reason"], "used": False})
        except (OSError, ValueError, KeyError, TypeError) as e:
            stop(f"{args.allow}: {e!r}")
    try:
        from frame_text import cv2, frames_of, read
    except ImportError as e:
        stop(e)
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        for old in Path(args.out).glob("small-??-*.jpg"):
            old.unlink()

    failed = 0
    for name in args.files:
        still = Path(name).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
        seen, last, frames = [], None, 0
        try:
            for frame in frames_of(name, None if still else FPS):
                if last is None or np.abs(frame[::4, ::4].astype(np.int16) - last[::4, ::4]).max() > 12:
                    seen.append(judged(read(frame)))
                    last = frame
                else:
                    seen.append(seen[-1])                                      # the same picture: it is not read again
                frames += 1
        except (OSError, ValueError) as e:
            stop(e)
        if not frames:
            stop(f"{name} has no frames")
        tracks, sizes, brief = follow(seen), [], 0
        for track in sorted(tracks, key=lambda t: t[0][0]):
            if not still and len(track) < SHORTEST * FPS:
                brief += 1
                continue
            size, needed, (n, text, _, (x, y, w, h), _) = settled(track)
            sizes.append(size)
            if size >= needed * MISS:
                continue
            start, end = track[0][0] / FPS, track[-1][0] / FPS
            entry = next((a for a in allowed if a["box"][0] <= x + w / 2 <= a["box"][0] + a["box"][2] and a["box"][1] <= y + h / 2 <= a["box"][1] + a["box"][3]
                          and (still or (a["from"] - .5 <= start and end <= a["to"] + .5))), None)
            when = Path(name).name if still else f"{start:5.1f}-{end:.1f} s"
            print(f"{'ok  ' if entry else 'SMALL'} {when}: \"{text}\" at {size:.0f} px, and it needs {needed:.0f}" + (f"; declared: {entry['reason']}" if entry else ""))
            if entry:
                entry["used"] = True
                continue
            failed += 1
            if args.out:
                frame = next(frames_of(name, at=None if still else n / FPS)).copy()
                cv2.rectangle(frame, (int(x), int(y)), (int(x + w), int(y + h)), (60, 60, 255), 4)
                cv2.imwrite(str(Path(args.out) / f"small-{failed:02d}-{Path(name).stem}-{n / FPS:04.1f}.jpg"), frame)
        print(f"{Path(name).name}: {len(sizes)} texts measured" + (f", the smallest at {min(sizes):.0f} px" if sizes else "") + (f"; {brief} seen for less than {SHORTEST} s" if brief else ""))
    for a in allowed:
        if not a["used"]:
            print(f"note: nothing small was found in the zone declared from {a['from'] * args.speed:g} to {a['to'] * args.speed:g} s: take it off")
    if failed:
        print(f"{failed} text{'s' * (failed > 1)} too small for a phone: make it bigger, say it with fewer words or leave it out")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
