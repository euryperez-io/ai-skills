# Maintaining this repository

- Pull requests use the repository's template when there is one, and the description is one paragraph at most.
- Commit messages, pull requests and issue comments read as a person wrote them: natural, plain and about the change.

## Instruction files hold current rules only

`CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md`, skills, agents and the docs they point to contain only the rules in force and the reason that helps apply them. No anecdotes, quotes, ticket or PR numbers, incident stories, or when and by whom a rule was set. When something is learned, rewrite the rule in its own section and replace what it makes obsolete; never append the story. Dates that are data, such as when an external fact was last checked, stay.

## Plugins and releases

- The repository is the `euryperez-io` marketplace for Claude Code (`.claude-plugin/marketplace.json`) and Codex (`.agents/plugins/marketplace.json`), with two plugins: `plugins/video-assistant/`, for short videos, and `plugins/design-assistant/`, for design. The orchestrator pattern's skills in `skills/` and its guide in `docs/` stay outside any plugin. `CONTRIBUTING.md` holds the layout and the rules for writing a skill.
- Every change to a plugin raises its version in all of its `plugin.json` files and adds the entry to its `CHANGELOG.md`: installed copies update only when the version changes. Never put a version in the marketplace entries.
- Skills that call each other's scripts stay in the same set.
- Before a commit, run `claude plugin validate --strict` on the root and on each plugin, and `python3 .github/scripts/check-plugins.py origin/main`.
