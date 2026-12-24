#!/usr/bin/env python3
"""Finds a pause inside the name of a company or a product in a voice recording, which a synthetic or cloned voice makes
where the name joins two words ("Crumb… Theory").

Usage: uv run -q --python 3.11 --with numpy python check-names.py <audio> <words.json or cut.json> [--names "One, Two"]
         [--pause S] [--under DB]

<words.json> is the transcript with word times of that audio (transcribe.sh); cut.json, the one written with a voice.wav.
The names are the ones of --names or, without it, "transcription.vocabulary" in video-assistant.json. A name is found
however the transcript splits it ("CrumbTheory", "Crumb Theory"), and whatever its accents and capitals. Where one name
starts with another, the longer one counts.
A pause is a stretch inside the name, with voice before and after it, that stays --under DB (18) below the level of the
voice for --pause S (0.06) or longer: a consonant that closes the mouth is shorter or not that quiet.
Exit code 0 every name found is said in one go; 1 one has a pause: say it again, with the spelling or the reading that
joins it; 2 nothing could be checked (a file that cannot be read, no names, or none of them in the transcript).
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata

import numpy as np

import video_context as workspace

RATE, STEP = 16000, 80                       # one level every 5 ms

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("audio")
ap.add_argument("words")
ap.add_argument("--names")
ap.add_argument("--pause", type=float, default=0.06)
ap.add_argument("--under", type=float, default=18)
args = ap.parse_args()


def stop(message):
    print(f"check-names: {message}", file=sys.stderr)
    sys.exit(2)


def letters(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFD", text).casefold())


names = [n.strip() for n in (args.names or workspace.vocabulary()).split(",")]
wanted = {letters(n): n for n in names if letters(n)}
if not wanted:
    stop('no names: pass --names or set "transcription.vocabulary" in video-assistant.json')
try:
    said = json.load(open(args.words, encoding="utf-8"))
    if isinstance(said, dict):               # cut.json
        said = [{"word": w["w"], "start": w["t0"], "end": w["t1"]} for segment in said["segments"] for w in segment["words"]]
    words = [(w["word"], float(w["start"]), float(w["end"])) for w in said]
except (OSError, ValueError, KeyError, TypeError) as e:
    stop(f"{args.words}: {e!r}")
raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", args.audio, "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                     capture_output=True)
sound = np.frombuffer(raw.stdout[:len(raw.stdout) // 4 * 4], np.float32)
if raw.returncode or len(sound) < RATE // 10:
    stop(f"cannot read {args.audio}: {raw.stderr.decode(errors='replace').strip()[-300:]}")
power = np.concatenate([[0], np.cumsum(sound.astype(np.float64) ** 2)])
at = np.arange(0, len(sound), STEP)
lo, hi = np.maximum(at - STEP, 0), np.minimum(at + STEP, len(sound))
level = 10 * np.log10((power[hi] - power[lo]) / (hi - lo) + 1e-12)
voice = np.percentile(level[level > level.max() - 40], 80)


def pause_in(start, end):
    """The longest quiet stretch between the first and the last sound of the name: its start and its length in seconds."""
    quiet = level[int(start * RATE / STEP):int(np.ceil(end * RATE / STEP))] < voice - args.under
    loud = np.flatnonzero(~quiet)
    if not len(loud):
        return start, 0
    longest = max(((b - a - 1, a + 1) for a, b in zip(loud, loud[1:])), default=(0, 0))
    return start + longest[1] * STEP / RATE, longest[0] * STEP / RATE


found = paused = 0
for i in range(len(words)):
    said = name = ""
    for j in range(i, min(i + 6, len(words))):
        said += letters(words[j][0])
        if said in wanted and said != name:
            name, end = said, words[j][2]
    if name:
        found += 1
        when, length = pause_in(words[i][1], end)
        bad = length >= args.pause
        paused += bad
        print(f"{'FAIL' if bad else 'ok  '} {words[i][1]:.2f} s: {wanted[name]}" + (f", a pause of {length:.2f} s inside, at {when:.2f} s" if bad else ""))
if not found:
    stop("none of the names is in the transcript: check how it writes them and pass them with --names")
sys.exit(1 if paused else 0)
