# Opening and closing

- **Spectacular hook, never still.** The first seconds (the hook line) are the most produced of the piece: animations and transitions that grab attention, on the camera shots as much as on the b-roll, each with an impactful sound. A hook where only the text changes, or where the creator's shot sits still while the b-roll moves, looks flat. By default there are no subtitles on it; the hook text is the animated typography, synced word by word with the voice. It carries four things:
  - **Camera:** a slow continuous push-in, one or two zoom hits on the word that hooks and, if there is one, on the punchline, and every shot change inside the hook as an effect transition (dynamic zoom, whip pan, wipe with an object) rather than a plain cut. Never one hit per word: three zooms with sound in four seconds sound mechanical.
  - **Impactful sound:** the hook's zoom hits and transitions carry the strongest sounds of the piece (the main emphasis hit, a riser that lands on the hook word, a whoosh with body), still under the voice in every word they overlap (`scripts/verify-sfx.py`); they count within the featured sounds and the effect transitions of `references/visual-system/punch-ins-and-sounds.md`, which spends them here first.
  - **Visual world from frame 0:** if the piece has its own world (the objects that later star in the video), it is on screen from frame 0 in layers at different depths behind the creator cut out, drifting slowly and linearly (`brand-guide/motion.md`) and reacting to the line. If it does not have one (opinion, event, commentary), the topic's b-roll darkened with the dark background color, without the background appearing abruptly. These background layers do not count toward the maximum of two graphic elements; the drift stays slow so the eye goes to the word and to the creator's face.
  - **Hierarchy in the text:** the word that hooks enters at double size, in the accent and with a scale hit (a figure counts up to its value with a low hit; words that stack; a large punchline with an underline that draws itself). The rest goes in short lines, each on its own dark background pill, never a band that covers the gesture.

  The hook has no music: the bed enters right after it, under the voice of the next line (`references/visual-system/sound.md`). The hook ends with an action that leads to the next shot: the objects leave toward where they reappear. In a series with an intro, that exit leads into the intro, which stays as defined. Subtitles start with the second line. Exception: in a humor sketch a still, deadpan hook can be the joke itself; it is decided and stated in the proposal.

- By default, no logo, card or presentation before the hook. The first frame is the one the script's hook card describes; the hook text enters at frame 0. Until the first word only the hook graphic shows, with no camera; the creator enters on the word.
- **Intro only if the series defines it.** A standalone piece has no intro. Whether the intro exists is decided once per series, when designing it with the user, and stays in its plan (`editorial/series/<series>/series.md`). If the plan defines an intro, every episode carries it, right after the hook and never before, exactly as defined (text, animation and duration), brief (about 4 to 7 s at the final pace) and without redesigning it per episode. If the plan does not define it, no episode carries it.
- By default the video ends on the payoff and the one call to action that follows it, with a hard cut: no outro, closing card or graphic signature, unless the brand guide defines one.

## See also

- `references/visual-system/punch-ins-and-sounds.md`: the sound budget the hook hits count in
- `references/visual-system/subtitles.md`: subtitles from the second line
- `references/hyperframes/special-effects.md`: the freeze with depth and the closing gesture
- `references/hyperframes/text.md`: headline and giant typography recipes
