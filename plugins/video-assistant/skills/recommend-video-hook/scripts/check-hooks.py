#!/usr/bin/env python3
"""Checks a table of hooks before the user sees it: that the lines they wrote were read, and that every type is different.

Usage:
  python3 check-hooks.py <hooks.md> [--one-type]

hooks.md is the file "Deliver" in SKILL.md describes; only its first table, the current round, is checked. It fails when:
  - "Hook references read: <path> at <version>" is missing, or the file has changed on the remote since that version;
  - "Closest line of theirs" is not, word for word, one of the lines the user wrote or chose in that file;
  - an option repeats the first line of one they turned down;
  - an option has no type of references/hook-types.md, two share one (unless --one-type) or five come from fewer than
    three groups;
  - none, or more than one, is recommended with a star.
It does not judge the lines: "The direct hook" of PROCESS.md does, one by one.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

if "-h" not in sys.argv and "--help" not in sys.argv:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "../../analyze-video/scripts"))
    try:
        import video_context as workspace
    except ImportError:
        workspace = None       # without the analyze-video skill the labels are the English ones

TYPES = Path(__file__).resolve().parent / "../references/hook-types.md"
CODE = r"\b([A-F][1-6])\b"


def label(name):
    """The label in English or as `fields` translates it, for a regular expression."""
    return "(?:" + "|".join(re.escape(x) for x in {name, workspace.field(name) if workspace else name}) + ")"


def value(text, name):
    """What follows a label at the start of a line, or None."""
    found = re.search(rf"^[-*\s]*{label(name)}:\**\s*(.+?)\s*$", text, re.M | re.I)
    return found.group(1) if found else None


def same(text):
    """The words of a line, without marks, quotes or capitals."""
    return " ".join(re.sub(r"[*\"“”«»★]", " ", text).lower().split()).strip(" .")


def said(cell):
    """The lines of a cell of the references: [(first line, whole line), ...]."""
    lines = [same(line) for line in cell.split(" · ")]
    return [(line.split(" / ")[0].strip(" ."), line) for line in lines if line]


def tables(text):
    """Every table as (headers, rows)."""
    for block in re.findall(r"(?:^[ \t]*\|.*(?:\n|\Z)){3,}", text, re.M):
        rows = [[cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))] for line in block.strip().splitlines()]
        yield rows[0], rows[2:]


def column(headers, name):
    return next((i for i, header in enumerate(headers) if re.fullmatch(label(name), header, re.I)), None)


def git(folder, *args):
    try:
        run = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return run.stdout if run.returncode == 0 else None


def references(folder, path, version, problems):
    """The current text of the references, after checking that the version read says the same."""
    root = git(folder, "rev-parse", "--show-toplevel")
    if root is None:
        file = next((base / path for base in [folder, *folder.parents] if (base / path).is_file()), None)
        if file is None:
            problems.append(f"{path} does not exist")
        return file.read_text(encoding="utf-8") if file else ""
    root = Path(root.strip())
    git(root, "fetch", "-q", "origin")
    head = (git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD") or "").strip()
    for ref in filter(None, (head, "origin/main", "origin/master", "HEAD")):
        current = git(root, "show", f"{ref}:{path}")
        if current is not None:
            if git(root, "show", f"{version}:{path}") != current:
                problems.append(f"{path} has changed since {version}, or that version does not exist: read it again")
            return current
    if (root / path).is_file():
        return (root / path).read_text(encoding="utf-8")         # a list that is not committed yet
    problems.append(f"{path} does not exist")
    return ""


def lines_of(text, name):
    """The lines of one column of "What the user writes": [(first line, whole line), ...]."""
    return [line for headers, rows in tables(text) for at in [column(headers, name)] if at is not None
            for row in rows if at < len(row) for line in said(row[at])]


def check(file, one_type=False):
    text = file.read_text(encoding="utf-8")
    problems = []
    table = next(((h, r) for h, r in tables(text) if column(h, "Hook") is not None and column(h, "Type") is not None), None)
    if table is None:
        return ["there is no table with the columns Hook and Type"]
    headers, rows = table
    options = [(row[0], row[column(headers, "Hook")], row[column(headers, "Type")]) for row in rows if len(row) == len(headers)]
    if len(options) < len(rows):
        problems.append("a row does not have the columns of its table; a bar inside a cell is written \\|")

    turned_down = set()
    read = value(text, "Hook references read")
    if not read:
        problems.append('the line "Hook references read: <path> at <version>" is missing: read the user\'s own lines first')
    elif not re.fullmatch(label("none") + r"\.?", read, re.I):
        source = re.match(r"`?([^`\s]+\.md)`?\D*?\s`?([0-9a-f]{7,40})\b", read)
        if not source:
            problems.append(f'"{read}" does not say the path and the version of the references')
        else:
            known = references(file.resolve().parent, *source.groups(), problems)
            turned_down = {first for first, _ in lines_of(known, "What they turned down")}
            closest = same(value(text, "Closest line of theirs") or "")
            theirs = lines_of(known, "What they wrote or chose")
            # A list with other columns only has to hold the line somewhere.
            if not closest or (closest not in {line for pair in theirs for line in pair} if theirs else closest not in same(known)):
                problems.append('"Closest line of theirs" is not a line of "What they wrote or chose", word for word')

    codes = set(re.findall(rf"^\| {CODE} \|", TYPES.read_text(encoding="utf-8"), re.M))
    used = []
    for number, hook, kind in options:
        number = number.replace("★", "").strip()
        code = re.search(CODE, kind)
        if code and code.group(1) in codes:
            used.append(code.group(1))
        else:
            problems.append(f'{number}: "{kind}" is not a type of hook-types.md')
        bold = re.match(r"\*\*(.+?)\*\*", hook)
        if same(bold.group(1) if bold else hook.split(" / ")[0]) in turned_down:
            problems.append(f"{number}: they already turned that line down")
    if not one_type:
        problems += [f"{code} is the type of {used.count(code)} options: change all but one"
                     for code in sorted(set(used)) if used.count(code) > 1]
        if len(options) >= 5 and len({code[0] for code in used}) < 3:
            problems.append("the types come from fewer than three groups")
    stars = sum("★" in number for number, _, _ in options)
    if stars != 1:
        problems.append(f"{stars} options are recommended: it has to be one")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hooks", type=Path, help="hooks.md of the piece, or a file with the same content")
    parser.add_argument("--one-type", action="store_true", help="The user or the workspace asked for a single type")
    args = parser.parse_args()
    problems = check(args.hooks, args.one_type)
    if problems:
        sys.exit("Do not show this table yet:\n" + "\n".join(f"- {problem}" for problem in problems))
    print('The user\'s lines were read and every option has its own type. Now read each line alone against "The direct hook".')


if __name__ == "__main__":
    main()
