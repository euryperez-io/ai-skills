"""Workspace overrides from video-assistant.json.

The workspace is WORKSPACE_ROOT when it is set; otherwise the nearest folder with video-assistant.json from the current
one up to the root of its repository (the first folder with .git), so a script run inside a piece's folder reads the
same names as one run at the root. A script run from outside the workspace looks the same way up from its first
argument, the file or folder it works on (a project, a candidates folder), and from no other. Without the file, the
current folder.
"""
import json
import os
import re
import shlex
from pathlib import Path
import sys

def _find(start):
    for folder in (start, *start.parents):
        if (folder / "video-assistant.json").is_file():
            return folder
        if (folder / ".git").exists():
            return None
    return None


def _root():
    if os.environ.get("WORKSPACE_ROOT"):
        return Path(os.environ["WORKSPACE_ROOT"]).resolve()
    here = Path.cwd().resolve()
    found = _find(here)
    if not found and len(sys.argv) > 1 and not sys.argv[1].startswith("-") and Path(sys.argv[1]).exists():
        # only the first argument: an option's value (a voice take, a reference) can live in another workspace
        path = Path(sys.argv[1])
        found = _find((path if path.is_dir() else path.parent).resolve())
    return found or here


ROOT = _root()
FILE = ROOT / "video-assistant.json"
CONFIG = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


def field(default):
    return CONFIG.get("fields", {}).get(default, default)


def name(default):
    value = CONFIG.get("names", {}).get(default, default)
    if not isinstance(value, str) or value in ("", ".", "..") or Path(value).name != value or any(ord(c) < 32 for c in value):
        raise ValueError(f"{FILE}: invalid name for {default}")
    return value


def check_choices(rows, kind=None):
    """Check the format before reading or updating saved selections."""
    required = {"takes": {"clip", "takes", "sentence"}, "sounds": {"clip", "options"},
                "recording": {"sentence"}, "hooks": {"clip", "hooks"}}
    if not isinstance(rows, list):
        raise ValueError("Expected a list of choices")
    schemas = [required[kind]] if kind else [{"clip", key} for key in ("takes", "options", "hooks")]
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict) or not any(keys <= row.keys() for keys in schemas):
            raise ValueError(f"Unrecognized {kind or 'choice'} row {i}. Convert a copy to the plugin schema first.")


def resource(key, default):
    return ROOT / CONFIG.get("paths", {}).get(key, default)


def fonts():
    if os.getenv("BRAND_DIR"):
        return Path(os.environ["BRAND_DIR"]).resolve() / "assets/fonts/fonts.css"
    return resource("fonts", resource("brand", "brand-guide") / "assets/fonts/fonts.css")


def command(key):
    value = CONFIG.get("commands", {}).get(key, "")
    if not value:
        return ""
    # Chrome is one executable. Other launchers may include arguments.
    args = [value] if key == "chrome" else shlex.split(value)
    if not args or any("\n" in arg for arg in args):
        raise ValueError(f"Invalid command: {key}")
    if "/" not in args[0]:
        return value
    args[0] = str(ROOT / args[0])
    return args[0] if key == "chrome" else shlex.join(args)


def matte_args(video, masks):
    cmd = os.getenv("PORTRAIT_MATTE_CMD") or command("matte")
    if not cmd:
        return []
    args = shlex.split(cmd)
    if "{video}" not in args and "{masks}" not in args:
        return args + [video, masks]
    if "{video}" not in args or "{masks}" not in args:
        raise ValueError("matte needs both {video} and {masks}")
    return [{"{video}": video, "{masks}": masks}.get(arg, arg) for arg in args]


def aliases():
    rules = []
    for role, token in CONFIG.get("tokens", {}).items():
        if role in ("--bg-rgb", "--accent-rgb") and isinstance(token, list):
            if len(token) != 3 or any(type(n) is not int or not 0 <= n <= 255 for n in token):
                raise ValueError(f"{role} needs three integers between 0 and 255")
            rules.append(f"{role}:" + ",".join(map(str, token)) + ";")
            continue
        if not all(isinstance(t, str) and re.fullmatch(r"--[a-zA-Z0-9_-]+", t) for t in (role, token)):
            raise ValueError("Expected CSS custom property names")
        if role != token:
            rules.append(f"{role}:var({token});")
    return "\n:root{" + "".join(rules) + "}" if rules else ""


if __name__ == "__main__":
    key = sys.argv[1]
    if key == "hyperframes":
        cli = os.getenv("HYPERFRAMES_CLI") or command(key)
        for arg in shlex.split(cli):
            print(arg)
    else:
        print(name(sys.argv[2]) if key == "name" else fonts() if key == "fonts" else command(key))
