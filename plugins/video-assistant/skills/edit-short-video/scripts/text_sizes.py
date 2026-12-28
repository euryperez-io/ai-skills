"""The least size a text can have to be read on a phone, on the 1080 canvas: one rule for what places a text (effects.py),
for the space map and for what measures it on the finished video (check-text-size.py).

The workspace decides it, in this order:
1. "edit": {"minTextSize": 60} in video-assistant.json: one size for every text, or [a sentence, everything else];
2. what brand-guide/visual-identity.md says about the least size of its text ("Minimum text size: 60 px"). The size must be
   in px and in the same sentence. It only raises the sizes of the plugin: to go under them, the setting says so;
3. without either, the sizes of the plugin. Why these: references/visual-system/typography.md.
"""
import json
import os
import re
from collections import namedtuple
from functools import lru_cache
from pathlib import Path

from edit_workspace import workspace

SENTENCE, OTHER = 56, 48                     # px: a sentence, of four words or more, and everything else
Least = namedtuple("Least", "sentence other origin")
NAMED = re.compile(r"^\s*[^\W\d_]+( [^\W\d_]+)?\s*:")                 # "Source: ...", which also holds for its next lines
CREDIT = re.compile(r"\b[ur]/\w|[@#]\w|\w\.[a-z]{2,}(/|\s|$)|\b(19|20)\d\d\W*$")
CODE = re.compile(r"^\s*[$>]\s|[{}=<>;]|\w\(|\[\w|--\w|\w_\w|/\w+/")
# How a guide written in English or in a Romance language says it.
A_TEXT = re.compile(r"\b(te[xs]t(?!ur)|let(ter|ra)|lettr|read|leer|le[ae]\b|le[cg][git]|lir)", re.I)
A_LEAST = re.compile(r"\b(m[ií]n(im|\b)|least|less|below|under\b|smaller|debajo|menos|menor|inferior|baja)", re.I)
NOT_A_LETTER = re.compile(r"\b(logo|monogram|wordmark|isotip|imagotip|margin|m[aá]rgen|padding|gap|between|entre|spac|espaci|separa|distan|edge|borde|radi)", re.I)
IN_PX = re.compile(r"(?<![\d.,])(\d{2,3})(?:\s?(?:px\s?)?(?:-|–|to|a)\s?\d{2,3})?\s?(?:px|p[ií]xel)", re.I)          # of a range, where it starts


def in_the_guide(text):
    """[(size, sentence)]: every size in px that a guide gives as the least of its text."""
    whole = re.sub(r"\n[ \t]*(?=[^\s|#*>-])", " ", text)                  # a sentence cut in several lines, together
    return [(int(size), part.strip(" |*-")) for line in whole.splitlines() for part in re.split(r"(?<=[.;])\s+(?=[^\sa-zà-ÿ(\d])", line)
            if A_TEXT.search(part) and A_LEAST.search(part)
            for clause in re.split(r",\s", part) if not NOT_A_LETTER.search(clause) for size in IN_PX.findall(clause)]


@lru_cache(None)
def least_sizes():
    """The least sizes of this workspace and where they come from; ValueError when it is not clear which they are."""
    root = Path(workspace.ROOT)
    file = root / "video-assistant.json"
    config = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
    given = (config.get("edit") or {}).get("minTextSize")
    if given is not None:
        pair = given if isinstance(given, list) else [given, given]
        if len(pair) != 2 or any(isinstance(n, bool) or not isinstance(n, (int, float)) or not 24 <= n <= 120 for n in pair):
            raise ValueError(f"{file}: edit.minTextSize is a size in px from 24 to 120, or [a sentence, everything else]")
        return Least(*map(round, pair), "edit.minTextSize in video-assistant.json")
    guide = Path(os.getenv("BRAND_DIR") or root / workspace.resource("brand", "brand-guide")) / workspace.name("visual-identity.md")
    told = [(n, said) for n, said in in_the_guide(guide.read_text(encoding="utf-8")) if OTHER <= n <= 120] if guide.is_file() else []
    if len({n for n, _ in told}) > 1:
        raise ValueError(f"{guide} gives more than one least size for a text: " + "; ".join(f'"{said}"' for _, said in told)
                         + '. Say which one holds in video-assistant.json: "edit": {"minTextSize": 60}, or [a sentence, everything else]')
    if told:
        size, said = told[0]
        return Least(max(size, SENTENCE), size, f'{guide.name}: "{said}"')
    return Least(SENTENCE, OTHER, "the plugin's: the workspace sets none, in edit.minTextSize or in its guide")


def least_size(line, whole=()):
    """The least size of a line; "whole" are all the lines of its text, in order, itself included."""
    whole = whole or [line]
    words = sum(len(re.findall(r"[^\W\d_]+", re.sub(r"\d ?[^\W\d_]\b", " ", t))) for t in whole)         # "124 g" has no word
    return least_sizes().other if words < 4 or NAMED.search(whole[0]) or any(p.search(line) for p in (NAMED, CREDIT, CODE)) else least_sizes().sentence


def raised(sizes):
    """The [least, most] sizes of a text of an effect, with the least of the workspace when it is larger."""
    low = max(sizes[0], least_sizes().other if sizes[0] < SENTENCE else least_sizes().sentence)
    return [low, max(sizes[1], low)]


def steps(most, low, step):
    """From the largest size to the least one, which is always tried."""
    return [*range(max(most, low), low, -step), low]
