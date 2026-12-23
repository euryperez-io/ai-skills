#!/usr/bin/env python3
"""Turns a song into a music bed of any length that loops without audible cuts, for a piece longer than the track.

Usage: uv run -q --with librosa --with soundfile python -I music-loop.py <song> --bpm <N> --length <seconds>
       --out <bed.wav> [--crossfade 0.3] [--fade 2] [--beats-per-bar 4]

How it loops: it finds the song's body (after the intro and before the ending, which in many tracks and generated
songs is a fade of several seconds) and lays a bar grid on it: beats tracked near the given BPM (folded when the
tracker locks on half or double that tempo) and the downbeat where the low end hits hardest, each cut moved onto the
nearest attack. Among the stretches of whole bars inside the body (4-bar phrases first, then 2 bars) it keeps the
longest one whose join holds: after the join the bed plays what follows the start of the stretch instead of what
followed its end, so the attacks after both points must line up (lag of 20 ms or less, correlation of 0.6 or more).
The bed plays the song from its start to the end of that stretch and then repeats the stretch; at each join, the
audio that would have followed fades out while the start of the stretch fades in (--crossfade seconds), so the period
stays exactly on the grid. The fade is linear, with constant gain, because both sides are the same music on the same
beat: an equal-power fade would add up to 3 dB at the join. The bed is cut to --length with a final fade (--fade;
about 3 s if the piece itself loops), and if its peak would pass -1 dBFS the whole bed is lowered to it (`gain_db` in
the report), so nothing clips when it is written; its level against the voice is set later in the mix. The output is
a 48 kHz, 24-bit WAV; the song is never written over.

It prints a JSON report with the loop points, the bars, the repeats and the join measurements: `join_ok` false means
no stretch held and the best one was used anyway, so the song is a poor candidate for a loop. The agent cannot hear:
the user always listens to the bed before it is used. Exits 1 with a JSON error when the body holds less than two
whole bars, and 2 on bad arguments or missing packages.
"""
import argparse
import json
import os
import sys

try:
    import librosa
    import numpy as np
    import soundfile as sf
except ImportError as e:
    sys.stderr.write("Missing Python package (%s): run it with "
                     "uv run -q --with librosa --with soundfile python -I music-loop.py ...\n" % e.name)
    sys.exit(2)

ANALYSIS_SR = 22050
HOP = 256
MAX_OFFSET_MS = 20
MIN_RHYTHM_CORR = 0.6


def body_bounds(mono, sr):
    """Start and end of the body: where the level first reaches, and last holds, 70 % of its median level."""
    rms = librosa.feature.rms(y=mono, frame_length=2048, hop_length=HOP)[0]
    t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=HOP)
    duration = len(mono) / sr
    middle = rms[(t > duration * 0.15) & (t < duration * 0.6)]
    level = np.median(middle if len(middle) else rms)
    loud = np.where(rms >= 0.7 * level)[0]
    return float(t[loud[0]]), float(t[loud[-1]])


def bar_grid(mono, sr, bpm, beats_per_bar):
    """Downbeat times and the tempo they follow. The beats are tracked near the given BPM; when the tracker locks on
    half of it, the missing beats are put back halfway, and when it locks on double, every other beat is dropped. The
    downbeat is the beat phase where the low end hits hardest."""
    _, beats = librosa.beat.beat_track(y=mono, sr=sr, hop_length=HOP, start_bpm=bpm, tightness=400, trim=False)
    times = librosa.frames_to_time(beats, sr=sr, hop_length=HOP)
    if len(times) > 2:
        ratio = 60.0 / np.median(np.diff(times)) / bpm
        if 0.45 <= ratio <= 0.55:
            times = np.sort(np.concatenate([times, (times[:-1] + times[1:]) / 2]))
        elif 1.8 <= ratio <= 2.2:
            low_first = librosa.onset.onset_strength(y=mono, sr=sr, hop_length=HOP, fmax=250)
            frames = librosa.time_to_frames(times, sr=sr, hop_length=HOP)
            times = times[int(np.argmax([low_first[frames[k::2]].mean() for k in (0, 1)]))::2]
    frames = librosa.time_to_frames(times, sr=sr, hop_length=HOP)
    low = librosa.onset.onset_strength(y=mono, sr=sr, hop_length=HOP, fmax=250)
    strength = [low[frames[k::beats_per_bar]].mean() if len(frames[k::beats_per_bar]) else 0
                for k in range(beats_per_bar)]
    tempo = 60.0 / np.median(np.diff(times)) if len(times) > 2 else float(bpm)
    return times[int(np.argmax(strength))::beats_per_bar], float(tempo)


def snap(times, onsets, window=0.03):
    """Moves each cut to the nearest attack within the window, so it lands on the note, not near it."""
    out = []
    for x in times:
        near = onsets[np.abs(onsets - x) <= window]
        out.append(float(near[np.argmin(np.abs(near - x))]) if len(near) else float(x))
    return np.array(out)


def rhythm_join(env, sr, a, b, span):
    """Lag (ms) that best lines up the attacks after a with those after b, and their correlation at that lag."""
    fa, fb = librosa.time_to_frames([a, b], sr=sr, hop_length=HOP)
    n = min(int(librosa.time_to_frames(span, sr=sr, hop_length=HOP)), len(env) - max(fa, fb))
    if n < 8:
        return None, None
    x, y = env[fa:fa + n] - env[fa:fa + n].mean(), env[fb:fb + n] - env[fb:fb + n].mean()
    max_lag = int(librosa.time_to_frames(0.1, sr=sr, hop_length=HOP))
    pair = lambda k: (x[max(0, k):n + min(0, k)], y[max(0, -k):n - max(0, k)])
    best = max(range(-max_lag, max_lag + 1), key=lambda k: float(np.dot(*pair(k))))
    corr = np.corrcoef(*pair(best))[0, 1]
    return round(best * HOP / sr * 1000), round(float(np.nan_to_num(corr)), 2)


def timbre_join(mono, sr, a, b, span):
    """How alike the music sounds right after a and right after b (chroma and MFCC cosine, 0 to 1)."""
    def features(start):
        seg = mono[int(start * sr):int((start + span) * sr)]
        if len(seg) < sr * 0.2:
            return None
        return (librosa.feature.chroma_cqt(y=seg, sr=sr, hop_length=512).mean(axis=1),
                librosa.feature.mfcc(y=seg, sr=sr, n_mfcc=20)[1:].mean(axis=1))
    fa, fb = features(a), features(b)
    if fa is None or fb is None:
        return None
    cos = lambda x, y: float(np.dot(x, y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
    return round((cos(fa[0], fb[0]) + (cos(fa[1], fb[1]) + 1) / 2) / 2, 3)


def choose_stretch(downbeats, env, sr, start, end, crossfade, bar_s):
    """The longest stretch of whole bars inside the body whose join holds, 4-bar phrases before 2-bar ones; if none
    holds, the one with the best rhythm correlation. Returns (i_in, i_out, offset_ms, corr, holds)."""
    inside = [i for i, d in enumerate(downbeats) if start - 0.02 <= d <= end - crossfade]
    candidates = []
    for multiple in (4, 2):
        for i_in in inside:
            for i_out in inside:
                bars = i_out - i_in
                if bars >= multiple and bars % multiple == 0:
                    offset, corr = rhythm_join(env, sr, downbeats[i_in], downbeats[i_out], 2 * bar_s)
                    if corr is not None:
                        holds = abs(offset) <= MAX_OFFSET_MS and corr >= MIN_RHYTHM_CORR
                        candidates.append((holds, multiple, bars, corr, i_in, i_out, offset))
        if any(c[0] for c in candidates):
            break
    if not candidates:
        return None
    holding = [c for c in candidates if c[0]]
    best = max(holding, key=lambda c: (c[2], c[3])) if holding else max(candidates, key=lambda c: c[3])
    return best[4], best[5], best[6], best[3], best[0]


def main():
    p = argparse.ArgumentParser(description="Loops a song into a music bed of a given length, on whole bars.")
    p.add_argument("song")
    p.add_argument("--bpm", type=float, required=True)
    p.add_argument("--length", type=float, required=True, help="seconds of the bed: from where the music enters to the last frame of the video")
    p.add_argument("--out", required=True)
    p.add_argument("--crossfade", type=float, default=0.3)
    p.add_argument("--fade", type=float, default=2, help="final fade in seconds (about 3 if the piece loops)")
    p.add_argument("--beats-per-bar", type=int, default=4)
    a = p.parse_args()
    if not os.path.isfile(a.song):
        p.error("song not found: %s" % a.song)
    if a.bpm <= 0 or a.length <= 0 or a.crossfade < 0 or a.fade < 0 or a.beats_per_bar < 1:
        p.error("--bpm and --length must be positive, --crossfade and --fade zero or more, --beats-per-bar 1 or more")
    if os.path.exists(a.out) and os.path.samefile(a.out, a.song):
        p.error("--out is the song itself: the bed goes to a new file and the song stays as is")
    if os.path.dirname(a.out):
        os.makedirs(os.path.dirname(a.out), exist_ok=True)

    audio, sr = sf.read(a.song, always_2d=True, dtype="float32")
    mono = librosa.resample(audio.mean(axis=1), orig_sr=sr, target_sr=ANALYSIS_SR)
    start, end = body_bounds(mono, ANALYSIS_SR)
    downbeats, tempo = bar_grid(mono, ANALYSIS_SR, a.bpm, a.beats_per_bar)
    onsets = librosa.onset.onset_detect(y=mono, sr=ANALYSIS_SR, hop_length=HOP, units="time", backtrack=True)
    downbeats = snap(downbeats, onsets)
    env = librosa.onset.onset_strength(y=mono, sr=ANALYSIS_SR, hop_length=HOP)
    bar_s = 60.0 * a.beats_per_bar / tempo
    picked = choose_stretch(downbeats, env, ANALYSIS_SR, max(start, 0.0), end, a.crossfade, bar_s)
    if picked is None:
        print(json.dumps({"error": "the body holds less than two whole bars between its start and its end",
                          "body_start_s": round(start, 2), "body_end_s": round(end, 2)}))
        sys.exit(1)
    i_in, i_out, offset_ms, rhythm, holds = picked
    loop_in, loop_out = float(downbeats[i_in]), float(downbeats[i_out])

    s_in, s_out, xf = int(loop_in * sr), int(loop_out * sr), int(a.crossfade * sr)
    xf = min(xf, len(audio) - s_out, s_out - s_in)
    ramp = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
    target = int(a.length * sr)
    pieces, total, repeats = [audio[:min(s_out, target)]], min(s_out, target), 0
    while total < target:
        joined = audio[s_out:s_out + xf] * (1 - ramp) + audio[s_in:s_in + xf] * ramp
        pieces += [joined, audio[s_in + xf:s_out]]
        total += s_out - s_in
        repeats += 1
    bed = np.concatenate(pieces)[:target]
    fade = min(int(a.fade * sr), len(bed))
    if fade:
        bed[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
    if sr != 48000:
        bed = np.stack([librosa.resample(bed[:, c], orig_sr=sr, target_sr=48000) for c in range(bed.shape[1])],
                       axis=1)
        sr = 48000
    peak = float(np.max(np.abs(bed))) if len(bed) else 0.0
    ceiling = 10 ** (-1 / 20)
    gain = ceiling / peak if peak > ceiling else 1.0
    sf.write(a.out, bed * gain, sr, subtype="PCM_24")

    print(json.dumps({
        "out": a.out, "length_s": round(len(bed) / sr, 2), "tempo_bpm": round(tempo, 1),
        "body_start_s": round(start, 2), "body_end_s": round(end, 2),
        "loop_in_s": round(loop_in, 3), "loop_out_s": round(loop_out, 3), "bars": i_out - i_in,
        "stretch_s": round(loop_out - loop_in, 3), "repeats": repeats, "crossfade_s": round(xf / sr, 3),
        "join_ok": holds, "join_offset_ms": offset_ms, "join_rhythm_corr": rhythm,
        "join_timbre": timbre_join(mono, ANALYSIS_SR, loop_in, loop_out, min(bar_s, 2.0)),
        "gain_db": round(20 * np.log10(gain), 2),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
