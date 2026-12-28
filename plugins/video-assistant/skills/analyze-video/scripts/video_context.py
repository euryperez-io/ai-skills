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
import subprocess
import sys
import tempfile
from pathlib import Path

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


COLORS = {"background": ("--ds-bg", "#15171C"), "surface": ("--ds-surface", "#232730"), "text": ("--ds-text", "#F3F1EC"),
          "accent": ("--ds-accent", "#4F8CFF"), "onAccent": ("--ds-on-accent", "#0E1116"),
          "success": ("--ds-success", "#4CC38A"), "danger": ("--ds-danger", "#FF6B6B"), "warning": ("--ds-warning", "#F5B83D")}


# The neutral status colors are light, for the dark palette: over a light background these take their place
LIGHT_STATUS = {"success": "#1E7B4F", "danger": "#C0362C", "warning": "#8A5A00"}


def _colors():
    colors = CONFIG.get("colors", {})
    bad = [k for k, v in colors.items() if k not in COLORS or not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(v))]
    if bad:
        raise ValueError(f"{FILE}: colors takes {', '.join(COLORS)} as #RRGGBB; check {', '.join(bad)}")
    return colors


def color(role):
    """The workspace's color for the pages and contact sheets, or the neutral default."""
    return _colors().get(role, COLORS[role][1])


def page_values():
    """What every page template takes: the shared styles with the workspace's colors, and the colors of its icon."""
    css = (Path(__file__).resolve().parent.parent / "assets/preview-base.css").read_text(encoding="utf-8")
    own = _colors()
    rules = [f"{COLORS[k][0]}: {v};" for k, v in own.items()]
    if "text" in own:
        rules.append(f"--ds-text-strong: {own['text']};")
    bg = color("background")
    if sum(w * int(bg[i:i + 2], 16) for w, i in ((0.299, 1), (0.587, 3), (0.114, 5))) > 150:
        rules.append("color-scheme: light; --ds-sunken: color-mix(in srgb, var(--ds-bg) 94%, #000);")
        rules += [f"{COLORS[k][0]}: {v};" for k, v in LIGHT_STATUS.items() if k not in own]
    if rules:
        css += "\n:root { " + " ".join(rules) + " }\n"
    return {"BASE_STYLES": css, "ICON_BG": "%23" + bg[1:], "ICON_ACCENT": "%23" + color("accent")[1:]}


def setting(path):
    """Value of a dotted key such as schedule.timeZone, or "" when it is not set."""
    value = CONFIG
    for key in path.split("."):
        value = value.get(key, "") if isinstance(value, dict) else ""
    return value


def _transcription(key, kind, default):
    value = CONFIG.get("transcription", {}).get(key, default)
    if not isinstance(value, kind):
        raise ValueError(f"{FILE}: transcription.{key} is not valid")
    return value


def language():
    """Default transcription language: a Whisper code, or "auto" to detect it."""
    return os.getenv("WHISPER_LANGUAGE") or _transcription("language", str, "auto") or "auto"


def vocabulary(extra=""):
    """The standing names and terms, plus the ones given for this file, separated by commas."""
    terms = os.getenv("WHISPER_VOCABULARY") or ", ".join(map(str, _transcription("vocabulary", list, [])))
    return ", ".join(t for t in (terms, extra) if t)


def pitch_range():
    """(min, max) in Hz of the pitch search."""
    text = os.getenv("VOICE_PITCH_RANGE")
    pair = text.split("-") if text else _transcription("pitchRange", list, [60, 500])
    try:
        low, high = (float(x) for x in pair)
    except (TypeError, ValueError):
        low = high = 0
    if not 40 <= low < high <= 2000:
        raise ValueError("The pitch range is two numbers in Hz between 40 and 2000: VOICE_PITCH_RANGE=60-500, or "
                         "transcription.pitchRange [60, 500] in video-assistant.json")
    return low, high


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


def ask_reader(prompt):
    """The answer of commands.localReader, a small model that reads the prompt on stdin and prints its answer, run in an
    empty folder so it sees nothing of the piece. None when no command is set."""
    cmd = os.getenv("LOCAL_READER") or command("localReader")
    if not cmd:
        return None
    with tempfile.TemporaryDirectory() as folder:
        try:
            run = subprocess.run(shlex.split(cmd), input=prompt, text=True, capture_output=True, cwd=folder, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise RuntimeError(f"commands.localReader did not answer: {e}")
    if run.returncode or not run.stdout.strip():
        raise RuntimeError(f"commands.localReader failed ({run.returncode}): {run.stderr.strip()[-400:] or 'no answer'}")
    return run.stdout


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
        print(name(sys.argv[2]) if key == "name" else color(sys.argv[2]) if key == "color"
              else setting(sys.argv[2]) if key == "get"
              else fonts() if key == "fonts" else command(key))
