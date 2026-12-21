# Map of the references

Read at the start. Each case and step of `SKILL.md` names the files it needs, and each file is read whole; this map says what every file holds and when it is read, so whatever a step did not name can be found. Paths are relative to the skill's folder.

| File | Holds | Read |
|---|---|---|
| `references/sentence-recording/transcribe.md` | What the takes flow does, the files as the camera wrote them (the one question about the material, the map file → rows), `takes.sh` and the invented segments | Step 1 of a recording by sentences, and steps 2 and 3 for the map file → rows |
| `references/sentence-recording/sentences.md` | Assigning takes to sentences, improvised material, discarded takes, `choose-takes.py`, the fields of `sentences.json`, rows split in two, takes from several files | Steps 2 and 3, and whenever `sentences.json` is edited by hand |
| `references/sentence-recording/cuts.md` | `score-takes.py` and the favorite, `cuts.py` and its rules (voice, face, in and out points, end gesture, glued takes, pause, held reaction, manual points), changing voice detection | Steps 4 and 5, and whenever a cut is recomputed (also while the user chooses) |
| `references/sentence-recording/audit.md` | `audit-cuts.py` until it reports zero, testing the audit, `check-cuts.py` and the mouth check | Step 5, after every computed cut; steps 6 and 7 when a cut is recomputed and for the last `check-cuts.py` |
| `references/sentence-recording/choice-page.md` | Building, serving and explaining the choice page, recomputing a cut while the user chooses, the page protocol, closing the choice | Steps 6 and 7 |
| `references/find-gesture.md` | Finding a gesture or expression in every take | A specific gesture or expression |
