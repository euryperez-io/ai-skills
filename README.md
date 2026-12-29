# AI Skills

Reusable [Agent Skills](https://agentskills.io) for building with AI beyond code. Each skill is a folder with a `SKILL.md` that any agent with skills support can load.

There are two plugins and a set of plain skills:

- **[Video Assistant](plugins/video-assistant)** takes short vertical videos from research to scheduling. [Follow the four-part guide](plugins/video-assistant/README.md#guides). [Install with your agent](plugins/video-assistant/README.md#install-with-your-agent) and [configure your workspace](plugins/video-assistant/README.md#workspace-configuration-video-assistantjson).
- **[Design Assistant](plugins/design-assistant)** keeps images, videos and web pages from looking AI-made or templated, and exports images light, sharp and with their light corrected when they need it, in any project. [Install it](#install-the-design-assistant) and ask for it before designing, to review what you have or to publish your photos.
- **[Orchestrator pattern](#orchestrator-pattern):** keeps a project's knowledge on disk so every new session starts knowing how the work is done, and keeps those documents true with two rules. Its five skills are plain skill folders in [`skills/`](skills), not a plugin.

## Install the video assistant

### Claude Code

In a Claude Code session:

```
/plugin marketplace add euryperez-io/ai-skills
/plugin install video-assistant@euryperez-io
```

Or from the shell, with `claude plugin marketplace add euryperez-io/ai-skills` and `claude plugin install video-assistant@euryperez-io`. Run `/reload-plugins` or start a new session, then `/video-assistant:check-setup` to see what your computer still needs.

**Updates.** Claude Code leaves auto-update off for marketplaces outside Anthropic's. Turn it on once in `/plugin`: **Marketplaces**, select `euryperez-io`, **Enable auto-update**. Or add the marketplace to `~/.claude/settings.json` with `autoUpdate`:

```json
{
  "extraKnownMarketplaces": {
    "euryperez-io": {
      "source": { "source": "github", "repo": "euryperez-io/ai-skills" },
      "autoUpdate": true
    }
  }
}
```

With it on, Claude Code checks for new versions in the background after a session starts. Without it, update by hand:

```
claude plugin marketplace update euryperez-io
claude plugin update video-assistant@euryperez-io
```

### Codex

```
codex plugin marketplace add euryperez-io/ai-skills
codex plugin add video-assistant@euryperez-io
```

Then ask Codex to use `$check-setup`. To update, refresh the marketplace and add the plugin again, which installs its new version:

```
codex plugin marketplace upgrade euryperez-io
codex plugin add video-assistant@euryperez-io
```

## Install the design assistant

In Claude Code:

```
claude plugin marketplace add euryperez-io/ai-skills
claude plugin install design-assistant@euryperez-io
```

In Codex:

```
codex plugin marketplace add euryperez-io/ai-skills
codex plugin add design-assistant@euryperez-io
```

In Gemini, with Antigravity:

```
git clone --depth 1 https://github.com/euryperez-io/ai-skills
agy plugin install ./ai-skills/plugins/design-assistant
```

[Its README](plugins/design-assistant#install) also covers Gemini CLI, updates and how to call its skills in each agent. It needs no account and no other plugin.

## Any agent, with `npx skills`

The [skills CLI](https://github.com/vercel-labs/skills) copies skills into your agent's skills folder (Claude Code, Codex, Cursor and others):

```
npx skills add euryperez-io/ai-skills
```

It lists the video, design and orchestrator skills and asks which to install and for which agents; `--skill <name>` and `--agent <agent>` choose without asking, and `npx skills update` updates them later. Install all the video skills together, side by side in the same folder: they call each other's scripts by sibling path, and `schedule-social-piece` does not work without `buffer-api`. Installed this way the skills have no plugin folder around them, so they read `CONVENTIONS.md` and the example brand on GitHub; copy [`CONVENTIONS.md`](plugins/video-assistant/CONVENTIONS.md) into your workspace if you prefer a local copy.

## Outside accounts

Some video skills work through services you sign up for yourself, each with its own terms and pricing: an OpenAI account signed in to the Codex CLI (`generate-ai-images`), Buffer (`buffer-api`, `schedule-social-piece`), Cloudflare R2 or Vercel Blob to host the media Buffer downloads, and optionally Openverse (`find-video-audio`). Keys are read from environment variables or external credentials files and never printed. The plugin creates no account and pays for nothing; see [what each one is for](plugins/video-assistant/README.md#outside-accounts).

## Orchestrator pattern

An agent forgets everything between sessions. This set puts the project's process and domain knowledge in small documents on disk (a map at the root, a README per folder, skills, state files), turns every correction into a lasting change the user approves, and moves the exact rules to scripts. The guide explains the pattern and how to start in five steps: [English](docs/orchestrator-pattern.md), [Español](docs/orchestrator-pattern.es.md).

| Skill | What it does |
|---|---|
| [`create-agents-map`](skills/create-agents-map) | Interviews you and writes the root `AGENTS.md` with the two rules; optionally a README per folder |
| [`capture-lesson`](skills/capture-lesson) | Turns a correction into an exact change in the right document, written after your approval |
| [`turn-task-into-skill`](skills/turn-task-into-skill) | Packages a repeated task as a minimal skill or an orchestrator with a state file |
| [`promote-rule-to-script`](skills/promote-rule-to-script) | Finds exact, repeated rules and proposes a script or a hook for each |
| [`review-stale-docs`](skills/review-stale-docs) | Compares documents and skills with the code, applies "the code wins" and proposes fixes and retirements |

Copy the folders you want from `skills/` into your agent's skills folder (for example `.claude/skills/` or `.agents/skills/` in your workspace), or install them with `npx skills add euryperez-io/ai-skills --skill create-agents-map` and the names of the others. They need nothing but Markdown files, and Python 3.7 or later for `review-stale-docs`' mechanical check (`check-docs.py`, standard library only); no outside accounts.

## How the repository is organized

- `.claude-plugin/marketplace.json` is the catalog Claude Code reads, and `.agents/plugins/marketplace.json` the one Codex reads; both list the two plugins by path.
- `plugins/video-assistant/` holds the video plugin: `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.antigravity-plugin/plugin.json`, `skills/`, `CONVENTIONS.md`, `examples/crumb-theory/`, `README.md`, `CHANGELOG.md` and `LICENSE`. Its skills that call each other's scripts live in it, so an install always brings them together.
- `plugins/design-assistant/` holds the design plugin, with the same manifests. Each of its skills also works alone.
- Each plugin has its own version, in its `plugin.json` files only, following [Semantic Versioning](https://semver.org). Every change to it raises the version and adds an entry to its `CHANGELOG.md`: installed copies update only when the version changes.
- `skills/` holds the orchestrator pattern's skills, and `docs/` the pattern's guide, both outside any plugin.

[`CONTRIBUTING.md`](CONTRIBUTING.md) explains how to change a skill, test it and release it.

## License

[Apache License 2.0](LICENSE).
