#!/usr/bin/env bash
# Transcribes the audio of a video or audio file with word times, without any paid API: mlx-whisper on an Apple Silicon
# Mac, or the command in $TRANSCRIBE_COMMAND on any system (whisper.py chooses).
# Usage: transcribe.sh <video|audio> <output_dir> [language] [vocabulary]
#   language:   Whisper language code (es, en...). Default: $WHISPER_LANGUAGE, transcription.language in
#               video-assistant.json, or "auto", which detects it.
#   vocabulary: proper names and terms that appear in the audio, comma-separated, so Whisper spells them correctly.
#               They are added to the workspace's standing list ($WHISPER_VOCABULARY or transcription.vocabulary).
# Output: transcript.txt (with times), transcript.srt, transcript.json and words.json (per-word times, for subtitles and cuts)
set -euo pipefail
if [ "$#" -lt 2 ]; then sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 1; fi
src="$1"; out="$2"; lang="${3:-}"; vocab="${4:-}"
here="$(cd "$(dirname "$0")" && pwd)"
deps="$(python3 "$here/whisper.py" --uv-args)"     # the uv dependencies of the transcription backend this computer uses
mkdir -p "$out"; out="$(cd "$out" && pwd)"
ffmpeg -v error -y -i "$src" -vn -ac 1 -ar 16000 "$out/.audio.wav"
uv run -q --python 3.11 $deps python - "$out" "$lang" "$vocab" "$here" <<'PY' 2>&1 | grep -v -E "Fetching|it/s\]|%\|"
import json, sys
out, lang, vocab, here = sys.argv[1:5]
sys.path.insert(0, here)
from whisper import transcribe, workspace
lang, vocab = lang or workspace.language(), workspace.vocabulary(vocab)
r = transcribe(f"{out}/.audio.wav", language=lang, prompt=f"Vocabulary: {vocab}." if vocab else "")
def ts(t, sep=","):
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h:02d}:{m:02d}:{t % 60:06.3f}".replace(".", sep)
segs = [s for s in r["segments"] if s["text"].strip()]
with open(f"{out}/{workspace.name('transcript.txt')}", "w") as f:
    for s in segs:
        f.write(f"[{s['start']:6.1f}-{s['end']:6.1f}] {s['text'].strip()}\n")
with open(f"{out}/{workspace.name('transcript.srt')}", "w") as f:
    for i, s in enumerate(segs, 1):
        f.write(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text'].strip()}\n\n")
with open(f"{out}/{workspace.name('transcript.json')}", "w") as f:
    json.dump([{"start": s["start"], "end": s["end"], "text": s["text"].strip()} for s in segs], f, ensure_ascii=False, indent=1)
words = [{"word": w["word"].strip(), "start": round(w["start"], 3), "end": round(w["end"], 3)} for s in segs for w in s.get("words", []) if w.get("word", "").strip()]
with open(f"{out}/{workspace.name('words.json')}", "w") as f:
    json.dump(words, f, ensure_ascii=False, indent=0)
print(f"{len(segs)} segments, {len(words)} words -> {out}/{workspace.name('transcript.txt')}, {workspace.name('words.json')}")
PY
rm -f "$out/.audio.wav"
