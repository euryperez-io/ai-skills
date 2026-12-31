#!/usr/bin/env python3
"""Checks a table of hooks before the user sees it: that the lines they wrote were read, and that every type is different.

Usage, from the workspace:
  python3 check-hooks.py <hooks.md> [--one-type]

hooks.md is the file "Deliver" in SKILL.md describes, in the piece or anywhere else; only its first table, the current
round, is checked. It fails when:
  - "Hook references read: <path> at <version>" is missing, names another file than `paths.hooks`, or that file has changed
    on the remote since that version (the hash of the file or of a commit; "uncommitted" while it is not committed);
  - "Closest line of theirs" is not, word for word, one of the lines the user wrote or chose in that file;
  - an option repeats a line they turned down;
  - an option has no type of references/hook-types.md, two share one (unless --one-type) or they come from too few groups;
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
SUPPORT = r"\s+/\s+|<br\s*/?>"          # what separates the first line of a hook from its second one


def label(name):
    """The label in English or as `fields` translates it, for a regular expression."""
    return "(?:" + "|".join(re.escape(x) for x in {name, workspace.field(name) if workspace else name}) + ")"


def value(text, name):
    """What follows a label at the start of a line, or None."""
    found = re.search(rf"^[-*\s]*{label(name)}:\**[ \t]*(.+?)[ \t]*$", text, re.M | re.I)
    return found.group(1) if found else None


def same(text):
    """Only the words of a line: marks, quotes, punctuation and capitals do not make it another one."""
    return " ".join(re.findall(r"\w+", re.sub(r"['’‘]", "", text.lower())))


def first(line):
    return same(re.split(SUPPORT, line)[0])


def tables(text):
    """Every table as (headers, rows). Rows after a blank line are still of the table above."""
    found = []
    for block in re.findall(r"(?:^[ \t]*\|.*(?:\n|\Z))+", text, re.M):
        rows = [[cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))] for line in block.strip().splitlines()]
        if len(rows) > 1 and all(re.fullmatch(r":?-+:?", cell) for cell in rows[1]):
            found.append((rows[0], rows[2:]))
        elif found:
            found[-1][1].extend(rows)
    return found


def column(headers, name):
    return next((i for i, header in enumerate(headers) if re.fullmatch(label(name), header, re.I)), None)


def lines_of(text, name=None):
    """The lines in one column of the references, or in every cell: a cell separates them with a middle dot."""
    return [line for headers, rows in tables(text) for row in rows for i, cell in enumerate(row)
            if name is None or i == column(headers, name) for line in cell.split(" · ") if same(line)]


def git(*args):
    root = workspace.ROOT if workspace else Path.cwd()
    try:
        run = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return run.stdout if run.returncode == 0 else None


def hash_at(ref, path):
    return (git("rev-parse", "--verify", "-q", f"{ref}:./{path}") or "").strip()


def references():
    """The path of the references and, as they are now, their text and the hash of the file: (path, text, hash, problem).
    The hash is None while they are not committed as they are, and the text while there are no references."""
    root = workspace.ROOT if workspace else Path.cwd()
    path = workspace.CONFIG.get("paths", {}).get("hooks", "editorial/hook-references.md") if workspace else "editorial/hook-references.md"
    remote, problem = "origin" in (git("remote") or "").split(), None
    if remote and git("fetch", "-q", "--no-write-fetch-head", "origin") is None:
        problem = f"{path} could not be brought from the remote, and the copy here can be old: check the connection"
    head = (git("symbolic-ref", "--short", "refs/remotes/origin/HEAD") or "").strip()
    for ref in filter(None, (head, "origin/main", "origin/master")) if remote else ():
        blob = hash_at(ref, path)
        if blob:
            return path, git("show", blob), blob, problem
    file = root / path             # with no remote, or not there yet, the copy here is the only one
    if not file.is_file():
        return path, None, None, problem
    blob = (git("hash-object", "--", path) or "").strip()
    return path, file.read_text(encoding="utf-8"), blob if blob == hash_at("HEAD", path) else None, problem


def check_read(text):
    """What is wrong with the two lines that prove the references were read, and the text of these."""
    path, known, blob, problem = references()
    read = value(text, "Hook references read")
    if not read:
        return ['the line "Hook references read: <path> at <version>" is missing: read the user\'s own lines first'], known or ""
    if re.fullmatch(label("none") + r"\.?", read, re.I):
        return ([] if known is None else [f"{path} exists: read it"]), known or ""
    if known is None:
        return [f'{path} does not exist: the line says "none"'], ""
    problems = [problem] if problem else []
    named = re.match(r"[`*]*(.+?\.md)[`*]*(.*)", read)
    version = named and re.search(rf"\b[0-9a-f]{{7,40}}\b|{label('uncommitted')}", named.group(2), re.I)
    if not version:
        problems.append(f'"{read}" does not say the path and the version of the references')
    elif Path(named.group(1)) != Path(path):
        problems.append(f"the references are {path}, not {named.group(1)}")
    elif blob and not blob.startswith(version.group()) and hash_at(version.group(), path) != blob:
        problems.append(f"{path} has changed since {version.group()}, or that version does not exist: read it again")
    # A list with other columns only has to hold the line in one of its cells.
    ordered = any(column(headers, "What they wrote or chose") is not None for headers, _ in tables(known))
    theirs = lines_of(known, "What they wrote or chose" if ordered else None)
    if theirs and same(value(text, "Closest line of theirs") or "") not in {form(line) for line in theirs for form in (first, same)}:
        problems.append('"Closest line of theirs" is not a line of "What they wrote or chose", word for word')
    return problems, known


def check(file, one_type=False):
    text = file.read_text(encoding="utf-8")
    table = next(((h, r) for h, r in tables(text) if column(h, "Hook") is not None and column(h, "Type") is not None), None)
    if table is None:
        return ["there is no table with the columns Hook and Type"]
    problems, known = check_read(text)
    headers, rows = table
    options = [(row[0], row[column(headers, "Hook")], row[column(headers, "Type")]) for row in rows if len(row) == len(headers)]
    if len(options) < len(rows):
        problems.append("a row does not have the columns of its table; a bar inside a cell is written \\|")

    # A first line they kept with another second line is theirs, not one they turned down.
    turned_down, chosen = ({form(line) for line in lines_of(known, name) for form in (first, same)}
                           for name in ("What they turned down", "What they wrote or chose"))
    codes = set(re.findall(rf"^\| {CODE} \|", TYPES.read_text(encoding="utf-8"), re.M))
    used = []
    for number, hook, kind in options:
        number = number.replace("★", "").strip()
        code = re.search(CODE, kind)
        if code and code.group(1) in codes:
            used.append(code.group(1))
        else:
            problems.append(f'{number}: "{kind}" is not a type of hook-types.md')
        if {first(hook), same(hook)} & (turned_down - chosen):
            problems.append(f"{number}: they already turned that line down")
    if not one_type:
        problems += [f"{code} is the type of {used.count(code)} options: change all but one"
                     for code in sorted(set(used)) if used.count(code) > 1]
        groups = min(3, len(options) - 1)
        if len({code[0] for code in used}) < groups:
            problems.append(f"the types come from fewer than {groups} groups")
    stars = sum("★" in number for number, _, _ in options)
    if stars != 1:
        problems.append(f"{stars} options are recommended: it has to be one")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("hooks", type=Path, help="hooks.md of the piece, or a file with the same content")
    parser.add_argument("--one-type", action="store_true", help="The user asked for a single type")
    args = parser.parse_args()
    problems = check(args.hooks, args.one_type)
    if problems:
        sys.exit("Do not show this table yet:\n" + "\n".join(f"- {problem}" for problem in problems))
    print('The user\'s lines were read and every option has its own type. Now read each line alone against "The direct hook".')


if __name__ == "__main__":
    main()
