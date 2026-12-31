# Video Assistant

Make short vertical videos from an idea or a recording. Review the script, takes, sound and edit before rendering. Publishing requires explicit approval.

| Skill | What it does |
|---|---|
| [check-setup](skills/check-setup) | Checks tools, encoders and credentials by skill. |
| [research-content-topic](skills/research-content-topic) | Verifies claims and proposes an angle. |
| [recommend-video-hook](skills/recommend-video-hook) | Reads the lines you wrote, chose and rejected before, then writes openings that name the thing or the problem and hit from the first line, and shows them in a table, each of a different type and one recommended: videos, carousel covers and posts. |
| [write-short-video-script](skills/write-short-video-script) | Drafts a script and builds review and recording pages for one or more speakers. |
| [analyze-video](skills/analyze-video) | Transcribes footage, previews frames and lets you choose takes. |
| [edit-short-video](skills/edit-short-video) | Edits footage or builds a visual video in HyperFrames, renders and checks the MP4. |
| [add-video-effect](skills/add-video-effect) | Turns an effect you saw into one of your catalog, tried on takes that differ. |
| [generate-ai-images](skills/generate-ai-images) | Creates or edits supporting images with Codex. |
| [find-video-audio](skills/find-video-audio) | Finds music and effects, records licenses and builds a listening page. |
| [design-reel-cover](skills/design-reel-cover) | Designs a cover and checks the profile crop. |
| [write-caption](skills/write-caption) | Writes a caption for each platform. |
| [schedule-social-piece](skills/schedule-social-piece) | Checks approved exports and schedules them in Buffer. |
| [buffer-api](skills/buffer-api) | Manages Buffer posts and media from the command line. |

## From the idea to the publication

Tell the agent your idea ("I want to make a short video about…") or give it what you already have, such as a recording. It takes the piece through 16 steps and shows you the list at the start, with what it will need from you:

| Steps | You | Web page |
|---|---|---|
| 1 Brief, 2 Research, 3 Plan and hook, 4 Script, 5 Visual direction | Say what you want, choose the kind of video (**camera only**, **to camera** with b-roll or graphics, **voice-over** or **visual only**), the hook and the look (the image you already have in mind, if you have one), and approve the plan and the script. Camera only skips step 5 by itself; in the others you can skip it | 4: review the script and change the hook |
| 6 Recording, 7 Takes | Record and choose your best takes. A visual-only video skips both | 6: read while you record. 7: choose the takes |
| 8 Edit proposal, 9 Sound, 10 Visual test, 11 Review render, 12 Final render | Approve the proposal (without a camera, a frame of each screen), choose the effects by ear, choose the music between two whole versions of the video and approve the whole video, once: the final render follows | 9: listen and choose. 10: review the visuals, only when they are built before the recording. 11: watch the whole video |
| 13 Cover, 14 Caption, 15 Publication, 16 Results | Choose the frame and the design, approve the cover and the captions, and authorize the publication. Seven days later, choose what to repeat, change or drop with its metrics | No |

When a step opens a page, the message gives you its address and says whether you answer on it or in the chat. In the others the images, the video and the audio come in the conversation itself, so you can follow it from another device, and you ask for each change to the video with its second ("0:12, the title covers the hand"). After each step it says what came out, whether it needs anything from you and what comes next. The progress stays in the piece's `piece.md`: open another conversation, ask to continue the piece and it goes on from the same step. You can also join midway, with a video already recorded or edited. [PROCESS.md](PROCESS.md) has every step in full.

## Guides

Follow the four-part series on euryperez.io, also available in [Spanish](https://euryperez.io/guias/video-assistant/).

- **Part 1 of 4:** [Install the plugin and write your first script](https://euryperez.io/en/guides/video-assistant/)
- **Part 2 of 4:** [Analyze your recording and pick the best takes](https://euryperez.io/en/guides/video-assistant-crudo/)
- **Part 3 of 4:** [Edit, add sound, and export your video](https://euryperez.io/en/guides/video-assistant-edicion/)
- **Part 4 of 4:** [Design the cover, write captions, and schedule in Buffer](https://euryperez.io/en/guides/video-assistant-publicar/)

## Install with your agent

Copy this prompt into an agent working at the repository root. [Qwen Code](https://github.com/QwenLM/qwen-code/blob/main/docs/users/extension/introduction.md) installs the plugin as a project extension.

```text
Install video-assistant@euryperez-io for the agents I use here. Skip existing
installs and registered marketplaces. Merge settings without replacing other
entries. Preserve existing user preferences and flag duplicate local skills.

Claude Code:
  claude plugin marketplace add euryperez-io/ai-skills
  claude plugin install video-assistant@euryperez-io
For a new install intended only for this repo, turn off the user default:
  claude plugin disable --scope user video-assistant@euryperez-io
Merge into .claude/settings.json:
{
  "extraKnownMarketplaces": {
    "euryperez-io": {"source": {"source": "github", "repo": "euryperez-io/ai-skills"}}
  },
  "enabledPlugins": {"video-assistant@euryperez-io": true}
}

Codex:
  codex plugin marketplace add euryperez-io/ai-skills
  codex plugin add video-assistant@euryperez-io
Merge into .codex/config.toml:
  [plugins."video-assistant@euryperez-io"]
  enabled = true

Qwen Code (run from this repository):
  qwen extensions install https://github.com/euryperez-io/ai-skills:video-assistant --scope project
If already installed but disabled here:
  qwen extensions enable video-assistant --scope=workspace

Antigravity (agy): use the euryperez-io/ai-skills marketplace
checkout, cloning it separately if needed. From that checkout run:
  agy plugin install ./plugins/video-assistant
Activation affects every repo for this user. Confirm that scope first:
  agy plugin enable video-assistant

Back in this repo, inspect its guides, brand kit, sample pieces and tools.
Create or update video-assistant.json at the root with only verified overrides
(use {} if none). Keep existing names and files. Never store secrets.
Reload or start a fresh session, verify all 13 skills and run check-setup.
Report missing tools and any steps you could not verify.
```

## Gemini

**Antigravity** (its app, its CLI and its IDE) installs a plugin from a folder, so clone the repository first:

```
git clone --depth 1 https://github.com/euryperez-io/ai-skills
agy plugin install ./ai-skills/plugins/video-assistant
```

`agy plugin list` shows it. To update, run `git -C ai-skills pull` and the second command again. For a single project, copy `plugins/video-assistant` to `.agents/plugins/video-assistant` in it.

**Gemini CLI** is what Google keeps for organizations with Gemini Code Assist Standard or Enterprise and for paid API keys; personal accounts use Antigravity. It installs the 13 skills, not the plugin:

```
gemini skills install https://github.com/euryperez-io/ai-skills.git --path plugins/video-assistant/skills
```

Add `--scope workspace` for a single project, in a folder that Gemini CLI trusts. To update, run it again.

Then ask in your own words ("I want to make a short video about…"). To call a skill by name, type `/write-short-video-script` in Antigravity, or name it in the request in Gemini CLI.

What is not the same there:

- **Long skills.** Antigravity loads the first 24,000 bytes of a skill and reads a file in parts of up to 800 lines or 45 KiB. `edit-short-video`, `write-short-video-script` and `design-reel-cover` are longer: ask the agent to read the whole `SKILL.md` before it starts.
- **Images.** `generate-ai-images` always runs Codex, so it needs the Codex CLI installed and signed in.
- **Questions.** The choices that Claude Code shows as buttons can come as text in the chat.
- **Without the plugin folder**, as in Gemini CLI, the skills read [PROCESS.md](PROCESS.md), [CONVENTIONS.md](CONVENTIONS.md) and the example brand on GitHub.

## Workspace configuration (video-assistant.json)

Put optional `video-assistant.json` at the workspace root. Scripts find it from any folder inside the workspace, looking up to the repository root, and the Python scripts run from outside it also look up from their first argument; otherwise set `WORKSPACE_ROOT`. Missing keys keep their defaults. An example:

```json
{
  "paths": {"voice": "guides/voice.md", "tokens": "kit/colors.css"},
  "names": {"piece.md": "record.md", "edit": "post"},
  "fields": {"Status": "State", "approved": "ready"},
  "tokens": {"--font-display": "--font-title", "--accent-rgb": [24, 82, 160]},
  "commands": {"matte": "scripts/matte {video} --out {masks}"},
  "fillerPhrases": ["thanks for watching"],
  "transcription": {"language": "en", "vocabulary": ["Crumb Theory", "biga"]},
  "colors": {"background": "#1B1A17", "accent": "#E76D34"},
  "schedule": {"timeZone": "Europe/London", "queueLimit": 10},
  "flow": {"scriptCritic": "a second reviewer, reached as operations/video.md says", "schedule": true},
  "script": {"approach": "direct"},
  "edit": {"screenMode": "split", "minTextSize": 60},
  "closing": {"scene": "brand-guide/closing/closing.html", "sound": "media/audio/brand/signature.wav"},
  "identity": {"name": "Crumb Theory", "sounds": ["media/audio/brand"], "logos": ["brand-guide/assets/logo"],
               "colors": ["#E76D34"], "others": ["../other-brand"]},
  "paidSources": false,
  "maintainer": false
}
```

### paths

Paths start at the workspace root unless noted. Explicit files override folder defaults.

| Key | Default |
|---|---|
| `brand` | `brand-guide/` |
| `fonts`, `logo` | Under `brand` at `assets/fonts/fonts.css`, `assets/logo/` |
| `voice`, `motion`, `ideation` | Under `brand` at `voice-and-humor.md`, `motion.md`, `visual-ideation.md` |
| `tokens` | Visual template's `assets/brand.css` |
| `editorial` | `editorial/` |
| `hooks`, `concepts` | Under `editorial` at `hook-references.md`, `concepts.md` |
| `research`, `review` | `operations/research-policy.md`, `operations/review-and-approval.md` |
| `pieceResearch` | `research.md` relative to each piece |
| `reports` | `reports/`, created when it is missing: research that belongs to no piece |
| `icons`, `textures` | Under `brand` at `assets/icons/`, `assets/textures/` |
| `effects` | Under `brand` at `effects/`: the effects of your own that `add-video-effect` makes, which `edit-short-video` lists with the plugin's |
| `effectClips` | `media/effect-clips/` (keep out of Git): the takes a new effect is tried on |
| `bufferRegistry` | `.buffer-state/media.json` (keep out of Git) |
| `scriptLabels` | Unset: the script's review and recording pages are in English. A JSON file with their texts in your language, for every piece |
| `integration`, `workMedia` | Unset. Optional tool guide, and scratch directory with one folder per piece, which `schedule cleanup` empties when the piece is finished. |

### names and fields

Both default to the key itself. Use exact English keys.

- **names** maps any single file or folder in the [workspace layout](CONVENTIONS.md#layout) or [piece folder](CONVENTIONS.md#a-piece-folder). Examples include `social`, `media`, `inventory.md`, `piece.md`, `script.md`, `source`, `edit`, `takes`, `space-map.png`, `space-map.md`, `slides` and `export`. Also accepts `cover-`, `-archive.mp4`, `-light.mp4` and `-buffer.mp4`. No slashes. Internal JSON keys stay unchanged.
- **fields** maps visible labels and values. Channel headings stay unchanged.

| Area | Default field keys |
|---|---|
| Piece | Status, Date, Time zone, Schedule, File, Cover, Caption, Slides, Title, Privacy, Category, Buffer, Link, AI, Source, Brands, Metrics, Decision |
| States | approved, scheduled, published, error in Buffer, yes, no, none |
| Script | Agreed plan, Concept, Offer, List, Hook, Effectiveness review, New reader, CTA, Spoken script, For recording, Unified script, Proposed caption, YouTube title, Publication date, Changes, Presenter, Speaker, Who, Say, Voice-over, Voice over, On screen, Sound, Words, Total words |
| Hooks and cues | Template, Type, Hook type, Spoken line, Line, Second line, Second sentence, First frame, Frame 0, On-screen text, On screen text, Delivery, Why, Why this one, Why not, Stops the scroll, Points, What they get, The question it leaves, Score, What the user writes, Hook references read, Closest line of theirs, uncommitted, What they wrote or chose, What they turned down, What they said, Chosen hook, Round, chosen, open, closes, closed, none |

### tokens, commands and fillerPhrases

**tokens** defaults to no aliases. Map CSS roles to your custom properties. The template uses `--font-display`, `--font-text`, `--font-mono`, `--bg`, `--accent`, `--text`, `--ink`, `--light`, `--mid`, `--code-bg` and `--on-accent`. Both `--bg-rgb` and `--accent-rgb` also accept three integers from 0 to 255.

**commands** defaults to no overrides. Review launchers first. Environment variables take precedence. Executables containing a slash resolve from the root. Quote paths with spaces in command strings.

| Key | Default | Override |
|---|---|---|
| `transcribe` | Local Whisper | Use `{audio}`, `{language}`, `{prompt}`. Print Whisper JSON with word timings. |
| `chrome` | Detect Chrome or Chromium | One executable path, without flags or embedded quotes. |
| `hyperframes` | Verified HyperFrames version via npx | CLI prefix including any fixed arguments. |
| `localReader` | None: a separate conversation on a small model | A small model on your machine that reads the prompt on stdin and prints the answer (`LOCAL_READER`). It plays the new reader of a script ([Blind readings](PROCESS.md#blind-readings)). |
| `sources` | None: the hook references are read with git from the default branch on the remote | Use `{piece}`, the folder of the piece. Print the rules it is written with, as they are now, and their version. |
| `matte` | Fast on macOS, portrait elsewhere | Use both `{video}` and `{masks}` or receive them as trailing arguments. Write numbered masks. |

**fillerPhrases** defaults to `[]`. Add literal phrases to the built-in transcription filter.

### transcription, colors and schedule

The environment variable named in a row, when it is set, wins over the key.

| Key | Default | Effect |
|---|---|---|
| `transcription.language` | `"auto"` | Language code Whisper starts from (`WHISPER_LANGUAGE`) |
| `transcription.vocabulary` | `[]` | Names and terms Whisper must spell right (`WHISPER_VOCABULARY`, separated by commas) |
| `transcription.pitchRange` | `[60, 500]` | Hz searched for the pitch of the voice (`VOICE_PITCH_RANGE=60-500`) |
| `colors` | A neutral palette | Colors of the pages and contact sheets, as `#RRGGBB`: `background`, `surface`, `text`, `accent`, `onAccent`, `success`, `danger`, `warning`. Missing ones keep the neutral color. |
| `schedule.timeZone` | Unset: scheduling asks for one | IANA zone of every date and time the user reads or writes (`BUFFER_TIMEZONE`) |
| `schedule.secondaryTimeZone` | Unset | Second zone shown next to it (`BUFFER_SECONDARY_TIMEZONE`) |
| `schedule.queueLimit` | Unset: the queue is counted, never blocked | Scheduled posts per channel your Buffer plan allows; a full queue stops the plan (`BUFFER_QUEUE_LIMIT`) |
| `schedule.youtubeCategory` | Unset | YouTube category id of the pieces that name none (`BUFFER_YOUTUBE_CATEGORY`) |
| `cleanup.materialAfterHours` | Unset: only when the user asks | Hours after its last network when `schedule cleanup` counts a piece's recordings, project and final video as no longer needed |
| `cleanup.since` | Unset | First day (`YYYY-MM-DD`) of the pieces `schedule cleanup` touches by itself; the ones finished before only by their name |
| `cleanup.folders` | `[]` | Folders with loose files of the pieces, such as `["deliveries", "~/scratch"]`, relative to each checkout or absolute. In them, the folder named like a piece, with or without its date, goes with its material, unless it may also be of another piece |
| `cleanup.ignoreSections` | `[]` | Headings of a record that have a status and are not a network, such as `["DM campaign"]`. Any other section that `schedule cleanup` cannot read as one network counts as not published |

### flow

How the workspace takes part in [the process](PROCESS.md). Every key is unset by default, and the plugin never picks a value for them. The keys that name a skill take the name of one the agent can use in this workspace; it is invoked at its step, and its rules win over the plugin's on what it covers.

| Key | Effect |
|---|---|
| `scriptCritic` | Who critiques every script after the agent's review and before the user sees it, and how to reach it (or the file that says how). Unset: no critique step. |
| `schedule` | `true` when the workspace schedules its pieces with `schedule-social-piece`: once the cover and the caption are approved, `schedule-social-piece` prepares its plan and schedules only with the user's authorization of it. Unset or `false`: step 15 follows `publishSkill` or the workspace's own way, and Buffer is not mentioned. |
| `publishSkill` | Skill that publishes the pieces when `schedule` is not `true`. |
| `reviewSkill` | Skill that reviews a piece against the brand: before the review render, before the final one and on each caption. |
| `brollSkill` | Skill that finds the b-roll in the workspace's library. Unset: `media/broll/` and the piece's `source/broll/`. |
| `salesSkill` | Skill that prepares the sales argument of a piece that sells or is made for a client. Unset: the plugin's own rules. |
| `decider` | Who decides in the user's place when they ask to go on without them: one value, or one per step. See [Without the user](PROCESS.md#without-the-user). |

### script, edit, closing and the rest

| Key | Default | Effect |
|---|---|---|
| `script.approach` | `"direct"` | `"direct"`: it opens with [the direct hook](PROCESS.md#the-direct-hook). `"story"`: a story is the thread of the piece. See [The approach of the script](PROCESS.md#the-approach-of-the-script) |
| `edit.screenMode` | Unset: chosen for each beat by its function | Screen mode a talking-head piece starts from: `"split"`, `"graphic"` or `"camera"` |
| `edit.minTextSize` | Unset: what the brand guide says or, without it, `[56, 48]` | Least size in px of the text of a video and of a cover, on the 1080 canvas: one number for every text, or two, for a sentence (four words or more) and for everything else. What goes under it is refused when it is placed and fails the render ([Legibility and composition](skills/edit-short-video/references/visual-system/typography.md#legibility-and-composition)) |
| `closing.scene` | Unset: payoff, call to action and hard cut | HTML scene, clip or image that closes every piece, from the root |
| `closing.sound` | Unset | Sound that goes with it |
| `closing.box` | Unset: not checked | `[x, y, width, height]` on 1080x1920 where the closing's mark must be; `verify-closing.py` checks it in the render |
| `identity.name`, `.sounds`, `.logos`, `.colors` | Unset | What identifies the brand: its name, its sounds and logos (files or folders, from the root) and its colors as `#RRGGBB` |
| `identity.others` | `[]`: nothing to compare with | The other brands a piece must not be mistaken for: folders of their workspaces, whose own `identity` is read (`~` and `*` are allowed), or an identity written in place. `check-brand.py` fails on a sound, logo or color of theirs |
| `links.<channel>` | Unset: the user gives them | Short link a piece gives out in that channel, in a direct message or a QR code, with `{name}` for the piece's own word: `https://example.com/ig/{name}` |
| `paidSources` | `false` | `true` lets the agent propose paid sounds, footage or images. Otherwise they are never proposed |
| `platformLimitsDays` | `90` | Days the platform limits written in the skills are trusted before checking them again |
| `maintainer` | `false` | `true` when the user maintains this plugin: a generic cause of a failure in the process is also corrected in its repository |

## Outside accounts

Some skills work through services you sign up for yourself. Each has its own terms and pricing; this plugin creates no account, pays for nothing and never prints your keys, which stay in environment variables.

| Service | Skills | What for |
|---|---|---|
| [OpenAI](https://openai.com), signed in to the [Codex CLI](https://github.com/openai/codex) | generate-ai-images | Generating and editing images |
| [Buffer](https://buffer.com) | buffer-api, schedule-social-piece | Scheduling and publishing on Instagram, TikTok and YouTube |
| [Cloudflare R2](https://developers.cloudflare.com/r2/) or [Vercel Blob](https://vercel.com/docs/vercel-blob) | buffer-api, schedule-social-piece | Optional: hosting the media in a store of your own, from which Buffer downloads it. Without one, each file of up to 100 MB is uploaded to Buffer itself |
| [Openverse](https://openverse.org) (optional account) | find-video-audio | Search effects and music with higher request limits |

Everything else runs on your computer: transcription, cutouts, rendering and the choice pages are local.

## Requirements

macOS or Linux. `check-setup` checks all of this for you.

| Tool | Used by |
|---|---|
| ffmpeg and ffprobe | analyze-video, edit-short-video (with `libvpx-vp9`), add-video-effect, find-video-audio, design-reel-cover, schedule-social-piece |
| An HE-AAC encoder: ffmpeg's `aac_at` on macOS, `libfdk_aac` or the `fdkaac` command | edit-short-video (compressed-audio test) |
| curl and Python 3 with numpy | find-video-audio |
| Python 3 with Pillow | generate-ai-images |
| cwebp (optional) | design-reel-cover, edit-short-video |
| Google Chrome or Chromium (found at the macOS path or in the `PATH`, or `CHROME_BIN`) | analyze-video, design-reel-cover (rendering pages to images) |
| Python 3.11+ and [uv](https://docs.astral.sh/uv/) | video scripts with dependencies: transcription (mlx-whisper on Apple Silicon, faster-whisper elsewhere), Silero VAD, OpenCV, rembg, MediaPipe, Pillow, librosa and soundfile (find-video-audio, optional); schedule-social-piece (carousel slides to JPEG outside macOS) |
| Node.js 18+ (22+ for HyperFrames) | buffer-api, schedule-social-piece, HyperFrames |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | add-video-effect and edit-short-video (composition and rendering, through `npx` at the version in `skills/edit-short-video/assets/hyperframes-verified.txt`) |
| [Codex CLI](https://github.com/openai/codex) | generate-ai-images |
| curl 7.84+ plus Cloudflare credentials (`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`), a Wrangler login or the [Vercel CLI](https://vercel.com/docs/cli) | buffer-api, schedule-social-piece (optional: uploading local media to a store of your own, Cloudflare R2 or Vercel Blob, instead of to Buffer) |

A remote engine is only ever an optional override through an environment variable.

### Environment variables

| Variable | Skill | Required |
|---|---|---|
| `BUFFER_API_KEY` | buffer-api, schedule-social-piece | Yes, to talk to Buffer. To upload media to Buffer itself, the key needs the `assets:write` permission |
| `BUFFER_TIMEZONE` | buffer-api, schedule-social-piece | To schedule (or `schedule.timeZone`, or `- Time zone:` in `piece.md`) |
| `BUFFER_R2_BUCKET`, `BUFFER_R2_PUBLIC_URL` | buffer-api, schedule-social-piece | No: to upload local media to Cloudflare R2 |
| `BLOB_READ_WRITE_TOKEN` | buffer-api, schedule-social-piece | No: to upload local media to Vercel Blob when R2 is not configured |
| `BUFFER_YOUTUBE_CATEGORY` | buffer-api, schedule-social-piece | For YouTube, unless `schedule.youtubeCategory` or the piece's `- Category:` gives it |
| `BUFFER_ORGANIZATION`, `BUFFER_QUEUE_LIMIT`, `WORKSPACE_ROOT`, `BUFFER_STATE_DIR`, `BUFFER_SECONDARY_TIMEZONE`, `BUFFER_API_URL`, `BUFFER_UPLOADS_URL`, `BUFFER_MEDIA`, `BUFFER_R2_PREFIX`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | buffer-api, schedule-social-piece | No |
| `audio.openverseEnv` or `audio.openverseFile` in the workspace configuration | find-video-audio | Name of a JSON credentials variable or path outside the repository. See CONVENTIONS.md for `paths.sfxPool`. |
| `WHISPER_MODEL`, `WHISPER_DEVICE` | analyze-video | No: faster-whisper model (default `large-v3-turbo`; `small` or `medium` on a slow CPU) and device (`cpu` or `cuda`) on computers other than an Apple Silicon Mac |
| `TRANSCRIBE_COMMAND` | analyze-video | No: another transcription engine instead of the local one; it prints Whisper-style JSON with word times |
| `WHISPER_VOCABULARY`, `WHISPER_LANGUAGE`, `VOICE_PITCH_RANGE` | analyze-video | No: they win over the `transcription` keys |
| `CHOICE_PAGE_HOST` | analyze-video, find-video-audio, edit-short-video | No: address the server of the takes, sounds, b-roll and review pages listens on (default `127.0.0.1`) |
| `CHROME_BIN` | analyze-video, design-reel-cover | No: browser binary if it is not found at the macOS path or in the `PATH` |
| `HYPERFRAMES_CLI`, `PORTRAIT_MATTE_CMD`, `HYPERFRAMES_EXTRACT_CACHE_DIR` | edit-short-video | No: another HyperFrames version (checked with `verify-hyperframes.sh`), another portrait-matte command, the extraction cache folder |
| `BRAND_DIR`, `CONTACT_SHEET_*`, `COMPARE_*` | analyze-video, design-reel-cover | No: they win over `paths.brand` and `colors` |

Each skill's `SKILL.md` lists its variables in its "Prerequisites" section.

[Apache License 2.0](LICENSE). The review and b-roll pages of `edit-short-video` play video with [hls.js](https://github.com/video-dev/hls.js) 1.6.13, included under its own Apache License 2.0 (`skills/edit-short-video/assets/player/LICENSE-hls.txt`).
