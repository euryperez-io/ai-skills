# With voice-over

1. **Voice.** When more than one voice is possible (several people, a cloned or a synthetic one), send in the conversation the same short fragment of the script in each one, and wait for the user to choose before recording or generating the rest: every time of the piece comes from the voice, so changing it once built means building again.
2. **Recording.** One audio file (or a video whose image is ignored) in `source/recording/`, read in one go from the script. When a sentence goes wrong the creator repeats it and keeps going; a second of silence before each repetition makes the cut easy to find. A takes flow that measures the face does not apply to a voice recording.
   With a synthetic or cloned voice, the name of a company or a product is said in one go, without a pause where it joins two words ("Crumb… Theory"). When it has one, that sentence is generated again with the name spelled the way that voice joins it; the spelling is written with the voice's settings in the workspace, and the subtitles keep the real name. `check-names.py` of the `analyze-video` skill finds the pause:

   ```bash
   uv run -q --python 3.11 --with numpy python <analyze-video>/scripts/check-names.py <voice> <its words.json> --names "Name One, Name Two"
   ```
3. **Analysis.** A word-level transcript of the recording, `words.json` (the time of every word; `SKILL.md`, "Prerequisites", gives its format). The `analyze-video` skill writes it when it is installed.
4. **Cut.** Write the cut list as for a single take ("Cut" in `SKILL.md`): the best reading of each sentence, without long silences, filler or false starts, the first word on the first frame, and the last segment ending 0.5 s after the last word. Then:

   ```bash
   python3 <skill-dir>/scripts/build-cut.py single social/<piece> social/<piece>/edit/cuts.json \
     --voice-only --words social/<piece>/edit/analysis/<recording>/words.json
   uv run -q --python 3.11 --with numpy --with silero-vad --with onnxruntime python <skill-dir>/scripts/verify-cut.py social/<piece>/edit/project
   <skill-dir>/scripts/loudness.sh social/<piece>/edit/project/voice.wav --fix      # then rename voice-norm.wav to voice.wav
   ```

   `build-cut.py` writes `voice.wav` and `cut.json` (whose `master` is `voice.wav`) with the same rules as a camera cut: whole frames, an 8 ms fade in and a 12 ms fade out per segment, the time of every word on the master. `verify-cut.py` runs its click, pause and length checks; it has no image to check and says so. After leveling, run it again.
5. **Scenes on the words.** Each scene belongs to a beat of the script and declares in `data-word` the first word of that beat. The first scene starts at 0; every other scene starts 0.3 s before its word, so it has settled when the word is heard, and stays on screen up to the start of the scene after it plus that scene's transition overlap. The composition lasts as long as `voice.wav`. A lead visual acts on the word that names it (`data-act` = the word's time minus the scene's start), and a block that has to wait for a word carries `data-at`.
6. **The hook.** Its headline is the hook line as animated typography, each word appearing as it is spoken: `data-times` with the `t0` of each word. The hook has no subtitle, as in a talking-head piece.
7. **Subtitles.** From the second sentence on, built from the `words` of `cut.json` with the recipe "Subtitles" of `references/hyperframes/text.md` and the rules of `references/visual-system/subtitles.md`, in the default position: there is no face to stay below, and the `voiced` class keeps the scenes above them. While a scene shows a key phrase as typography, that line has no subtitle.
8. **Music and sounds.** Music is optional, enters on the first word after the hook and sits about 17 dB below the voice (`references/visual-system/sound.md`). The whoosh of a scene change carries an `id` that starts with `s-cut-`, so `verify-sfx.py` holds it 10 dB under any word it overlaps; featured sounds stay 6 dB under.
9. **Check it.** `verify-scenes.py` on the project fails when a scene does not start on its word, when `data-word` is missing or out of order, when the composition and the voice differ in length, and when there are no subtitles or one falls outside the voice, besides the track, overlap and transition checks of `references/visual-video/without-voice.md`. Then `verify-sfx.py`, as in any piece with a voice.

The elements a voiced piece adds to the template, inside the root:

```html
<div id="root" class="voiced" data-composition-id="main" data-start="0" data-duration="24.4" data-width="1080" data-height="1920" data-fps="30">
  <audio id="voice" src="voice.wav" data-start="0" data-duration="24.4" data-track-index="1" data-volume="1"></audio>
  <div id="s2" class="scene clip" data-start="3.1" data-duration="5.9" data-track-index="2" data-visual-seconds="1" data-word="9">...</div>
  <div id="cap-1" class="cap clip" data-start="3.4" data-duration="1.1" data-track-index="4">straight from <span class="k">the bag</span></div>
  <audio id="s-cut-2" src="assets/sfx/whoosh.wav" data-start="3.1" data-duration="0.3" data-track-index="10" data-volume="0.5"></audio>
  <audio id="sfx-figure" src="assets/sfx/hit.wav" data-start="5.2" data-duration="0.4" data-track-index="11" data-volume="0.6"></audio>
  <audio id="music" src="assets/music/bed.wav" data-start="3.4" data-duration="21" data-track-index="12" data-volume="1"></audio>
</div>
```

A piece without voice has the same `<audio>` elements except `#voice`, no `voiced` class, no `data-word` and no subtitles, and its whooshes can take any `id`.

## See also

- `references/visual-video/template.md`: the attributes `verify-scenes.py` reads
- `references/hyperframes/cut-master.md`: the rules of `build-cut.py`
- `references/hyperframes/text.md`: the subtitle recipe
- `references/visual-system/subtitles.md`: the subtitle rules
