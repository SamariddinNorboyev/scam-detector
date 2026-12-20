"""Naive Bayes, by hand.

Idea: count how much every feature appears in scam messages and in normal
ones. A new message is scored by adding up, for each of its features,

    weight = ln P(feature | scam) - ln P(feature | normal)

plus a starting score from how common scam is at all. "Naive" means the
features are treated as independent of each other, which is not true but
works well for text.

Training is one pass of counting. There is nothing to tune except the
smoothing, which keeps a feature never seen in one class from getting
probability zero.
"""

from __future__ import annotations

import numpy as np

from ..metrics import sigmoid


class NaiveBayes:
    name = "nb"

    def __init__(self, smoothing: float = 1.0) -> None:
        self.smoothing = smoothing
        self.weights = np.zeros(0)
        self.bias = 0.0

    def fit(self, rows, labels, check=None) -> "NaiveBayes":
        labels = np.asarray(labels, dtype=float)
        in_scam = rows.t_dot(labels)  # total weight of each feature in scam messages
        in_normal = rows.t_dot(1 - labels)
        s = self.smoothing
        log_scam = np.log((in_scam + s) / (in_scam.sum() + s * rows.width))
        log_normal = np.log((in_normal + s) / (in_normal.sum() + s * rows.width))
        self.weights = log_scam - log_normal
        share = float(np.clip(labels.mean(), 1e-6, 1 - 1e-6))  # how common scam is
        self.bias = float(np.log(share / (1 - share)))
        return self

    def probability(self, rows) -> np.ndarray:
        return sigmoid(rows.dot(self.weights) + self.bias)

    def settings(self) -> dict:
        return {"smoothing": self.smoothing}

    def params(self) -> dict:
        return {"weights": self.weights, "bias": np.array([self.bias])}

    def set_params(self, params: dict) -> None:
        self.weights = np.asarray(params["weights"], dtype=float)
        self.bias = float(np.asarray(params["bias"]).ravel()[0])
