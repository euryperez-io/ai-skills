# Video Assistant

Make short vertical videos from an idea or a recording. Review the script, takes, sound and edit before rendering. Publishing requires explicit approval.

| Skill | What it does |
|---|---|
| [check-setup](skills/check-setup) | Checks tools, encoders and credentials by skill. |
| [research-content-topic](skills/research-content-topic) | Verifies claims and proposes an angle. |
| [recommend-video-hook](skills/recommend-video-hook) | Scores opening lines and recommends one. |
| [write-short-video-script](skills/write-short-video-script) | Drafts a script and builds review and recording pages for one or more speakers. |
| [analyze-video](skills/analyze-video) | Transcribes footage, previews frames and lets you choose takes. |
| [edit-short-video](skills/edit-short-video) | Edits footage or builds a visual video in HyperFrames, renders and checks the MP4. |
| [generate-ai-images](skills/generate-ai-images) | Creates or edits supporting images with Codex. |
| [find-video-audio](skills/find-video-audio) | Finds music and effects, records licenses and builds a listening page. |
| [design-reel-cover](skills/design-reel-cover) | Designs a cover and checks the profile crop. |
| [write-caption](skills/write-caption) | Writes a caption for each platform. |
| [schedule-social-piece](skills/schedule-social-piece) | Checks approved exports and schedules them in Buffer. |
| [buffer-api](skills/buffer-api) | Manages Buffer posts and media from the command line. |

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
Reload or start a fresh session, verify all 12 skills and run check-setup.
Report missing tools and any steps you could not verify.
```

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
| `bufferRegistry` | `.buffer-state/media.json` (keep out of Git) |
| `integration`, `workMedia` | Unset. Optional tool guide and scratch directory. |

### names and fields

Both default to the key itself. Use exact English keys.

- **names** maps any single file or folder in the [workspace layout](CONVENTIONS.md#layout) or [piece folder](CONVENTIONS.md#a-piece-folder). Examples include `social`, `media`, `inventory.md`, `piece.md`, `script.md`, `source`, `edit`, `takes`, `space-map.png`, `space-map.md`, `slides` and `export`. Also accepts `cover-`, `-archive.mp4`, `-light.mp4` and `-buffer.mp4`. No slashes. Internal JSON keys stay unchanged.
- **fields** maps visible labels and values. Channel headings stay unchanged.

| Area | Default field keys |
|---|---|
| Piece | Status, Date, Time zone, Schedule, Caption, Title, Privacy, Category, Buffer, Link, AI, Source |
| States | approved, scheduled, published, error in Buffer, yes |
| Script | Agreed plan, Concept, Hook, Spoken script, For recording, Unified script, Speaker, Who, Say, Voice-over, Voice over, On screen, Sound, Words, Total words |
| Hooks and cues | Template, Type, Hook type, Spoken line, Line, Second line, Second sentence, First frame, Frame 0, On-screen text, On screen text, Delivery, Why this one, Why not, Chosen hook, Round, chosen, open, none |

### tokens, commands and fillerPhrases

**tokens** defaults to no aliases. Map CSS roles to your custom properties. The template uses `--font-display`, `--font-text`, `--font-mono`, `--bg`, `--accent`, `--text`, `--ink`, `--light`, `--mid`, `--code-bg` and `--on-accent`. Both `--bg-rgb` and `--accent-rgb` also accept three integers from 0 to 255.

**commands** defaults to no overrides. Review launchers first. Environment variables take precedence. Executables containing a slash resolve from the root. Quote paths with spaces in command strings.

| Key | Default | Override |
|---|---|---|
| `transcribe` | Local Whisper | Use `{audio}`, `{language}`, `{prompt}`. Print Whisper JSON with word timings. |
| `chrome` | Detect Chrome or Chromium | One executable path, without flags or embedded quotes. |
| `hyperframes` | Verified HyperFrames version via npx | CLI prefix including any fixed arguments. |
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

### flow

Both keys are unset by default, and the plugin never picks a value for them.

| Key | Effect |
|---|---|
| `scriptCritic` | Who critiques every script after the agent's review and before the user sees it, and how to reach it (or the file that says how). Unset: no critique step. |
| `schedule` | `true` when the workspace schedules its pieces with `schedule-social-piece`: once the cover and the caption are approved, the agent suggests scheduling and, on the user's yes, `schedule-social-piece` prepares its plan and schedules only with the user's authorization of it. Unset or `false`: the piece ends with its cover and caption approved. |

## Outside accounts

Some skills work through services you sign up for yourself. Each has its own terms and pricing; this plugin creates no account, pays for nothing and never prints your keys, which stay in environment variables.

| Service | Skills | What for |
|---|---|---|
| [OpenAI](https://openai.com), signed in to the [Codex CLI](https://github.com/openai/codex) | generate-ai-images | Generating and editing images |
| [Buffer](https://buffer.com) | buffer-api, schedule-social-piece | Scheduling and publishing on Instagram, TikTok and YouTube |
| [Cloudflare R2](https://developers.cloudflare.com/r2/) or [Vercel Blob](https://vercel.com/docs/vercel-blob) | buffer-api, schedule-social-piece | Hosting the media Buffer downloads, since Buffer only takes public URLs |
| [Openverse](https://openverse.org) (optional account) | find-video-audio | Search effects and music with higher request limits |

Everything else runs on your computer: transcription, cutouts, rendering and the choice pages are local.

## Requirements

macOS or Linux. `check-setup` checks all of this for you.

| Tool | Used by |
|---|---|
| ffmpeg and ffprobe | analyze-video, edit-short-video (with `libvpx-vp9`), find-video-audio, design-reel-cover, schedule-social-piece |
| An HE-AAC encoder: ffmpeg's `aac_at` on macOS, `libfdk_aac` or the `fdkaac` command | edit-short-video (compressed-audio listening test) |
| curl and Python 3 with numpy | find-video-audio |
| Python 3 with Pillow | generate-ai-images |
| cwebp (optional) | design-reel-cover, edit-short-video |
| Google Chrome or Chromium (found at the macOS path or in the `PATH`, or `CHROME_BIN`) | analyze-video, design-reel-cover (rendering pages to images) |
| Python 3.11+ and [uv](https://docs.astral.sh/uv/) | video scripts with dependencies: transcription (mlx-whisper on Apple Silicon, faster-whisper elsewhere), Silero VAD, OpenCV, rembg, MediaPipe, Pillow, librosa and soundfile (find-video-audio, optional); schedule-social-piece (carousel slides to JPEG outside macOS) |
| Node.js 18+ (22+ for HyperFrames) | buffer-api, schedule-social-piece, HyperFrames |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | edit-short-video (composition and rendering, through `npx` at the version in `skills/edit-short-video/assets/hyperframes-verified.txt`) |
| [Codex CLI](https://github.com/openai/codex) | generate-ai-images |
| curl 7.84+ plus Cloudflare credentials (`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`), a Wrangler login or the [Vercel CLI](https://vercel.com/docs/cli) | buffer-api, schedule-social-piece (uploading local media to Cloudflare R2, or to Vercel Blob when R2 is not configured) |

A remote engine is only ever an optional override through an environment variable.

### Environment variables

| Variable | Skill | Required |
|---|---|---|
| `BUFFER_API_KEY` | buffer-api, schedule-social-piece | Yes, to talk to Buffer |
| `BUFFER_TIMEZONE` | buffer-api, schedule-social-piece | To schedule (or `schedule.timeZone`, or `- Time zone:` in `piece.md`) |
| `BUFFER_R2_BUCKET`, `BUFFER_R2_PUBLIC_URL` | buffer-api, schedule-social-piece | To upload local media to Cloudflare R2 (or `BLOB_READ_WRITE_TOKEN`) |
| `BLOB_READ_WRITE_TOKEN` | buffer-api, schedule-social-piece | To upload local media to Vercel Blob when R2 is not configured |
| `BUFFER_YOUTUBE_CATEGORY` | buffer-api, schedule-social-piece | For YouTube, unless `schedule.youtubeCategory` or the piece's `- Category:` gives it |
| `BUFFER_ORGANIZATION`, `BUFFER_QUEUE_LIMIT`, `WORKSPACE_ROOT`, `BUFFER_STATE_DIR`, `BUFFER_SECONDARY_TIMEZONE`, `BUFFER_API_URL`, `BUFFER_MEDIA`, `BUFFER_R2_PREFIX`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | buffer-api, schedule-social-piece | No |
| `audio.openverseEnv` or `audio.openverseFile` in the workspace configuration | find-video-audio | Name of a JSON credentials variable or path outside the repository. See CONVENTIONS.md for `paths.sfxPool`. |
| `WHISPER_MODEL`, `WHISPER_DEVICE` | analyze-video | No: faster-whisper model (default `large-v3-turbo`; `small` or `medium` on a slow CPU) and device (`cpu` or `cuda`) on computers other than an Apple Silicon Mac |
| `TRANSCRIBE_COMMAND` | analyze-video | No: another transcription engine instead of the local one; it prints Whisper-style JSON with word times |
| `WHISPER_VOCABULARY`, `WHISPER_LANGUAGE`, `VOICE_PITCH_RANGE` | analyze-video | No: they win over the `transcription` keys |
| `CHOICE_PAGE_HOST` | analyze-video, find-video-audio, edit-short-video | No: address the server of the takes, sounds and b-roll pages listens on (default `127.0.0.1`) |
| `CHROME_BIN` | analyze-video, design-reel-cover | No: browser binary if it is not found at the macOS path or in the `PATH` |
| `HYPERFRAMES_CLI`, `PORTRAIT_MATTE_CMD`, `HYPERFRAMES_EXTRACT_CACHE_DIR` | edit-short-video | No: another HyperFrames version (checked with `verify-hyperframes.sh`), another portrait-matte command, the extraction cache folder |
| `BRAND_DIR`, `CONTACT_SHEET_*`, `COMPARE_*` | analyze-video, design-reel-cover | No: they win over `paths.brand` and `colors` |

Each skill's `SKILL.md` lists its variables in its "Prerequisites" section.

[Apache License 2.0](LICENSE)
