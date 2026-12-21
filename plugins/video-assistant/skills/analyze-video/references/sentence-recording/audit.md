# Recording by sentences: audit and check the cuts

## Audit every cut

Before anyone sees a cut, audit it:

```bash
uv run -q --python 3.11 $(python3 whisper.py --uv-args) --with silero-vad --with onnxruntime python audit-cuts.py <rec> <takes> [--rows 02,03] [--chosen-only]
```

`audit-cuts.py` measures the audio around both edges of every take again, without trusting `cuts.py`: sound more than 15 dB over the room noise that goes on 40 ms or more outside the cut next to speech (a syllable cut: something is missing), a last syllable left outside after a plosive closure, more than 0.15 s before the first sound, more than 0.28 s after the last speech or a breath inside the cut (something is left over), and Whisper on the exact cut starting and ending on the take's own first and last word, in the take's language. It writes `audit` per take in `sentences.json` and exits with 1 if any fails. Each failure is fixed at its cause (a take that needs `glued_end`, a wrong word boundary in `takes.json`, a rule of `vad.py`), and `cuts.py` and the audit run again until it reports zero: `choose-takes.py` refuses to build the page while a cut is unaudited or failing. It does not notice a soft first syllable trimmed by less than 0.1 s, so the hook and the first word of every block are still checked by ear on the page.

When `vad.py` or `cuts.py` change, the audit also runs with `--chosen-only` on a copy of the `takes` folder of an earlier piece that keeps its `source/` (a sibling folder, so `../analysis` resolves), before and after recomputing its cuts; and the audit itself is tested with cuts spoiled on purpose (an out point 0.15 s early, one 0.45 s late, an in point 0.12 s late): it has to flag every one. A full pass of cuts and audit takes minutes for a few dozen takes; while fixing one row, work on a sibling folder with only that row.

## Check the cuts with frames

```bash
python3 check-cuts.py <rec> <takes> social/<piece>/edit/tests/cuts favorite
```

Four frames of the face per sentence, cropped to the `face` area `cuts.py` saved in the row (the center of the frame if the row has none): 0.12 s before the in point, the in point, the last frame of the cut (0.02 s before the out point) and 0.12 s after the out point (or the last frame of the clip). Look at the sheets at full size: the in point looks the same as the previous frame and the out point shows no change. The mouth is too small on these sheets to judge: in the hook, the punchlines and any take with a smile, check the last frames with `frame-sheet.py` at 50 fps cropped on the mouth, and confirm that the last frame shown still has the shape of the last syllable. A failing cut is fixed in `cuts` (or with `manual_out`), audited and checked again.

## See also

- `references/sentence-recording/cuts.md`: the rules each cut follows
- `references/sentence-recording/choice-page.md`: the page, once the audit reports zero
