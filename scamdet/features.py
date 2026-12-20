"""From clean text to numbers: a vocabulary and TF-IDF weights, written by hand.

TF-IDF in one sentence: a feature counts for more when it is frequent in this
message and rare in the whole collection.

    weight = count in the message * (ln((1 + N) / (1 + df)) + 1)

N is the number of training messages and df the number of them that contain
the feature. Each row is then scaled to length 1, so that long and short
messages can be compared.

With words and letter pieces together (kind "both") one word gives a dozen
pieces and only one whole word, so in a plain row the pieces would drown the
words. There the words of a message and its pieces are each scaled to length 1
first: the two halves of the row weigh the same.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from .text import clean, features, is_piece, signs


class Rows:
    """A table that is mostly zeros, stored row by row.

    A message has a few hundred features out of tens of thousands, so only the
    non-zero cells are kept. Row i owns the cells start[i] .. start[i + 1]:
    their columns are in ``cols`` and their numbers in ``values``.
    """

    def __init__(self, start, cols, values, width: int) -> None:
        self.start = np.asarray(start, dtype=np.int64)
        self.cols = np.asarray(cols, dtype=np.int64)
        self.values = np.asarray(values, dtype=np.float64)
        self.width = int(width)
        # for every kept cell, the row it belongs to
        self.row_of = np.repeat(np.arange(len(self.start) - 1), np.diff(self.start))

    def __len__(self) -> int:
        return len(self.start) - 1

    def dot(self, weights: np.ndarray) -> np.ndarray:
        """Every row multiplied by one column of weights: one number per row."""
        return np.bincount(
            self.row_of, weights=self.values * weights[self.cols], minlength=len(self)
        )

    def t_dot(self, per_row: np.ndarray) -> np.ndarray:
        """The other direction: for every column, the sum of cell * per_row[its row]."""
        return np.bincount(
            self.cols, weights=self.values * per_row[self.row_of], minlength=self.width
        )

    def take(self, rows) -> "Rows":
        """A table with the chosen rows only."""
        rows = np.asarray(rows, dtype=np.int64)
        lengths = self.start[rows + 1] - self.start[rows]
        cells = (
            np.concatenate([np.arange(self.start[r], self.start[r + 1]) for r in rows])
            if len(rows)
            else np.zeros(0, dtype=np.int64)
        )
        start = np.concatenate([[0], np.cumsum(lengths)])
        return Rows(start, self.cols[cells], self.values[cells], self.width)

    def dense(self) -> np.ndarray:
        """The same table with every zero written out."""
        full = np.zeros((len(self), self.width))
        full[self.row_of, self.cols] = self.values
        return full


class Vectorizer:
    """Learns a vocabulary from training messages and turns messages into rows."""

    def __init__(
        self, kind: str = "pieces", latin: bool = True, min_count: int = 2,
        max_features: int = 20000, tricks: bool = True, signs: bool = False,
    ) -> None:
        self.kind = kind  # "words", "pieces" (letter pieces of words) or "both"
        self.latin = latin  # run the Cyrillic-to-Latin cleaning step?
        self.tricks = tricks  # run the step that undoes hiding tricks?
        self.signs = signs  # also count how the message is written (capitals, "!!", ...)?
        self.min_count = min_count  # a feature must be in this many messages
        self.max_features = max_features
        self.vocabulary: list[str] = []
        self.index: dict[str, int] = {}
        self.piece_columns = np.zeros(0, dtype=bool)  # kind "both": which columns are letter pieces
        self.idf = np.zeros(0)

    def _set_vocabulary(self, names) -> None:
        self.vocabulary = list(names)
        self.index = {name: i for i, name in enumerate(self.vocabulary)}
        self.piece_columns = np.array([is_piece(name) for name in self.vocabulary], dtype=bool)

    def features_of(self, masked_text: str) -> list[str]:
        found = features(clean(masked_text, self.latin, self.tricks), self.kind)
        return found + signs(masked_text) if self.signs else found

    def fit(self, texts: list[str]) -> "Vectorizer":
        in_messages: Counter = Counter()
        for text in texts:
            in_messages.update(set(self.features_of(text)))
        kept = [(name, n) for name, n in in_messages.items() if n >= self.min_count]
        kept.sort(key=lambda item: (-item[1], item[0]))  # most common first
        if self.kind == "both":  # the words and the pieces each keep their own most common
            words = [item for item in kept if not is_piece(item[0])][: self.max_features]
            kept = words + [item for item in kept if is_piece(item[0])][: self.max_features]
        else:
            kept = kept[: self.max_features]
        self._set_vocabulary(name for name, _ in kept)
        df = np.array([n for _, n in kept], dtype=float)
        self.idf = np.log((1 + len(texts)) / (1 + df)) + 1
        return self

    def transform(self, texts: list[str]) -> Rows:
        start, cols, values = [0], [], []
        for text in texts:
            counts = Counter(
                self.index[name] for name in self.features_of(text) if name in self.index
            )
            if counts:
                col = np.fromiter(counts.keys(), dtype=np.int64, count=len(counts))
                weight = np.fromiter(counts.values(), dtype=float, count=len(counts)) * self.idf[col]
                if self.kind == "both":  # the words and the pieces weigh the same
                    pieces = self.piece_columns[col]
                    for half in (pieces, ~pieces):
                        if half.any():
                            weight[half] /= np.sqrt((weight[half] ** 2).sum())
                weight /= np.sqrt((weight * weight).sum())  # row length 1
                order = np.argsort(col)
                cols.append(col[order])
                values.append(weight[order])
            start.append(start[-1] + len(counts))
        return Rows(
            start,
            np.concatenate(cols) if cols else [],
            np.concatenate(values) if values else [],
            len(self.vocabulary),
        )

    def known_share(self, masked_text: str) -> tuple[float, int]:
        """Which part of a message's features the vocabulary knows, and how many."""
        found = self.features_of(masked_text)
        known = sum(name in self.index for name in found)
        return (known / len(found) if found else 0.0), known

    # saving and loading
    def state(self) -> dict:
        return {
            "kind": self.kind, "latin": self.latin, "min_count": self.min_count,
            "max_features": self.max_features, "tricks": self.tricks, "signs": self.signs,
            "vocabulary": self.vocabulary,
        }

    @classmethod
    def from_state(cls, state: dict, idf: np.ndarray) -> "Vectorizer":
        made = cls(
            state["kind"], state["latin"], state["min_count"], state["max_features"],
            # a file saved before these two existed was trained without them
            state.get("tricks", False), state.get("signs", False),
        )
        made._set_vocabulary(state["vocabulary"])
        made.idf = np.asarray(idf, dtype=float)
        return made
