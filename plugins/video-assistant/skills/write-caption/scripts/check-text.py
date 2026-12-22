#!/usr/bin/env python3
"""Find characters that do not belong in public text.

Invisible ones (zero-width spaces, direction marks, soft hyphens, private use) and exotic spaces break the search,
the copy and paste and the line breaks of a caption, a script or an article. What a language or an emoji needs is
left alone: joiners inside emojis and inside scripts that use them, the ideographic space, and the no-break space
next to punctuation, a sign or a figure.

  check-text.py FILE [FILE ...]      report; exit code 1 if anything is found
  check-text.py --fix FILE ...       also remove the invisible ones and turn exotic spaces into normal ones
  check-text.py --dashes FILE ...    report em and en dashes too, for a voice guide without them (never fixed:
                                     a comma, a colon, a period or parentheses is an editorial decision)
"""
import argparse
import sys
import unicodedata
from pathlib import Path

KEPT = set("\u200d\ufe0e\ufe0f\u3000")
NO_BREAK = set("\u00a0\u202f")
AROUND = set("!?:;%«»‹›€$£°")


def latin(ch):
    return ch.isalpha() and unicodedata.name(ch, "").startswith("LATIN")


def classify(text, i, dashes):
    ch, before, after = text[i], text[i - 1:i], text[i + 1:i + 2]
    if ch in "\u2013\u2014":
        return "dash" if dashes else None
    if ch in KEPT and not (ch == "\u200d" and latin(before) and latin(after)):
        return None
    if ch == "\u200c" and before.isalpha() and not latin(before):
        return None
    if 0xE0020 <= ord(ch) <= 0xE007F:  # the letters of a regional flag follow a black flag
        flag = text[:i].rstrip("".join(map(chr, range(0xE0020, 0xE0080))))
        return None if flag.endswith("\U0001F3F4") else "invisible"
    if ch in NO_BREAK and (before in AROUND or after in AROUND or before.isdigit() or after.isdigit()):
        return None
    category = unicodedata.category(ch)
    if category in ("Cf", "Co"):
        return "invisible"
    return "space" if category == "Zs" and ch != " " else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--fix", action="store_true")
    parser.add_argument("--dashes", action="store_true")
    args = parser.parse_args()
    left = 0
    for path in args.files:
        text = path.read_bytes().decode("utf-8")
        found = {i: kind for i in range(len(text)) if (kind := classify(text, i, args.dashes))}
        for i, kind in found.items():
            line, column = text.count("\n", 0, i) + 1, i - text.rfind("\n", 0, i)
            fixed = args.fix and kind != "dash"
            left += not fixed
            print(f"{path}:{line}:{column}: {kind}: U+{ord(text[i]):04X} {unicodedata.name(text[i], 'private use')}"
                  + (" (fixed)" if fixed else ""))
        if args.fix and set(found.values()) - {"dash"}:
            clean = "".join({"invisible": "", "space": " "}.get(found.get(i), ch) for i, ch in enumerate(text))
            path.write_bytes(clean.encode("utf-8"))
    if not left:
        print("OK")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
