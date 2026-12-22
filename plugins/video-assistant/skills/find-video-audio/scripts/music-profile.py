#!/usr/bin/env python3
"""Describes music tracks with measurements, since the agent cannot listen: the base of the brand's taste profile in
background music (references/music-brief.md) and of comparing a candidate or a generated song against it.

Usage: uv run -q --with librosa --with soundfile python -I music-profile.py <output.json> <track> [<track> ...]

Per track: tempo and how steady the beat is, key, integrated loudness, loudness range and true peak (ffmpeg ebur128),
brightness (spectral centroid), share of energy below 150 Hz and above 4 kHz, percussive share (HPSS), attacks per
second, seconds until the body starts, seconds of ending tail, and the level of each fifth of the track against the
body in dB (a last fifth far below 0 is a fade-out). Tempo can come out at double or half the felt tempo. Writes all
tracks to <output.json> and prints one JSON line per track. The output comes first and must end in .json: any other
name stops the script before it writes, so a track passed first is never overwritten. Needs ffmpeg.
"""
import json
import os
import re
import shutil
import subprocess
import sys

try:
    import librosa
    import numpy as np
except ImportError as e:
    sys.stderr.write("Missing Python package (%s): run it with "
                     "uv run -q --with librosa --with soundfile python -I music-profile.py ...\n" % e.name)
    sys.exit(2)

MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def ebur128(path):
    """Integrated loudness (LUFS), loudness range (LU) and true peak (dBTP) with ffmpeg."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null",
                        "-"], capture_output=True, text=True)
    text = r.stderr[r.stderr.rfind("Summary:"):]

    def pick(label):
        m = re.search(label + r":\s+(-?[\d.]+|-inf)", text)
        return None if not m or m.group(1) == "-inf" else float(m.group(1))
    return {"lufs": pick("I"), "lra": pick("LRA"), "true_peak_dbtp": pick("Peak")}


def key_of(chroma):
    profile = chroma.mean(axis=1)
    best = None
    for shift in range(12):
        for mode, ref in (("major", MAJOR), ("minor", MINOR)):
            score = np.corrcoef(profile, np.roll(ref, shift))[0, 1]
            if best is None or score > best[0]:
                best = (score, f"{NOTES[shift]} {mode}")
    return best[1], round(float(best[0]), 2)


def describe(path):
    y, sr = librosa.load(path, sr=22050, mono=True)
    duration = len(y) / sr
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beats, sr=sr)
    ibi = np.diff(beat_times)
    harmonic, percussive = librosa.effects.hpss(y)
    e_h, e_p = float(np.sum(harmonic ** 2)), float(np.sum(percussive ** 2))
    spec = np.abs(librosa.stft(y, n_fft=4096)) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=4096)
    total = spec.sum()
    band = lambda lo, hi: float(spec[(freqs >= lo) & (freqs < hi)].sum() / total)
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
    onsets = librosa.onset.onset_detect(y=y, sr=sr, units="time")
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=512)
    body = np.median(rms[(t > duration * 0.2) & (t < duration * 0.8)])
    reach = np.argmax(rms >= 0.7 * body)
    above = np.where(rms >= 0.5 * body)[0]
    fade_s = duration - t[above[-1]] if len(above) else 0.0
    parts = np.array_split(rms, 5)
    curve = [round(float(20 * np.log10(np.mean(p) / body + 1e-9)), 1) for p in parts]
    chroma = librosa.feature.chroma_cqt(y=harmonic, sr=sr)
    key, key_fit = key_of(chroma)
    out = {
        "file": os.path.basename(path),
        "duration_s": round(duration, 1),
        "tempo_bpm": round(float(np.atleast_1d(tempo)[0]), 1),
        "beat_steadiness": round(float(1 - np.std(ibi) / np.mean(ibi)), 3) if len(ibi) > 4 else None,
        "key": key,
        "key_fit": key_fit,
        "brightness_hz": round(float(np.mean(centroid))),
        "low_end_share_below_150hz": round(band(0, 150), 3),
        "high_share_above_4khz": round(band(4000, sr / 2), 3),
        "percussive_share": round(e_p / (e_h + e_p), 3),
        "onsets_per_s": round(len(onsets) / duration, 2),
        "intro_to_body_s": round(float(t[reach]), 1),
        "ending_tail_s": round(float(fade_s), 1),
        "energy_curve_db_by_fifths": curve,
        "dynamics_rms_cv": round(float(np.std(rms) / np.mean(rms)), 2),
    }
    out.update(ebur128(path))
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        sys.exit(0)
    if len(sys.argv) < 3:
        sys.stderr.write(__doc__.strip() + "\n")
        sys.exit(2)
    if os.path.splitext(sys.argv[1])[1].lower() != ".json":
        # a track passed first would be overwritten with the JSON
        sys.exit("The first argument is the output, a .json file, and %s is not one: nothing written." % sys.argv[1])
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not installed: this script needs it.")
    missing = [p for p in sys.argv[2:] if not os.path.isfile(p)]
    if missing:
        sys.exit("Track not found: %s" % ", ".join(missing))
    if os.path.exists(sys.argv[1]) and any(os.path.samefile(sys.argv[1], p) for p in sys.argv[2:]):
        sys.exit("The output %s is one of the tracks (a link to it): nothing written." % sys.argv[1])
    results = [describe(p) for p in sys.argv[2:]]
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
