#!/usr/bin/env python3
"""Exact in and out cut of each candidate take, so the face is not seen changing.

Usage: uv run -q --python 3.11 --with numpy --with "opencv-python-headless<5" --with silero-vad --with onnxruntime python cuts.py <recording_dir> <takes_dir> [x0,y0,x1,y1]
Reads <takes_dir>/sentences.json and ../analysis/takes.json. Writes in each row "cuts": {"Take N": [in, out]}
and "voice": {"Take N": [start, end]} (the measured voice edges), in seconds of the original clip, and "face": [x0, y0, x1, y1]
(the face area used in the row's file, in fractions of the frame). choose-takes.py cuts the proxies with those times,
check-cuts.py crops its sheets to that face and edit-short-video/scripts/build-cut.py, when that skill is installed,
assembles the master with the cuts.
The face is detected automatically in each clip (OpenCV, from the eyebrows to the chin), in a vertical, horizontal or square
frame; the optional last argument fixes it in fractions of the frame if detection fails.

How it decides:
- The voice is measured with energy in 10 ms windows (more precise than Whisper's word times), and Silero VAD
  decides which sound stretches are speech: a breath or a mouth click before speaking does not move the in point earlier.
  Anchored to the first and the last word: whatever sounds afterwards (a laugh, a comment) does not come in. From there
  each edge follows the sound until it dies out into the room noise of the whole clip, so the attack of the first syllable
  and the decay of the last one (the vowel fading, a final "s", the release of a final "k") come in whole (see vad.py).
- A take marked in takes.json with "glued_end" or "glued_start" was cut out of continuous speech (the next word follows
  with no pause): that edge is the joint between the two words (see vad.py), with no margin when there is no silence
  there. A row's takes can come from several files ("take_file": {"N": file}); a take whose file was made by joining
  clips carries "min_start" and "max_end" in takes.json, and its cut never crosses into the neighbouring clip.
- The face is measured frame by frame: mean difference between frames inside the face area.
  A peak above 1.3 times the typical movement while speaking is a face change
  (opening the mouth before speaking, raising the eyebrows, relaxing the expression, looking away).
- Every search after the voice stops 0.05 s before the next take of the same file starts.
- Cuts are tight: no air beyond what the breath between sentences needs.
- In point: between 0.05 and 0.02 s before the voice, after the last face change in that stretch.
- The end of the voice is its audible end: the last syllable whole, including a final "s", whose soft hiss the energy
  threshold misses (see gaze.py).
- Out point: 0.04 s after the audible end (0.02 s if the sentence's "intonation" is "open" and it continues in the next one). Any
  expression once the sentence is over is not shown: a face change, the mouth leaving the shape of the last syllable
  (closing, pressing, smiling), the eyes moving or the body leaning, searched up to 0.25 s after the voice (0.12 s if
  "open") (gaze.py: eye and mouth bands stabilized on the face, whole frame). The cut goes before the first one, even if that trims the tail of
  the final consonant; the floor is the end of the voice plus one frame. If the eyes move before the last syllable ends,
  the word stays whole and the take is marked: it loses against a similar take that keeps its eyes still. The air of one
  take's out point plus the next take's in point is the whole breath between sentences: the edit adds no gap.
- A row with "hold": s holds the shot s seconds after the voice in all its takes, for a reaction the script
  asks for (a face of amazement after the hook): that reaction is content and is not cut like a face change.
- A row with "pause": s is a silence the script asks for (after a punchline, before the payoff), which the edit makes by
  letting the take run past its out point. Here it is measured how long each take stays still and looking at the camera
  after its out point ("final": {"Take N": {"still_pause": s}}), up to the first jump of the frame or the eyes. A take
  that holds at least 80 % of the pause has it; the others have no pause. If the favorite does not hold it and another
  take with the same text does, that one becomes the favorite; if none does, the row gets a "warning".
- Among takes whose voice score is close to the favorite's ("score" within 0.5, from score-takes.py), one that keeps its
  eyes still at the end beats one that moves them ("eyes_move_before_end"). The favorite only changes by these two
  reasons, and "reason" says which one. "reason" and "warning" are text for the user: their phrases are the
  "reason_..." and "warning_..." texts of labels.py, or of <takes_dir>/labels.json.
- A row with "manual_in": {"Take N": s} sets that in point by hand, when the audit shows the computed one is wrong and
  the cause is the material (a word boundary Whisper misplaces next to a short pause); it is kept when recomputing.
- A row with "manual_out": {"Take N": s} sets that out point by hand (for example, to hold the shot on a visual
  punchline while the face stays still); it is kept when recomputing.
- End gesture: a closing gesture that collapses the image detail (a hand covering the lens to cut to black) is content,
  so the changes after the voice are not cut out. Its out point is where the detail collapses after the voice: the frame
  with the least detail in the 0.4 s after the detail first falls under a quarter of its level while speaking, plus three
  frames. In the last row it is detected in each take ("final": {"Take N": {"end_gesture": true}}); "end_gesture": true
  or false in a row forces it, and it is the only way to get it in a row that is not the last. When it is forced and the
  detail never collapses, the script says so: set the out point with "manual_out".
- Every new cut has to pass audit-cuts.py before anyone sees it: this script clears the row's "audit".
"""
import json, os, subprocess, sys
import video_context as workspace

if len(sys.argv) < 3: sys.exit(__doc__)
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vad import voice_edges, room_noise
from gaze import Gaze, audible_end, frame_size, _fps
from labels import label, load, take_name
rec, tdir = sys.argv[1:3]
load(tdir)
SHORT = 108                                      # short side of the frames where movement is measured, px
import cv2
FIXED_ZONE = tuple(map(float, sys.argv[3].split(","))) if len(sys.argv) > 3 else None
CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")   # OpenCV 4; version 5 does not ship it

def face_zone(f, t):
    """Face box (fractions of the frame) at frame t, with margin for eyebrows and chin."""
    if FIXED_ZONE: return FIXED_ZONE
    X, Y = frame_size(f, SHORT * 4)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", f, "-frames:v", "1", "-vf", f"scale={X}:{Y},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    img = np.frombuffer(raw, np.uint8).reshape(Y, X)
    faces = CASCADE.detectMultiScale(img, 1.1, 5, minSize=(SHORT // 2, SHORT // 2))
    if not len(faces):
        print(f"  {os.path.basename(f)}: no face detected, using the center of the frame; pass x0,y0,x1,y1 if the face is elsewhere", flush=True)
        return (0.3, 0.2, 0.7, 0.55)
    x, y, w, h = max(faces, key=lambda c: c[2] * c[3])
    return (max(0, (x - 0.1 * w) / X), max(0, (y - 0.05 * h) / Y), min(1, (x + 1.1 * w) / X), min(1, (y + 1.15 * h) / Y))
sj = os.path.join(tdir, workspace.name("sentences.json"))
sentences = json.load(open(sj))
workspace.check_choices(sentences, "takes")
T = {(x["file"], x["take"]): x for x in json.load(open(os.path.join(tdir, "..", workspace.name("analysis"), workspace.name("takes.json"))))}
BEFORE = (0.05, 0.02)                            # margin before the voice (maximum, minimum), s
AFTER = {"closed": (0.04, 0.25), "open": (0.02, 0.12)}   # after the audible end: (air of the cut, window where a change is searched)
PLOSIVES = tuple("ptkcqbdg")                     # last letters of a word that ends in a plosive (Latin-script spelling)
FLOORS = {}                                      # room noise of each file, in dB

def take_file(row, k):
    """File of take k of a row: the row's own, or the one "take_file" gives for that take (the takes of one sentence can
    come from several clips)."""
    return row.get("take_file", {}).get(str(k), row["file"])

def floor_of(f):
    return FLOORS.setdefault(f, room_noise(f))

def voice(f, a, b, w0, w1, w0e, glued, plosive):
    """Start and end of the voice near Whisper's first (w0) and last (w1) word."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", f, "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return voice_edges(np.frombuffer(raw, np.int16).astype(np.float32) / 32768, a, w0, w1, w0e, glued, plosive, floor_of(f))

def silence(f, a, b):
    """True when the audio between a and b stays within 10 dB of the room noise of the clip."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, a - 0.5):.3f}", "-to", f"{b + 0.5:.3f}", "-i", f, "-vn", "-ac", "1",
                          "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    n = len(y) // 160
    db = 20 * np.log10(np.sqrt(np.mean(y[: n * 160].reshape(n, 160) ** 2, axis=1)) + 1e-9)
    t = max(0, a - 0.5) + np.arange(n) * 0.01
    inside = db[(t >= a) & (t < b)]
    return bool(len(inside) and inside.max() <= floor_of(f) + 10)

def movement(f, a, b, zone):
    """Face movement and frame detail at the clip's own frame rate (resampling repeats frames, which measure zero)."""
    x0, y0, x1, y1 = zone
    W, H = frame_size(f, SHORT)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", f, "-an",
                          "-vf", f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(float)
    face = v[:, int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)]
    m = np.r_[0, np.abs(np.diff(face, axis=0)).mean(axis=(1, 2))]
    detail = np.abs(np.diff(v, axis=2)).mean(axis=(1, 2))         # frame edges: the end gesture is found where they collapse
    return a + np.arange(len(m)) / _fps(f), m, detail

def choose_favorite(row):
    """Adjusts the favorite with what only the image tells: a pause held still and eyes still at the end."""
    fav = row.get("favorite")
    row.pop("warning", None)
    if row.get("favorite_locked") or fav not in row["final"]: return
    met, ends = row.get("metrics", {}), row["final"]
    pts = lambda k: met.get(k, {}).get("score", -99)
    text = lambda k: met.get(k, {}).get("text", 1)
    cand = [k for k in ends if text(k) >= min(0.97, text(fav))]
    warnings, reason = [], None
    pause = row.get("pause")
    if pause:
        held = [k for k in cand if ends[k].get("still_pause", 0) >= 0.8 * pause]
        if not held: warnings.append(label("warning_no_pause"))
        else:
            cand = held
            if fav not in held: fav, reason = max(held, key=pts), label("reason_holds_pause")
    if ends[fav]["eyes_move_before_end"]:
        still = [k for k in cand if not ends[k]["eyes_move_before_end"] and pts(k) >= pts(fav) - 0.5]
        if still: fav, reason = max(still, key=pts), label("reason_still_eyes")
        elif all(ends[k]["eyes_move_before_end"] for k in cand):
            warnings.append(label("warning_eyes_all"))
        else: warnings.append(label("warning_eyes_favorite", take=take_name(fav)))
    if reason and fav != row["favorite"]:
        row["reason"] = label("reason_by_voice", reason=reason, take=take_name(row["favorite"]))
        row["favorite"] = fav
    if warnings: row["warning"] = "; ".join(warnings)


zones = {}
for row in sentences:
    cuts, edges, final = {}, {}, {}
    for tk in row["takes"]:
        ks = tk if isinstance(tk, list) else [tk]
        lab = "Take " + "+".join(map(str, ks))
        A = take_file(row, ks[0])
        f = os.path.join(rec, A)
        x0, x1 = T[(A, ks[0])], T[(A, ks[-1])]
        a, b = x0["start"], x1["end"]
        words = [p for k in ks for p in T[(A, k)]["words"]]
        last_word = words[-1]["word"].strip(" .,;:!?\"')»”’").lower()
        v_start, v_end = voice(f, max(0, a - 0.3), b + 0.3, words[0]["start"], words[-1]["end"], words[0]["end"],
                               (bool(x0.get("glued_start")), bool(x1.get("glued_end"))), last_word[-1:] in PLOSIVES)
        if A not in zones: zones[A] = face_zone(f, (v_start + v_end) / 2)
        zone = zones[A]
        # The next take of the same file bounds every search after the voice
        nxt = [x["start"] for x in T.values() if x["file"] == A and x["start"] > v_end]
        limit = min(nxt) - 0.05 if nxt else v_end + 1.5
        t, m, detail = movement(f, max(0, v_start - 0.8), min(v_end + 1.5, limit), zone)
        frame = 1 / _fps(f)
        # End gesture: after the voice and before the next take, the image detail collapses (under a quarter of the detail
        # it had while speaking, as when a hand covers the lens). In the last row it is the ending of the video and is
        # detected without being marked; in any other row it only counts with "end_gesture": true
        base_detail = np.median(detail[(t >= v_start) & (t <= v_end)])
        collapses = bool(((t > v_end) & (t <= limit) & (detail < 0.25 * base_detail)).any())
        gesture = bool(row["end_gesture"]) if "end_gesture" in row else (row is sentences[-1] and collapses)
        audible = audible_end(f, v_end)
        speaking = m[(t >= v_start) & (t <= v_end)]
        threshold = 1.3 * (np.median(speaking) if len(speaking) else m.mean())
        # In point: after the last face change before the voice, no later than 0.02 s before the voice
        prior = t[(t >= v_start - BEFORE[0]) & (t < v_start - BEFORE[1]) & (m > threshold)]
        cut_in = min(prior[-1] + frame, v_start - BEFORE[1]) if len(prior) else v_start - BEFORE[0]
        # Out point: tight, just after the audible end; any change after the voice (face, mouth, eyes, body) is cut out,
        # even if that trims the tail of the final consonant; never before the end of the voice plus one frame
        air, window = AFTER[row.get("intonation", "closed")]
        floor = v_end + frame
        cut_out = audible + air
        later = t[(t > v_end) & (t <= audible + window) & (m > threshold)]
        if len(later): cut_out = min(cut_out, max(later[0] - frame, floor))
        final[lab] = {"eyes_move_before_end": False}
        if not gesture and not row.get("hold"):
            pause = row.get("pause", 0)
            gz = Gaze(f, max(0, v_end - 1.2), audible + window + pause + 0.15, audible)
            s = gz.first_jump(audible, v_start, v_end, audible + window)              # the eyes move or the body leans
            if s is not None: cut_out = min(cut_out, max(s - frame, floor))
            s = gz.mouth_change(v_end)                                        # the mouth leaves the last syllable's shape
            if s is not None: cut_out = min(cut_out, max(s, floor))
            # the eyes move before the last syllable ends: the word stays whole and the take is marked
            r0 = max(v_start, v_end - 0.25)
            final[lab]["eyes_move_before_end"] = gz.first_jump(r0, v_start, r0, v_end) is not None
            if pause:
                # stillness after the out point, where the pause will run
                s = gz.first_jump(audible, v_start, cut_out, cut_out + pause)
                final[lab]["still_pause"] = round(max(0, (s - frame if s is not None else cut_out + pause) - cut_out), 2)
        final[lab]["end_gesture"] = gesture
        if gesture:
            # The closing gesture is content: the take runs until the image detail collapses after the voice
            collapsed = t[(t > v_end) & (t <= limit) & (detail < 0.25 * base_detail)]
            if len(collapsed):
                # the gesture is complete on the frame with the least detail in the next 0.4 s
                win = (t >= collapsed[0]) & (t <= collapsed[0] + 0.4)
                cut_out = t[win][np.argmin(detail[win])] + 3 * frame       # three frames later: the gesture is seen complete
            else: print(f"  {row['clip']} {lab}: the end of the closing gesture was not found (the image detail never collapses); set manual_out", flush=True)
        if row.get("hold"):
            # Reaction asked for by the script after the sentence: it is content, the shot is held without looking at the
            # face change, without reaching the next take of the same clip
            cut_out = min(v_end + row["hold"], limit)
        if lab in row.get("manual_out", {}): cut_out = row["manual_out"][lab]   # manual adjustment (e.g., holding a visual punchline)
        # An edge cut out of continuous speech sits exactly on the joint between the two words: any margin would bring in
        # a piece of the neighbouring word (when a silence was found at that edge after all, the usual margins fall in it)
        if x0.get("glued_start") and not silence(f, v_start - 0.06, v_start): cut_in = v_start
        if x1.get("glued_end") and lab not in row.get("manual_out", {}) and not silence(f, v_end, v_end + 0.06): cut_out = v_end
        if lab in row.get("manual_in", {}): cut_in = row["manual_in"][lab]      # in point set by hand after measuring it
        # A take from several joined clips never crosses into the neighbouring clip
        cut_in = max(cut_in, x0.get("min_start", 0)); cut_out = min(cut_out, x1.get("max_end", cut_out))
        cuts[lab] = [round(max(0, cut_in), 3), round(cut_out, 3)]
        edges[lab] = [round(v_start, 3), round(v_end, 3)]
    row["cuts"], row["voice"], row["final"] = cuts, edges, final
    used = [take_file(row, tk[0] if isinstance(tk, list) else tk) for tk in row["takes"]]
    zone = zones.get(row["file"]) or next((zones[x] for x in used if x in zones), None)
    if zone: row["face"] = [round(float(v), 3) for v in zone]
    row.pop("audit", None)                           # new cuts have to be audited again (audit-cuts.py)
    choose_favorite(row)
    print(row["clip"], " ".join(f"{k.split()[1]}:{v[0]:.2f}-{v[1]:.2f}" for k, v in cuts.items()), flush=True)
json.dump(sentences, open(sj, "w"), ensure_ascii=False, indent=1)
