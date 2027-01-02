#!/usr/bin/env python3
"""Checks a table of hooks before the user sees it: that the lines they wrote were read, and that every type is different.

Usage, from the workspace:
  python3 check-hooks.py <hooks.md> [--one-type]

hooks.md is the file "Deliver" in SKILL.md describes, in the piece or anywhere else; only its first table, the current
round, is checked. It fails when:
  - "Hook references read: <path> at <version>" is missing, names another file than `paths.hooks`, or that file has changed
    on the remote since that version (the hash of the file or of a commit; "uncommitted" while it is not committed);
  - that file has no table with the columns of the template, so nobody can tell their lines from the ones they turned down;
  - "Closest line of theirs" is not, word for word, one of the lines the user wrote or chose;
  - an option repeats a line they turned down, also when they did it just now and only the copy here says so;
  - an option has no type of references/hook-types.md, two share one (unless --one-type) or they come from too few groups;
  - none, or more than one, is recommended with a star.
It does not judge the lines: "The direct hook" of PROCESS.md does, one by one.
"""
import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

if "-h" not in sys.argv and "--help" not in sys.argv:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "../../analyze-video/scripts"))
    try:
        import video_context as workspace
    except ImportError:
        workspace = None       # without the analyze-video skill the labels are the English ones

TYPES = Path(__file__).resolve().parent / "../references/hook-types.md"
CODE = r"\b([A-F][1-6])\b"
SUPPORT = r"\s+/\s+|(?<=[\"”»*])/|<br\s*/?>"          # what separates the first line of a hook from its second one


def label(name):
    """The label in English or as `fields` translates it, for a regular expression."""
    return "(?:" + "|".join(re.escape(x) for x in {name, workspace.field(name) if workspace else name}) + ")"


def value(text, name):
    """What follows a label at the start of a line, or None."""
    found = re.search(rf"^[-*\s]*{label(name)}\**[ \t]*:\**[ \t]*(.+?)[ \t]*$", text, re.M | re.I)
    return found.group(1) if found else None


def same(text):
    """Only the words of a line: marks, quotes, punctuation, accents, capitals and "5,000" for "5000" do not make it another one."""
    text = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", re.sub(r"['’‘]|(?<=\d)[.,](?=\d{3}\b)", "", text)))


def first(line):
    return same(re.split(SUPPORT, line)[0])


def tables(text):
    """Every table as (headers, rows). Rows after a blank line are still of the table above."""
    found = []
    for block in re.findall(r"(?:^[ \t]*\|.*(?:\n|\Z))+", text, re.M):
        rows = [[cell.strip() for cell in re.split(r"(?<!\\)\|", re.sub(r"^\||(?<!\\)\|$", "", line.strip()))] for line in block.strip().splitlines()]
        if len(rows) > 1 and all(re.fullmatch(r":?-+:?", cell) for cell in rows[1]):
            found.append((rows[0], rows[2:]))
        elif found:
            found[-1][1].extend(rows)
    return found


def column(headers, name):
    return next((i for i, header in enumerate(headers) if re.fullmatch(label(name), header.strip("* "), re.I)), None)


def decided(text):
    """What each row of the template's table says they wrote or chose and turned down, or None without that table."""
    for headers, rows in tables(text):
        columns = [column(headers, name) for name in ("What they wrote or chose", "What they turned down")]
        if None not in columns:
            return [tuple(row[i] if i < len(row) else "" for i in columns) for row in rows]
    return None


def decisions(rows):
    """The lines the user wrote or chose and the ones they turned down, whole and only their first line. The upper row is
    the newest: a line it decides is not what a lower one says."""
    kept, turned_down = set(), set()
    for row in rows:
        wanted, refused = ({form(line) for line in cell.split(" · ") if same(line) for form in (first, same)} for cell in row)
        # In one row, a first line they kept with another second line is theirs.
        kept |= wanted - turned_down
        turned_down |= refused - kept
    return kept, turned_down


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
    """Where the user's lines are and what they say now: (path, text, own, hash, committed, problem). The text is the one of
    the remote's default branch, whose hash has to be the one read; own is the copy here and the one it started from, when
    it has decisions of its own."""
    root = workspace.ROOT if workspace else Path.cwd()
    path = workspace.CONFIG.get("paths", {}).get("hooks", "editorial/hook-references.md") if workspace else "editorial/hook-references.md"
    file = root / path
    here = (git("hash-object", "--", path) or "").strip() if file.is_file() else ""
    text = file.read_text(encoding="utf-8") if file.is_file() else None
    remotes = (git("remote") or "").split()
    problem = None
    if remotes:
        remote = "origin" if "origin" in remotes else remotes[0]
        default = re.search(r"refs/heads/(\S+)\s+HEAD\s+([0-9a-f]{40,})", git("ls-remote", "--symref", remote, "HEAD") or "")
        ref = f"{remote}/HEAD"
        if default and git("fetch", "-q", "--no-write-fetch-head", remote, default.group(1)) is not None:
            ref = default.group(2)
        elif git("ls-remote", "--heads", remote) != "":          # nothing at all: nobody has pushed yet
            problem = f"{path} could not be brought from the remote, and the copy here can be old: check the connection"
        blob = hash_at(ref, path)
        if blob:
            base = (git("merge-base", "HEAD", ref) or "").strip()
            start = hash_at(base, path) if base else ""
            own = (text, git("show", start) if start else "") if here not in ("", blob, start) else None
            return path, git("show", blob), own, blob, True, problem
    # With no remote, or not there yet, the copy here is the only one.
    return path, text, None, here, bool(here) and here == hash_at("HEAD", path), problem


def check_read(text):
    """What is wrong with the two lines that prove the references were read, and the lines they turned down."""
    path, now, own, blob, committed, problem = references()
    problems = [problem] if problem else []
    rows = decided(now or "")
    if own and (here := decided(own[0])) is not None:
        # What only the copy here says was decided after what the remote has.
        start = decided(own[1]) or []
        rows = [row for row in here if row not in start] + (rows or [])
    kept, turned_down = decisions(rows or [])
    read = value(text, "Hook references read")
    if not read:
        problems.append('the line "Hook references read: <path> at <version>" is missing: read the user\'s own lines first')
    elif re.fullmatch(label("none") + r"\.?", read, re.I):
        problems += [f"{path} exists: read it"] if now is not None else []
    elif now is None:
        problems.append(f'{path} does not exist: the line says "none"')
    elif path not in read:
        problems.append(f"the references are {path}, and the line does not name them")
    else:
        version = read.split(path)[-1]
        hashes = re.findall(r"\b[0-9a-f]{7,40}\b", version)
        if not (hashes or re.search(label("uncommitted"), version, re.I)):
            problems.append(f'"{read}" does not say the version of the references')
        elif not (any(blob.startswith(x) or hash_at(x, path) == blob for x in hashes if blob) if hashes else not committed):
            problems.append(f"{path} is not, or is no longer, the one of that version: read it again")
        if rows is None:
            problems.append(f'{path} has no table with the columns "What they wrote or chose" and "What they turned down": move it to the one '
                            "of assets/hook-references-template.md, or map its headings under `fields`")
        elif kept and same(value(text, "Closest line of theirs") or "") not in kept:
            problems.append('"Closest line of theirs" is not a line of "What they wrote or chose", word for word')
    return problems, turned_down


def check(file, one_type=False):
    text = file.read_text(encoding="utf-8")
    table = next(((h, r) for h, r in tables(text) if column(h, "Hook") is not None and column(h, "Type") is not None), None)
    if table is None:
        return ["there is no table with the columns Hook and Type"]
    problems, turned_down = check_read(text)
    headers, rows = table
    options = [(row[0], row[column(headers, "Hook")], row[column(headers, "Type")]) for row in rows if len(row) == len(headers)]
    if len(options) < len(rows):
        problems.append("a row does not have the columns of its table; a bar inside a cell is written \\|")

    codes = set(re.findall(rf"^\| {CODE} \|", TYPES.read_text(encoding="utf-8"), re.M))
    used, lines = [], set()
    for number, hook, kind in options:
        number = number.replace("★", "").strip()
        code = re.search(CODE, kind)
        if code and code.group(1) in codes:
            used.append(code.group(1))
        else:
            problems.append(f'{number}: "{kind}" is not a type of hook-types.md')
        bold = re.match(r"\*\*(.+?)\*\*", hook)
        line = first(bold.group(1) if bold and not re.search(SUPPORT, hook) else hook)
        if {line, same(hook)} & turned_down:
            problems.append(f"{number}: they already turned that line down")
        if line in lines:
            problems.append(f"{number}: repeats the first line of another option")
        lines.add(line)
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
    parser.add_argument("--one-type", action="store_true", help="The user asked for a single type, or a hook goes next to its corrected version")
    args = parser.parse_args()
    problems = check(args.hooks, args.one_type)
    if problems:
        sys.exit("Do not show this table yet:\n" + "\n".join(f"- {problem}" for problem in problems))
    print('The user\'s lines were read and every option has its own type. Now read each line alone against "The direct hook".')


if __name__ == "__main__":
    main()
