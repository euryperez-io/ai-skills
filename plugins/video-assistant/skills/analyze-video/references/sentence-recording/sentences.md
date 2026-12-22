# Recording by sentences: assign the takes to their sentences

## 2. Review what was said

- Assign each take to the script sentence it says by comparing its text with the "For recording" table, whatever file it is in: `choose-takes.py` drafts that assignment (see "Prepare the sentences") and you check it. Without a script, the takes that say the same idea form one row. Whatever does not match is intentional improvisation: it is treated as an editorial option and new claims are verified before using them.
- Ask the user (with the structured question tool, if the agent has one) what to do with improvised material that changes the script or claims something unverified, with the full text of each version in the question (questions are written in the user's language).
- Discard incomplete takes, takes with stumbles or with a version the user discarded: they never reach the choice page (see "Prepare the sentences").

## 3. Prepare the sentences

```bash
python3 choose-takes.py <rec> <analysis> <takes> "<title>"
```

The first time it writes `<takes>/sentences.json` as a draft from what each take says, never from the file names, how many files there are or their order. With `script.md` (two folders above `<rec>`), it makes one row per row of its "For recording" table that some take says, with its clip, part, sentence, intonation and speaker, and puts each take in the row whose sentence it matches best, from whatever file. A row the creator recorded in pieces (no take says it whole, and each piece was repeated) becomes one row per piece, `07a`, `07b`..., each with its part of the script's sentence. Without a script, it makes one row per sentence said. It prints the map file → rows, the rows no take says, the rows said only in part, the pieces of a row that also has whole takes (usually false starts) and the takes that match no row (improvised, or two sentences in one take, which is split as described below). It is edited by hand before continuing:

| Field | What it is |
|---|---|
| `clip`, `part`, `sentence` | Row id (`02`, or `02a` and `02b` for a clip split in two), script part (Hook, B1...) and the decided sentence |
| `file`, `takes`, `take_file` | The file that holds most of the row's takes and its candidate takes; a list such as `[4, 5]` joins two consecutive takes (a sentence split in two with its pause); `take_file: {"5": "<file>"}` gives the file of each take that comes from another file |
| `discarded` | Takes removed from the row before the page, each with its reason: `{"Take N": "<reason>"}` |
| `intonation` | `open` if the sentence continues in the next clip; `closed` by default |
| `end_gesture` | `true` or `false` forces the closing-gesture rule (see "End gesture" in `references/sentence-recording/cuts.md`); without it, it is detected only in the last row |
| `hold` | Seconds the shot continues after the voice in all takes, when the script asks for a reaction after the sentence ("a second and a half facing the camera"): the reaction is content and is not cut like a face change |
| `favorite`, `reason`, `metrics` | Written by `score-takes.py` by voice (each take's metrics with its `score`); `cuts.py` can then change the favorite for a pause held still or eyes still at the end, and `reason` says so; `favorite_locked: true` keeps a favorite set by hand. `reason` is written with the phrases of `labels.py`, or of `labels.json` |
| `cuts`, `voice`, `face`, `final`, `warning` | Written by `cuts.py`: the cut of each take, its measured voice edges, the face area of the row's clip in fractions of the frame (`[x0, y0, x1, y1]`, which `check-cuts.py` crops to), what the image does at the end (`eyes_move_before_end`, `still_pause`, `end_gesture`) and a warning, with the same phrases, when no take meets the pause or the eyes rule; `manual_in` and `manual_out` (`{"Take N": s}`) set an in or out point by hand |
| `audit` | Written by `audit-cuts.py`: `OK` or the problems of each take's cut; `cuts.py` clears it whenever it recomputes the row |
| `pause` | Seconds of silence the script asks for after the sentence (after a punchline, before the payoff); the edit makes it by letting the same take run while the person stays still (see "Pause" in `references/sentence-recording/cuts.md`) |
| `chosen` | The take chosen by the user |

Takes are labeled `Take N` (or `Take 4+5` for joined takes) in every field keyed by take; the page shows them with the word `take` of `labels.py`, or of `labels.json`.

Every row is one segment of the master, and a file can feed several rows. When the user wants a visible cut inside a clip (between two sentences said in one go, to drop what happens between them, such as leaning towards the camera), split it into two rows (`02a`, `02b`): in `<analysis>/takes.json`, each take N becomes two takes, N1 and N2, with numbers no other take of the recording has (take 3 becomes takes 301 and 302), the first with the words up to the end of the first sentence and the second with the rest. A take that says two rows of the script in one go is split the same way, and each part goes to its row. Take N2 starts at least 0.32 s after the last word of N1, because `cuts.py` looks for the voice from 0.3 s before the start of the take and would otherwise take the tail of the previous sentence as the start. Then check with `frame-sheet.py` which takes have already finished the movement when the voice starts and leave only those as candidates of the second row; in the others the movement shows during the first word.

Every row is one sentence, and all its candidates go in that row, whatever file they come from: the same sentence recorded in two files, a retake in a later file, or a mix made for it (the voice of one take over the video of another, which works only when the shot does not show the mouth: encode the mix once from the originals at their resolution, CRF 10, and add its take to `<analysis>/takes.json`). The row keeps its `file`, and `take_file` gives the file of each take that comes from another one. Take numbers are unique in the whole recording (`takes.sh` numbers them across the files), and a take added by hand, such as a mix or a split, gets a number no other take has. Never a second row for the same sentence: the user would see two decisions where there is one. A take whose file was made by joining clips carries `min_start` and `max_end` in `takes.json`, the seconds of that file where its own clip starts and ends, so no cut or audit crosses into the neighbouring clip.

Before the page is built, takes that do not serve leave the row: a false start, a stumble, a wrong or missing word, a take cut off by the end of the clip. Each one is noted in `discarded` with its reason, so the user can ask for it back. A different wording of the same idea is not a bad take: it stays as a candidate.

## See also

- `references/sentence-recording/transcribe.md`: the files and `takes.json`
- `references/sentence-recording/cuts.md`: the rules behind `cuts`, `pause`, `hold` and `end_gesture`
