---
name: analyze-video
description: Analyze a creator's video locally, without spending tokens on the audio, to understand its content before working with it. Transcribes the audio with Whisper (locally on an Apple Silicon Mac, or through a configurable transcription command on any system), detects shot cuts and builds a contact sheet of frames. With a recording by sentences (each script sentence repeated several times, in files with any name and in any number, as the camera wrote them), it transcribes each take, assigns it to its sentence by what is said, proposes the favorite, computes and audits the exact cut of each one and serves a page where the user chooses the best take. Use whenever the user shares a video or audio file (.MOV, .mp4, .m4a...) and it is necessary to understand what it says or shows, transcribe it, get subtitles, choose frames or takes, write its caption, design its cover or edit it, even if they do not explicitly ask for a transcription.
---

# Analyze Video

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

This skill is step 7 of [the process of a piece](../../PROCESS.md) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md) without the plugin). When a piece starts, is taken up or ends a step, follow it: it says how to show the list of steps, what to ask the user for and how to keep the progress in `piece.md`.

Understand a video without watching it: what is said comes from the local transcription and what is seen, from a contact sheet. The scripts do the heavy work on the machine where the agent runs; the model reads text and looks at images.

Script paths below are relative to this skill's folder (`scripts/`, `assets/`, `references/`). Read `references/map.md` first: it says what each reference file holds and when it is read; each case below names the files it needs, and each file is read whole. Piece folders follow the workspace layout described in the plugin's `CONVENTIONS.md`.

There are three cases:

- **One video or one audio file** (a take to camera, a b-roll, an export, a voice recording): analyze it with `analyze.sh` and read the result (below).
- **A recording with repeated takes** (several repetitions of each row of the script's "For recording" table, or an unscripted recording where the same idea was said several times): follow the files of `references/sentence-recording/`, one per phase, each read when its step begins. Paths in those files: the scripts are in this skill's `scripts/` folder; `<rec>` is `social/<piece>/source/recording`, `<analysis>` is `social/<piece>/edit/analysis` and `<takes>` is `social/<piece>/edit/takes`. The files come as the camera wrote them, with any names, in any number and order and with gaps in their numbering: never ask the user to rename, sort or explain them; the transcripts say which take is which sentence, and the only question about the material is a row that no take says at all. In short: transcribe take by take (`transcribe.md`, which also says how the files come and what to report about them), assign each take to its sentence by what it says and report the map file → rows, decide what to do with the improvised material (`sentences.md`, also whenever `sentences.json` is edited by hand, with `transcribe.md` for what the map reports and the one question about the material), propose the favorite of each sentence, compute the exact cut (`cuts.md`, also whenever a cut is recomputed), audit every cut with `audit-cuts.py` until none fails (nothing missing and nothing left over at either edge) and check it with frames (`audit.md`), and only then give the user a page where they choose the best take by listening (`choice-page.md`, which also closes the choice, with `cuts.md` and `audit.md` for a cut recomputed meanwhile and `audit.md` for the last `check-cuts.py`). The user chooses the takes: the agent proposes a favorite and decides only when they asked to go on without them and `flow.decider` leaves it to the agent ("Without the user" in `../../PROCESS.md`). Cuts are tight and the last frame of a take is still part of the sentence: any expression once it is over (the mouth closing or smiling, the eyes moving, the body moving) stays out.
- **A specific gesture or expression** (for a cover, a graphic or a shot): search for it in all takes with `references/find-gesture.md`: one sheet per take, then the instant frame by frame and finally the candidates at full resolution, side by side.

Everything the user reads (chat summaries, questions) is written in the user's language, or the one the workspace instructions set. The choice page's own texts are in English in `LABELS` of `scripts/labels.py`; when the user speaks another language, write `<takes>/labels.json` with its keys translated before running `score-takes.py`, which saves each row's reason in `sentences.json` with them.

The scripts assume one person on camera: with several faces in the frame, the largest one is measured. The contact sheets of `frames.sh` are laid out for vertical video; a horizontal one leaves empty space under each frame.

## Prerequisites

Check these when the skill is invoked, before doing anything else. Check that environment variables are set without printing their values. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If an optional item is missing, say once what will be skipped and continue without it. Never replace a missing item with invented values. If everything is in place, continue without mentioning this check.

`CONVENTIONS.md` and the example brand `examples/crumb-theory/` named below are at the root of the video-assistant plugin, two folders above this skill's folder; when this skill was installed without the plugin, they are at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| The video or audio file; in a recording by sentences, every file in `social/<piece>/source/recording/`, with the camera's names | Yes | What is analyzed | Shared by the user; piece folder layout in `CONVENTIONS.md` |
| Transcription, local | Yes (automatic) | Transcription with word times (`transcribe.sh`, `analyze.sh`, `takes.sh`, `audit-cuts.py`, all through `scripts/whisper.py`), on the same computer: mlx-whisper on an Apple Silicon Mac, faster-whisper on any other computer (Linux, Windows, an Intel Mac; on the NVIDIA GPU when there is one, otherwise on the CPU). `python3 scripts/whisper.py --uv-args` says which one this machine uses | Nothing to install: `uv` brings the package and the first run downloads the model (about 1.6 GB). On a slow CPU, `WHISPER_MODEL=small` or `medium` trades some accuracy for speed; `WHISPER_DEVICE=cpu` or `cuda` forces the device |
| `TRANSCRIBE_COMMAND` | No | Another transcription engine instead of the local one: a command that transcribes a 16 kHz mono WAV and prints Whisper-style JSON with word times on stdout; when set, it is used on every system. Its arguments may hold `{audio}` (appended when absent), `{language}` (a code, or `auto`) and `{prompt}`; the JSON shape is in the docstring of `scripts/whisper.py` (segments with their words, or a top-level word list as an OpenAI-compatible `/audio/transcriptions` endpoint returns it) | A wrapper around whisper.cpp or a transcription server: `export TRANSCRIBE_COMMAND="/path/to/wrapper {audio} {language} {prompt}"`. Without `avg_logprob`, `no_speech_prob` and `compression_ratio` in its segments, `takes.sh` cannot drop invented text by confidence |
| `ffmpeg` and `ffprobe`, with the `libx264` and `aac` encoders | Yes | Reading, cutting and measuring video and audio in every script; the encoders make the proxies of the choice page | `brew install ffmpeg` on macOS (its build includes both encoders); the distribution's `ffmpeg` package on Linux |
| Python 3 | Yes | The `.py` scripts and the helpers inside the shell scripts | `brew install python`, or the system's Python 3 |
| `uv` | Yes | Running the Python packages on demand, in temporary environments, with Python 3.11, which it also fetches: `mlx-whisper` (only for the local backend), `silero-vad` (it installs `torch`), `onnxruntime`, `librosa`, `numpy`, `opencv-python-headless<5` and `pillow` | `brew install uv` (other methods at [docs.astral.sh/uv](https://docs.astral.sh/uv/)) |
| Internet on the first run | Yes, once | Downloading those Python packages and, with the local backend, the Whisper model (`mlx-community/whisper-large-v3-turbo` from Hugging Face, about 1.6 GB); later runs work offline | Nothing to install: the first run caches them |
| Google Chrome or Chromium | Yes, for `analyze.sh` and `frames.sh` | Rendering the contact sheet with headless Chrome | Found at the macOS path of Google Chrome or as `google-chrome`, `google-chrome-stable`, `chromium` or `chromium-browser` in the `PATH`; otherwise set `CHROME_BIN` |
| A web browser and the local port 8766 free | Yes, for the choice page | `serve-choice-page.py` serves the page at `http://localhost:8766` (another port can be passed) and the user chooses the takes in the browser | Any browser; pass another port as the second argument if 8766 is taken |
| `CHOICE_PAGE_HOST` | No | Address the choice page server listens on, when the user opens the page from another device than the agent's machine; by default `127.0.0.1`, reachable only from that machine | `export CHOICE_PAGE_HOST=<address of the machine on a private network the user trusts>`: the server has no authentication, so never on a public interface |
| `CHROME_BIN` | No | Path to the Chrome or Chromium binary when it is not found by itself | `export CHROME_BIN="/path/to/chrome"` |
| `transcription.language`, or `WHISPER_LANGUAGE` | No | Default transcription language code (`en`, `es`...); unset or `auto`, Whisper detects it | In `video-assistant.json`, as the next two; the variable wins over the key |
| `transcription.pitchRange`, or `VOICE_PITCH_RANGE` | No | Pitch search range of `score-takes.py` in Hz; without it, 60 to 500 Hz, which covers low and high adult voices and children | Only to narrow it to one voice when the pitch measurements jump an octave: `[70, 300]`, or `70-300` in the variable |
| `transcription.vocabulary`, or `WHISPER_VOCABULARY` | No | The workspace's standing list of proper names and jargon (the creator's name, brand and product terms); it is always added to the Whisper prompt, before the per-call vocabulary argument | `["Name", "Brand", "term"]`, or separated by commas in the variable |
| `colors` | No | The colors of the pages and of the contact and frame sheets; without them, a neutral palette | `"colors": {"background": "#…", "text": "#…", "accent": "#…"}` with the values of `brand-guide/visual-identity.md` (keys in the plugin's README); `CONTACT_SHEET_BG` and `CONTACT_SHEET_ACCENT` win over it on the sheets |
| `brand-guide/assets/fonts/fonts.css` | No | The brand fonts of those pages: `serve-choice-page.py` serves the `assets/fonts/` folder of `$BRAND_DIR`, or else of the first `brand-guide/` in the current folder or above the served one, and the pages use its `--font-display`, `--font-text` and `--font-mono`; without it, the system fonts | Write it following `CONVENTIONS.md`; `export BRAND_DIR=<path to brand-guide>` when the server runs outside the workspace |
| `social/<piece>/script.md` with its "For recording" table | No | Assigning each take to its script sentence in a recording by sentences; without it, the takes that say the same idea form one row, whatever file they are in | Written by hand or, if it is installed, by the `write-short-video-script` skill |
| Skill `generate-ai-images` | No | Editing the closest frame when a gesture exists in no take (`references/find-gesture.md`); without it, the way out is a new photo | Install the `generate-ai-images` skill of the video-assistant plugin next to this one |

## Analyze a video

```bash
scripts/analyze.sh "<video|audio>" <work>/analysis [language] ["Name1, term2"]
```

- `<work>` is `social/<piece>/edit/analysis/<video>` when the video belongs to a piece (every work file of a piece lives in the project); only a standalone video without a piece is analyzed in a scratch folder. When the video belongs to a piece, copy the transcript (`transcript.srt` and `transcript.txt`) next to it in `social/<piece>/source/recording/` after the analysis; no script does it. The final exported video is transcribed in `social/<piece>/edit/analysis/final-video/`, which survives the cleanup of `source/` after publishing.
- Language: the argument, else `transcription.language`, else auto-detect. The last argument adds proper names or jargon from the audio so Whisper spells them correctly; the standing terms of the workspace come from `transcription.vocabulary`.

It leaves in the folder `analysis.md` (metadata, shots and transcript with times), `transcript.txt`, `.srt` and `.json`, `words.json` (start and end of each word, for subtitles, cuts and measuring the real pace of speech; the `edit-short-video` and `write-short-video-script` skills read it when they are installed) and `frames/contact.png` (one frame per shot and one every ~3 s in long shots, at most 24; at full resolution in `frames/f_<t>.png`). A clip too short for shot detection counts as one shot. An audio file has no shots and no frames: it gets `analysis.md` with the metadata and the transcript, and the transcript files. Headless Chrome sometimes fails to render the contact sheet when several analyses run at once: if `frames.sh` stops saying Chrome did not render it, run the analysis of that clip again.

## Read the result

1. Read `analysis.md` and look at `frames/contact.png`.
2. Cross what is said with what is seen: which shot accompanies each sentence, where there is b-roll, on-screen text, scene changes and the ending.
3. Pay attention to what the transcription does not capture: props, gestures, wardrobe, visual jokes, music, burned-in subtitles and text cards. If something small matters, extract the full frame of that moment and enlarge it.
4. Check proper names and figures against the burned-in subtitles or against what the user said. Whisper can abbreviate or confuse names, and in stretches without voice it invents text; if a word that matters is doubtful, ask about it.

## Where it runs

The same scripts run on macOS and Linux. Everything runs on one computer. Transcription goes through `scripts/whisper.py`, which uses mlx-whisper on an Apple Silicon Mac, faster-whisper on any other computer, and `TRANSCRIBE_COMMAND` when it is set; Chrome is found by `frames.sh` (see Prerequisites); the Python packages the scripts need always come through `uv run`, never from the system's Python (the scripts run with plain `python3` use only its standard library). To show the user an image or a sheet, open it with `open` on macOS or `xdg-open` on a Linux desktop; when the agent runs on a remote machine without a screen, attach the file in the chat or give its path.

## Tools

| Script | What for |
|---|---|
| `analyze.sh <video\|audio> <dir> [language] [vocabulary]` | Full analysis: transcription, shots and contact sheet (transcription only for an audio file) |
| `transcribe.sh <video\|audio> <dir> [language] [vocabulary]` | Transcription only |
| `scenes.sh <video> [threshold]` | Shots (threshold 0.3; 0.2 detects softer cuts); nothing for a file without a video stream |
| `frames.sh <video> <dir> [t1 t2 ...]` | Frames and contact sheet (without times, 12 spread out); it stops with a message if Chrome is missing or the file has no video stream |
| `uv run -q --with pillow python frame-sheet.py <video> <output> <start> <duration> [--fps 6] [--crop x,y,w,h] [--width 270] [--cols 9]` | Every frame of a short stretch with its time, to find an exact gesture (see `references/find-gesture.md`) |
| `whisper.py` | The transcription backend the other scripts import; `python3 scripts/whisper.py --uv-args` prints the `uv run` dependencies it needs on this machine |
| `takes.sh`, `vad.py`, `voice-bank.py`, `choose-takes.py`, `score-takes.py`, `cuts.py`, `gaze.py`, `audit-cuts.py`, `check-cuts.py` | Recording by sentences (see `references/sentence-recording/`) |
| `uv run -q --python 3.11 --with numpy python check-names.py <audio> <words.json\|cut.json> [--names "A, B"]` | Pauses inside the name of a company or a product, which a synthetic or cloned voice makes; without `--names`, the ones of `transcription.vocabulary` |
| `serve-choice-page.py <dir> [port] [state.json\|-] [page]` | Serves the editing pages and saves each choice in their JSON: takes (`sentences.json`), the sounds of `find-video-audio` (`sounds.json`), the b-roll and the review render of `edit-short-video` (`-`, no choice is saved) and the script pages of `write-short-video-script` (`script-state.json`); usage in its docstring |

## Deliver

A brief summary for the user: what the video is about, its structure by times (intro, development, punchline, ending), the tone and what is seen that the audio does not say. Flag transcription doubts instead of correcting them silently. Do not describe from memory what can be checked in a frame.
