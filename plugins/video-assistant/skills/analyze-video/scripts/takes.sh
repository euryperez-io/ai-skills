#!/usr/bin/env bash
# Recording by sentences: splits each repetition in every file by its silences and transcribes each take separately.
# Silero VAD (vad.py) splits the takes by speech, not by level: a low recording or noise do not affect it,
# it discards stretches without voice and separates two repetitions said with a breath between them. A stretch whose voice
# goes on well past its last transcribed word, or whose text repeats a sentence, holds repetitions said less than 0.6 s
# apart: it is split again with a 0.25 s gap and each part is transcribed on its own.
# Usage: takes.sh <folder_or_video> <output_dir> [language] [vocabulary]
#   language and vocabulary work as in transcribe.sh ($WHISPER_LANGUAGE, $WHISPER_VOCABULARY, $TRANSCRIBE_COMMAND).
# Output: takes.md (table file | take | time | duration | text) and takes.json (with word times relative to the clip and
# the language of each take), with the takes numbered across all the files. Transcribing take by take keeps Whisper from
# merging repetitions or inventing text in silences.
set -euo pipefail
if [ "$#" -lt 2 ]; then sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 1; fi
src="$1"; out="$2"; lang="${3:-${WHISPER_LANGUAGE:-auto}}"; vocab="${4:-}"
base="${WHISPER_VOCABULARY:-}"
vocab="$base${base:+${vocab:+, }}$vocab"
here="$(cd "$(dirname "$0")" && pwd)"
deps="$(python3 "$here/whisper.py" --uv-args)"     # the uv dependencies of the transcription backend this computer uses
mkdir -p "$out"; out="$(cd "$out" && pwd)"
uv run -q --python 3.11 $deps --with silero-vad --with onnxruntime python - "$src" "$out" "$lang" "$vocab" "$here" <<'PY' 2>&1 | grep -v -E "Fetching|it/s\]|%\|"
import glob, json, os, re, subprocess, sys, unicodedata
src, out, lang, vocab, here = sys.argv[1:6]
sys.path.insert(0, here)
import numpy as np
from vad import speech_segments
from whisper import transcribe, workspace
MEDIA = (".mp4", ".mov", ".m4v", ".m4a", ".wav", ".mp3")
files = sorted(f for f in glob.glob(os.path.join(src, "*")) if f.lower().endswith(MEDIA)) if os.path.isdir(src) else [src]
MIN_VOICE, BEFORE, AFTER = 0.35, 0.25, 0.15   # minimum speech stretch and air before and after each take (s)
NO_VOICE = "(no voice or noise)"               # read by choose-takes.py

def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))

def voice_stretches(f, d, a=0.0, b=None, min_silence=0.6):
    """Speech stretches of the clip (or of its a-b span), in seconds of the clip."""
    span = ["-ss", f"{a:.2f}", "-to", f"{b:.2f}"] if b else []
    raw = subprocess.run(["ffmpeg", "-v", "error", *span, "-i", f, "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    return [(a + x, min(a + z, d)) for x, z in speech_segments(y, min_silence=min_silence) if z - x > MIN_VOICE]

# Common filler phrases Whisper invents in silences.
fillers = ["amara.org", "subscribe to", "thanks for watching", "subtitles by"]
fillers.extend(workspace.CONFIG.get("fillerPhrases", []))
HALLUCINATIONS = re.compile("|".join(re.escape(t) for t in fillers if t.strip()), re.I)
VOCAB_TAIL = ", ".join(vocab.split(", ")[-3:]) if vocab else None
# Whisper language codes written in the Latin alphabet. In them, a segment with letters of another script is invented
# text; in every other language (Greek, Cyrillic, Arabic, Hindi, CJK...) the script says nothing and is not checked.
LATIN_SCRIPT = set("""af az bs br ca cs cy da de en es et eu fi fo fr gl ha haw hr ht hu id is it jw la lb ln lt lv mg mi
ms mt nl nn no oc pl pt ro sk sl sn so sq su sv sw tk tl tr vi yo""".split())

def foreign_script(t, language):
    """True if the take's language uses the Latin alphabet and t has a letter of another script. Digits, punctuation
    and symbols (a currency sign, an ellipsis, a curly apostrophe) are not letters and never count."""
    return language in LATIN_SCRIPT and any(c.isalpha() and "LATIN" not in unicodedata.name(c, "") for c in t)

def real_voice(seg, language):
    # Whisper invents text in stretches without voice: low confidence, loops, prompt echo, YouTube filler phrases
    # or another alphabet in a Latin-script language
    t = seg["text"].strip()
    return not (seg.get("no_speech_prob", 0) > 0.5 and seg.get("avg_logprob", 0) < -0.5
                or seg.get("compression_ratio", 0) > 2.4 or seg.get("avg_logprob", 0) < -1.0
                or "Vocabulary" in t or (VOCAB_TAIL and VOCAB_TAIL in t)
                or HALLUCINATIONS.search(t) or foreign_script(t, language))

res, wav = [], os.path.join(out, ".take.wav")

def transcribe_take(f, d, a, b):
    a0 = max(0, a - BEFORE)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a0:.2f}", "-to", f"{min(d, b + AFTER):.2f}", "-i", f,
                    "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
    r = transcribe(wav, language=lang, prompt=f"Vocabulary: {vocab}." if vocab else "")
    language = r.get("language") if lang == "auto" else lang     # the requested language, or the one Whisper detected
    segs = [s for s in r["segments"] if s["text"].strip() and real_voice(s, language)]
    txt = " ".join(s["text"].strip() for s in segs).strip()
    words = [{"word": w["word"].strip(), "start": round(a0 + w["start"], 3), "end": round(a0 + w["end"], 3)}
             for s in segs for w in s.get("words", []) if w.get("word", "").strip()]
    take = {"file": os.path.basename(f), "take": 0, "start": round(a, 2), "end": round(b, 2), "text": txt or NO_VOICE, "words": words}
    if language: take["language"] = language                    # audit-cuts.py transcribes the cut in it
    return take

def several_repetitions(t):
    # Repetitions said with less than 0.6 s between them come out as one stretch, and Whisper often transcribes only
    # the first: the voice goes on well after its last word, or the same sentence appears twice in the text
    if not t["words"]: return False
    sentences = [x.strip().lower() for x in re.split(r"(?<=[.?!])\s+", t["text"]) if x.strip()]
    return t["end"] - t["words"][-1]["end"] > 0.9 or len(sentences) != len(set(sentences))

n = 0                                          # numbered across the whole recording: a sentence's takes can come
for f in files:                                # from any file without two of them sharing a number
    d = dur(f)
    for a, b in voice_stretches(f, d):
        t = transcribe_take(f, d, a, b)
        # the finer gap is only used inside such a stretch: from the start it would cut sentences at their inner pauses
        parts = voice_stretches(f, d, a, b, min_silence=0.25) if several_repetitions(t) else []
        for t in ([transcribe_take(f, d, x, z) for x, z in parts] if len(parts) > 1 else [t]):
            n += 1; t["take"] = n; res.append(t)
            print(f"{t['file']} take {n} {t['start']:.1f}-{t['end']:.1f}: {t['text']}", flush=True)
if os.path.exists(wav): os.remove(wav)
json.dump(res, open(os.path.join(out, workspace.name("takes.json")), "w"), ensure_ascii=False, indent=1)
with open(os.path.join(out, workspace.name("takes.md")), "w") as o:
    o.write("# Takes per clip\n\n| File | Take | Time | Duration | Text (Whisper) |\n|---|---|---|---|---|\n")
    for x in res:
        o.write(f"| {x['file']} | {x['take']} | {x['start']}-{x['end']} s | {x['end'] - x['start']:.1f} s | {x['text']} |\n")
print(f"{len(res)} takes -> {out}/{workspace.name('takes.md')}, {workspace.name('takes.json')}")
PY
rm -f "$out/.take.wav"
