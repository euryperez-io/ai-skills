# Camera recipes

## Punch-ins and emphasis zoom (with sound)

```js
tl.set('#cam',{scale:1.12},0.9);    // cut to close shot on a change of idea
tl.set('#cam',{scale:1.0},1.9);     // back to medium shot at the next change
tl.to('#cam',{scale:1.18,duration:0.12,ease:'power3.out'},2.6);   // emphasis
tl.to('#cam',{scale:1.0,duration:0.4,ease:'power3.inOut'},3.4);
```
```html
<audio id="s-cut-1" src="assets/sfx/cut.wav" data-start="0.9" data-duration="0.25" data-track-index="10" data-volume="0.7"></audio>
<audio id="sfx-1" src="assets/sfx/hit.wav" data-start="2.6" data-duration="0.4" data-track-index="10" data-volume="0.6"></audio>
```
Rule: every `set` or `to` on `#cam` has an `<audio>` at the same instant. The scales shown assume a 1296x2304 master; with a 1080x1920 original they stay at 1.15 or below. SFX share track 10 while they do not overlap; one that overlaps another goes on track 11.

Cut hits (the sound of a punch-in or of a cut between takes): the `id` starts with `s-cut-`, which is how `verify-sfx.py` knows to hold them to the stricter margin; every other effect has any other `id`. The attack falls on the frame of the cut (`data-start` = `cut` of `cut.json` minus 0.01 s). The tail is trimmed with a 30 ms fade so it ends right before `voice_start` of the new sentence; if the voice starts almost at the cut, only the hit remains (40 ms minimum). The fade goes in the file (`afade=t=out` with the length already trimmed in `assets/sfx/`). Then, with the composition finished:

```bash
uv run -q --python 3.11 --with numpy python <skill-dir>/scripts/verify-sfx.py social/<piece>/edit/project
```

It reads every `<audio>` of `index.html` except the voice and the music in `assets/music/`, and fails if an effect is less than 6 dB under the voice in a word it overlaps, or less than 10 dB for a cut hit, counting only the instants with real voice (Whisper's word times also cover the silence around each word). The voice is the master `cut.json` names: `clip.mp4` in `<video id="a-roll">`, or `voice.wav` in `<audio id="voice">`. It also fails if it finds no effect, no `cut.json`, no element carrying the voice, or an `<audio>` without its file or its timing; a visual video without voice has no word to mask and does not run it. It reads the times of `cut.json`, so a composition that inserts b-roll with its own sound between sentences (every later sentence shifts by the inserts) gets false failures: there, check each hit by measuring the render around it (the tail ends before the first syllable of the new sentence and the effect stays the required dB under the voice) instead of trusting the script.

## Picture in picture

`#cam` reduced: `tl.set('#cam',{scale:0.32,x:-300,y:560,transformOrigin:'0% 100%'},t)` with `#cam video{border-radius:20px}` enabled by class, and the screen b-roll on track 3 full screen underneath. Return with a 400 ms `to`.

## See also

- `references/visual-system/punch-ins-and-sounds.md`: shot sizes, zooms and the system sounds
- `references/hyperframes/preparing-clips.md`: the master size that allows each scale
- `references/hyperframes/text.md`: the other layers on screen
