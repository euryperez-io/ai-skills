# Sound brief, music taste and beds

## Brief template

Write the brief in the user's language, or the one the workspace instructions set; the template below shows the structure.

```markdown
## Sound brief: <piece>

Format: <educational | demo | opinion | progress log | sketch | another format of the workspace> · Duration: <N> s · Tone: <one line>

### Effects

| Time | Movement | Type (catalog) | Character | Level under the voice | Candidate | Source and license |
|---|---|---|---|---|---|---|
| 0.9 | cut to close-up | dry cut hit | 200 ms, low, no tail | 8 dB | sfx/hits-and-impacts/<file> | pool (<source>, <page>, <license>) |
| 2.6 | emphasis zoom on "five hundred" | emphasis hit | 400 ms, with body | 6 dB | sfx/hits-and-impacts/<file> | pool |
| 12.0 | the screenshot comes in | entrance whoosh | 400 ms | 8 dB | sfx/whoosh-and-transitions/<file> | pool |

### Music

- Has music? <yes | no> · Reason: <...>
- Mood: <bright neutral | restrained with pulse | optimistic | comic suspense | another>
- Energy: <low | medium | high> · BPM: <range> · Instrumentation: <...> · No lyrics
- Duration needed: <N> s · Change points: <t1 lifts, t2 drops>
- Candidates: <file, source, license, attribution>

### Pending
- <missing cues or tracks>
```

## The brand's taste in background music

The music a brand uses as background has a profile that can be measured, and inside the range that "Music by format" in `sound-catalog.md` sets for each format, that profile decides between candidates and shapes the prompt of a generated song. It lives in the "Sound identity" section of `brand-guide/motion.md`.

When that section has no music profile and the workspace already used background music in published pieces (`media/audio/log.md`), offer to measure those tracks:

```bash
uv run -q --with librosa --with soundfile python -I scripts/music-profile.py <output.json> <track> [<track> ...]
```

Per track it gives tempo and beat steadiness, key, integrated loudness and loudness range, brightness, the share of energy below 150 Hz and above 4 kHz, the percussive share, attacks per second, the seconds until the body starts, the ending tail and the level of each fifth of the track against the body. The JSON is a working file; what stays is the profile, written as ranges across the tracks, with the tracks measured and the date:

- Tempo range, meter and how steady the beat is (tempo can come out at double or half the felt one).
- Intro (how soon the groove starts), energy curve (flat, or with builds and drops; loudness range in LU) and ending tail.
- Sound: where the energy sits (low end, brightness, how much above 4 kHz), translated into instrumentation words (warm and bass-led, no bright hi-hats or cymbals, and so on).
- Texture: attacks per second and percussive share, which separate busy textures of small notes from pads alone.
- Mode, vocals or not, and the families of tracks the profile holds with the kind of piece each one goes with.

They are measurements, not listening: the user confirms the profile by ear before it is written, and it is measured again when new tracks get used. A candidate or a generated song is compared against it with the same script.

## How to describe music to search for it

- Mood in two words and a functional reference ("explanation background, not the lead"), not an artist.
- Choose BPM by format and brand preference.
- Instrumentation by exclusion: "no heavy drums, no vocals, no brass".
- Structure: the groove from the first second, so the voice comes in within 1 s, a stable body and no ending of its own before the video's: the bed's final fade makes it. A lift where the piece turns is made with the levels of the bed ("Levels by time"), not asked of the track.
- Duration: the video's plus 2 s of margin.

## Generated music

The last resort, when no track of the library or the catalogs fits, with a model the workspace runs locally and whose license allows commercial use (ACE-Step 1.5 does: MIT weights, read on 2026-12-06).

- **Prompt** in English tags: family ("light funk groove"), the instrument that carries the texture, mood and use, instrumental, and always `steady groove from the first beat, constant energy, no build-up, no breakdown, no fade out, seamless loop`, or the song closes with a fade of several seconds.
- **Whole bars:** bars = seconds × BPM / 240 in 4/4, so 30 s fits 88, 96, 104 or 112 BPM. The model may not keep the tempo: measure it with `music-profile.py` before looping it with `music-loop.py`.
- **Two or three variants** with other seeds, on the choice page with the rest of the candidates.
- **Similarity, before publishing:** the training data is not disclosed, so listen for a known song in it, pass it through a music recognition app and discard it if either one finds a resemblance. Write the result and the date in the inventory.
- **Register** the model and its version, the prompt, the seed and the date.
- **Rights:** the license covers the code and the weights, not the song, and in many countries nobody owns what a prompt alone produces. Never promise a client that it is exclusive; a paid ad or a sponsorship goes to a lawyer first.
- **Label:** background music generated with AI needs none on YouTube, TikTok or Instagram (read on 2026-10-27).

## Verification with ffmpeg

`scripts/audio-check.sh <file> [...]` prints duration, sample peak, mean level, leading and trailing silence, whether the file is broken, and whether the levels of the first and the last 0.1 s are close enough to join in a loop (in very short SFX integrated loudness is not measurable, so sample peak and mean level are used). Rejection criteria: broken file or smaller than 2 KB, sample peak above -1 dBFS after preparation, leading silence longer than 150 ms in an SFX, a tail that extends beyond the movement it accompanies, music with lyrics.

Typical preparation:

```bash
# SFX: trim leading and trailing silence and normalize the sample peak to -3 dBFS (prepare-sfx.sh measures the peak with volumedetect; alimiter does not work because it renormalizes the level by default)
scripts/prepare-sfx.sh in.mp3 out.wav
# Music: starting level -31 LUFS (17 dB under a voice at -14) for the mix
ffmpeg -y -i in.mp3 -af "loudnorm=I=-31:TP=-6:LRA=11" -ar 48000 -b:a 256k out.mp3
# Music as AAC: -vn, because an MP3 with cover art carries it as a video stream and the .m4a container refuses it
ffmpeg -y -i in.mp3 -vn -c:a aac -b:a 256k -ar 48000 out.m4a
# Multi-hit sound: the instant of each hit, written to out.hits.json
scripts/hit-times.sh out.wav
```

## Music bed longer than its track

The whole file is never repeated: most tracks have an intro and an ending (often a fade to silence of several seconds), and repeating them leaves a gap and an intro in the middle of the video. `scripts/music-loop.py` loops only the body, on whole bars:

```bash
uv run -q --with librosa --with soundfile python -I scripts/music-loop.py <track> --bpm <N> --length <seconds> --out social/<piece>/edit/candidates/music/<name>-bed.wav
```

- `--bpm` is the track's tempo (from its page, `music-profile.py`); the script tracks the beat near it and folds half or double tempo. `--length` goes from where the music enters to the last frame of the video, never beyond it. The bed comes out without a final fade: the mix makes it, once ("Levels by time").
- It keeps the longest stretch of whole bars inside the body (4-bar phrases first, then 2) whose join holds, joins it with a 0.3 s constant-gain crossfade, keeps the peak under -1 dBFS and writes a 48 kHz WAV. The track itself is never written over.
- Its JSON report gives the loop points, the bars, the repeats and the join measurements. `join_ok` false means no stretch held: the bed is discarded and another track is chosen. The user hears every bed before it stays, because only the ear judges the join.

### Levels by time

The bed enters the mix after the hook, at a fixed volume, with its levels by time already applied: louder in the gaps without voice, about 17 dB under the voice while it talks. With `edit-short-video` installed, its "Music bed" recipe does this inside the composition. Otherwise, one ffmpeg command on the bed, in seconds from when the music enters: here 28 % until `<t1>`, 18 % until `<t2>` and 5 % under the voice from then on, and the final fade, from the last word (`<w>`) to the last frame (`<length>`), 2 s or more (3 s if the piece itself loops):

```bash
ffmpeg -y -i bed.wav -af "volume='if(lt(t,<t1>),0.28,if(lt(t,<t2>),0.18,0.05))':eval=frame,afade=t=out:st=<w>:d=<length minus w>,aresample=48000" -ac 2 bed-levels.wav
```
