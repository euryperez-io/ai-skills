# Design Assistant

Design skills that work in any project, with or without a brand guide. One advises and reviews, and you decide what changes; the other prepares your images without touching the originals.

| Skill | What it does |
|---|---|
| [prevent-design-slop](skills/prevent-design-slop) | Keeps images, videos and web pages from looking AI-made or templated |
| [optimize-images](skills/optimize-images) | Corrects the light of a photo when it needs it and exports any image light, sharp and without metadata |

It needs no account and no other skill or plugin.

## Install

Each agent installs it for all your projects unless noted. Start a new session afterwards.

### With your agent

Copy this prompt into the agent you use:

```text
Install the design-assistant plugin from euryperez-io/ai-skills for the agents
I use here. If I did not name them, ask me which. Skip what is already
installed and marketplaces already registered, and keep my other settings.

Claude Code:
  claude plugin marketplace add euryperez-io/ai-skills
  claude plugin install design-assistant@euryperez-io

Codex:
  codex plugin marketplace add euryperez-io/ai-skills
  codex plugin add design-assistant@euryperez-io

Antigravity (agy), from a clone kept outside my project:
  git clone --depth 1 https://github.com/euryperez-io/ai-skills
  agy plugin install ./ai-skills/plugins/design-assistant

Gemini CLI, which gets the skills without the plugin:
  gemini skills install https://github.com/euryperez-io/ai-skills.git --path plugins/design-assistant/skills

These commands install it for all my projects. If a copy of prevent-design-slop
or optimize-images is already in a skills folder, tell me and do not delete it.
The plugin has no configuration file and needs no key. Do not write a
design-exemptions.md: it is optional, and I decide what goes in it. Check that
uv is installed, which optimize-images needs; if it is not, tell me how to
install it.

Then confirm that both skills are installed, tell me how to call them in each
agent and that I need a new session to use them, and report anything you could
not install or verify.
```

### Claude Code

```
claude plugin marketplace add euryperez-io/ai-skills
claude plugin install design-assistant@euryperez-io
```

Or, inside a session, `/plugin marketplace add euryperez-io/ai-skills` and `/plugin install design-assistant@euryperez-io`.

To update: `claude plugin marketplace update euryperez-io` and `claude plugin update design-assistant@euryperez-io`.

### Codex

```
codex plugin marketplace add euryperez-io/ai-skills
codex plugin add design-assistant@euryperez-io
```

To update: `codex plugin marketplace upgrade euryperez-io` and the second command again.

### Gemini, with Antigravity

Antigravity installs a plugin from a folder, so clone the repository first:

```
git clone --depth 1 https://github.com/euryperez-io/ai-skills
agy plugin install ./ai-skills/plugins/design-assistant
```

`agy plugin list` shows it. To update, run `git -C ai-skills pull` and the second command again. For a single project, copy `plugins/design-assistant` to `.agents/plugins/design-assistant` in it, which also works without the CLI.

### Gemini CLI

Google keeps Gemini CLI for organizations with Gemini Code Assist Standard or Enterprise and for paid API keys; personal accounts use Antigravity. It installs the skills, not the plugin:

```
gemini skills install https://github.com/euryperez-io/ai-skills.git --path plugins/design-assistant/skills
```

Add `--scope workspace` for a single project, in a folder that Gemini CLI trusts. To update, run it again.

### Only one skill, in any agent

```
npx skills add euryperez-io/ai-skills --skill prevent-design-slop
npx skills add euryperez-io/ai-skills --skill optimize-images
```

It asks for which agents and installs it in the current project; `-g` installs it for all of them. You can also copy its folder from [`skills/`](skills) into your agent's skills folder: `.claude/skills/` in Claude Code, `.agents/skills/` in Codex, Antigravity and Gemini CLI.

## Use it

Ask in your own words.

**Before designing.** It asks at most three questions and returns one page: the direction, what to avoid in this piece and what real content is missing.

> I need a landing page for my bicycle repair shop. Use prevent-design-slop before designing and tell me what direction to take.

**On a finished image, video or page.** It reports what looks generic, with evidence, severity and a fix, apart from what is simply broken.

> Use prevent-design-slop to review index.html. What looks AI-made, and how do I fix it?

**With images to publish.** It says what is wrong with the light of each photo, corrects only that, and exports each image as light as it can be without a visible loss, with a table of weights before and after.

> Use optimize-images on the photos in event/ for my website, cropped to 16:10 with the speaker in the center.

To call it by name:

| Agent | Command |
|---|---|
| Claude Code | `/design-assistant:prevent-design-slop`, `/design-assistant:optimize-images` |
| Codex | `$prevent-design-slop`, `$optimize-images` |
| Antigravity | `/prevent-design-slop`, `/optimize-images` |
| Gemini CLI | Name the skill in the request; it asks before loading it |

Installed without the plugin, Claude Code calls them `/prevent-design-slop` and `/optimize-images`.

## Requirements

`optimize-images` needs [uv](https://docs.astral.sh/uv/), which brings its Python libraries by itself. `prevent-design-slop` needs nothing; these are optional:

- **Python 3.9 or later with Playwright**, to measure a page with [its script](skills/prevent-design-slop/scripts/check_design.py): text size, contrast, fonts that never load, overflow, repeated patterns. `uv run` installs Playwright by itself. Without it, the review relies on what the agent sees.
- **`ffmpeg`**, to take frames from a video.
- **[`design-exemptions.md`](skills/prevent-design-slop/references/exemptions.md)** in your project, with what your brand does on purpose, so the skill does not report it.

## License

[Apache License 2.0](LICENSE).
