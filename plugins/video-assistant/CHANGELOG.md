# Changelog

All notable changes to the video-assistant plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.33.0] - 2027-01-02

### Changed

- `write-caption` writes captions of 50 words at most, without counting the hashtags, and with no web address. Sources, method, versions, requirements and credits stay out of them: what keeps the viewer from believing something false is said in the piece, and the rest goes in its record or in the creator's own comment. It reads the guide of each channel first, and what that guide says of captions wins. When the finished piece has a sound, music or an image that needs a credit, it asks whether to change it or to keep it with its credit in the caption.
- `find-video-audio` and `edit-short-video` propose for a short piece only music, effects, photos and footage that need no credit. The credit of a file the user keeps is one line without web addresses, which stay in its receipt.

## [1.32.0] - 2027-01-02

### Changed

- `recommend-video-hook` is rewritten around one idea, the direct hook: the first line names the thing, or says the problem as it is, and hits. "The direct hook" of `PROCESS.md` replaces "The plain promise", which left out problems, mistakes and warnings and let news go out with nobody behind it, or with a loose advantage instead of what the thing is; the old links still land on it. The script, caption, cover and visual video skills link to it.
- All 24 types of hook are used in every piece, and the five options of a table are of five different types, instead of five results in one type. Their forms and examples are rewritten without scenes, metaphors or answers held back, in a single file, `references/hook-types.md`, with the 23 spoken formulas. It replaces the index and the six files of cards.
- What the user writes is read first and wins. `editorial/hook-references.md` keeps one row per piece with their line next to the ones they turned down. A list in the older format is moved to that table the next time the skill reads it; until then `check-hooks.py` asks for it.

### Added

- `check-hooks.py` stops a table of hooks before it is shown when the user's lines were not read in their current version, when two options share a type, or when one repeats a line they turned down. Map `Hook references read`, `Closest line of theirs`, `What they wrote or chose` and `What they turned down` under `fields` when the workspace is not in English.

### Removed

- The gates, the score and the simulated readers of the hooks (`read-hooks.py`), which took names out and left the plainest line behind. `commands.localReader` still reads scripts.

## [1.31.1] - 2027-01-01

### Changed

- `schedule sync --write` writes in `- Published at:` the time Buffer says a post went out, with its zone. `- Schedule:` keeps the planned one.
- `write-short-video-script` shows the script in the chat one block per beat, never as a table.

### Fixed

- `schedule sync --write` says why an uploaded copy of a published piece stays. When the store refused to delete one, it ended well and only said `media cleanup: {}`. Now it names each copy and its reason, exits with 1 when one could not be deleted, and tries again the copies an earlier run left, also when the record already says published.
- `buffer media cleanup` goes on when one file cannot be deleted and lists it in `failed`, asks Buffer once for each post, and says when Buffer did not answer for one. An R2 refusal (401 or 403) names the file and the token to check.
- `buffer media cleanup` and `schedule sync --write` keep the copy of a post that only notified the phone, which is not out yet. It goes when its record says published, or with the new `--published <id>,<id>`.
- Only Buffer's own "Post not found" counts as a deleted post. A failed answer with "not found" in it, such as an HTML 404, could delete the copy of a scheduled post. `schedule sync` says that Buffer did not answer and exits with 1.
- `schedule sync --write` always keeps the copy of a post that Buffer no longer has and its record gives as scheduled, also when another post goes out in the same run. `buffer media cleanup` deletes it, unless `--scheduled <id>,<id>` names it.

## [1.31.0] - 2026-12-30

### Changed

- `schedule` blocks a channel whose record has no `- AI:` line, on Instagram, TikTok and YouTube, instead of only warning. Write `- AI: yes` or `- AI: no` in the header of the pieces still to be scheduled, or in the section of the channel. With `--ai` the line is not needed.
- `write-short-video-script` narrates a news piece: what the thing does, in order and without examples, except one the news is not understood without, in one sentence and later on. Each beat gives a new fact, some beat proves the hook, and the payoff is the last new fact instead of the hook in other words.
- A price or a unit the audience does not use, such as what an API charges for people who pay a subscription, stays out of the voice, the screen, the cover and the caption ("Proof" in `PROCESS.md`).
- When a workspace asks for a kind of line in one place, such as cover headlines that shout the problem, every option there follows it, the recommended one too. `design-reel-cover` reads the headlines the user approved and rejected and writes down the new ones.

### Fixed

- `schedule run --now` writes the publishing time in `- Schedule:` always with its zone, also when the record already has one.
- `schedule cleanup` no longer leaves a finished piece waiting because a web page or an SVG of another one names its folder in a comment or in its text, or a stylesheet in a comment. Tags, scripts, styles and templates still count, and so does a name with a quote, a `=` or the bracket of a call right before it.
- `schedule cleanup` no longer takes a loose folder without a date that may be of several pieces, because another piece has that name in its own or something in the folder is called like another piece. The list says of which pieces it may be; with the date of its piece in its name, it is that piece's.
- `schedule cleanup` keeps a whole loose folder while a piece still open names it or one of its files, also in a text and when the folder is reached through a link.
- `schedule cleanup` keeps the files of a path it cannot read whole. With a space, `%20`, `?v=`, a wildcard, a list in braces, a variable or `...`, every file that begins like the part it can read stays, or the whole folder; `//`, `%2F` and capitals no longer hide a path. A wildcard in the name of the folder counts for each piece it fits, a loose folder named in the middle of a list counts as named, and so does an image that the record names in any of those ways.
- `schedule cleanup` keeps the files and subfolders that a text with the folder of their piece names by their name alone, such as "from `../bread/`: `crust-1.png` and `crust-2.png`", and looks also in the repositories inside the workspace, in the folders of `paths.workMedia` that are of no piece and in the links git does not have yet. A link that a path in use goes through stays.
- An AI line inside a comment that starts its line in the record is not read.

## [1.30.0] - 2026-12-29

### Added

- Three effects over the shot or on the whole frame. `progress-line`: a light runs along a groove and lights each step or date when it is said. `receipt`: a paper unrolls with two to five real amounts and their source, and the total, which the script adds up, drops on it. `profile-grid`: the covers already published on a wall, the last one dropping into its place, with the call on a plate.
- The skill `add-video-effect`: from an effect the user saw to one of the catalog. It takes the idea and never the look or unlicensed code, screens it, remakes it with the brand's tokens, tries it on takes that differ and waits for the user's yes on the frames. `check-effect-files.py` says what in its files would break it, and `try-effect.py` places and checks every case on every clip and puts them on one sheet.
- A workspace can have effects of its own in `paths.effects` (`effects/` in its brand guide by default). `effects.py` and `check-effect.py` read both catalogs, and with the same `id` the workspace's wins. `paths.effectClips` holds the takes a new effect is tried on.
- `check-effect.py` checks that the light of a `progress-line` is at each stop when it is said, and that each cover of a `profile-grid` is the picture that was given.

### Fixed

- `check-effect.py` no longer says that a dot or a comma is covered when the soft edge of another letter has its color.

## [1.29.1] - 2026-12-29

### Changed

- `schedule-social-piece`, `design-reel-cover` and `edit-short-video` name the `optimize-images` skill of the design-assistant plugin, when it is installed, where they prepare images. Without it they work as before.

## [1.29.0] - 2026-12-29

### Added

- `write-short-video-script` has a structure for lists ("List" in `references/structures.md`): the number and the name of each point first and on screen until the next one, the same form in all of them, how many fit and how to close.
- Every script is heard once by someone who has not read it, a person when there is one at hand. Without one, `check-script.py --reader` takes their place, also asks what to do about each point, and the user is told that no person has tested it.

### Changed

- The thing is named before its example, not only before a comparison, and a comparison comes after the literal sentence.
- What the close offers is also seen working in the body, after advice that already works without it.
- The number and the name of each point of a list stay on screen: `write-short-video-script` and `edit-short-video` no longer count them as text that repeats the voice.
- The reference pace for Spanish comes from the original study: 170 words per minute with dense text and 190 with light text, instead of a mean of 152.
- What tires is the joke, the anecdote or the fact that does not explain the point, not a long list. Words that say where we are ("the second one is…") may stay.
- With a script critic, the four looks are the critic's and are not done twice.
- A reading by simulated people finds faults and is never shown as proof that a hook or a script works.

### Fixed

- `schedule` reads the AI label of the record in the plugin's words and in the workspace's (`- AI: yes` where the workspace writes `- IA: sí`), whatever its bullet, indent or bold. It blocks the channel, naming the line, when the value is neither a yes nor a plain no, and when a line says yes under another name or in a section nobody reads. With no line at all, the plan warns. Before, the piece went out without the label.
- `check-script.py` asks for the reading by someone new in every script, not only in those with an offer or a list.
- The educational structure no longer carries one example through the whole video: each screen is understood without remembering another.

## [1.28.0] - 2026-12-28

### Added

- The script's review page shows what a piece without a voice also needs reviewed: the code blocks inside a beat (a prompt, a command) line by line, the whole caption with its paragraphs, the YouTube title, the date and the table of what changes from the approved text. The caption, the title and the date are read from `script.md` or, when it does not have them, from `piece.md`. A piece without them gets the page it had.
- `paths.scriptLabels` in `video-assistant.json` names one file with the texts of the script pages in the user's language, for every piece. The `labels.json` of a piece still works and wins over it.
- The table of hooks on the review page shows the `Why` column of `hooks.md`.
- `check-script.py` in `write-short-video-script` checks two new lines of "Concept" before anyone sees the script: `Offer`, what the close offers, and `List`, the points of a list. It fails when no earlier beat names the offer, when a point is not numbered and named, in the voice and on the screen, before its example, and when nobody new has read the script. The review page is not built until it passes; a script without those lines still opens, with a warning.
- `read-hooks.py` in `recommend-video-hook` and `check-script.py --reader` write the reading for someone who does not know the piece, and `commands.localReader` in `video-assistant.json` lets a small model of your own machine answer it.
- "Blind readings" in `PROCESS.md`: they go in a separate conversation opened in an empty folder, never in a subagent, which receives the brief too.
- The recording page has a link back to the review page.

### Changed

- The simulated readers of the hooks cost one call to a small model, with every candidate that passed the gates and three people in it, and at most one more with the rewritten ones and the two best. The gates decide first and win: a reader says what is not understood, and whether they would stay only breaks a tie.
- The recording page marks only the clips that stay open. "Closes" is no longer repeated in each one, nor taken from "How to say it".
- Unknown keys in a file of texts of the script pages are ignored with a warning instead of stopping the page.
- With another hook picked, the review page changes the beat that opens with the hook also when it is called "1. Hook" or has another name, and also its on-screen text when nobody speaks, and says which beat changes and that the rest is still written for the hook of the script.
- After every change to a script, also beat by beat, the whole updated script is shown with what changed marked.
- When nobody speaks, the review page only offers the views of the script that have something in them.
- The jumps of the review page leave each section below the top bar on a phone too, and its summary shows every line.

### Fixed

- On a phone, the views of the script on the review page go in two rows, so "Concept" is not cut.
- `schedule cleanup` says which piece another one waits for (`waits_for`). A finished piece whose files are all in use elsewhere is listed as `waiting`, not as `nothing left`.
- `schedule` sends the list under `- Alt text:` even when that line says something too. A note there without a list ("one per slide", "N/A") and a text of the list still to be written (`…`, `<what slide 1 shows>`, "pending") block the channel, naming their lines, instead of going out as alternative texts, and a description that goes on in the next line is sent whole.
- `schedule sync` says which channels it does not check because the status of the record is none of the workspace's, and ends with an error. For a status in the plugin's own words where the workspace uses others, `plan`, `sync`, `review` and `cleanup` say how it is written.
- The note on `editPost` in `buffer-api` says what Buffer keeps when a field is left out and what it replaces.
- The review page no longer takes the recommended hook for a chosen one: it says that no hook is chosen until someone picks, and picking the recommended one saves it.
- A `## ` line inside a code block of `script.md` or `hooks.md` no longer ends its section.

## [1.27.0] - 2026-12-28

### Added

- The hook references of a workspace have a table of what the user approved and rejected, with their words. `recommend-video-hook` reads it before writing anything, in the version of the remote's default branch, says in the delivery which version it read, and adds a row with every choice, approval, change or rejection in the same turn.
- A hook the user wrote goes in the table as it is, whatever its type: no gate or score takes it out.
- `commands.sources` in `video-assistant.json`: a command of the workspace that prints the rules a piece is written with, as they are now. `recommend-video-hook` and `write-short-video-script` run it before writing.
- With a voice, no graphic delays or covers the first word of the video.

### Changed

- By default a hook, a title, a cover headline and the first line of a caption are a plain promise: they say what the person who watches gets, with a result verb and the concrete thing, and the support line says how or with what. "The plain promise" in `PROCESS.md` is the only definition; every skill links to it.
- "Stop…" is a plain promise when it names a concrete problem the person recognizes and the support line says what they take away. It is not with a metaphor, a riddle, blame, or a support that promises nothing.
- Any other hook built on a problem, a mistake, a contrast, a question or curiosity is offered only when the workspace or the user asks for it, and is never the recommended one. No gate, score or reader takes out a plain promise for saying its whole answer.
- The options of the table change the result they promise, not the mold. Its last column is now `What they get` instead of `The question it leaves`; the review page opens both.
- The rubric scores "Result" and "How or with what" instead of "Contrast or tension" and "Open unknown", still out of 16.
- Readers who do not know the piece can only say that something is not understood: they no longer take hooks out, order them or change one the user approved.

## [1.26.0] - 2026-12-28

### Added

- Eight effects that take the whole frame, for the moment of a video that matters and with nobody on camera: `word-window` (a clip plays inside a word), `text-ribbon`, `ink-burst`, `neon-sign`, `eclipse`, `full-figure` (a disc covers the share of the screen the percentage says), `share-out` (a total splits into parts to scale) and `cursor-walk` (a cursor uses real screenshots of a page). Each one says what it is for, what it is not for and how many times it can go in a video. The brand guide wins over the catalog: `neon-sign` is not offered when the guide rules out neon.
- An `eclipse` hands its ring to the `full-figure` that follows it, and a `full-figure` its disc to a `share-out` of that same number.
- `check-pace.py` in `edit-short-video` finds where nothing new comes on screen for 2 seconds or more (5 with a person on camera), a closing that lasts longer than it takes to read it and react, and a video whose first 2 seconds do not say what it is about. `check-render.sh` runs it on every render, and what it finds is fixed before the user sees anything.
- `check-text-size.py` in `edit-short-video` measures the letters on the rendered frames, not the size the composition declares, and fails the render when one is seen below its least size. `check-render.sh` runs it too. What is not there to be read (the menus of a real screen, the small logo of the brand) is declared in `edit/small-text.json` with its reason.
- The review looks at the video once at normal speed with someone who has not seen it, who says what they read, what they saw and what they missed.
- What the viewer has just read becomes the object of the next scene, when both talk about the same thing.

### Changed

- The thing itself is shown by default: the product, the screen, the document or the result the line names. A visual world or a metaphor goes in only when the user asks for it, or as an alternative beside a direct direction, which always comes first and is the recommended one. The script, hook, ideation, cover and editing skills say the same.
- One thing to look at at a time: a text to read and an action to follow do not run at once in two places. Short subtitles close to what is being looked at do not count.
- The least a text can have goes up from 36 px to 56 px for a sentence and 48 px for everything else, on the 1080 canvas. The effects, the visual video template, the space map and the cover example follow it: a text that does not fit at that size is refused, never shrunk.
- A workspace sets its own least size with `edit.minTextSize` in `video-assistant.json`, one number or a sentence and everything else, and it wins. Without it, a guide that says it ("Minimum text size: 60 px") is followed when it asks for more.
- `effects.py list` says how many times each effect can go in a video.
- The effects ask a font with optical sizes for the one of its large letters, whose thin strokes still show on a phone.

### Fixed

- `check-effect.py` could take the thin strokes of a serif font for another font.
- `real-chart` and `tier-list` mix their backgrounds with the one of the brand, so their letters stand out in a dark brand too.
- The line under a `before-after` goes in two lines when it needs them and stays clear of the buttons of the app.

## [1.25.1] - 2026-12-28

### Changed

- Hooks are always shown in a table with the type of each one and one recommended, also on the script's review page and when another skill shows them. `recommend-video-hook` is the only one that says how, and it now covers the cover title of a carousel and the first line of a post.
- It writes at least 20 candidates and shows the best five, instead of the ten it writes. Each one has to pass four gates: one concrete thing at stake, a question only the piece answers, understood in two seconds and a promise the piece keeps. Three new readers, who do not know which one is preferred, compare the best eight before the user sees any.
- `hooks.md` holds that table. The review page still opens the numbered list and the earlier table.

## [1.25.0] - 2026-12-28

### Added

- `schedule cleanup` in `schedule-social-piece` deletes what a finished piece no longer needs: its tests and intermediates once it is out on every network, and its recordings, project and final video the hours later that `cleanup.materialAfterHours` says. It reads the records of every worktree, takes the hour of each network from Buffer and checks that no other file of the workspace uses what goes. `cleanup.folders` adds the folders where a workspace leaves loose files. Without `--yes` it only lists, and it always names what it does not see or touch. The texts, the cover and the approved images stay, and `- Keep: yes` in the record keeps everything. A section it cannot read as one network counts as not published, unless `cleanup.ignoreSections` lists it, and the copies of a record have to agree on what is discarded.
- `discarded (YYYY-MM-DD)` as the status of a channel.
- One alternative text per image: `schedule-social-piece` sends the list under `- Alt text:` with the slides, and `buffer post create` and `post edit` take `--alt-text-file`.

### Changed

- A carousel is only scheduled with as many alternative texts as slides, or with `- Alt text: none`.
- The sounds page loads each sound whole before it plays it.
- A piece is approved whole, its images or video with its caption, date and AI label, when the workspace's review guide asks for it.
- The small logo a brand guide asks for stays fixed from the first frame to the last, goes in the proposal and is checked on the render.

### Fixed

- `buffer post edit` keeps the alternative text and the tagged people of each image, and creating or editing a post fails when the post read back lost an alternative text.
- The pages of takes, sounds and script say that a choice was not saved when the server takes more than 5 seconds, instead of waiting without an end.

## [1.24.0] - 2026-12-27

### Added

- The review render is watched on a page, once, and what is approved there is approved. `review-page.py` in `edit-short-video` builds it: it plays the video at 1080x1920 without downloading it whole, in three levels that differ only in how compressed they are, says which one is on screen and can stay in the highest. Two versions that differ in the music go on the same page, which changes from one to the other at the same second.
- `stream_levels.py` in `edit-short-video` makes those levels, checks that an open page answers, and deletes the ones of a review closed 48 hours ago. The render stays.
- `viewing-times.jsonl`, beside the review page: how long each visit took to start and how much it stopped.

### Changed

- The go on the review render also orders the final render, without another question. The user is told only if something changed.
- The b-roll page plays its renders in the same levels. `--no-levels` leaves them out.
- `serve-choice-page.py` keeps one connection open for all the pieces of a video, lets the browser keep what does not change and compresses the pages.

## [1.23.1] - 2026-12-27

### Changed

- The copy of a video the user reviews keeps 1080x1920 and loads fast, also when it has to be lighter to be sent.
- A choice between versions says first what is being decided and then only how they differ.
- An educational script about how something works explains the mechanism before the advice, simplified and never left out.
- A brand guide can ask for a small logo on screen from the start in a piece made to be shared. Without it, there is still no logo.

## [1.23.0] - 2026-12-27

### Added

- Guide for Gemini in the README: how to install and use the plugin in Antigravity and its skills in Gemini CLI, and what is not the same there. The plugin has a manifest for Antigravity, `.antigravity-plugin/plugin.json`.
- `edit-short-video` and `design-reel-cover` call the `prevent-design-slop` skill, when it is installed, before designing and before the user sees the result. It only warns.
- `data-enter` in the template of a visual video: how each block of a scene enters.

### Changed

- The background of a video changes with the content: it moves to present the topic, between ideas, in the key line and at the close, and is plain or still while there is something to read or look at.
- One protagonist per screen focuses in and the rest enters as what it is, instead of the same entry for everything. The recipes of the label, the giant typography and the window follow it.
- The template of a visual video has a place as its backdrop instead of two glows, one list instead of a card per step, and no line above the headline that adds nothing. The worked example of `design-reel-cover` loses its halo, its rotated pill and its tilted card.
- A highlighted line has no bar at its side, a glow goes only behind the fact that matters, and a kicker goes in only when it adds a fact.
- `generate-ai-images` asks for objects that could exist and be used, and checks it.

## [1.22.0] - 2026-12-27

### Added

- The music is chosen on two whole versions of the finished video that differ only in the bed. `music-versions.py` in `edit-short-video` makes them from a single render without music: it encodes the image once and mixes each bed in seconds. `final-encode.sh --image` takes an image that is already encoded and writes only the audio.
- The voice of a voice-over is chosen on a short fragment of the script with each candidate, before anything is timed.
- `links` in `video-assistant.json`: the pattern of the short link of each channel. A piece gives every channel its own link, and `schedule-social-piece` checks online that each one reaches its page before it schedules.

### Changed

- The edit proposal of a video without a camera is one frame of each screen, and the user approves them before the edit is built. The visual test asks again only for the screens that changed since then.
- The choice page is for effects. It takes music only when `edit-short-video` is not installed or the user asks to hear the candidates first.

## [1.21.0] - 2026-12-26

### Added

- Five more effects in `edit-short-video/assets/effects/`: a pen that circles, underlines or points at something on screen (`marker`), two real clips of the same thing under one curtain (`before-after`), a board where things fly to their level and that says it is an opinion (`tier-list`), real headlines that pile up around the word they share (`same-word`) and a term, a name or a price on a strip of tape, a note or a price tag (`tag`). `same-word` is never proposed, only used when the user asks for it, and `tier-list` is proposed only when the script sorts things into levels: their records say so in `offer`, which `effects.py list` shows.
- `check-effect.py` also fails when the pen's stroke cannot be seen or a clip did not load.

### Fixed

- `check-effect.py` takes its frames after running the timeline to its end and back, as the render does. An element that comes back hidden from that run passed the check and was missing from the video.
- `check-effect.py` could fail a short text on a tilted plate as if the browser had drawn another font.

## [1.20.0] - 2026-12-26

### Added

- The effects of `edit-short-video/assets/effects/` are offered where they fit: in the first frame of a hook, with the visuals of the script and in the edit proposal. Each one comes in a sentence, with what will be seen and why there, and the user chooses; when none fits, none is offered. The skills read the catalog each time, so a new effect is offered as soon as it is in it.

## [1.19.0] - 2026-12-26

### Added

- Five more effects in `edit-short-video/assets/effects/`: a list whose steps are ticked when they are said (`live-checklist`), the official logos of two to five brands joined by a cable (`logo-link`), a room that goes dark and leaves a light on the speaker (`lights-out`), a stamp that hits what is on screen (`stamp`) and the accent color flooding the room around the speaker in black and white (`color-punch`).
- Effects with a layer behind the speaker and another in front, and `"cut": true` for an effect that stays whole until the cut at its end.
- `check-effect.py` also fails when a logo did not load or cannot be seen on its card.

### Changed

- `real-chart` can be proposed like the other effects, when the voice gives figures that are understood better side by side. No effect replaces a scene or a metaphor that is already approved, nor takes off the screen a figure the voice says.

### Fixed

- The effects of 1.18.0 drew words with "fi" or "fl" with joined letters in the fonts that have them, not as they had been measured.
- `check-effect.py` could take a hand for the speaker's face and fail an effect that covered nothing.

## [1.18.0] - 2026-12-26

### Added

- The base of a library of effects in `edit-short-video/assets/effects/`, with its first three: a word that rises from behind the speaker's head (`word-behind`), an idea struck out and replaced (`strike-replace`) and a chart to scale with its source on screen (`real-chart`), which is used only when the user asks for it or the figures have no other image. The piece gives only the values; colors and fonts come from the brand tokens. No skill offers them yet: its `README.md` says how to use them and how to make another.
- `effects.py` measures the shot, places the effects of `effects.json` in the composition and refuses the ones that do not fit, saying why and what to use instead.
- `check-effect.py` checks them on the frames of the composition: letters covered or cut, the speaker's face covered, low contrast, a bad cutout, text under the app's interface, columns out of scale and effects edited by hand.

## [1.17.0] - 2026-12-25

### Added

- `schedule review`: looks in Buffer for every piece its record does not give as published, before a calendar counts it as pending, and lists the ones already out, past their time, failed or not in Buffer, the pieces without a record and the published ones without their 7-day results. It only reads.
- Step 16 of the process, Results: seven days after publishing, the metrics of each channel and one decision, in `- Metrics:` and `- Decision:`.
- `- Cover: none` and `- Caption: none` in a channel's section, for a channel that goes without one.
- `- Slides: <number>` in `piece.md`: `schedule-social-piece` blocks a carousel with another number of slides, and warns when the record does not say it.
- Before exploring directions for how a video looks, the agent asks whether the user already has an image in mind.
- Every figure of the finished image or video is checked against its source: number, unit, what it measures and what it is a share of.

### Changed

- The state of a piece is only the `- Status:` of each channel: the header of `piece.md` no longer has one.
- The cover of a video without a camera skips the choice among ten frames and is designed from the video's own material.

### Fixed

- `schedule-social-piece` takes as approved only `approved`, with at most its date: "approved only the text" was scheduled.
- `schedule-social-piece` no longer publishes on a channel a video named for another network, nor the archive copy when there are other videos.
- A step 13 or 14 skipped "for TikTok only" no longer removes the cover or the caption of the other channels, and the plan says when a post goes out without text.
- `schedule-social-piece` blocks the video when `edit-short-video` is installed without its compressed-audio test, and reads the record of that test also where the skill is not installed.

## [1.16.1] - 2026-12-24

### Added

- `schedule-social-piece` reads `- File:` and `- Cover:` in a channel's section, the video and the cover of that channel, before looking for them by name. One that does not exist blocks the channel. A workspace with its own labels maps them in `fields`.
- `schedule-social-piece` also takes carousel slides named `slide-01.png`.

### Changed

- `generate-ai-images`: with several ideas for one image, each is shown first as a simple sketch and only the one the user chooses is generated in final quality.

### Fixed

- `schedule-social-piece` reads as the time zone all that follows the time in `- Schedule:`, and accepts only `Area/City` or `UTC`. `(UTC-4)` was scheduled in UTC, and an abbreviation in the piece's zone or, when it came from the configuration, in the one Node gives it.
- `schedule-social-piece` and `compressed-audio-test.py --check` refuse a video accepted by measurements when the acceptance has no measure.
- `schedule-social-piece --type story` with a carousel's slides is refused: it was scheduled as a carousel post.
- The video with the cover stuck on is made again when another video or cover is chosen, also when it is older than the copy.

## [1.16.0] - 2026-12-23

### Added

- `scripts/check-screen-changes.py`: looks at every change of screen of a finished video and fails when two screens are seen at once. A dissolve the piece asks for is declared in `edit/overlaps.json` with its reason.
- `scripts/check-brand.py` and `"identity"` in `video-assistant.json`: each workspace declares its brand's sounds, logos and colors, and the other brands its pieces must not be mistaken for. The check fails when a sound, a logo or a color of a piece is another brand's, also a sound with the same notes in another timbre. A piece about a brand names it in `piece.md` (`- Brands:`).
- `compressed-audio-test.py --measured`, for a user who asks to go on without listening: it compares the compressed files with the deliverable and records an acceptance by measurements, with its figures and apart from `listened`. `schedule-social-piece` takes it and says in the plan that nobody listened.
- `buffer` uploads media to Buffer itself, up to 100 MB per file, when the workspace has no store of its own (or with `BUFFER_MEDIA=buffer`). The key needs the `assets:write` permission, which keys created before 2026-12-03 lack. Buffer's documentation does not say whether its free plan includes these uploads.
- `check-names.py` in `analyze-video`: finds a pause inside the name of a company or a product in a synthetic or cloned voice, which has to say it in one go.
- News scripts: the company announces, and in a test, a demo or an example what acts is the model or the product.

### Changed

- A change of scene in the visual template is a clean cut or a camera move: no screen turns transparent over the next one.
- A media store is optional for `schedule-social-piece`, and `check-setup` no longer reports one as missing.
- The brand motif plays only in the moments that "Sound identity" gives it, the success sound included.

## [1.15.0] - 2026-12-23

### Added

- "Proof" in `PROCESS.md`: what a piece presents as proof is data from the official source or real work by others, with the source on screen. Nothing made for the piece (a before and after of its own, "a test we ran", a built screen) is.
- `scripts/verify-music-end.py`: measures on the bed and on the exported file that the music goes down little by little and dies on the last frame, without a cut, a jump or a silence before it.
- `scripts/check-cutout.py`: measures how far the edge of the head jumps between frames in a cutout, and fails above 6 px.
- Phones on screen look like one in use, every click has its reaction and leaves its new state, and labels over someone else's footage are short and carry the author's handle.
- Hooks: an affirmative headline that reads as a question in capitals is rewritten. Scripts: a figure of cost or improvement says compared with what, examples are told by what they achieve, and names and titles say what the thing is.
- 3D letters seen from above get a camera that comes down until they read clean, and an object in front of a word is whole or the letters show complete.

### Changed

- An educational piece says early what the viewer loses or gains, before how anything works inside, with a single example from the problem to the solution and nothing its audience already knows.
- `cutout.py` cuts the head apart at full resolution and steadies the mask over three frames in the `portrait` and `command` engines, which take about twice as long.
- Labels come from the visual world of the piece, without a box; the generic card (rounded box, side bar, pill) goes in only when the brand guide or the user asks for it. In a visual video, `pill` is still the key of that label.
- The strongest shot of the material opens the piece and the title never covers it. A title is clean typography or an object of the scene, never 3D by default, and the scenery never covers what has to be read.
- The brand's text color over its accent wins over any contrast check.
- The length of a music bed goes from its entry to the last frame, and only the mix fades it, over 2 s or more.
- `build-visual.py` stops when the music is shorter than the piece instead of repeating it from its start.

### Removed

- `--fade` of `music-loop.py`: the mix makes the only final fade.
- Cutting the music dead, also as the punchline of a sketch.
- The advice to prove a claim with a test, a before and after or a demo of the creator's own, in the research, the script, the hooks and the cover.

## [1.14.0] - 2026-12-23

### Added

- `--help` shows the help in any `buffer` command, as it already did in `schedule`, and runs nothing.

### Changed

- `buffer` and `schedule` stop at an option the command does not take and name the ones it does, before anything is sent. Before, they ignored it, so `buffer post delete <id> --dry-run --yes` deleted the post. An option of another command counts too: `schedule plan --yes` is an error.

## [1.13.0] - 2026-12-23

### Added

- News is a format of its own: the hook gives the news, and the rest explains what it is, what it does, who can use it and its limit. A lesson, a technique or a stance goes in only when the user asks for it, also in the angle the research recommends.
- The review of a script reads its screens or beats in a row: each one leads to the next, about a single problem or fact. The script critic marks it too.
- The examples of a script are as big as what the piece promises.

### Changed

- The beats of a script follow one thread. The most useful one goes first only in a list, whose order is free.
- In every kind of video with a visual direction, and in covers, the user chooses among two or three shown as images, never from a description or with a single option. Before that choice only those samples are composed; the whole piece comes after it.

### Removed

- The rule that a piece about an announcement needs a stance.

## [1.12.0] - 2026-12-23

### Added

- Every script comes with a brief "Effectiveness review", in `script.md` and in the chat: the techniques it uses, in which sentence or screen, and what the four looks corrected. A piece that does not sell is checked for whether it hooks and convinces, without forcing a sale.

### Changed

- Hooks start from the central idea of the piece. A concrete example enters only when it is stronger than the idea; the rubric no longer takes a point from a hook for saying the idea without one, and on a tie the idea goes first.

## [1.11.1] - 2026-12-23

### Changed

- `generate-ai-images` no longer asks to use fictional people sparingly: how often they appear is the brand guide's decision.

### Fixed

- `compare-renders.py` notices another color with the same brightness and another sound at the same level. Before, both came out as "Equal".
- `verify-hyperframes.sh --accept` repeats the verification and records the new version only if its check and its render pass. Before, it recorded the version without checking it. The frames are shown for approval only when everything else passes.
- `check-setup` no longer calls `edit-short-video` ready when HyperFrames was not checked: it says `UNCHECKED` and names what is left.
- The example piece has its progress, with the 15 steps, and the example's format shows it.

## [1.11.0] - 2026-12-23

### Changed

- `edit/compressed-audio.json` keeps one listening per export, so a piece with a video for each channel can have all of them approved and scheduled. Before, testing one video erased the approval of the other. Records with a single listening are still valid and take the new form the next time a video of the piece is tested.

## [1.10.0] - 2026-12-23

### Added

- `buffer media cleanup --posts <id>,<id>` limits the cleanup to the files those posts use.

### Changed

- `--yes=false` and `--yes false` leave the flag off in `buffer` and `schedule`, like `--now`, `--force`, `--write` and the other on-off flags. Any other value is an error, written as `--yes=maybe` or as `--yes maybe`. Before, every value counted as yes.
- `buffer` and `schedule` stop at a word the command does not take, instead of ignoring it and going on. `buffer raw` takes the query as one quoted word.
- A date or time that does not exist is refused instead of moved to another one, and so is an hour the clock change skips or repeats.
- When a piece has slides and a video without its name in `export/`, Instagram is blocked until the video is named or taken out, instead of going with the video.

### Fixed

- `buffer raw` without `--yes` sends only what is certainly a read-only query. Before, a mutation after a comment, a fragment or another operation was sent.
- `--check` rules over `--yes` and `--write` in `buffer` and `schedule`: with both, nothing is scheduled, edited or deleted. Before, `schedule run --check --yes` scheduled.
- A channel written twice in `--channels` creates one post, not two.
- `schedule sync <piece> --write` deletes only the uploaded files of that piece's posts.
- A carousel with PNG and JPEG slides goes whole, instead of only with the PNG ones, and a missing or repeated slide number blocks it.
- When Buffer does not answer for a queue, `schedule run` stops before scheduling on any channel.

## [1.9.0] - 2026-12-22

### Added

- Every script gets four looks before anyone sees it, whether it sells or not: what would make each person leave and what they would change, with only what improves the text applied. The script critic takes them too, when the workspace has one.
- A script answers something its audience asks or lives through, taken from comments, messages or the audience file. When none of them says it, it is asked together with the other questions of the plan. The caption starts from the same thing.
- One sentence of the script settles the doubt that would make the viewer leave, without making it longer.
- The ten hooks have at least four different reasons to keep watching, and each one says which. A test of two hooks changes the reason, not only the template, and so do the cover options.
- For pieces that sell: comments are sorted into doubts, objections and intentions to buy, the script, the hook and the caption promise only what the buyer can check before paying (in the demo, a trial or a sample), and the main objection is answered with proof.

### Changed

- The CTA of the script is the one action the piece is after, and the caption asks for the same one (on LinkedIn, a genuine question). It can be a follow; asking for likes stays out.
- In a demo, the sentence with the benefit falls when the result is already on screen, and the edit keeps it that way.

## [1.8.1] - 2026-12-22

### Added

- **Camera only** is a kind of video of its own, chosen in step 1: someone speaks on camera, with no b-roll, graphics or screenshots.
- `PROCESS.md`, the list of steps and the progress of a piece say in which steps a web page opens (4, 6, 7, 9 and, with visuals built before the recording, 10), what for and whether the user answers on it or in the chat. When one of those steps starts, the message announces the page with its address.

### Changed

- Step 5, Visual direction, is skipped without asking in camera only, and the progress says why. In visual only the user can skip it too; the agent recommends not to and says why. A step the user skipped is not offered again in the edit proposal.
- A visual-only piece gets the review page of its script without the recording page.
- In steps 5, 10, 11, 12 and 13 the images, the video or the audio are shown or sent in the conversation itself, not only as a path, because the user may be on another device. Changes to the video are asked for with their second.

## [1.8.0] - 2026-12-22

### Added

- [PROCESS.md](PROCESS.md): the 15 steps of a piece, from the idea to the publication, with what each one delivers and what it needs from the user. The agent shows the list at the start, reports each step in a few lines and keeps the progress in `piece.md`, so another conversation goes on from the same point. It also covers working without the user (`flow.decider`) and the contract of any way of publishing.
- The kind of video is chosen in step 1: to camera, voice-over or visual only. Visual only is a full kind, with a required choice among 6 to 8 directions, the best three as real composed frames, its own rules and checks, a level every direction reaches (a central image understood without sound or text, depth, light and a camera that leads from one idea to the next) and a visual critic that checks it before the user sees the frames, and four new scenes in `build-visual.py`: `strike`, `check`, `fill` and `zoom`.
- `script.approach`, `"direct"` by default: the idea or the problem first, then what to do and the action. `"story"` makes a story the thread of the piece.
- The full catalog of hooks: 24 types in 6 families, each with why it works, its structure, when to use it, examples, first frame, length, mistakes, audience, evidence with source and date, score and whether it is direct or narrative; the spoken formulas V20 to V23, a table that matches formulas and types, and a ranking that rests on that evidence.
- Settings in `video-assistant.json`, all optional: `maintainer`, `paths.reports`, `paths.icons`, `paths.textures`, `transcription`, `colors`, `schedule`, `flow.publishSkill`, `flow.reviewSkill`, `flow.brollSkill`, `flow.salesSkill`, `flow.decider`, `script.approach`, `edit.screenMode`, `closing`, `paidSources` and `platformLimitsDays`.
- `compare-renders.py` tells whether the final render still is what the user approved, and `verify-closing.py` checks the brand's closing in its box and its sound. `space-map.py` warns about the safe zone of each platform.
- `uisfx.py`: 78 CC0 interface sounds in 12 styles. `audio-search.py` also finds images, checks each license on its source page and, when one download fails, goes on with the rest and says which failed.
- `synth-cue.py` makes six more cues without samples: `whip`, `tap`, `pop`, `creak`, `rise` and `tumble`.
- `check-text.py` finds invisible and exotic characters in public text. Photos and carousels get their alternative text in `piece.md`.
- Rules for pieces that sell or are made for a client, and for delivery by messaging: thumbnail, final fade, master and light version.
- `compressed-audio-test.py --check`, for any skill that publishes to require the user's listening.

### Changed

- The ten hooks come in a numbered list, not a table, and the best one is recommended even when its type was used recently.
- The user's choice of takes is final: it is not confirmed again, and the proposal explains a discarded take only when there was a doubt or the choice changed.
- Every page takes its texts from `labels.json`, in the user's language, and its colors from the workspace.
- `expressions.py` looks for the face of the cover in several takes and favors a closed mouth, a frontal face and a gaze at the camera. In `cover`, the default `count` goes from 3 to 10 and `mouth` from 0.06 to 0.
- In a video without voice, a scene needs 0.3 s per word and holds up to 12 words.
- Sounds are searched in the library and the free catalogs at once, tracks without required credit go first, and music generated with AI is the last resort.
- A video without its cover is not scheduled unless the progress of the piece says it goes without one; a Story needs neither cover nor caption. A channel with a full queue stops the schedule before anything is prepared. Deleting a post waits for the user's yes; a new time they give is applied directly.
- AI changes the face, the expression or the gesture of a real person only with permission each time.
- The script template has a `Presenter` column. `Speaker` still works.
- The reference frames of the layout gate are neutral drawings in the colors of the example brand, with the same framing.
- The verified HyperFrames version goes from 0.10.10 to 0.10.44: same frames, check and render of the visual video template.

### Fixed

- `verify-hyperframes.sh` gives both versions the same local copy of GSAP, so a blocked CDN is no longer taken for a difference between versions.
- A cut moved while the user is choosing on the takes page also brings its new note about the face and its warnings.

## [1.7.2] - 2026-12-22

### Changed

- The cover is chosen in two steps: the user first picks its frame among ten distinct, sharp moments of the video, shown numbered in a sheet and as separate files, and only then are the concepts and design alternatives made, all on that frame. No design is shown before the frame is chosen. `edit-short-video` names this order where it hands the cover over.
- `frames.sh` numbers each frame in its contact sheet next to its time.

## [1.7.1] - 2026-12-22

### Added

- `flow` in `video-assistant.json`, unset by default: `flow.scriptCritic` names a critic every script goes to before the user sees it, and `flow.schedule` set to `true` takes the piece on to scheduling with `schedule-social-piece`, on the user's yes, once its cover and caption are approved. Without it the piece ends with its cover and caption approved.

### Changed

- Scripts are written one at a time, never several in parallel.
- Only the music bed the user chose goes into the mix: the sounds page marks the favorite bed without selecting it, and a music row without their pick is asked, not filled with the favorite.
- Tokens are saved by the order of reading, never by a script choosing which frames the agent looks at.
- The question for the piece's main color or background is skipped when the user already gave it for that piece.

## [1.7.0] - 2026-12-22

### Added

- Step 8 of `edit-short-video`, cover and caption: once the deliverable is checked, the agent suggests working on the cover and the caption, each on the user's yes, and a piece is not finished, or reported as finished, without them unless the user said it goes without one.

### Changed

- The edit goes one step at a time and every step waits for the user's go: the go on the layouts and the hook does not approve the full video, the review render waits for the go on the complete video, and the final render starts only after asking and getting a yes. A commit of the piece or a pull request for it also waits for the user's yes.
- The review render is encoded into `edit/tests/review/`, never into `export/`, which only the final render writes.
- Approvals brought back: at the default 110 % the proposal offers a close alternative speed for the user to choose; a chosen design variant goes into the piece's build script so a rebuild keeps it; the framing check follows the approved proposal; the cover waits for the recording without offering another in the meantime; the script and the cover ask the piece's main color first when the brand guide sets one; `find-video-audio` installs nothing without the user's go-ahead.
- With a matte command set (`PORTRAIT_MATTE_CMD` or `commands.matte`), cutouts run with `cutout.py --engine command`, which stops when the command fails instead of falling back to the local engine.
- Split view recipe: the card's `clipPath` is animated with `fromTo` and both ends written whole. The GSAP traps add the strip a `to` on `clipPath` leaves and the `gsap_css_transform_conflict` of a CSS `transform` on an element GSAP moves or scales.
- Music to AAC drops the cover art of an MP3 with `-vn`.

### Fixed

- `check-layouts.py` takes the duration of the video stream, not the container's, which the AAC of `final-encode.sh` leaves about 67 ms longer.
- Python scripts run from outside the workspace (`verify-sfx.py`, `verify-cut.py`, `choose-sounds.py` and the rest) find `video-assistant.json` from their first argument, the file or folder they work on.
- `music-profile.py` refuses an output that is not a `.json` file or a link to one of the tracks, instead of writing the profile over a track.

## [1.6.2] - 2026-12-21

### Changed

- The video starts on the voice: its first frame is the first word's, with the first segment at its in point like the others.

### Removed

- The 0.4 s before the first word, with the hook graphic that covered them and everything that kept them: the start silence check of the render review, the layout gate's frames before the first word, `build-cut.py --hold-start` and its warning, the held first frame `verify-cut.py` accepted and the `hold` field of `cut.json`, and the `schedule-social-piece` warning for a sound before 0.4 s.

## [1.6.1] - 2026-12-21

### Changed

- No camera before the first word: the hook graphic covers the 0.4 s of silence at the start and the creator enters on the word. The layout gate checks every frame before the first word of `cut.json`.
- Split view: in every change of mode the cut-out head leaves and enters whole with its card. In graphic only the card and the head drop and come back together; in full camera the head layer stays until the card covers it. The recipe in `references/hyperframes/cutout.md` does it.
- The layout gate checks every frame of each change of mode into or out of split view, from 0.4 s before the boundary to 0.4 s after it, and fails a frame where a straight edge cuts the head, a head is left behind, or the eyebrows show at a card edge without the whole head above them.

## [1.6.0] - 2026-12-21

### Added

- Layout gate in `edit-short-video`: `check-layouts.py` takes a frame of every section of a visual test or a render, checks on the creator's real silhouette that the head is whole and, in split view, sticks out of a full-width card, and that no creator is left in graphic-only sections, and sets every frame next to the piece's approved frame of its layout (`edit/tests/layouts/approved/`, passed with `--references`) and the plugin's reference (`assets/layout-references/`), every frame on the sheet. A split section declares where its subtitle goes, a video with the creator needs its cut (`--cut`, or `--cut none` for a stand-in) so every take gets its frame, and a layout without the piece's approved frame is not a pass. `check-render.sh` runs it with `layouts.json`, and nothing reaches the user before it passes.
- Recipe for the split view card and the cut-out head above its edge.
- The music choice page plays every candidate alone first and then over the voice, in the stretch after the hook and at the level of the mix; `choose-sounds.py` mixes those fragments (`--voice`, `--from`), one per candidate file, and stops when there is music and no voice to hear it over.

### Changed

- When an approved element cannot be built (a cutout that fails, a graphic that does not fit), the agent stops and tells the user; a degraded substitute (the card without the head sticking out, the take in a box, a floating screenshot instead of the brand background) goes in only with the user's yes.
- Split view: the take as wide as the frame and moved only vertically, the head sticking out about 150 to 250 px, leaning sections moved to full camera or graphic only, the head hidden before the card leaves, the context pill on the window's corner, a single card radius of 80.
- The hook is spectacular: animations and effect transitions on the camera shots as well as the b-roll, with the strongest sounds of the piece; words that stack and a punchline with an underline that draws itself come back among its typography.
- The music bed is silent during the hook and enters on the first word after it, under the voice (`build-visual.py` places it there), and sits 17 dB under the voice instead of 20 (-31 LUFS instead of -34 under a voice at -14), with the format levels of the sound catalog raised by the same 3 dB.
- The scripts that assemble a piece get no code review: they are judged by the checks of their render.
- Editing rules brought back: the credential pill under the chin, the headline band from y 240 to 460, four text sizes per piece at most, the main color asked first and the light variant stated in the proposal, the mixed format, the provisional framing of visuals built before the recording, and space around the title in a 3:4 copy.

### Fixed

- Scripts find `video-assistant.json` from any folder inside the workspace, looking up to the repository root, so a script run in a piece's edit folder uses the workspace's file names (`verify-cut.py` and `verify-sfx.py` looked for `cut.json` where the workspace names it otherwise).
- `cutout.py` and `space-map.py` read the masks of a matte command numbered from `m_00000.png`: the cutout no longer runs one frame ahead of the take, and the space map no longer falls back to the local model. `cutout.py` checks that the cutout has exactly the frames of its source.

## [1.5.1] - 2026-12-21

### Changed

- The long references of `edit-short-video` (HyperFrames recipes, editing system, visual video) and of `analyze-video` (recording by sentences) are split into short topic files, moved word for word. Each skill reads its `references/map.md` at the start, every step names the exact files it needs, and every file ends with the files used with it.

## [1.5.0] - 2026-12-21

### Changed

- A sentence-by-sentence recording is taken as the camera wrote it: any file names, any number of files, retakes in later files and gaps in the numbering. The agent maps the takes to the script's rows by what they say and reports that map; it never asks the user to rename, sort or explain files, only about a row that no take says.
- `choose-takes.py` drafts `sentences.json` from what each take says, matched to the "For recording" table of `script.md` when there is one, splits a row recorded in pieces into `07a`, `07b`..., and prints the map from files to rows, the rows nobody said and the takes that match no row.
- `takes.sh` numbers takes across the whole recording, so the takes of one sentence can come from any file. Run it again before drafting a piece transcribed with an earlier version.

## [1.4.1] - 2026-12-19

### Added

- Guide to registering an Openverse application, storing its secret outside the workspace and verifying its email.
- `check-setup` and `audio-search.py credentials` say whether the configured Openverse application is anonymous, unverified or verified.

### Fixed

- Openverse errors tell rejected credentials apart from an exhausted quota.

## [1.4.0] - 2026-12-19

### Added

- Search a local effects index and Openverse, save license receipts and synthesize cut and card cues.
- Rank and crop cover frames by expression. Build visual scenes with supporting text, animated graphics, silent footage and leveled music.
- Upload to R2 with curl and verify public files before recording their URLs.

### Changed

- Copy video when joining compatible cuts. Choose layouts per beat and refine news hooks and spoken scripts.
- Read recording columns by label, update repository links and check for Python 3.11.

## [1.3.1] - 2026-12-18

### Added

- Links to the four-part Video Assistant guide in English and Spanish.

## [1.3.0] - 2026-12-18

### Added

- Optional workspace file `video-assistant.json` for brand resources, editorial guides, file names, record fields and tool launchers.
- Build visual videos from JSON with the HyperFrames template and track props on a moving face.
- Optional speaker column on the script review and recording pages.

### Fixed

- Retry loading take, sound and hook choices without overwriting changes made while waiting.
- Keep standalone tools usable without the shared workspace reader. Resolve configured launchers from workspace paths with spaces.
- Map local script headings, transcription filters, export suffixes and the Buffer registry through workspace settings.
- Buffer requests respect HTTPS proxy settings on Node versions with built-in proxy support.

## [1.2.0] - 2026-12-18

### Added

- `write-short-video-script`: `review-script.py` builds a page to compare every hook alternative of `hooks.md`, by round, next to the whole script and save the one chosen in `script-state.json`, and `record-script.py` builds a page to record the script clip by clip on a phone or a laptop, with the recorded clips, the list, the text size, a mirror, the notes and a presentation clicker. Both are served by `serve-choice-page.py` and take their texts from `labels.json` for other languages.
- `analyze-video`: `preview-base.css` gains the eyebrow, status and property list styles the script pages use.
- `check-setup`: reports `python3` and `analyze-video` as optional for `write-short-video-script`, which needs them for its pages.

### Changed

- The takes and sounds pages mark the selected card with an accent border and a bar on its left side, and show the save state as a dot and a word.
- `recommend-video-hook`: each new round of alternatives goes above the earlier ones in `hooks.md` as `## Alternatives, round N: <request>`, each card heading starts with the hook's number (with a ★ for the round's recommended one), and `- Status: chosen <number>` follows the `- Hook:` line.
- `write-short-video-script`: the Hook card and the Unified script beats of `script.md` use one `- Label: value` line per field, so the pages read them.

## [1.1.1] - 2026-12-18

### Fixed

- `find-video-audio`: the Mixkit row describes its current sound effects license, which also allows TV, radio, games, CDs and DVDs, on any platform, and says Mixkit's music has a license of its own.

## [1.1.0] - 2026-12-18

### Added

- `edit-short-video`: `preview-broll.py` builds a page to review the b-roll renders of each beat clean, with the camera guide, side by side or enlarged, from a `broll.json` manifest or by pairing the files by name.
- `analyze-video`: `assets/preview-base.css`, the styles the takes, sounds and b-roll pages share, with neutral colors to replace with the brand's and the brand fonts loaded from the workspace.
- `check-setup`: reports whether `analyze-video` is installed next to `find-video-audio` and `edit-short-video`, which take their page styles from it.

### Changed

- The takes and sounds pages work on a phone (each sentence's takes in a carousel) and on a computer (a grid with an index on the side), load posters and videos only when needed, and say "Saved" only once the server confirms the choice is on disk, with "Retry" when it fails. The sounds page filters the moments into all, to choose and signature.
- `serve-choice-page.py` writes the JSON file whole (temporary file, fsync and rename, keeping its mode and symlink), answers `{"ok", "clip", "choice"}` or an error, opens the page at `/`, serves byte ranges, serves the brand fonts at `/_brand/fonts/` and serves a page read only when the state file is `-`.
- `find-video-audio` needs `analyze-video` for its choice page.

## [1.0.0] - 2026-12-17

### Added

- First release as a plugin for Claude Code and Codex, from the `euryperez-io` marketplace: the eleven video skills, `CONVENTIONS.md` and the Crumb Theory example brand.
- `check-setup` skill: checks ffmpeg and its encoders, Python packages, uv, Chrome, Node.js, HyperFrames, the Codex CLI and the keys in environment variables, and reports per skill what is ready.

### Changed

- The skills find `CONVENTIONS.md` and the example brand at the root of the plugin, and on GitHub when a skill is installed without the plugin.
