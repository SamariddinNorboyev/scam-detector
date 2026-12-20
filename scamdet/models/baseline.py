"""Two answers that need no learning. Every model has to beat them.

AlwaysNormal  says "normal" to everything: the floor.
KeywordRules  says "scam" when the clean text holds a sign from a hand-written
              list: is a model needed at all?

Both read clean text (see text.clean), not feature rows.
"""

from __future__ import annotations

import numpy as np

# Signs as they look after cleaning: lower case, Cyrillic written in Latin.
KEYWORDS = (
    "<FILE:apk>", "yutdingiz", "yutib oldingiz", "yutuq", "sovg'a", "bloklandi", "blokdan",
    "kodni yubor", "kodni ayt", "sms kod", "ovoz ber", "tashlab yubor", "tashlab ber",
    "kafolat", "kompensatsiya", "yordam puli", "investitsiya",
    "viigrali", "zablokirovana", "progolosuy", "srochno", "kompensatsiyu", "kod iz sms",
)


class AlwaysNormal:
    name = "always_normal"

    def probability(self, clean_texts: list[str]) -> np.ndarray:
        return np.zeros(len(clean_texts))


class KeywordRules:
    name = "keywords"

    def __init__(self, keywords: tuple[str, ...] = KEYWORDS) -> None:
        self.keywords = keywords

    def probability(self, clean_texts: list[str]) -> np.ndarray:
        return np.array(
            [float(any(sign in text for sign in self.keywords)) for text in clean_texts]
        )
