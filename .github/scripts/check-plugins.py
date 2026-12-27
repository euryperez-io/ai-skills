#!/usr/bin/env python3
"""Checks what `claude plugin validate` does not: that both marketplaces list the same plugins, that each plugin has its
files, that its Claude Code, Codex and Antigravity manifests agree and the last one follows Antigravity's schema, that every
skill's name matches its folder (in the plugins and in `skills/`), and that a plugin changed since BASE raised its version
and has a CHANGELOG entry for it.

Usage: check-plugins.py [BASE]   BASE is a commit to compare with (in CI, the pull request's base).
Exit codes: 0 everything passes; 1 a check fails; 2 wrong arguments.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
REQUIRED_FILES = [".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "README.md", "CHANGELOG.md", "LICENSE"]
SHARED_FIELDS = ["name", "version", "description", "license", "repository"]
# https://antigravity.google/schemas/v1/plugin.json accepts no other field, and three prompts at most
ANTIGRAVITY = ".antigravity-plugin/plugin.json"
ANTIGRAVITY_FIELDS = {"$schema", "name", "displayName", "description", "version", "disabled", "logo", "suggestedPrompts",
                      "skills", "author", "homepage", "repository", "license", "keywords", "extensions"}

errors = []


def fail(message):
    errors.append(message)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as e:
        fail(f"{path.relative_to(ROOT)}: {e}")
        return {}


def check_skill_names(folder):
    for skill in sorted(folder.glob("*/SKILL.md")):
        head = skill.read_text().split("---", 2)
        match = re.search(r"^name:\s*['\"]?([^'\"\n]+)", head[1] if len(head) > 2 else "", re.M)
        if not match or match.group(1).strip() != skill.parent.name:
            fail(f"{skill.relative_to(ROOT)}: its name does not match its folder")


def main():
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help")):
        print(__doc__)
        return 2 if len(sys.argv) > 2 else 0
    base = sys.argv[1] if len(sys.argv) == 2 and set(sys.argv[1]) != {"0"} else None

    plugin_dirs = sorted(p.name for p in (ROOT / "plugins").iterdir() if p.is_dir() and not p.name.startswith("."))
    claude_market = load(ROOT / ".claude-plugin/marketplace.json")
    codex_market = load(ROOT / ".agents/plugins/marketplace.json")
    for label, market, source in (
        ("Claude Code", claude_market, lambda e: e.get("source")),
        ("Codex", codex_market, lambda e: (e.get("source") or {}).get("path")),
    ):
        names = sorted(e.get("name") for e in market.get("plugins", []))
        if names != plugin_dirs:
            fail(f"the {label} marketplace lists {names}, the plugins folder has {plugin_dirs}")
        for entry in market.get("plugins", []):
            if source(entry) != f"./plugins/{entry.get('name')}":
                fail(f"the {label} marketplace entry {entry.get('name')} points to {source(entry)}")
            if "version" in entry:
                fail(f"the {label} marketplace entry {entry.get('name')} sets a version: keep it in plugin.json only")

    for name in plugin_dirs:
        plugin = ROOT / "plugins" / name
        for f in REQUIRED_FILES:
            if not (plugin / f).is_file():
                fail(f"plugins/{name}/{f} is missing")
        claude = load(plugin / ".claude-plugin/plugin.json")
        codex = load(plugin / ".codex-plugin/plugin.json")
        manifests = [(".codex-plugin", codex)]
        if (plugin / ANTIGRAVITY).is_file():
            antigravity = load(plugin / ANTIGRAVITY)
            manifests.append((".antigravity-plugin", antigravity))
            unknown = sorted(set(antigravity) - ANTIGRAVITY_FIELDS)
            if unknown:
                fail(f"plugins/{name}/{ANTIGRAVITY}: Antigravity does not accept {unknown}")
            if len(antigravity.get("suggestedPrompts", [])) > 3:
                fail(f"plugins/{name}/{ANTIGRAVITY}: suggestedPrompts has more than 3")
        if claude.get("name") != name:
            fail(f"plugins/{name}: plugin.json names it {claude.get('name')}")
        for field in SHARED_FIELDS:
            for folder, manifest in manifests:
                if claude.get(field) != manifest.get(field):
                    fail(f"plugins/{name}: {field} differs between .claude-plugin and {folder}")
        version = claude.get("version", "")
        if not SEMVER.match(version):
            fail(f"plugins/{name}: version {version!r} is not semver")
        changelog = (plugin / "CHANGELOG.md").read_text() if (plugin / "CHANGELOG.md").is_file() else ""
        if f"## [{version}]" not in changelog:
            fail(f"plugins/{name}: CHANGELOG.md has no '## [{version}]' entry")

        check_skill_names(plugin / "skills")

        if base:
            changed = git("diff", "--name-only", base, "HEAD", "--", f"plugins/{name}").stdout.split()
            if changed:
                old = git("show", f"{base}:plugins/{name}/.claude-plugin/plugin.json")
                old_version = json.loads(old.stdout).get("version") if old.returncode == 0 else None
                if old_version == version:
                    fail(f"plugins/{name} changed ({len(changed)} files) but its version is still {version}")

    check_skill_names(ROOT / "skills")

    for e in errors:
        print(f"FAIL: {e}")
    if not errors:
        print(f"OK: {len(plugin_dirs)} plugins, marketplaces, manifests, skill names and versions")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
