# The review page

The user watches the review render once, on this page, and what they approve there is approved. An MP4 opened over a far or slow connection stops, because the browser needs its whole bitrate all the time. The page plays the same video in pieces of 2 seconds (HLS) and in three levels, all at 1080x1920, that differ only in how compressed they are:

| Level | Compared with the render |
|---|---|
| High | The same to the eye: the level to approve on |
| Medium | A little more compressed; text and faces are still judged well |
| Light | For a poor connection, so the video does not stop; not for judging the detail |

It chooses by itself the highest one the connection carries, says which one is on screen and has a button that stays in the highest. A browser that cannot play the levels gets the render itself.

## Build it

From `edit/project/`, as soon as `final-encode.sh` or `music-versions.py` has written the file, while you review the render, so nobody waits for it:

```bash
python3 <skill-dir>/scripts/review-page.py ../tests/review/<slug>-review.mp4 --title "<title of the piece>"
python3 <skill-dir>/scripts/review-page.py ../tests/review/<slug>-review-music-a.mp4 ../tests/review/<slug>-review-music-b.mp4 --title "<title>"   # with music to choose
```

It writes `review.html` beside the render, with its levels in `.levels/`. It takes about as long as the video lasts on a fast computer, and about 2 GB of memory; a second version with the same image takes a second. When the workspace instructions give a command for heavy encodes, run it with that command. The page is in English: `labels.json` in the same folder translates it, with the keys of `LABELS` in the script and of `PLAYER_LABELS` in `scripts/edit_pages.py`.

## Serve it, check it and announce it

```bash
python3 <skills>/analyze-video/scripts/serve-choice-page.py <piece>/edit/tests/review 8770 - review.html
python3 <skill-dir>/scripts/stream_levels.py check http://localhost:8770/
```

The server has to stay alive while the user watches, and to listen where their device reaches it: the workspace instructions say how when it is not this computer, and otherwise the page of takes has the same needs (`references/sentence-recording/choice-page.md` of `analyze-video`). Say that the video is ready only when the review of `references/quality-control.md` is clean and `check` ends well, with the address that opens on the user's device. With two versions, say what is being chosen and which one you recommend.

Changes come back with their second. The next render has the same name: build the page again and it takes the place of the previous one at the same address, and a page left open says that there is a newer version. When the user says that it takes long or stops, read `viewing-times.jsonl`, in the same folder: a line per visit with its browser, how long it took to be ready and to start, the stops, each jump and the seconds in each level.

## Close it

With the user's go, stop the server and close the review:

```bash
python3 <skill-dir>/scripts/stream_levels.py close <piece>/edit/tests/review
```

The levels of a closed review are deleted 48 hours later, by the next page that is built in the workspace or with `stream_levels.py clean`, which can also run on a schedule. Only `.levels/` goes: the render stays, and building the page again makes them again. An open review is never touched.

## See also

- `references/hyperframes/speed-and-encode.md`: the review render
- `references/hyperframes/music-bed.md`: the two versions to choose the music from
- `references/hyperframes/visuals-before-recording.md`: the b-roll page, which streams its renders the same way
- `references/quality-control.md`: the review before showing it
