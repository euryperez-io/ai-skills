---
name: schedule-social-piece
description: Schedule in Buffer an already approved piece from `social/<YYYY-MM-DD-slug>/` at the time set in its piece record (`piece.md`) and in the time zone configured for it, and keep the record up to date when Buffer publishes. A video goes to Instagram, TikTok and YouTube Shorts with the cover stuck on as the first frames; a carousel (the approved slides in `slides/`) goes to Instagram as JPEG. Use it when the user asks to schedule a piece, book a Reel or a carousel for a given day and time, upload it to TikTok and Shorts, put it on the calendar, check what already went out or what is still pending, update the piece records with what was published or delete the files a finished piece no longer needs. Runs on the `buffer` CLI of the `buffer-api` skill, installed beside it. Does not write captions or titles and does not design covers.
---

# Schedule social piece

First read the workspace's `video-assistant.json` if present. Apply [workspace overrides](../../CONVENTIONS.md#workspace-overrides) to every step, reference and example, including commands and output paths.

This skill is step 15 of [the process of a piece](../../PROCESS.md) ([GitHub copy](https://github.com/euryperez-io/ai-skills/blob/main/plugins/video-assistant/PROCESS.md) without the plugin). When a piece starts, is taken up or ends a step, follow it: it says how to show the list of steps, what to ask the user for and how to keep the progress in `piece.md`.

Bridge between the piece records in `social/` and Buffer. The script runs
the `buffer` CLI that ships with the `buffer-api` skill, so both skills are
installed side by side (Prerequisites). When the agent also has
`buffer-api` loaded, its rules apply; the ones this skill needs are in
"Rules" below. The workspace layout (`social/<YYYY-MM-DD-slug>/`,
`piece.md`, `export/`, `slides/`, `edit/tests/`) is described in the plugin's
`CONVENTIONS.md`.

Write everything the user reads (chat, questions, plans)
in the user's language, or the one the workspace instructions set. The
field names the script reads and writes in `piece.md` are fixed (English,
listed below).

## Prerequisites

Check these when the skill is invoked, before doing anything else. Check that environment variables are set without printing their values. If a required item is missing, stop and tell the user, in their language, what is missing, what this skill needs it for and how to set it up. If an optional item is missing, say once what will be skipped and continue without it. Never replace a missing item with invented values. If everything is in place, continue without mentioning this check.

`CONVENTIONS.md` and the example brand `examples/crumb-theory/` named below are at the root of the video-assistant plugin, two folders above this skill's folder; when this skill was installed without the plugin, they are at https://github.com/euryperez-io/ai-skills/tree/main/plugins/video-assistant.

| Item | Required | Used for | How to set it up |
|---|---|---|---|
| The `buffer-api` skill, in the same skills folder as this one | Yes | Every Buffer call: `scripts/schedule.mjs` imports `../buffer-api/scripts/buffer.mjs` and runs it as the `buffer` CLI | Install `buffer-api` of the video-assistant plugin together with this skill, side by side; the two are one tool split in two skills |
| Node.js 18 or later, a Buffer account with the channels the piece goes to connected (this skill handles Instagram, TikTok and YouTube) and `BUFFER_API_KEY` | Yes | Running the script and talking to Buffer | Prerequisites of the `buffer-api` skill |
| curl 7.84+ and a media store: Cloudflare R2 (`BUFFER_R2_BUCKET`, `BUFFER_R2_PUBLIC_URL` and Cloudflare credentials or a `wrangler` login) or Vercel Blob (`BLOB_READ_WRITE_TOKEN` and the `vercel` CLI) | No | Hosting each video or slide until Buffer downloads it to publish: `plan --check` and `run` always send local files. Without a store they are uploaded to Buffer itself, up to 100 MB per video, with a `BUFFER_API_KEY` that has the `assets:write` permission | Prerequisites of the `buffer-api` skill |
| `ffmpeg` and `ffprobe`, with the `libx264` and `aac` encoders | Yes, for a video | Reading each video and generating the video with the cover stuck on, re-encoded in H.264 and AAC | `brew install ffmpeg`; on Linux, `sudo apt install ffmpeg` (both builds include the two encoders) |
| `sips` on macOS, or [uv](https://docs.astral.sh/uv/) elsewhere | Yes, for a carousel | Converting the PNG slides to JPEG at quality 92 (Pillow through `uv run`) | `sips` comes with macOS; elsewhere `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| The approved piece record `social/<YYYY-MM-DD-slug>/piece.md`, and its video in `export/` or its slides in `slides/` | Yes | What gets scheduled: caption, time, YouTube title, category and privacy, file (see "What the piece record needs") | Written by the earlier stages of the workspace (edit, captions, slides); layout in "A piece folder" of `CONVENTIONS.md` |
| A time zone for each schedule | Yes, except with `--now` | Reading `- Schedule:`; which zone wins is in "What the piece record needs". Without one, that channel is blocked | Set `schedule.timeZone` in `video-assistant.json`, or write `- Time zone: <IANA zone>` in the header of `piece.md` |
| A YouTube category for each Short | Yes, for YouTube | Buffer requires a category id to create a YouTube post; without one, that channel is blocked | Write `- Category: <id>` in the YouTube section of `piece.md`, or set `schedule.youtubeCategory` as the workspace default |
| `cover-<channel>.png` or `.jpg` in the piece folder, or the image the channel's `- Cover:` names | Yes, for a video | The cover stuck on as the first frames of a video. Without it the channel is blocked, unless the user said it goes without one ("What the piece record needs"): then the thumbnail is the video's first frame. A Story needs none and gets none | Any approved cover image at the video's aspect ratio (the `design-reel-cover` skill makes one when it is installed) |
| The compressed-audio test of the `edit-short-video` skill (`scripts/compressed-audio-test.py`), installed beside this one | No | With it, a video is scheduled only once the user listened to that exact export as the platforms serve it at a low bitrate or, if they asked to go on without listening, once its measurements accepted it (`edit/compressed-audio.json`); the plan says when nobody listened, and so does the agent. Without that skill, the plan warns and the user listens to the export at a low bitrate before approving | Install `edit-short-video` of the video-assistant plugin in the same skills folder |
| `social/index.md` | No | Checking after publishing that the piece has its row | Write it following `CONVENTIONS.md` |
| `schedule.queueLimit`, `schedule.secondaryTimeZone`, `BUFFER_STATE_DIR`, `WORKSPACE_ROOT`, `BUFFER_API_URL`, `BUFFER_UPLOADS_URL`, `BUFFER_ORGANIZATION`, `BUFFER_MEDIA`, `BUFFER_R2_PREFIX` | No | As in `buffer-api`; `WORKSPACE_ROOT` (default as in `buffer-api`) must contain `social/` | Prerequisites of the `buffer-api` skill |

## Rules

- Nothing is scheduled without the user's explicit approval of the full
  plan: every channel's time with its zone, file, caption, title and
  warnings.
- `plan` rehearses and `plan --check` validates on the server with
  temporary drafts that are deleted on the spot; neither schedules. Their
  uploads stay registered and `run` reuses them. `--check` rules over
  `--yes` and `--write`: with it, `run` and `sync` change nothing either.
- `run --yes` runs once. If it fails, read the state (`buffer queue`,
  `buffer posts list --status draft,error`) before repeating only the
  channels that failed, so as not to duplicate posts. Verify with
  `buffer queue`.
- Scheduling is a deferred public action: whatever enters the queue goes
  out on its own at its time. `--now` publishes right away.

## Commands

```bash
schedule() { node <skill-dir>/scripts/schedule.mjs "$@"; }
buffer() { node <skills-folder>/buffer-api/scripts/buffer.mjs "$@"; }
schedule plan 2026-11-02-example-piece            # rehearsal per channel, prepares the media (video with cover or carousel JPEGs)
schedule plan 2026-11-02-example-piece --check    # also validates on the server (temporary drafts)
schedule run 2026-11-02-example-piece --yes       # schedules and records in piece.md
schedule sync --write                              # marks published with link, records errors and cleans up the media
schedule sync 2026-11-02-example-piece --write     # the same for one piece: it touches no other piece's media
schedule review                                    # where each channel of every piece really is (only reads)
schedule cleanup                                   # what the finished pieces no longer need, with its size; --yes deletes it
```

`--channels instagram,tiktok` limits the channels (one written twice counts
once); `--type post|story` asks Buffer for another Instagram type for a video
(a video is a Reel by default; validate another type with `plan --check`,
since Buffer decides whether it accepts it; a Story needs no caption and no
cover, and takes no slides); `--force` creates another post even if the
section already has a Buffer id; `--now` publishes right away instead of at
the `Schedule` time, and writes the publishing time in that field. `schedule
cover <piece> [--channel instagram|tiktok|youtube]` only generates the video
with the cover stuck on and its control frame.

## What the piece record needs

One section per channel the piece goes to: `## Instagram`, `## TikTok` and
`## YouTube` (or `## YouTube Shorts`). A channel without a section is
skipped. Each section has:

~~~markdown
## TikTok

- Status: approved
- Schedule: 2026-11-10 19:00
- Link:

Caption:

```
<approved caption>
```
~~~

- Time zone of `Schedule`, first match wins: a zone written in the field
  (`2026-11-10 19:00 (Europe/London)`), `- Time zone: <IANA zone>` in the
  record's header (before the first `##` section), or
  `schedule.timeZone` (the `BUFFER_TIMEZONE` variable wins over it). Without
  any of them that channel is blocked. All that follows the time is read as
  its zone, and only `Area/City` or `UTC` is valid: anything else (`UTC-4`,
  `AST`) blocks the channel. So does a date or time that does not
  exist, and an hour the clock change skips or repeats: for one that happens
  twice, ask the user which and write it in UTC (`2026-10-25 00:30 (UTC)`).
- `- File:` and `- Cover:`, both optional, name the channel's video and its
  cover, from the piece folder: `` - File: `export/final.mp4` ``. The path goes
  in backticks when text follows it. They win over the search by name of "What
  it does", and one that does not exist blocks the channel.
- `Caption:` is required too.
- `- Alt text:` of a carousel is a list below it, one line per slide and in
  their order (`  1. <what slide 1 shows>`). Each slide goes to Buffer with
  its own. The text of a single slide can go on the line itself, but the list
  wins when there is one. These block the channel, and the plan names the
  lines: another number of texts than slides, one of the list still to be
  written (`…`, `<…>`, `[…]`, "pending") and a note on the line itself ("one
  per slide", "N/A"). When the user said they go without it,
  `- Alt text: none`.
- `- Status:` starts with one of the states of the workspace, in its words
  (`fields` in `video-assistant.json`). With any other, also the plugin's own
  word where the workspace uses another, `plan` leaves the channel out and
  `sync` ends with an error if it has a Buffer id; both say how it is
  written.
- `- Status: discarded (YYYY-MM-DD)` in a channel the piece will not go to,
  and `- Keep: yes` in the record's header when the user wants every file kept
  ("Clean up a finished piece").
- Without a cover or a caption, only when the user said so: for the whole
  piece, step 13 or 14 marked `[-]` in the progress of `piece.md`, in a line
  that names no channel; for one channel, `- Cover: none` or
  `- Caption: none` in its section.
- YouTube also needs `- Title:` (100 characters at most, no `<` or `>`)
  and a category: `- Category: <id>` (the numeric YouTube category id;
  text after it, such as the category name, is ignored), or
  `schedule.youtubeCategory` when the section has none. It accepts
  `- Privacy: public|unlisted|private` (public by default). That section's
  caption is the Short's description.
- A carousel has only the `## Instagram` section: the other channels are
  blocked for it. `- Slides: <number>`, in any section of the record, says how
  many it has.
- `- AI: yes` in the record's header (before the first `##` section) flags
  the content as AI-generated on every channel; written in a channel's
  section, only on that channel. The label and its value are read in the
  plugin's words and in the workspace's (`fields` in
  `video-assistant.json`). A channel that carries no label says so with
  `- AI: no`, with any reason after a full stop: with no line at all, in the
  header or in its section, it is blocked, unless `--ai` puts the label. It
  is also blocked, naming the line, by any other
  value, by a "no" with something else in the same sentence, and by a yes
  that is not read, also beside a `- AI: no`: under another name
  (`- AI label: yes`), in a numbered list, a quote or a table, or in a
  section that is not a channel's. Text that only talks about AI (a caption,
  a title or an alternative text that says "AI: yes…") blocks too until the
  record has its `- AI: no`, and then the plan names the title or the
  alternative text in a warning; an alternative text that starts with "AI"
  has to be reworded. The label goes on
  realistic image, video or audio made or altered with AI that could pass as
  real (a photo of the creator edited with AI, a synthetic voice, a
  generated clip); clearly stylized illustrations, graphics or animations
  and minor touch-ups do not need it.
  Instagram keeps realistic AI content without the label out of
  recommendations to new audiences and stops recommending profiles that
  repeat it; the label itself is informational and does not reduce reach
  (Instagram announcement of 2026-12-02, reported by TechCrunch).

## What it does

1. Reads each section with `Status: approved`, with at most the date of the
   approval after it: `approved only the text` is not an approval of the
   channel. Skips the channels with no section, those that are not approved
   or that already have `- Buffer: <id>`, and blocks if the schedule time or its time zone
   (unless `--now`), the caption, the AI line, the YouTube title or category,
   or the media (video or slides) is missing. With the compressed-audio test of
   `edit-short-video` installed, it also blocks a video whose export has
   neither a recorded listening nor an acceptance by measurements with its
   figures, or whose export changed after it.
2. Media:
   - Video: the section's `- File:`; without it,
     `export/<slug>-<channel>.mp4` (`-instagram`, `-tiktok`, `-youtube`), if
     it does not exist `export/<slug>.mp4`, and otherwise the only video in
     `export/`, unless its name says another network. An `-archive.mp4` copy is
     only used when there is no other, with a warning.
   - Carousel: the approved slides `slides/01.png`, `02.jpg`… or
     `slide-01.png`… (PNG, JPEG or both), numbered in a row. A missing or
     repeated number blocks the channel, and so does another number of slides
     than the record's `- Slides:`; without that line, the plan warns. The PNG ones are converted to
     `export/`, with the same name (JPEG at quality 92, regenerated when a PNG
     changes, because Instagram only takes JPEG images) and the JPEG ones go
     as they are, all in one Instagram post (`--files`, `--type post`) whose
     cover is slide 1. When the `optimize-images` skill is installed, invoke it
     first on the PNG ones with `--profile social --widths full --light off
     --no-width --out <piece>/export`: it finds the lightest JPEG that keeps
     the text sharp, and `plan` uses the ones already in `export/`.
   - With slides and a video, Instagram gets the video only when `- File:`
     names it or it is called `<slug>-instagram.mp4` or `<slug>.mp4`. Beside
     a video with any other name (one named for another channel does not
     count) the channel is blocked: ask the user which one goes, then write
     it in `- File:` or take it out of `export/`.
3. For a video, on every channel it generates
   `export/<slug>-<channel>-buffer.mp4` (or `<slug>-social-buffer.mp4` if
   several share video and cover) with the section's `- Cover:` or, without
   it, `cover-<channel>.png|jpg` stuck on as the first 2 frames (about 66 ms
   at 30 fps), re-encoded in H.264 CRF 16. The file follows Instagram's
   Reels spec, which the other two channels also accept: AAC at 128 kbps and 48 kHz, BT.709 color tags (the
   cover is converted with that matrix), no edit lists and the moov atom at
   the front. Without an edit list the AAC priming and the B-frame delay
   would play, so the audio is trimmed by the priming samples and the video
   uses negative composition offsets: both start at 0 and the voice stays
   in sync with the lips. TikTok and YouTube use `cover-instagram` if they
   do not have their own. The control frame is left in
   `edit/tests/buffer-<channel>-frame0.jpg` (`buffer-social-frame0.jpg`
   for the shared file). In a piece that goes without a cover, the
   thumbnail is the video's first frame.
4. Rehearses `buffer post create` per channel (videos with
   `--thumb-offset 0`): local time with its zone, UTC and the optional
   secondary zone, the channel's scheduled posts (against
   `schedule.queueLimit` when it is set), daily limit, text, problems and
   warnings.
5. With `run --yes` it uploads the media once (a file `--check` already
   uploaded is reused, and channels that share video and cover share it),
   schedules, and writes in the section
   `- Status: scheduled (YYYY-MM-DD HH:MM, <zone>).` and `- Buffer: <id>`
   (with `--now`, also the publishing time, with its zone, in
   `- Schedule:`). If a channel
   fails, it stops; the previous ones are already scheduled and recorded.
6. `sync --write` checks the records' scheduled posts: the sent ones move
   to `- Status: published (YYYY-MM-DD).` with their `- Link:` and, in
   `- Published at:`, the time Buffer says they went out, which is not the
   one in `- Schedule:`; the ones
   that failed to `- Status: error in Buffer (YYYY-MM-DD): <message>` (the
   post stays in Buffer with that status: reschedule it with
   `buffer post edit <id> --at "YYYY-MM-DD HH:MM" --tz <zone> --yes` and
   write `scheduled (…)` and the new `- Schedule:` back in the record); and
   it deletes the uploaded copies of the posts already published. With a
   piece, only the files its own posts used; without one, everything
   `buffer media cleanup` marks. Each copy that stays is named with its
   reason. `copy kept` may still be needed: another post has not gone out,
   one failed and can be rescheduled, Buffer did not say where one is or
   no longer has it (schedule it again or correct the record), or the phone
   was only notified (mark that channel as published in the record once it
   is out). `copy not deleted` was refused by the store. `sync` exits with
   1 when the store refuses a copy or Buffer does not answer for a post,
   and says it in its last lines. Correct what the reason says and repeat
   the same command: it tries again the copies an earlier run left, also
   when every record is up to date.
7. `review` looks in Buffer for every channel its record does not give as
   published, by its id or by the start of its caption, and lists it as
   `published`, `scheduled`, `past its time`, `error` or `not in Buffer`. It
   also lists the pieces without a record and the channels published 7 to 37
   days ago that lack `- Metrics:` or `- Decision:` (`results due`). It exits
   with 1 when a record is behind.

## Clean up a finished piece

A piece is finished when it is out on every network of its record, or
discarded (`- Status: discarded (YYYY-MM-DD)`). `schedule cleanup` finds the
finished ones in every worktree of the repository, also those whose record is
not in this checkout yet, and lists what goes, in two parts:

- **At once:** every `tests/` and `candidates/` folder, the media of
  `edit/analysis/` and `edit/takes/`, the renders and caches of the project,
  `cover-src/frames/` and the `*-buffer.mp4` copies.
- **`cleanup.materialAfterHours` after the last network:** the recordings, the
  project, the finished video, the images of `cover-src/` and all that
  `paths.workMedia` and the folders of `cleanup.folders` have of the piece.
  Without that setting, and in a discarded piece, they stay until the user asks
  (`schedule cleanup <piece> --material`). The hours count from Buffer's own
  time. A network that only the record tells counts from the end of its day.

`cleanup.folders` lists where the workspace leaves loose files, such as a folder
of deliveries or a scratch one: `["deliveries", "~/scratch"]`. A relative one is
looked for in every checkout. In each, only the folder named like the piece,
with or without its date, is its own. Name them so, because the others are never
touched. A name without the date is a subject that several pieces may share:
give each piece its own folder, with the date when another piece has that name
in its own.

What stays: every file git has, the texts of the piece's folder, the license
receipts, the cover and the approved images, PDFs included. An image is approved
when the record names it, also with a wildcard or a list, or when it is directly
in `slides/`, `export/` or the piece's folder, whatever its name, so variants
and comparisons go in a `tests/` folder. One called like a cover stays in
`edit/` and `cover-src/` too. The top of a loose folder says nothing: there the
record has to name it. The ones that git does not have are copied to
`paths.workMedia` when they are not there.
`- Keep: yes` in the header of the record, in any worktree, keeps the whole
piece.

The deletion is for good, so it stops at any doubt and says why in `note` or
`waits`:

- A network not out yet, in the record of any worktree, stops the whole piece.
  So does a section that cannot be read as one network, which counts as not
  published: several networks in one heading ("TikTok and LinkedIn"), one that
  is not known, the same one twice or any other section with its own
  `- Status:`. Give each network its section, or list in `cleanup.ignoreSections`
  the headings that are none, such as `["DM campaign"]`.
- A network discarded in one copy of the record and not in another waits until
  they say the same.
- Instagram, TikTok and YouTube are out only when Buffer says so, which finds a
  post by its id or by its caption. One published by hand that Buffer does not
  show waits: open its link and repeat with `schedule cleanup <piece>
  --by-record`. LinkedIn and the others are out when Buffer says so or, if it
  has nothing pending there, when the record has `published (YYYY-MM-DD)` and
  its link. If Buffer does not answer, nothing is deleted.
- A file that the site, a piece still open or any other file of the workspace
  names or links to stays, under `in_use`. Of a path, it reads up to the first
  character that the disk may have in another way (a space, `%20`, `?v=2`, `*`,
  a list in braces, a variable, `...`, the `NN` of `shot-NN.png`) and keeps every
  file of the piece whose path begins like that, without looking at accents or
  capitals: `shot-*.png` keeps every `shot-`, and a path that cannot be read from
  its start, the whole folder. A wildcard or a list in the name of the folder
  counts for each piece it fits, but `social/*/` alone names none.
- A text that names the folder also keeps the files and the subfolders of the
  piece that it names apart from it, anywhere in the text: "from `../bread/`:
  `crust-1.png` to `crust-4.png`", which keeps the four. A name without an
  extension counts when it has a letter and a number (crust-1) or is in quotes or
  backticks; a subfolder, when it has a slash (`source/broll`, `broll/`) or is in
  quotes or backticks. A name that cannot be read whole keeps all that begins like
  it (`crust-*`) or, without a beginning, every file that ends like it (`*.png`) or,
  in backticks or in a ``` block, that has it in its name (`*crust*`, which anywhere
  else is read as italics). A path with the name of another piece does not count. A
  file of something else with the same name does, because nothing can tell which one
  it is. Another way of naming a file ("from 1 to 4"), or other signs joined to its
  name, may not be read: for one that has to stay, write its path with the folder.
- Text naming only the folder does not count, nor does a comment or the text of a
  web page; code does, such as its tags, its scripts and its styles, and keeps
  everything in it. A name with a quote, a `=` or the bracket of a call right
  before it, with no space, counts as code anywhere in the page.
- When what uses a file is another piece, `waits_for` names it: the file goes once
  that piece is finished too. A piece that only has files in use is `waiting`,
  never `nothing left`.
- It looks for those uses in what git has or would add in every checkout, in the
  repositories and submodules inside them, in all that the folders of the open
  pieces have and in the folders of `paths.workMedia` that are of no piece. It
  does not read what git ignores anywhere else, such as the build of a site, nor
  the folders of `cleanup.folders` that are of no piece: name in the record of an
  open piece, or mark with `- Keep: yes`, what only those use.
- The recordings and the project also wait when one of their files changed in
  those hours, and when no cover is found, in git or out of it. The slides of a
  carousel are enough when `export/` has no video.
- A folder of a piece without a `piece.md` in any worktree waits. A worktree that
  cannot be read stops the whole cleanup.
- A git repository inside the folders of a piece stays.
- A loose folder whose name has no date stays when it may be of several pieces,
  and `in_use` names them: its name is in the name of another piece, or something
  in it is called like another piece.
- A loose folder that a piece still open names, or one of its files, waits for
  that piece whole, also when only a text names it, on its own or in a list
  ("in `deliveries/`: bread, rolls"). A piece finished before
  `cleanup.since`, or whose record has every network published or discarded, does
  not hold it; one with `- Keep: yes` always does.
- To let a loose folder go, once the user says whose it is, name it with the date
  of its piece (`2026-11-02-example-piece`). When no name and no text says that a
  folder is shared, nothing can tell.

The list also names what the cleanup leaves aside: `not touched`, finished before
`cleanup.since`, and `not seen`, a worktree whose folder is gone or a folder of
`paths.workMedia` or `cleanup.folders` not named like a piece. In a piece,
`not_copied` has the images whose name in `paths.workMedia` is another version.

`--list` names every file that goes and every image that stays, and
`--in <repository>,…` also looks in another clone and its worktrees; those of
this one are always looked at. With `cleanup.since`, the pieces finished before
that day are only touched by their name. Run without a piece it can go on a
schedule, once a day, with `--yes`: it also deletes the levels of closed reviews
(`stream_levels.py clean` of `edit-short-video`, when it is installed). Show the
user the list before the first run that deletes.

## Before counting a piece as pending

In a calendar, a plan of the week or an answer about what is left to publish,
the records are not enough. Run `schedule review` first. What it gives as
`published` is out: `sync --write` records it when it has its Buffer id, and
otherwise write its status and its link by hand. What it gives as `past its
time` or `not in Buffer` may have been published from the app: look for it in
the account itself, and when you cannot see the account, ask the user. Only
what is in neither place is pending.

## Flow with the user

1. Read the queue of every channel first (`buffer queue`) and count: the
   posts already scheduled plus the pieces of this plan must fit in
   `schedule.queueLimit`. Without room, nothing is prepared: tell the user
   which posts fill it and ask which one goes or waits. `plan` and `run`
   check it again for all the channels before touching any of them, and
   stop there when Buffer does not answer for one (exit 4: rate limit).
2. For a video, before proposing the schedule, tell the user that on
   every channel the cover is stuck on as the first 2 frames of the
   video (a barely noticeable flash at the start and on every loop, see
   "Cover and publishing on each channel"), because this skill sets the
   cover only as a frame of the video: a separate cover image is a
   paid-plan feature of Buffer that the CLI does not use. If the workspace
   has a way to publish to Instagram directly with a real cover (publishing
   right away, without scheduling), mention it as the alternative. The user
   chooses the route. A carousel needs no warning.
3. Confirm that each channel has an approved caption, a time with a known
   time zone and, on YouTube, a title. A day without a time ("on Saturday")
   gets its time asked with the agent's structured question tool, offering
   first the times of the posts already in the queue (`buffer queue`); a
   weekday name means its next date. Write `- Schedule:` in `piece.md`
   before continuing. When the piece gives out a link of the brand's, each
   channel has its own short one and it already reaches its page:
   `curl -sIL -o /dev/null -w '%{http_code} %{url_effective}\n' <link>`
   prints 200 and the address with what identifies the channel.
4. `schedule plan <piece> --check` and present in the chat, per channel:
   time with its zone (and the secondary zone if configured), file and
   duration (or the number of slides), full caption, YouTube title,
   category and privacy, whether it goes out with the AI label, queue and
   warnings. For a video, open the control frame so they see the cover.
   Several pieces at once go in one plan and one authorization.
5. Ask for authorization in the chat, right below that plan: it carries the
   full captions, and a structured question dialog can hide them. Without
   an explicit yes, nothing is scheduled.
6. `schedule run <piece> --yes` and verify with `buffer queue`.
7. After the scheduled time, `schedule sync --write` and check the link. Once
   it is out everywhere, `schedule cleanup <piece>` and, with the list seen,
   `--yes` ("Clean up a finished piece").
   Seven days later comes step 16 of the process.
   After a YouTube time, also look for an `error` (see "Limits"). Check
   that `social/index.md` has the row with the channels the piece went to.

## Cover and publishing on each channel

With the cover stuck on as the first 2 frames (`COVER_FRAMES` in
`schedule.mjs`), the Instagram grid, the TikTok profile and YouTube's Shorts
tab show the cover, and the flash at the start and on every loop is
barely noticeable. TikTok may publish on its own or may send a notification
to finish the post in the app, depending on how the channel is connected:
check it on the first piece scheduled there. If a channel does not behave
as described, review it with the user and adjust `COVER_FRAMES` or the
channels that carry the cover (`coverFrame`).

## Limits

- How many posts a channel can have scheduled, and how many channels the
  account can connect, depend on the Buffer plan (see "Plan limits" in the
  `buffer-api` skill's `references/api.md`). With `schedule.queueLimit` set
  to the plan's figure, a full queue in one channel stops all of them
  before anything is prepared.
- YouTube can reject a scheduled Short at publishing time for its daily
  limit even within the figure Buffer reports: schedule one Short a day per
  channel, and after each YouTube time run `schedule sync --write` to catch
  an `error`.
- Buffer needs the media at a live URL until publication: do not delete the
  media of a pending post (`buffer media cleanup` already respects it).
- To change the time of a scheduled post, when the user gives the new one:
  `buffer post edit <id> --at "…" --tz <zone> --yes` right away, without
  another plan, then `piece.md` by hand and the new time told to the user.
- To cancel it, `buffer post delete <id> --yes`, only after the user's yes
  to deleting that post, named with its channel, text and time; then
  `piece.md` by hand.
- The script handles Instagram, TikTok and YouTube, in the Buffer
  organization `buffer-api` works on (the account's first, or the one
  `BUFFER_ORGANIZATION` names); other networks need another tool.
