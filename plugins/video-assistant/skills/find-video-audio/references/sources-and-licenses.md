# Sources and licenses

## Which licenses are used

CC0, CC BY and the free licenses that allow commercial use in a video; a short piece uses only the ones that need no credit ("Credit" below). Out: NC (a brand's piece is commercial), ND (every edit modifies the work), BY-SA (the video would have to carry the same license) and Sampling+ (excludes advertising). A paid source is proposed only with `paidSources` in `true`; a library the user already pays for is used when they say so.

Before choosing a track, check that its license covers every place the piece goes: organic posts, a paid ad, a client's account, an event. "Free for creators" often means only their own channel. Write the exclusions in the license column of `inventory.md`.

## Catalogs

A date says when the terms of that row were last read. When more than `platformLimitsDays` days (90 by default) have passed, read them again before using it. A row without a date is checked file by file. Incompetech, Bensound, Uppbeat, ccMixter and the music of Openverse need a credit, so they are not for a short piece.

| Source | For | License and credit | Limits |
|---|---|---|---|
| Local packs (`paths.sfxPool`) | Effects | Each pack's. Kenney is CC0; the [Sonniss GDC license](https://sonniss.com/gdc-bundle-license/) allows commercial productions without credit | Sonniss forbids redistributing the sounds and AI training |
| [uisfx](https://uisfx.com) 0.4.0, with `scripts/uisfx.py` (2026-12-22) | Interface sounds: 78 cues in 12 styles, synthesized | Audio CC0, no credit | Short MP3 files at 64 to 96 kbps: fine for a click, not for a lead sound |
| Openverse, with `scripts/audio-search.py` | Freesound effects, Jamendo music, images | CC0 or CC BY | See "Openverse" |
| Pixabay (2026-10-27) | Music and effects | Pixabay Content License: commercial use, no credit | Its terms forbid automated collection: the user downloads by hand. A track whose page says "Content ID Registered" is discarded, because the platforms claim it; record that result with its date |
| [Mixkit](https://mixkit.co/free-sound-effects/) (2026-12-18) | Effects | Sound Effects Free License: commercial use, no credit | Its terms forbid bulk downloads with scripts: the user downloads by hand. Its music has another license |
| [Incompetech](https://incompetech.com/music/royalty-free/) (2026-12-22) | Music | CC BY 4.0, with the credit text its page gives | The catalog is at `https://incompetech.com/music/royalty-free/pieces.json`; one chosen track at a time with `curl -fL "https://incompetech.com/music/royalty-free/mp3-royaltyfree/<filename with %20>"`. Well known: it may sound familiar |
| [Bensound](https://www.bensound.com) (2026-10-27) | Music | Free with credit | Small catalog; the user downloads by hand |
| [Uppbeat](https://uppbeat.io/pricing), free account (2026-12-22) | Music and effects | Credit text given by the site | 3 downloads, for individuals on their own channels: never for a company or a client |
| ccMixter (2026-10-27) | Music | Only its CC BY tracks | Uneven |

**Only for YouTube.** They are free there and their terms promise nothing on other platforms, so they go only in a piece that is published on YouTube alone:

- The [YouTube Audio Library](https://support.google.com/youtube/answer/3376882) (2026-12-22): some of its tracks also need credit in the description.
- Any "free for YouTube" or "free for creators" catalog whose license names only that platform, or that clears a video by its channel.

**Not used:** the libraries inside the apps (they cover audio added in the app, not burned into the file), Suno and Udio (open litigation, changing terms), MusicGen (weights for non-commercial use), the BBC archive (non-commercial) and sites whose sounds declare no license.

In `paths.sfxPool/index.json`, store an array of entries like
`{"file":"pack/slide.wav","name":"Slide","tags":["paper","card"],"license":"CC0 1.0","source":"pack page URL"}`.
Search terms match names, tags and license. Keep packs and license evidence outside the repository.

## Openverse

Use the [official API](https://api.openverse.org/v1/) with optional client credentials (see Credentials below). Budget anonymous requests at 20 per minute and 200 per day, including detail lookups. Respect HTTP 429: `audio-search.py` says when the quota is exhausted and when Openverse rejects the credentials, which need different fixes.

Openverse repeats what the source declares, so `python3 scripts/audio-search.py music <uuid> [<uuid> ...] --download <candidates>` (or `sfx`, or `image`) compares it with the original page: a different license is not downloaded, and one it cannot read is checked by hand on the page it prints, or skipped. Keep the `.license.json` it leaves next to each file: it is also what a wrongful claim is disputed with.

What arrives through Openverse: from Freesound, a 128 kbps preview; from Jamendo, an MP3 at about 192 kbps; from Flickr, 1024 px on the long side, short for a full vertical screen; from StockSnap, a thumbnail; from Wikimedia, the original.

### Images

`python3 scripts/audio-search.py image "flour bowl" --aspect tall`. A free license covers the author's rights, not the people or the brands in the picture: discard a photo whose subject is an identifiable person, a logo or a product, and one that looks like someone else's commercial work uploaded as free. In a short piece, only CC0 ("Credit" below). The credit of the others: `Image: "<title>" by <author> (CC BY 2.0)`, with ", edited" when it is cropped or retouched.

### Credentials

A registered application whose email is verified gets a higher quota than anonymous use. Registering is the user's action, never the agent's: it sends the user's email and a description of their project to Openverse and accepts its terms on their behalf. The agent may prepare the command below; the user runs it, or asks the agent to run it with the name, description and address they give.

1. Register with a name no other Openverse application uses (up to 150 characters), a description of what the project uses Openverse for and a contact email. Save the response straight to a new file outside the workspace, so the secret never shows in the terminal or the chat:

   ```bash
   (umask 077; mkdir -p ~/.local/share/openverse
    curl -sS -X POST -H "Content-Type: application/json" \
      -d '{"name":"<unique name>","description":"<what the project uses Openverse for>","email":"<address>"}' \
      -o ~/.local/share/openverse/credentials.json \
      https://api.openverse.org/v1/auth_tokens/register/)
   ```

   The response holds `client_id` and `client_secret`, and Openverse never shows the secret again. Never write over an existing credentials file: it may hold the only copy of an earlier secret. A failed registration (a name already taken, for example) saves the error instead, so check that the file has both keys without printing it: `python3 -c 'import json, os; print(sorted(json.load(open(os.path.expanduser("~/.local/share/openverse/credentials.json")))))'`.
2. Point the workspace to it: `audio.openverseFile` with the file's path, or `audio.openverseEnv` with the name of a variable that holds the same JSON (see [workspace overrides](../../../CONVENTIONS.md#workspace-overrides)). `audio-search.py` refuses a credentials file inside the workspace.
3. Open the link in the email Openverse sends to that address. It cannot be resent: if it is lost, register another application with another name. Until the email is verified, the application gets the anonymous quota with no error or warning.
4. Check the state with `python3 scripts/audio-search.py credentials` or the `check-setup` skill: both ask for a token and print `anonymous`, `unverified` or `verified`. Openverse answers HTTP 401 `invalid_client` to a wrong id or secret. To read the application's state by hand, call key_info as `https://api.openverse.org/v1/rate_limit/?nocache=<timestamp>` with the bearer token: Cloudflare caches `/v1/rate_limit/` regardless of the token, and without a unique query string it returns an answer stored for another client.

## Credit

A short piece (a video, a carousel or a post) goes with sounds, music and images that need no credit: its caption is short and has no credits or links. A file that needs one is for where the credit has its place, such as a long video's description or a web page.

When the user keeps such a file in a short piece, knowing it, the credit goes at the end of the caption, never on screen, in one line without web addresses, which stay in the receipt. CC BY 4.0 asks for the author, the license and whether it was modified, so several files share one line: `Sounds: <author>, <author> and <author> on Freesound (CC BY 4.0), edited`. CC BY 3.0 also asks for the title, and a site that gives its own text gets that text. A version with no caption (a Story, a file sent by message, a screen at an event) uses a track that needs no credit; if there is none, that version alone shows it on screen for its reading time.

## Register

Two files in `media/audio/`, as the video-assistant plugin's `CONVENTIONS.md` defines them, plus the piece record. Column names are written in the user's language.

`inventory.md` describes the library: one row per file, grouped under a heading per folder. A file enters with its row and leaves with it.

```markdown
## sfx/hits-and-impacts

| File | Duration s | Origin (source, URL, author) | License | Required attribution | Notes |
|---|---|---|---|---|---|
| <file> | 0.24 | Freesound, https://freesound.org/s/<id>/, <author> | CC0 | None | System sound: cut hit A |
```

- Origin: source, page link and author, or synthesis settings; for generated music, the model with its version, the prompt, the seed and the date.
- License: include the version and restrictions.
- Required attribution: a CC BY file always carries "edited" in it, because preparing a file (trimming, normalizing, looping) modifies it and CC BY requires saying so.
- Notes: what the next piece needs to know about the file: the system role it holds, where the hit or the landing falls inside the file, limits such as "sketch only".

Keep the original receipt beside each candidate.

`log.md` records use: one row each time a piece prepares or uses a file, newest first.

```markdown
| Date | Piece | File | Prepared | Used for | License and credit |
|---|---|---|---|---|---|
| 2026-11-19 | 2026-11-16-<slug> | sfx/hits-and-impacts/<file> | Trimmed, sample peak -3 dBFS | Cut hit at 0.9 s and 12.4 s | CC0, no credit |
```

Each piece's `piece.md` has an Audio section with the files used and, for a file that needs a credit, its text and where it goes.
