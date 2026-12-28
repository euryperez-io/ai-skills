#!/usr/bin/env python3
"""Has three simulated people read the hooks that passed the gates, in one short call to a small model.

Usage:
  python3 read-hooks.py ask <candidates.json> --reader "<who>" --reader "<who>" --reader "<who>"
  python3 read-hooks.py answers <candidates.json> <answer.txt>

candidates.json has the hooks in the order of the ranking:
  [{"id": "1", "line": "...", "second": "...", "first_frame": "..."}, ...]        second and first_frame are optional
Each --reader is one person of the audience in a sentence: what they do, what they know of the topic.

ask shuffles the hooks under letters and writes one prompt with the three people and four questions: stay or scroll, what
it is about, what they want to know next, and the word where they get lost. With commands.localReader in
video-assistant.json (a small model that reads the prompt on stdin and prints its answer) it makes three short calls, one
for each person, and prints the result. Without it, it writes prompt.txt in an empty folder: open a separate conversation
there, with a small model, give it only that file and pass its answer to `answers` ("Blind readings" in PROCESS.md).

The result is a table in the order of the ranking, because the readers do not order: it says what to rewrite. The
readings are kept in <candidates>-readings.json. There are two calls at most: the second one takes the rewritten hooks and
no more than two that were already read.
"""
import argparse
import json
import os
import random
import re
import string
import sys
import tempfile
from pathlib import Path

if "-h" not in sys.argv and "--help" not in sys.argv:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "../../analyze-video/scripts"))
    try:
        import video_context as workspace
    except ImportError:
        workspace = None       # without the analyze-video skill there is no commands.localReader

READERS = 3
PROMPT = """You play {people}. {each} scrolls a feed on a phone and sees these {count} openings of short videos, one by one, in
this order. Each opening is the line, what follows it, and what the first frame shows.

{readers}

{hooks}

For {scope}, answer with the first reaction, in one line and with this exact format:

reader number | letter | stays or scrolls | what they think the video is about | what they want to know next | the word where they get lost, or none

Write "stays" or "scrolls" and "none" in English, and the rest in the language of the openings, in under 12 words each.
Scrolling is the normal thing: stay only when this person would. Print only those {lines} lines. Do not look for files or
context, do not compare the openings and do not improve them.
"""


def load(path):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not all(isinstance(r, dict) and str(r.get("line", "")).strip() for r in rows):
        sys.exit(f"{path} is not a list of hooks with their line")
    rows = [{k: str(r.get(k) or "").strip() for k in ("id", "line", "second", "first_frame")} for r in rows]
    ids = [r["id"] for r in rows]
    if not all(ids) or len(set(ids)) != len(ids):
        sys.exit(f"{path}: every hook needs its own id")
    if not 2 <= len(rows) <= len(string.ascii_uppercase):
        sys.exit(f"{path} has {len(rows)} hooks: the reading takes from 2 to {len(string.ascii_uppercase)}")
    return rows


def readings_path(candidates):
    return Path(candidates).with_name(Path(candidates).stem + "-readings.json")


def save(path, rounds):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rounds, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def prompt(rnd, order, only=None):
    """The text of one call: every reader, or only one of them."""
    who = [only] if only is not None else range(READERS)
    hooks = []
    for letter in order:
        h = rnd["letters"][letter]
        hooks.append(f"{letter}. {h['line']}" + (f"\n   Then: {h['second']}" if h["second"] else "")
                     + (f"\n   First frame: {h['first_frame']}" if h["first_frame"] else ""))
    return PROMPT.format(
        people="one person" if only is not None else "three different people, one at a time, without mixing their answers",
        each="This person" if only is not None else "Each one", count=len(order),
        readers="\n".join(f"Reader {n + 1}: {rnd['readers'][n]}" for n in who), hooks="\n\n".join(hooks),
        scope="each opening" if only is not None else "each reader and each opening", lines=len(order) * len(who))


def parse(text, rnd):
    """{(reader, letter): answer} of the lines that follow the format."""
    out = {}
    for line in text.splitlines():
        cells = [c.strip(" *`") for c in line.strip().strip("|").split("|")]
        reader = re.fullmatch(r"(?:reader\s*)?([1-3])", cells[0], re.I)
        if len(cells) != 6 or not reader or cells[1] not in rnd["letters"] or cells[2].lower() not in ("stays", "scrolls"):
            continue
        lost = "" if cells[5].lower().strip(" .\"'“”«»") in ("none", "", "-", "—") else cells[5]
        out[int(reader.group(1)), cells[1]] = {"stays": cells[2].lower() == "stays", "about": cells[3], "next": cells[4], "lost": lost}
    return out


def finish(path, rounds, text):
    rnd = rounds[-1]
    answers = parse(text, rnd)
    absent = [f"{n}{letter}" for n in range(1, READERS + 1) for letter in rnd["letters"] if (n, letter) not in answers]
    if absent:
        sys.exit(f"{len(absent)} answers are missing or do not follow the format (reader and letter): {', '.join(absent)}")
    rnd["answers"] = [{"reader": n, "letter": letter, "id": rnd["letters"][letter]["id"], **a} for (n, letter), a in sorted(answers.items())]
    save(path, rounds)
    print("| # | Hook | Stays | Gets lost at | What they think it is about | What they want to know next |\n|---|---|---|---|---|---|")
    for h in rnd["hooks"]:
        mine = [a for a in rnd["answers"] if a["id"] == h["id"]]
        cells = (h["id"], h["line"], f"{sum(a['stays'] for a in mine)} of {READERS}", " · ".join(a["lost"] for a in mine if a["lost"]) or "none",
                 " · ".join(a["about"] for a in mine), " · ".join(a["next"] for a in mine))
        print("| " + " | ".join(cells) + " |")
    print("\nThe order is the one of the ranking. Rewrite the word where someone gets lost and the hook whose topic they get wrong; "
          + ("then one more call, with the rewritten ones and the two best." if len(rounds) == 1 else "there are no more calls."))


def ask(args):
    if len(args.reader) != READERS:
        sys.exit(f"Give {READERS} people with --reader, not {len(args.reader)}")
    hooks, path = load(args.candidates), readings_path(args.candidates)
    rounds = [r for r in json.loads(path.read_text(encoding="utf-8")) if r.get("answers")] if path.exists() else []
    if len(rounds) == 2:
        sys.exit(f"These hooks had their two calls ({path}): decide with the gates and the ranking")
    if rounds:
        read = {(h["line"], h["second"]) for h in rounds[0]["hooks"]}
        again = [h["id"] for h in hooks if (h["line"], h["second"]) in read]
        if len(again) > 2:
            sys.exit(f"The second call takes the rewritten hooks and the two best; these were already read: {', '.join(again)}")
    letters = list(string.ascii_uppercase[:len(hooks)])
    rnd = {"readers": args.reader, "hooks": hooks, "letters": dict(zip(letters, random.sample(hooks, len(hooks))))}
    rounds.append(rnd)
    try:
        # A new order for each person: what is read first and last does not weigh the same for the three
        answers = [workspace.ask_reader(prompt(rnd, random.sample(letters, len(letters)), n)) for n in range(READERS)] if (
            workspace and (os.getenv("LOCAL_READER") or workspace.command("localReader"))) else []
    except RuntimeError as e:
        sys.exit(str(e))
    if answers:
        return finish(path, rounds, "\n".join(answers))
    save(path, rounds)
    folder = Path(tempfile.mkdtemp(prefix="reading-"))
    (folder / "prompt.txt").write_text(prompt(rnd, letters), encoding="utf-8")
    print(f"Open a separate conversation in {folder}, with a small model, give it only prompt.txt, save its answer and run:\n"
          f"python3 {Path(__file__).name} answers {args.candidates} <answer.txt>")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    one = sub.add_parser("ask", help="Prepare the reading, or run it with commands.localReader")
    one.add_argument("candidates")
    one.add_argument("--reader", action="append", default=[], help="One person of the audience, in a sentence; three times")
    two = sub.add_parser("answers", help="Read the answer of the call and say what to rewrite")
    two.add_argument("candidates")
    two.add_argument("answer")
    args = parser.parse_args()
    if args.action == "ask":
        return ask(args)
    path = readings_path(args.candidates)
    if not path.exists():
        sys.exit(f"{path} is missing: run ask first")
    finish(path, json.loads(path.read_text(encoding="utf-8")), Path(args.answer).read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
