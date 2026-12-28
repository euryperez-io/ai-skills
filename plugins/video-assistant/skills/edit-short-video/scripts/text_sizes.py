"""The least size a text can have to be read on a phone, on the 1080 canvas: one rule for what places a text (effects.py)
and for what measures it on the finished video (check-text-size.py). Why these sizes: references/visual-system/typography.md."""
import re

SENTENCE, LEAST = 56, 48                     # px: a sentence, of four words or more, and everything else
NAMED = re.compile(r"^\s*[^\W\d_]+( [^\W\d_]+)?\s*:")                 # "Source: ...", which also holds for its next lines
CREDIT = re.compile(r"\b[ur]/\w|[@#]\w|\w\.[a-z]{2,}(/|\s|$)|\b(19|20)\d\d\W*$")
CODE = re.compile(r"^\s*[$>]\s|[{}=<>;]|\w\(|\[\w|--\w|\w_\w|/\w+/")


def least_size(line, whole=()):
    """The least size of a line; \"whole\" are all the lines of its text, in order, itself included."""
    whole = whole or [line]
    words = sum(len(re.findall(r"[^\W\d_]+", re.sub(r"\d ?[^\W\d_]\b", " ", t))) for t in whole)         # "124 g" has no word
    return LEAST if words < 4 or NAMED.search(whole[0]) or any(p.search(line) for p in (NAMED, CREDIT, CODE)) else SENTENCE
