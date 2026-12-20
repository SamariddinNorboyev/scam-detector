"""Rewrite a message the way scammers hide words from a filter. For one test only.

    python -m scamdet.attack "Kartangiz bloklandi, kodni yuboring"

Four tricks, the same four the cleaning step "tricks" undoes (see text.py):

    look-alike   a letter from the other alphabet that looks the same   bоnus
    digit        a digit put for a letter                                b0nus
    apart        the letters written apart                               b o n u s
    stretched    a letter repeated                                       bonuuus

train.py uses this to ask: when the scam messages of the test set are rewritten
like this, how many does the model still catch?

The disguise is our own, and the cleaning step was written against exactly
these four tricks. So the test shows that the step does its job. It does not
show that every trick a real scammer uses is covered.
"""

from __future__ import annotations

import random
import re
import sys

from .masking import outside_tags
from .text import LOOK_ALIKE

_TWIN = {**dict(LOOK_ALIKE), **{latin: cyrillic for cyrillic, latin in LOOK_ALIKE}}
_DIGIT = {"o": "0", "i": "1", "e": "3", "a": "4", "о": "0", "з": "3", "ч": "4"}
_VOWELS = "aeiouаеиоуыэюя"
_WORD_RE = re.compile(r"[^\W\d_]{4,}")  # words of four letters or more


def _look_alike(word: str, rng: random.Random) -> str | None:
    places = [i for i, c in enumerate(word[:-1]) if c.lower() in _TWIN]  # never only the last letter
    if not places:
        return None
    letters = list(word)
    for i in rng.sample(places, min(len(places), max(1, len(word) // 4))):
        twin = _TWIN[letters[i].lower()]
        letters[i] = twin.upper() if letters[i].isupper() else twin
    return "".join(letters)


def _digit(word: str, rng: random.Random) -> str | None:
    places = [i for i in range(1, len(word) - 1) if word[i].lower() in _DIGIT]  # inside the word
    if not places:
        return None
    i = rng.choice(places)
    return word[:i] + _DIGIT[word[i].lower()] + word[i + 1 :]


def _apart(word: str, rng: random.Random) -> str | None:
    return " ".join(word)


def _stretched(word: str, rng: random.Random) -> str | None:
    places = [i for i, c in enumerate(word) if c.lower() in _VOWELS]
    if not places:
        return None
    i = rng.choice(places)
    return word[:i] + word[i] * 3 + word[i + 1 :]


TRICKS = (_look_alike, _digit, _apart, _stretched)


def disguise(masked_text: str, rng: random.Random, share: float = 0.5) -> str:
    """Hide about ``share`` of the longer words, each with one trick. Tags stay as they are.

    >>> disguise("Kartangiz bloklandi <URL:karta-himoya.xyz>", random.Random(3), share=1.0)
    'Kartang1z bloklandiii <URL:karta-himoya.xyz>'
    """

    apart_before = False  # two words in a row written apart would read as one, for a person too

    def change(match: re.Match[str]) -> str:
        nonlocal apart_before
        word = match.group(0)
        was_apart, apart_before = apart_before, False
        if rng.random() >= share:
            return word
        for trick in rng.sample(TRICKS, len(TRICKS)):
            if trick is _apart and was_apart:
                continue
            hidden = trick(word, rng)
            if hidden is not None:
                apart_before = trick is _apart
                return hidden
        return word

    return outside_tags(masked_text, lambda part: _WORD_RE.sub(change, part))


if __name__ == "__main__":
    from .masking import mask_text
    from .text import clean

    sent = " ".join(sys.argv[1:]) or "Tabriklaymiz! Siz yutdingiz, kartangiz raqamini yuboring"
    hidden = disguise(mask_text(sent), random.Random(0), share=1.0)
    print("as sent:            ", sent)
    print("disguised:          ", hidden)
    print("the model reads:    ", clean(hidden))
    print("without the step:   ", clean(hidden, tricks=False))
