#!/usr/bin/env python3
"""Checks that the script keeps what its concept declares, before anyone sees it.

Usage: python3 check-script.py <piece_dir> [--reader]

Two lines of the "Concept" section of <piece_dir>/script.md say what the script has to keep:
- Offer: "<name, as it is said>": <what it is for>        what the close offers (a guide, a skill, a product), or none
- List: 1. "<as it is said>" / "<as it is on screen>"; 2. …   every point of a list, or none
It fails (exit 1) when
- either line is missing or empty;
- no beat before the close names the offer;
- a point is not said with its number, does not open its sentence, comes after its example or is not on the screen of its
  beat with its number and its name. In a video without voice, only the on-screen text counts;
- the "Effectiveness review" has no `- New reader:` line with one answer in quotes for each point and one for the offer, or
  with the idea when there is neither.

--reader prepares that reading: only what is heard (or read, without voice), with the questions. With
commands.localReader in video-assistant.json, the command answers here; without it, the text goes to prompt.txt in an
empty folder, for a separate conversation opened there ("Blind readings" in the plugin's PROCESS.md).
"""
import argparse
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script_pages import check_promises, is_none, parse_script, workspace, write_atomic  # noqa: E402

QUESTIONS = """You are watching a short video for the first time. Below is everything that is {how} in it, in order.
Read it once, at the pace of a video, and answer in the language of the text, in your own words:

1. Each thing the video teaches or lists, in order: what it is and what to do about it, as you would tell a friend. Do not
   copy its sentences.
2. What it offers or asks for at the end, what that is for, and where in the video you first heard of it.
3. Which sentence you had to read twice, or "none".

Do not look for files or context: this text is all there is. Do not say how to improve it.

---
{text}
"""


def reading(script):
    beats = script["beats"]
    voice = any(b["say"] and not is_none(b["say"]) for b in beats)
    texts = [b["say"] if voice else b["on_screen_text"] for b in beats] or [p["text"] for p in script["spoken"]]
    return QUESTIONS.format(how="said" if voice or not beats else "read on the screen",
                            text="\n\n".join(t for t in texts if t and not is_none(t)))


def main():
    parser = argparse.ArgumentParser(description="Checks that the script keeps what its concept declares.")
    parser.add_argument("piece", help="Folder of the piece, with script.md")
    parser.add_argument("--reader", action="store_true", help="Prepare the reading of someone new, or run it with commands.localReader")
    args = parser.parse_args()
    path = os.path.join(os.path.abspath(args.piece), workspace.name("script.md"))
    if not os.path.isfile(path):
        sys.exit(f"{args.piece} has no {workspace.name('script.md')}")
    script = parse_script(path)

    if args.reader:
        prompt = reading(script)
        try:
            answer = workspace.ask_reader(prompt)
        except RuntimeError as e:
            sys.exit(str(e))
        if answer:
            print(answer.strip())
            return
        folder = tempfile.mkdtemp(prefix="reading-")
        write_atomic(os.path.join(folder, "prompt.txt"), prompt)
        print(f"Open a separate conversation in {folder}, with a small model, and give it only prompt.txt")
        return

    missing, failures = check_promises(script)
    failures = [f"the concept has no `- {workspace.field(key.capitalize())}:` line, or nothing on it (write "
                f"\"{workspace.field('none')}\" when there is none)" for key in missing] + failures
    if failures:
        sys.exit("Not ready to be shown:\n- " + "\n- ".join(failures))
    print("The script keeps its offer and its list, and has the answers of its new reader")


if __name__ == "__main__":
    main()
