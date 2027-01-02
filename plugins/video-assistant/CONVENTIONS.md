# Workspace conventions

The skills of the video-assistant plugin assume the agent runs inside a **workspace**: a folder (usually a git repo) that holds the creator's brand, their pieces and their media library. This file describes that layout. Every skill refers here instead of explaining it again.

None of these files is mandatory. A skill reads what exists, skips what does not and says so. The more of the brand you write down, the less you have to repeat in every conversation.

## Workspace overrides

Read `video-assistant.json` in the workspace root before using any skill. Scripts find it from any folder inside the workspace, looking up to the repository root, and the Python scripts run from outside it also look up from their first argument, the file or folder they work on (`verify-sfx.py <project>`, `choose-sounds.py <candidates>`); for any other script run outside it, set `WORKSPACE_ROOT` to its absolute path. The example below shows overrides. Omitted keys keep the defaults in README.md. Install `analyze-video` alongside other skills for the shared Python and shell reader. Standalone editing and cover tools retain their defaults without it. Review launchers before running them. Never store secrets here.

```json
{
  "paths": {
    "brand": "brand", "fonts": "brand/kit/fonts.css", "tokens": "brand/kit/tokens.css",
    "logo": "brand/kit/logo", "voice": "brand/voice.md", "motion": "brand/movement.md",
    "ideation": "brand/ideas.md", "editorial": "guides", "review": "operations/review.md",
    "hooks": "guides/openings.md", "concepts": "guides/concepts.md",
    "research": "operations/sources.md", "integration": "operations/video.md",
    "workMedia": "/mnt/media", "bufferRegistry": "operations/buffer-media.json",
    "pieceResearch": "notes/research.md", "reports": "dossiers",
    "icons": "brand/kit/icons", "textures": "brand/kit/textures",
    "effects": "brand/kit/effects", "effectClips": "media/takes-to-try"
  },
  "names": {
    "piece.md": "record.md", "script.md": "draft.md", "source": "originals",
    "edit": "post", "takes": "attempts", "sentences.json": "lines.json",
    "-archive.mp4": "-backup.mp4", "inventory.md": "catalog.md"
  },
  "fields": {
    "Status": "State", "Schedule": "Publish at", "approved": "ready",
    "For recording": "Recording notes", "Presenter": "Host"
  },
  "fillerPhrases": ["remember to subscribe"],
  "transcription": {"language": "en", "vocabulary": ["Crumb Theory", "biga"], "pitchRange": [80, 350]},
  "colors": {"background": "#1B1A17", "text": "#F6EFE4", "accent": "#E76D34"},
  "schedule": {"timeZone": "Europe/London", "queueLimit": 10, "youtubeCategory": "26"},
  "cleanup": {"materialAfterHours": 48, "since": "2026-03-01", "folders": ["deliveries", "~/scratch"], "ignoreSections": ["DM campaign"]},
  "flow": {"scriptCritic": "operations/video.md", "reviewSkill": "brand-review", "schedule": true,
           "decider": {"default": "agent", "cover": "user"}},
  "script": {"approach": "direct"},
  "edit": {"screenMode": "split", "minTextSize": 60},
  "closing": {"scene": "brand/closing.html", "sound": "media/audio/brand/signature.wav", "box": [340, 760, 400, 400]},
  "links": {"instagram": "https://crumbtheory.example/ig/{name}", "tiktok": "https://crumbtheory.example/tt/{name}",
            "youtube": "https://crumbtheory.example/yt/{name}"},
  "identity": {"name": "Crumb Theory", "sounds": ["media/audio/brand"], "logos": ["brand/kit/logo"], "colors": ["#E76D34"],
               "others": ["../other-brand", {"name": "Second Brand", "colors": ["#2E6BFF"]}]},
  "tokens": {"--font-display": "--font-title", "--font-text": "--font-body",
             "--bg-rgb": [24, 30, 42], "--accent-rgb": [231, 109, 52]},
  "commands": {
    "transcribe": "transcribe {audio} --words --format json --language {language} --prompt {prompt}",
    "chrome": "scripts/chrome", "hyperframes": "scripts/hyperframes",
    "matte": "scripts/matte {video} --out {masks}"
  }
}
```

- **paths** locates resources from the root. Read the relevant guides, including integration instructions, before planning. A specific file wins over its parent folder. `hooks` replaces `editorial/hook-references.md`. Optional `concepts` and `integration` point to reference material and operating instructions. `workMedia` is an optional scratch folder. `tokens` replaces the template’s example CSS. `pieceResearch` is relative to each piece (default `research.md`); research that belongs to no piece goes in `reports` (default `reports/`, created when it is missing). `scriptLabels` is a JSON file with the texts of the script pages in the user's language, for every piece; the `labels.json` of a piece wins over it. `icons` and `textures` default to `assets/icons/` and `assets/textures/` under the brand. `effects` is the workspace's own catalog of effects, one folder each (default `effects/` under the brand): `effects.py` of `edit-short-video` joins it to the plugin's, and with the same `id` the workspace's wins. `effectClips` holds the takes `add-video-effect` tries a new one on (default `media/effect-clips/`): they show faces, so keep them out of git. Keep `bufferRegistry` (default `.buffer-state/media.json`) out of git. `BUFFER_STATE_DIR` overrides it with that directory’s `media.json`.
- **names** replaces individual workspace folder or file names everywhere in the layout, including examples in references. Use `cover-` for the cover prefix and `-archive.mp4`, `-light.mp4` or `-buffer.mp4` for export suffixes. Keep plugin files, URLs, HyperFrames internals and JSON data keys unchanged. For existing projects compare schemas before writing. Convert a copy of incompatible data and verify choices, cuts and approvals against the originals.
- **fields** replaces record labels, section names and status words literally, including `Caption`, `Buffer`, `Source` and `Hook`. Use English keys from the script template (including `For recording` and its columns `Clip`, `Part`, `Presenter`, `Sentence` and `How to say it` in any order) for script pages. Map `open`, `closes`, `none`, `Round`, `chosen` and `Chosen hook` for spoken cues and hook choices, `Offer`, `List`, `New reader` and `CTA` for the check of the script, and `Hook references read`, `Closest line of theirs`, `uncommitted`, `What they wrote or chose` and `What they turned down` for the check of the hooks. `fillerPhrases` extends the transcription filter with literal phrases. **tokens** maps CSS roles to local custom properties or RGB triples for `--bg-rgb` and `--accent-rgb`. Link the kit stylesheets and alias the roles in compositions.
- **cover** controls expression ranking and cropping. Defaults are `{"interval":0.5,"count":10,"minEye":0.018,"mouth":0,"smile":0.25,"size":[1080,1920],"faceHeight":0.32,"centerY":0.38}`. Sample interval is in seconds. Minimum eye opening and target lip gap are fractions of face width. Smile weights mouth width. Face height and vertical center are fractions of the output height.
- **paths.sfxPool** points to a folder with an [effects index](skills/find-video-audio/references/sources-and-licenses.md). **audio.openverseEnv** names an environment variable containing JSON with `client_id` and `client_secret`. **audio.openverseFile** names an external JSON file with the same keys. The variable takes precedence. Omit both for anonymous access. [Credentials](skills/find-video-audio/references/sources-and-licenses.md#credentials) says how to register an application and check it is verified.
- **commands** replaces the corresponding example commands. Use a single executable for Chrome and a CLI prefix for HyperFrames. Executables containing a slash resolve from the root. Quote paths with spaces inside CLI prefixes. Use a wrapper for shell logic. Environment overrides win. The transcription command prints Whisper JSON and the matte command writes numbered masks. `localReader` runs a small model of the user's machine: it takes a prompt on stdin and prints the answer. `sources`, with `{piece}`, prints the rules a piece is written with (the voice guide, the hook references) as they are now on the remote, with their version; the hook and script skills run it before writing. The agent runs music and other optional tools as documented by the workspace.
- **transcription**, **colors** and **schedule** set the transcription's language, vocabulary and pitch range, the colors of the pages and contact sheets, and the time zones, queue limit and YouTube category of the schedule. README.md has each key, its default and the environment variable that wins over it. Dates and times are always given to the user in `schedule.timeZone`.
- **cleanup** says when a finished piece loses its recordings, its project and its final video: `materialAfterHours`, in hours from its last network (unset, only when the user asks), `since`, the first day of the pieces the cleanup touches by itself, `folders`, the ones outside `social/` and `workMedia` where pieces leave loose files, each in a folder with its name, and `ignoreSections`, the headings of a record that have a status and are not a network ("Clean up a finished piece" in `schedule-social-piece`).
- **flow** is unset by default. `scriptCritic` names who critiques every script before the user sees it and how to reach it; `schedule` set to `true` takes a piece with its cover and caption approved on to `schedule-social-piece`; `publishSkill`, `reviewSkill`, `brollSkill` and `salesSkill` name the workspace's own skills for those parts, and `decider` who decides when the user asks to go on without them ([PROCESS.md](PROCESS.md#without-the-user)). README.md has each one.
- **script**: `approach` is `"direct"` (the default) or `"story"`, as [PROCESS.md](PROCESS.md#the-approach-of-the-script) defines them.
- **links** gives the short link of a piece in each channel, with `{name}` for the piece's own word; the workspace instructions say where its redirect is added. [PROCESS.md](PROCESS.md#the-kind-of-video) has the rule, with the rest of what holds for every publication.
- **identity** declares what identifies the brand (its name, sounds, logos and colors) and `others`, the brands its pieces must not be mistaken for: the folder of another workspace, whose own `identity` is read, or an identity written in place. `check-brand.py` of `edit-short-video` compares every piece with them; each workspace declares its own, and the plugin knows none.
- **edit**, **closing**, **paidSources**, **platformLimitsDays** and **maintainer**: the starting screen mode, the least size of a text, the brand's closing scene, sound and box, whether paid sources may be proposed, how long the platform limits are trusted and whether the user maintains the plugin. README.md has each key and its default.

## Layout

```
brand-guide/
  positioning.md          who the creator is, what they promise, what they are not
  audiences.md            who the content is for
  voice-and-humor.md      how the creator sounds, humor rules, forbidden patterns
  writing-style-playbook.md   detailed writing rules (optional)
  visual-identity.md      palette, typography, logo, graphic line, visual checklist, illustrated character of the creator if the brand has one
  motion.md               how things move and sound: easing, durations, physical effects, sound identity (motif, system sounds, measured taste in background music), closing gesture if the brand has one
  visual-ideation.md      how to brainstorm visual directions for a piece (optional)
  assets/
    fonts/fonts.css       stylesheet that loads the brand fonts: @font-face rules for local files or an @import of a web font service
    icons/  logo/  textures/
  effects/<id>/           effects of the brand's own, each with effect.json, component.js, component.css and place.py (add-video-effect)
editorial/
  pillars.md              content pillars
  <channel>.md            one guide per channel (instagram.md, linkedin.md, ...)
  concepts.md             optional concepts for scripts (paths.concepts)
  hook-references.md      hooks, titles and cover headlines the user wrote, chose and rejected, one row per piece, and hooks from creators they like (recommend-video-hook, design-reel-cover, write-caption)
  series/<series>/series.md   plan of a recurring series (intro, cover composition)
operations/
  research-policy.md      what must be verified and how
  review-and-approval.md  what needs the user's approval before going out
reports/                  research that belongs to no piece, as YYYY-MM-DD-<slug>.md (paths.reports)
social/
  AGENTS.md               piece conventions for this workspace
  index.md                one row per piece: date, piece (link `YYYY-MM-DD-slug/piece.md`), type, pillar, hook (code of its type), channels, cover concept
  YYYY-MM-DD-slug/        one folder per piece (see below)
media/
  AGENTS.md               how incoming material is handled
  inbox/                  material that has not been sorted yet
  broll/<topic>/          reusable b-roll
  references/             visual references
  effect-clips/           takes a new effect is tried on, out of git (add-video-effect)
  audio/
    sfx/<type>/           sound effects by type (see find-video-audio)
    music/<mood>/         music by mood
    inventory.md          every library file with duration, origin, license and notes
    log.md                what was prepared and used, piece by piece
```

`examples/crumb-theory/` contains a complete profile of a fictional brand you can copy and rewrite.

## A piece folder

```
social/YYYY-MM-DD-slug/
  piece.md                the record: status, progress, hook, caption per channel, schedule, edit, audio, metrics
  script.md               the script (write-short-video-script)
  hooks.md                hook candidates (recommend-video-hook)
  research.md             thesis, angle and verified claims (research-content-topic)
  cover-<channel>.png     the approved cover of each channel (design-reel-cover)
  source/
    recording/            the creator's camera takes or voice-over recording as the camera wrote them (any names and number of files), never modified
    broll/                support clips, screenshots and photos
  edit/
    analysis/<video>/     transcripts, words.json (a list of {word, start, end}), contact sheets (analyze-video)
    analysis/takes.json   every take of a sentence-by-sentence recording, transcribed, with its language (analyze-video)
    takes/                sentence-by-sentence takes: sentences.json (a take from another file names it in take_file), choose-takes.html, labels.json
    candidates/           sounds.json, choose-sounds.html, labels.json, sfx/, music/, each file with its .license.json receipt (find-video-audio)
    script/               review-script.html, record-script.html, script-state.json (the hook chosen on the page), labels.json (write-short-video-script)
    cuts.json             the cut list of a single-take recording; a segment may name its own file (edit-short-video)
    proposal.md           the edit proposal the user approves (edit-short-video)
    space.json            the space map input
    small-text.json       the small letters that are not there to be read (the menus of a real screen, the logo), with their seconds, their zone and the reason
    overlaps.json         only when a change of screen shows two screens on purpose: its seconds and the reason
    compressed-audio.json the approval of each export as the platforms compress it: exports, by path (export/<file>.mp4), each with sha1, generated, files, moments, listened (the date the user heard it) and measured ({date, measures}: the day and the figures that accepted it unheard) (edit-short-video; schedule-social-piece reads it). A file with one export's fields at the top level is still read
    project/              the HyperFrames project: clip.mp4 or voice.wav, cut.json and assets/ (sfx/, music/)
    tests/                test renders, frame reviews, compressed-audio/ and review/ (the review render and its page: review.html, labels.json, viewing-times.jsonl, .player/ and .levels/, which the skill deletes 48 hours after the approval)
  slides/                 approved carousel slides 01.png, 02.png… or slide-01.png… numbered in a row, one file each, PNG or JPEG (schedule-social-piece converts the PNG ones to JPEG in export/)
  cover-src/              cover sources: frames/, generated/ (design-reel-cover)
  export/<slug>-<channel>.mp4   the deliverables; for a carousel, 01.jpg…
```

`piece.md` has a header (`- Time zone: <IANA zone>`, `- AI: yes` or `- AI: no`, which says whether the platforms label it as made with AI and without which it is not scheduled, `- Source:` linking `script.md`, `- Hook: <code> <type name>: "<line>"`, and `- Brands: <name>, <name>` when the piece is about other brands and shows what is theirs, and `- Keep: yes` when the user wants all its files kept) and one section per channel, plus `## Edit`, `## Audio` and `## Cover` sections that the edit, sound and cover skills fill. The folder and `piece.md` are created in step 1 of [the process](PROCESS.md), with `## Progress` (the 16 steps, the kind of video and the steps that open a web page) and, when decisions are taken for the user, `## Decisions without the user`. The piece's row in `social/index.md` is added when its script is approved. The state of a piece is written only there: in the `- Status:` of each channel, and the step it is at in the progress. No other file of the piece repeats it. Scripts read and write these fields, so these are the default names: `- Status:` (`draft`, `approved` with at most its date, `scheduled (YYYY-MM-DD HH:MM, <zone>).`, `published (YYYY-MM-DD).`, `error in Buffer (YYYY-MM-DD): <message>`, `discarded (YYYY-MM-DD)`), `- Schedule: YYYY-MM-DD HH:MM` (publishing right away writes the real time here, with its zone), `- Published at: YYYY-MM-DD HH:MM (<zone>)` (the time it really went out, which `schedule sync` takes from Buffer), `Caption:` followed by the text in a code block, `- File:` and `- Cover:` (optional, the video and cover of that channel; `- Cover: none` and `- Caption: none` when only that channel goes without one), `- Slides: <number>` of a carousel, `- Title:`, `- Privacy:` and `- Category: <id>` (YouTube), `- AI: yes` when the content is AI-generated (in the header for every channel, or in one channel's section), `- Link:`, `- Buffer:`, `- Metrics:` and, once in the record, `- Decision:` (step 16). `- Alt text:` followed by a list with one line per image of a photo or a carousel (`- Alt text: none` when it goes without it). `schedule-social-piece` documents each one.

The date is the day the piece starts. The slug describes the piece, not the channel. Camera originals in `source/` are never modified: every render starts from them.

**A finished piece**, out on every network or discarded, is cleaned with `schedule cleanup` of `schedule-social-piece`: its tests and intermediates at once, and `source/`, `edit/project/`, the videos of `export/` and its files in `paths.workMedia` and `cleanup.folders` when `cleanup` or the user says. The text records, the transcripts, `sentences.json`, the approved images and the cover stay, and `- Keep: yes` in the record's header keeps everything. First check that `edit/analysis/` has the transcript of the final video. `.levels/`, the copies a page streams a render from, goes 48 hours after its review is closed, also in a piece still open, because they are made again from the render.

## Language

The default file names are in English. What the user reads (chat, questions, proposals, pages) is written in the user's language, or in the one the workspace instructions (`AGENTS.md`, `CLAUDE.md`) set. Content (scripts, captions, on-screen text) is written in the language of the piece.

## Approvals

Nothing is published, scheduled, sent or deleted without the user's explicit approval. Skills that ask questions use the agent's structured question tool when it has one and always show the full text being approved.

## Secrets

Credentials come from environment variables, listed in each skill's `SKILL.md`. Never commit them to the workspace. Local state files that skills write (for example Buffer's media cache) go in a git-ignored folder of the workspace.
