# Recording by sentences: the choice page

## 6. Provide the choice page

Once the audit reports zero problems, run `choose-takes.py` again: it leaves a light proxy per take, cut with its exact cut so it looks as it would enter the video, and `choose-takes.html` (template in `assets/choose-takes.html`, with the styles it shares with the sounds and b-roll pages in `assets/preview-base.css`), with one row per sentence, the favorite marked with its reason and already selected. On a phone each sentence's takes are a horizontal carousel; on a computer, a grid with the sentence index on the side. A piece has a hundred takes or more, so the page never loads them all: each card shows the first frame of its take as a WebP poster at the proxy's size, loaded when the card comes into view, the video loads only when it is played and playing another take unloads the previous one. The proxies carry their index at the start (`+faststart`) and `serve-choice-page.py` answers byte ranges, which Safari needs to start and seek a video without downloading it whole. Review the page at full size and serve it:

```bash
python3 serve-choice-page.py <takes> [port]   # in the background; default port 8766, http://localhost:<port>/ opens the page
```

Another session may already be serving its own piece on 8766 (`lsof -nP -iTCP:8766 -sTCP:LISTEN` shows which process): pass a free port as the second argument and leave that server alone. Before reviewing the page, check that its title and sentences are this piece's.

Open the local link, never the file: every selection is saved automatically as `chosen` in `sentences.json` and on reload the choice is restored (opened as a file, only the "Copy choice" button remains). The page says "Saved" only when the server answers that the choice is on disk (written whole, never half), "Saving…" meanwhile, and "Could not save" with "Retry" when it fails or takes more than 5 seconds. When the user is on another device than the agent's machine, the server has to listen where that device reaches it (`CHOICE_PAGE_HOST`, on a private network the user trusts), and it has to stay alive while they choose: if the agent's environment ends background processes with each command, run it with whatever that environment provides for long-running services. Explain how to use the page: listen to 2 or 3 takes per sentence, make sure open sentences do not drop the voice at the end and, in the hook and the punchlines, give more weight to expression than to perfection. If the user notices a face change at the start or end of a take, that cut is adjusted.

A cut that changes while the user is choosing (a hold removed, a cut moved) is recomputed (`references/sentence-recording/cuts.md`) and audited (`references/sentence-recording/audit.md`) without touching their choices: `cuts.py` rewrites the whole `sentences.json` when it ends, and any selection saved meanwhile would be lost. Run it on a temporary folder next to `<takes>` (so `../analysis` still resolves) holding only that row and a copy of `labels.json` when there is one, audit it there, merge its `cuts`, `voice`, `face`, `final`, `favorite`, `reason`, `warning` and `audit` into the live `sentences.json` (a `warning` the new row no longer has is deleted from the live one), and run `choose-takes.py` again so the page shows the new proxies.

The same server serves any page that follows its protocol: the sounds page of `find-video-audio` (`serve-choice-page.py <candidates_dir> 8767 sounds.json choose-sounds.html`), the script pages of `write-short-video-script` (`serve-choice-page.py <edit/script> 8769 script-state.json review-script.html`, which also shows `record-script.html`) and, without choices to save, the b-roll page (`serve-choice-page.py <broll_dir> 8768 - preview-broll.html`) and the review page (`serve-choice-page.py <review_dir> 8770 - review.html`) of `edit-short-video`. `GET /state` returns `{clip: chosen}` and `POST /choose` with `{"clip", "choice"}` saves `chosen` in that row and answers `{"ok": true, "clip", "choice"}` once the file is on disk, or `{"ok": false, "error"}`. The `clip` id is compared as text (`"2"` and `2` are the same row) and an id that matches no row answers 404.

## 7. Close the choice

The takes chosen on the page are final: they are not asked about again in the chat, and one changes only when its cut cannot be made or the user says so. When the user says they are done: stop the server, read `sentences.json` and write the favorite as `chosen` in every row the user did not change (the page only saves the rows that were touched, and the edit reads only `chosen`), record the choice with its cut in the "For recording" section of `script.md` and run `check-cuts.py` again with `chosen` (`references/sentence-recording/audit.md`). Each chosen take is then assembled from the original clip with its exact cut; if the `edit-short-video` skill is installed, its `scripts/build-cut.py` does it.

## See also

- `references/sentence-recording/audit.md`: auditing a recomputed cut
- `references/sentence-recording/cuts.md`: recomputing a cut while the user chooses
