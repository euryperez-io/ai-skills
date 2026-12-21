# Cut master

HyperFrames receives the recording already cut: `clip.mp4`, with `cut.json` next to it. The layer map timings are expressed on that cut clip. `build-cut.py` writes both, from the takes flow of a recording by sentences or from a cut list, and `verify-cut.py` measures them:

```bash
# recording by sentences chosen with analyze-video's takes flow: the chosen take of each row of edit/takes/sentences.json
python3 <skill-dir>/scripts/build-cut.py master social/<piece> --vf "scale=1296:2304:flags=lanczos"
# a cut list (a single take, or sentences from several clips) and the words.json of each file
python3 <skill-dir>/scripts/build-cut.py single social/<piece> social/<piece>/edit/cuts.json \
  --vf "scale=1296:2304:flags=lanczos" --words social/<piece>/edit/analysis/<take>/words.json
python3 <skill-dir>/scripts/build-cut.py single social/<piece> social/<piece>/edit/cuts.json \
  --vf "scale=1296:2304:flags=lanczos" --analysis-dir social/<piece>/edit/analysis     # several files
uv run -q --python 3.11 --with numpy --with silero-vad --with onnxruntime python <skill-dir>/scripts/verify-cut.py social/<piece>/edit/project
```

A cut list is a JSON with the file name in `source/recording/` and the segments in order, in seconds of the original; a segment that comes from another file names it, and then `--analysis-dir` finds the `words.json` of each file in `<dir>/<file name without extension>/`:

```json
{"file": "<take>.mov",
 "segments": [{"start": 0.42, "end": 3.10, "sentence": "..."},
              {"file": "<other clip>.mov", "start": 3.62, "end": 7.90, "sentence": "..."}]}
```

The first segment starts 0.4 s before its first word, on the take's own image while the face is still, so the first syllable lands at least 0.4 s after frame 0 ("Cut" in `SKILL.md`). When the take has no still image that long, `--hold-start <seconds>` holds the first frame in silence for the time missing; `cut.json` records it as `hold`, the one still image `verify-cut.py` accepts. `build-cut.py` warns when the first word lands under 0.4 s.

`cut.json` names its master (`"master": "clip.mp4"`) and holds, for each segment: the instant of the image change (`cut`), the cut of the take (`start`, `end`), the voice (`voice_start`, `voice_end`), the pause after it, the source range (`source`) and the time of every word on the master. Subtitles, animations, sounds and every other video of the piece are computed from `cut.json`, never from measurements of an encoded file. The rules `build-cut.py` applies:

- **Between sentences, only the gap of the exact cut.** The out point of one take plus the in point of the next is the breath between sentences. No gap is added and no frame is frozen: a still image between two sentences looks like a stuck video. In a single take, the cut list removes silences on the same continuous take, so the image between sentences is always real.
- **Pauses with real image.** In a recording by sentences built from the takes flow, the silence the script asks for after a sentence is written as `"pause": s` in its row. It runs on the same take after its out point, only while the creator stays still and looking at the camera (`still_pause`, which analyze-video's `cuts.py` measures) and up to the start of the next attempt of the same clip minus 0.05 s (the attempts come from Silero VAD in `takes.json`). If that leaves less than 80 % of the pause, there is no pause: the take is cut when the voice ends and the script says so. Never frames from another take. In a single take, a pause is simply part of a segment.
- **Whole frames, computed.** Each segment lasts `round((out - in) * 30)` frames plus its pause, cut with `trim=end_frame` and the audio with `atrim` to the same duration. The duration that `ffprobe` gives for an encoded file includes AAC padding, and adding it up sentence by sentence shifts the times.
- **Fades of 8 ms in and 12 ms out** on the audio of every segment: without them, every join clicks when the wave is not at zero, and they are too short to eat a syllable.
- **No frame through an image.** Repeating or freezing a frame via PNG or JPG changes its color (YUV to RGB and back); if a frame has to be held, it is done inside the video with `tpad=stop_mode=clone`.
- **Takes from several clips.** The candidates of one sentence can come from several clips (the same sentence recorded twice, a retake in a new clip): the row keeps its `file`, and `"take_file": {"5": "<file>"}` gives the file of each take that comes from another one.
- **A segment with no words stops the build.** If the cut of a take holds no word of its transcript, the cut is wrong or the segment is silent on purpose; in the second case, give its `"voice": [start, end]`.

The framing goes in `--vf`, or per row or segment with `"vf"`. Sections that need another framing of the same takes (split view sections, the intro) are rebuilt with `build-cut.py video <project>/cut.json <dir> --vf "<framing>" [--clips 05,06]`, which cuts each segment with exactly the frames of the master and leaves it frame-aligned with its audio.

The voice-over of a visual video goes through the same script with `single --voice-only` in place of `--vf`: it takes only the audio of the recording and writes `voice.wav` and a `cut.json` whose master is `voice.wav`, with the same rules for frames, fades and words (`references/visual-video/with-voice-over.md`). `build-cut.py video` refuses that `cut.json`: it has no image.

`verify-cut.py` reads the master `cut.json` names. On `voice.wav` the frozen image check does not apply and its output says so; the clicks, the pauses and the length are measured the same. It measures what the eye misses and fails with exit code 1: three identical consecutive frames (a frozen image, also after another encode), a click at a join (largest sample jump over 2 times the normal one) and speech inside a pause (Silero VAD; a breath is not speech), plus frames and audio matching `cut.json`.

## Voice level

The voice is leveled on the master (`clip.mp4`, or `voice.wav` in a visual video with voice-over, with the same commands), before composing, so every sound is mixed against a known level:

```bash
<skill-dir>/scripts/loudness.sh clip.mp4            # in range: -16 to -14 LUFS integrated, true peak -1 dBTP or lower
<skill-dir>/scripts/loudness.sh clip.mp4 --fix      # writes clip-norm.mp4 (video copied) at -14 LUFS, true peak target -1.5 dBTP
mv clip-norm.mp4 clip.mp4
```

Cleanup is moderate and only when the recording needs it (a hum, a constant hiss); listen before and after, and skip it if the voice loses body. It goes before the normalization:

```bash
ffmpeg -i clip.mp4 -c:v copy -af "highpass=f=80,afftdn=nr=10:nf=-40" -c:a aac -b:a 256k -ar 48000 clip-clean.mp4
```

After either step, run `verify-cut.py` again: the audio still has to match `cut.json`.

## See also

- `references/hyperframes/preparing-clips.md`: the encode settings and the master size
- `references/hyperframes/speed-and-encode.md`: sections at different speeds, done in the master
- `references/visual-video/with-voice-over.md`: the cut of a visual video's voice-over
- `analyze-video/references/sentence-recording/cuts.md`: how the takes flow computes each cut and pause, when that skill is installed
