#!/usr/bin/env python3
"""Checks the files of an effect before anyone sees it: its record is complete and its code can give the same frame twice
with any brand.

Usage: python3 check-effect-files.py <folder of the effect>...

The folder holds effect.json, component.js and component.css and, for an effect of the workspace, place.py. The rules and
their reasons are in "How an effect is made" of edit-short-video/assets/effects/README.md; how it looks is for
try-effect.py and for the person. Exit code 0 when nothing is wrong, 1 when something is.
"""
import json
import re
import sys
from pathlib import Path

EDIT = Path(__file__).resolve().parents[2] / "edit-short-video"
LIBRARY = EDIT / "assets/effects"
BANNED = re.compile(r"Math\.random|\bDate\b|performance\.now|requestAnimationFrame|setTimeout|setInterval|\bfetch\(|getBoundingClientRect")
LICENSES = ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0")
MODULES = {"effects", "effect_scene", "effect_frames", "text_sizes", "numpy", "PIL", "scipy", "math", "json", "re", "pathlib", "hashlib", "itertools", "collections", "functools"}
SPEAKER = {"split", "full-camera", "around", "cutout"}


def of_record(record, name):
    if record.get("id") != name or not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)*", name):
        yield f'"id" is {record.get("id")!r}: it has to be the name of the folder, in lowercase with hyphens'
    for key in ("name", "what", "moments", "use", "avoid", "layouts", "values", "limits", "sound", "alternatives"):
        if not record.get(key):
            yield f'"{key}" is missing or empty'
    if record.get("layer") not in ("behind", "front", "around"):
        yield '"layer" is behind, front or around'
    if not isinstance(record.get("needs"), list):
        yield '"needs" is a list, empty when it needs nothing'
    limits = record.get("limits") or {}
    seconds = limits.get("seconds")
    if not (isinstance(seconds, list) and len(seconds) == 2 and 0 < seconds[0] <= seconds[1]):
        yield '"limits" has no "seconds": [shortest, longest]'
    if not isinstance(limits.get("perVideo"), int) or limits["perVideo"] < 1:
        yield '"limits" has no "perVideo", how many times it can go in a video'
    if "covers" in record:                          # it takes the whole frame: it needs no speaker, and one is enough in a video
        if (record["covers"], record.get("layer"), limits.get("perVideo")) != ("frame", "front", 1):
            yield 'one that "covers" the frame goes in front and once per video'
        if {"camera", "cutout"} & set(record.get("needs") or []) or SPEAKER & set(record.get("layouts") or []):
            yield 'one that "covers" the frame neither needs the speaker nor suits a layout with one'


def of_origin(record, texts, own):
    origin = record.get("origin")
    if origin is None:
        if own:
            yield '"origin" is missing: {"seen": where it was seen, "author": whose it is, "code": "own" or the license of the code it takes}'
        return
    if not origin.get("seen") or not origin.get("code"):
        yield '"origin" says where it was "seen" and whose "code" it is'
    elif origin["code"] != "own":
        if origin["code"] not in LICENSES:
            yield f'code under {origin["code"]} is not taken: only {", ".join(LICENSES)}. Make it again from the idea'
        elif not re.search(r"copyright|public domain|CC0", texts, re.I):
            yield f'it takes code under {origin["code"]} and no file carries its notice'


def flaws(folder):
    """What is wrong in the files of an effect, or an empty list."""
    folder = Path(folder).resolve()
    name, own, found = folder.name, folder.parent != LIBRARY.resolve(), []
    try:
        record = json.loads((folder / "effect.json").read_text())
        code, style = (folder / "component.js").read_text(), (folder / "component.css").read_text()
    except (OSError, ValueError) as e:
        return [f"it needs effect.json, component.js and component.css, and one cannot be read: {e}"]
    found += of_record(record, name)
    placer = (folder / "place.py").read_text() if (folder / "place.py").is_file() else ""
    checks = "\ndef check(" in placer or f'effect == "{name}"' in (EDIT / "scripts/check-effect.py").read_text()
    found += of_origin(record, code + style + placer, own)

    if f'["{name}"] = function' not in code:
        found.append(f'component.js does not define effects["{name}"] = function')
    if not re.search(r"dataset\.(read|drawn)\b", code) and not checks:
        found.append("nothing it draws is marked with dataset.read or dataset.drawn and it brings no check of its own: nobody would know if it is not seen")
    if ("webgl" in (record.get("needs") or [])) != ("effectsGL(" in code):
        found.append('"needs" says webgl when, and only when, the component starts from effectsGL')
    if BANNED.search(code):
        found.append(f"component.js uses {BANNED.search(code)[0]}: the same second would not give the same frame")
    moves = lambda first, last: set(re.findall(rf"fromTo\(([\w.]+), \{{[^{{}}]*autoAlpha: {first}[^{{}}]*\}}, \{{[^{{}}]*autoAlpha: {last}\b", code))
    if moves(1, 0) - moves(0, 1):
        found.append(f"{', '.join(sorted(moves(1, 0) - moves(0, 1)))} only leaves, with autoAlpha: it is lost when the render rehearses the timeline. Use opacity")
    if re.search(r"animation|transition|@import", style):
        found.append("component.css has an animation, a transition or an @import: everything moves in the timeline")
    if f".fx-{name}{{font-variant-ligatures:none;" not in style or 'font-variation-settings:"opsz" 72;' not in style:
        found.append(f'component.css does not start its root with .fx-{name}{{font-variant-ligatures:none;font-variation-settings:"opsz" 72;: the letters are measured that way')
    colors = {c for c in re.findall(r"#[0-9a-fA-F]{3,8}\b", code + style)} - {"#fff", "#000"}
    if colors or re.search(r"font-family\s*:\s*[^v;]|fontFamily", code + style):
        found.append(f"it writes a color or a font of its own ({', '.join(sorted(colors)) or 'font-family'}): they come from the brand tokens")
    loose = [r for r in re.findall(r"(?m)^([^{}/]+)\{", style) if not r.startswith(f".fx-{name}")]
    if loose:
        found.append(f"{loose[0].strip()} is not under .fx-{name}: it would change the rest of the page")

    if own and not placer and f'"{name}"' not in (EDIT / "scripts/effects.py").read_text().split("\nPLAN = ")[-1].split("}")[0]:
        found.append("place.py is missing: the function place(project, entry, record, v, shot) that measures and decides")
    if placer:
        if "\ndef place(" not in "\n" + placer:
            found.append("place.py does not define place(project, entry, record, v, shot)")
        other = set(re.findall(r"(?m)^\s*(?:from|import)\s+(\w+)", placer)) - MODULES
        if other or re.search(r"\b(eval|exec|__import__|open)\(", placer):
            found.append(f"place.py only measures: it takes nothing from {', '.join(sorted(other)) or 'eval, exec or open'}")
    return found


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(sys.argv) > 1 else 2
    bad = 0
    for folder in sys.argv[1:]:
        found = flaws(folder)
        bad += bool(found)
        print(f"{'FAIL' if found else 'ok  '} {Path(folder).resolve().name}")
        for text in found:
            print(f"     {text}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
