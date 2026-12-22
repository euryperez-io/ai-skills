#!/usr/bin/env python3
"""Independent audit of every take cut in sentences.json: checks that nothing is missing and nothing is left over at both edges.

Usage: uv run -q --python 3.11 $(python3 whisper.py --uv-args) --with silero-vad --with onnxruntime \
         python audit-cuts.py <recording_dir> <takes_dir> [--rows 02,03] [--chosen-only]
It does not trust the cut cuts.py computed: it measures the audio around each edge again.
- Missing: at the in or out point the sound is still more than 15 dB over the room noise (lower than that it is a sound
  at the level of the room: a faint aspiration or a breath, 30 dB under the voice) and goes on for 40 ms or more outside
  the cut, next to speech (Silero). The cut goes through a syllable, unless the take is marked as cut out of continuous
  speech ("glued_start", "glued_end" in takes.json) and the cut sits in the valley between the two words.
- Leftover: more than 0.15 s inside the cut before the first sound or after the last one, more than 0.28 s after the last
  speech, or more than 0.2 s of sound without speech at either end (a breath, a click). Endings held on purpose (an end
  gesture, "hold", "manual_out") are not measured after the voice.
- Last syllable left out: a sound of 60 to 250 ms with speech in it (Silero) that starts within 100 ms past the out
  point, after the silence of a plosive closure. Whisper completes the word by itself and would not notice it.
- Text: Whisper on the exact cut must start and end on the take's own first and last word; a missing or extra word at
  either edge fails. It transcribes in the take's language from takes.json, else the workspace's (video_context.language).
--rows limits the audit to those clips; --chosen-only audits only the chosen take of each row (or its favorite).
Writes "audit" in each audited row of sentences.json ({"Take N": "OK" or the problems with their times}; the takes it
does not audit keep their earlier result) and prints a table. Exit code 1 if any audited take fails. choose-takes.py does not build the page while a cut is unaudited or failing.
"""
import json, os, re, subprocess, sys, unicodedata
import video_context as workspace

if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"): sys.exit(__doc__)
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vad import speech_prob, room_noise
from whisper import transcribe

SR = 16000
AFTER_VOICE_MAX = 0.28     # s from the last speech Silero hears to the out point: the decay of the last syllable plus its air
rec, tdir = sys.argv[1:3]
only_rows = set(sys.argv[sys.argv.index("--rows") + 1].split(",")) if "--rows" in sys.argv else None
chosen_only = "--chosen-only" in sys.argv
sj = os.path.join(tdir, workspace.name("sentences.json"))
sentences = json.load(open(sj))
workspace.check_choices(sentences, "takes")
TAKES = {(x["file"], x["take"]): x for x in json.load(open(os.path.join(tdir, "..", workspace.name("analysis"), workspace.name("takes.json"))))}
DEFAULT_LANGUAGE = workspace.language()

def take_file(row, k):
    """File of take k of a row: the row's own, or the one "take_file" gives for that take (the takes of one sentence can
    come from several clips)."""
    return row.get("take_file", {}).get(str(k), row["file"])

def audio(f, a, b):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, a):.3f}", "-to", f"{b:.3f}", "-i", f, "-map", "0:a:0", "-ac", "1",
                          "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def norm(w):
    """A word without case, accents or punctuation, in any script."""
    w = "".join(c for c in unicodedata.normalize("NFKD", w.lower()) if not unicodedata.combining(c))
    return re.sub(r"[\W_]", "", w)

def heard_words(y, language):
    if len(y) < SR * 0.2: return []
    r = transcribe(y, language=language)
    return [w for s in r["segments"] for w in s.get("words", [])]

def same_word(x, y):
    """Whisper spells the same sound in several ways (a word split in two, a brand name or an acronym spelled another way)."""
    return x == y or (min(len(x), len(y)) >= 4 and (x.endswith(y) or y.endswith(x) or x[:4] == y[:4])) \
        or (len(x) == len(y) >= 3 and x[:-1] == y[:-1])

failures, FLOORS = 0, {}
for row in sentences:
    if only_rows and str(row["clip"]) not in only_rows: continue
    # the takes it does not audit keep their result; cuts.py clears it whenever it recomputes the row
    row["audit"] = {k: v for k, v in row.get("audit", {}).items() if k in row.get("cuts", {})}
    for lab, (a, b) in row.get("cuts", {}).items():
        if chosen_only and lab != row.get("chosen", row.get("favorite")): continue
        ks = [int(k) for k in lab.split()[1].split("+")]
        A = take_file(row, ks[0]); src = os.path.join(rec, A)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                                   capture_output=True, text=True).stdout)
        x0t, x1t = TAKES[(A, ks[0])], TAKES[(A, ks[-1])]
        # the take's own words (each take can say its own version of the sentence)
        expected = [norm(w["word"]) for k in ks for w in TAKES[(A, k)]["words"] if norm(w["word"])]
        lo, hi = x0t.get("min_start", 0.0), x1t.get("max_end", dur)        # never measure across into a joined neighbouring clip
        gesture = row.get("final", {}).get(lab, {}).get("end_gesture", False)
        a0 = max(lo, a - 1.0); y = audio(src, a0, min(hi + 0.04, b + 1.0))
        n = len(y) // 80                                                   # 5 ms windows
        rms = np.sqrt(np.mean(y[: n * 80].reshape(n, 80) ** 2, axis=1)) + 1e-9
        db = 20 * np.log10(rms); t = a0 + np.arange(n) * 0.005 + 0.0025
        floor = FLOORS.setdefault(src, room_noise(src)); sound = db > floor + 12        # room noise of the whole clip
        speech = speech_prob(y, t - a0) >= 0.5
        def zone(x0, x1): return (t >= x0) & (t < x1)
        problems = []
        held = gesture or row.get("hold") or lab in row.get("manual_out", {})         # endings held on purpose
        for name, x in (("in point", a), ("out point", b)):
            if x >= hi - 0.01 or x <= lo + 0.01: continue                          # the clip itself ends or starts here
            at = db[np.argmin(np.abs(t - x))]
            outside = zone(x, x + 0.25) if name == "out point" else zone(x - 0.25, x)
            side = db[outside] if name == "out point" else db[outside][::-1]      # walking away from the cut
            goes_on = int(np.argmax(side <= floor + 10)) if (side <= floor + 10).any() else len(side)
            if at > floor + 15 and goes_on * 0.005 >= 0.04 and speech[zone(x - 0.1, x + 0.1)].any():
                # sound goes on past the cut: right only in the valley between two words said without a pause (only a take
                # marked as cut out of continuous speech has such a joint; inside a word, a consonant looks the same)
                glued = x1t.get("glued_end") if name == "out point" else x0t.get("glued_start")
                if glued:
                    smooth = np.convolve(db, np.ones(5) / 5, "same")
                    if smooth[np.argmin(np.abs(t - x))] > smooth[zone(x - 0.03, x + 0.03)].min() + 6:
                        problems.append(f"{name} at {x:.2f}: glued take and the cut is not at a low point of the joint")
                else:
                    lost = "the tail of the last syllable is left out" if name == "out point" else "the attack of the first syllable is left out"
                    problems.append(f"{name} at {x:.2f} cuts inside a sound: {lost} ({goes_on * 5} ms more, {at - floor:.0f} dB over the noise)")
        # a weak last syllable after a plosive closure: a sound of 60 to 250 ms that starts within 100 ms past the out
        # point, where Silero hears speech
        if b < hi - 0.01 and not held and not x1t.get("glued_end"):
            after = np.convolve(db, np.ones(5) / 5, "same")[zone(b, b + 0.4)] > floor + 10
            if after[:20].any():
                j0 = int(np.argmax(after)); j1 = j0 + (int(np.argmin(after[j0:])) if not after[j0:].all() else len(after) - j0)
                if 12 <= j1 - j0 <= 50 and speech[zone(b, b + 0.4)][j0:j1].mean() >= 0.5 and db[zone(b, b + 0.4)][j0:j1].max() > floor + 18:
                    problems.append(f"a sound of {(j1 - j0) * 5} ms that starts {j0 * 5} ms after the out point is left out (a last syllable after a plosive?)")
        inside = zone(a, b)
        sounding = t[inside & sound]
        if len(sounding):
            if sounding[0] - a > 0.15: problems.append(f"{sounding[0] - a:.2f} s left over before the voice")
            if b - sounding[-1] > 0.15 and not held: problems.append(f"{b - sounding[-1]:.2f} s left over after the voice")
        voiced = sound & speech
        if voiced[inside].any():
            iv = t[inside & voiced]; v0, v1 = iv[0], iv[-1]
            if b - v1 > AFTER_VOICE_MAX and not held: problems.append(f"left over: the cut goes on {b - v1:.2f} s after the last speech")
            # sound without speech before the first word or after the last one: a breath, a click, the mouth opening
            for name, s0, s1 in (("before the voice", a, v0), ("after the voice", v1, b)):
                if name == "after the voice" and held: continue
                if s1 - s0 > 0.2 and sound[zone(s0, s1)].mean() > 0.6:
                    problems.append(f"{s1 - s0:.2f} s of sound left over {name} ({s0:.2f} to {s1:.2f})")
        language = x0t.get("language") or DEFAULT_LANGUAGE
        said = [norm(w["word"]) for w in heard_words(audio(src, a, b), language) if norm(w["word"])]
        if said and expected:
            if not same_word(said[-1], expected[-1]) and expected[-1] not in said[-2:]:
                problems.append(f"ends on \"{said[-1]}\" and the take ends on \"{expected[-1]}\"")
            if not same_word(said[0], expected[0]) and expected[0] not in said[:2]:
                problems.append(f"starts on \"{said[0]}\" and the take starts on \"{expected[0]}\"")
        elif expected:
            problems.append("Whisper hears no voice in the cut")
        row["audit"][lab] = "OK" if not problems else "; ".join(problems)
        failures += bool(problems)
        print(f"{row['clip']:>4} {lab:<8} {a:7.2f}-{b:7.2f}  {'OK' if not problems else ' | '.join(problems)}  [{' '.join(said)}]", flush=True)
json.dump(sentences, open(sj, "w"), ensure_ascii=False, indent=1)
print(f"Takes with problems: {failures}")
sys.exit(1 if failures else 0)
