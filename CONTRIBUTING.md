# Contributing

Thanks for helping. Issues and pull requests are welcome: a bug in a skill, a tool that changed, a better rule, a new skill. Open an issue first for a new skill or a large change, so we agree on its scope before you write it.

## How the repository is laid out

```
.claude-plugin/marketplace.json     catalog for Claude Code (marketplace "euryperez-io")
.agents/plugins/marketplace.json    catalog for Codex, same plugins
plugins/video-assistant/
  .claude-plugin/plugin.json        name, version and metadata for Claude Code
  .codex-plugin/plugin.json         the same for Codex, plus its interface fields
  .antigravity-plugin/plugin.json   the same for Antigravity, only with the fields of its schema
  skills/<skill>/SKILL.md           one folder per skill, with its scripts/, references/, assets/ and agents/openai.yaml
  CONVENTIONS.md, examples/         the workspace layout and the Crumb Theory example brand
  README.md, CHANGELOG.md, LICENSE
plugins/design-assistant/           the design skills, with the same manifests and files
skills/<skill>/                     the orchestrator pattern's skills, outside any plugin
docs/                               the orchestrator pattern's guide, in English and Spanish
```

The marketplace is named `euryperez-io` and its plugins `video-assistant` and `design-assistant`. Users install them as `<plugin>@euryperez-io`, and Claude Code shows their skills as `/<plugin>:<skill>`, so these names do not change; a rename needs a `renames` entry in `.claude-plugin/marketplace.json`.

Antigravity reads `.antigravity-plugin/plugin.json` before any other manifest. Its fields are only those of [its schema](https://antigravity.google/docs/build-plugins#manifest-file-pluginjson), and the CI checks them. Gemini CLI needs no file: it installs the skills from their folder.

The skills in `skills/` are not in the marketplace: users copy them or install them with `npx skills`, so they have no version or changelog. Keep each one a self-contained folder.

## Writing a skill

- **Generic, not local.** A plugin serves any user, brand and workspace. It never names a user's workspaces, brands, people, accounts or own services, and never assumes which subscriptions or model providers they have. What varies by user (model providers, a script critic, scheduling, brand colors, extra approvals) is local configuration: the plugin defines an optional step or key and the workspace sets its value, in `video-assistant.json` or its own documents. Before adding a rule, decide whether it is generic or local; for a local one, only the hook goes into the plugin. What only maintainers need, like this criterion, stays in this file, never in a plugin's folder or its README, which users install.
- **Where it goes.** A video skill goes in `plugins/video-assistant/skills/`, a design skill in `plugins/design-assistant/skills/` and an orchestrator skill in `skills/`. A design skill is a self-contained folder that works in any project, also copied or installed with `npx skills` without its plugin. Skills that call each other's scripts by sibling path (`../buffer-api/scripts/...`) stay in the same set, so an install always brings them together.
- **Paths.** Write paths relative to the skill's own folder (`scripts/`, `references/`, `assets/`). A skill reaches a file at the root of its plugin as two folders above its own, and names the GitHub copy for the case where it was installed alone, as the video skills do with `CONVENTIONS.md`.
- **Keep the user's data out of the skill's folder.** An installed plugin lives in the agent's cache and is replaced on every update. State, downloads and the user's references go in the user's workspace, a cache folder of the user's or a folder an environment variable names. The one file a skill rewrites in place, `edit-short-video/assets/hyperframes-verified.txt`, goes back on update to the HyperFrames version that release was tested with.
- **Prerequisites first.** A skill that needs files, tools or keys starts its `SKILL.md` with a "Prerequisites" table of them and how to set each one up; it checks them before doing anything else and reads environment variables without printing them. A tool the video skills need also goes in `check-setup`'s script and in the plugin's README.
- **The plugin's README.** An agent can integrate the plugin from it alone: a prompt to paste into the agent that installs it, how to install it in Claude Code, Codex and Gemini and, when the plugin has a configuration file, every field with its default and an example.
- **Keys and accounts.** Keys come from environment variables, never from files in the workspace or the repository. A skill that needs an outside account says so in its prerequisites and in the plugin's README under "Outside accounts".
- **The human approves.** A skill proposes and waits for approval before it renders, publishes, schedules or writes the user's documents.
- **Language.** Write all plugin content in English, including examples, tests, filenames, keys, comments and messages. Map local names only in the workspace’s `video-assistant.json`. Skills answer users in their language. Docs, commits and pull requests are in English.
- **Codex.** Add `agents/openai.yaml` with the display name, a short description and a default prompt, like the other skills.

## Versions and the changelog

Each plugin has its own [semantic version](https://semver.org), written in all its `plugin.json` files and nowhere else (the marketplace entries carry none). The agents install a new copy only when that version changes, so every pull request that changes a plugin raises its version and adds an entry at the top of its `CHANGELOG.md`, in the [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format:

- **Patch** (1.0.0 → 1.0.1): a fix or a clearer instruction that changes nothing the user has to do.
- **Minor** (1.0.0 → 1.1.0): a new skill, a new option or a new optional tool.
- **Major** (1.0.0 → 2.0.0): something a user's workspace or setup must change for, such as a moved or renamed workspace file, a `piece.md` field, a required tool or variable, or a removed or renamed skill.

The CI checks the version and the changelog entry.

## Checking and trying a change

Run the same checks as the CI from the repository's root:

```
claude plugin validate --strict .
claude plugin validate --strict plugins/video-assistant
claude plugin validate --strict plugins/design-assistant
python3 .github/scripts/check-plugins.py origin/main
```

Then install your copy of the plugin you changed the way users do, here `video-assistant`, and try the skills you changed on a real case:

```
claude plugin marketplace add ./
claude plugin install video-assistant@euryperez-io

codex plugin marketplace add ./
codex plugin add video-assistant@euryperez-io
```

A marketplace added from a local folder loads its files in place, so edits show up after `/reload-plugins` or a new session. Remove it afterwards with `claude plugin marketplace remove euryperez-io` and `codex plugin marketplace remove euryperez-io`.

## Pull requests

Fill in the template: one paragraph on what changes and why, and the checklist. Keep a pull request to one change, write commit messages that say what changed, and add no anecdotes or credits to the instruction files: they hold the rules in force and the reason to apply them.

By contributing you agree that your contribution is licensed under the [Apache License 2.0](LICENSE).
