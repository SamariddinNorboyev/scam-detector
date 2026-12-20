"""Softmax regression, by hand: logistic regression for more than two answers.

It is used for one thing: naming the kind of a scam (prize, bank, app file ...).

Every kind k gets its own column of weights. A message gets one score per kind,
and the softmax turns the scores into chances that add up to 1:

    p_k = exp(score_k) / sum over all kinds of exp(score_j)

Training is gradient descent on the cross-entropy loss. The slope has the same
shape as in logistic regression, once per kind:

    d loss / d w_k = x^T (p_k - y_k) / n  +  l2 * w_k

where y_k is 1 for the messages of kind k and 0 for the others.

Why the step is 2: every row has length 1, so this loss never curves more
than 0.5, and gradient descent is stable for any step below 2 / 0.5 = 4.
"""

from __future__ import annotations

import numpy as np


def softmax(scores: np.ndarray) -> np.ndarray:
    """Each row of scores becomes chances that add up to 1.

    >>> softmax(np.array([[0.0, 0.0], [100.0, 0.0]])).round(2).tolist()
    [[0.5, 0.5], [1.0, 0.0]]
    """
    shifted = scores - scores.max(axis=1, keepdims=True)  # the largest becomes 0: no overflow
    grown = np.exp(shifted)
    return grown / grown.sum(axis=1, keepdims=True)


class Softmax:
    name = "softmax"

    def __init__(self, step: float = 2.0, rounds: int = 300, l2: float = 1e-4) -> None:
        self.step = step  # learning rate
        self.rounds = rounds  # passes over the training set
        self.l2 = l2  # strength of the pull towards zero
        self.weights = np.zeros((0, 0))  # one column per kind
        self.bias = np.zeros(0)
        self.history: list[float] = []  # the loss after every round

    def scores(self, rows) -> np.ndarray:
        return np.column_stack(
            [rows.dot(self.weights[:, k]) for k in range(self.weights.shape[1])]
        ) + self.bias

    def fit(self, rows, kinds, n_kinds: int) -> "Softmax":
        """``kinds`` holds one number per row: 0, 1 ... n_kinds - 1."""
        kinds = np.asarray(kinds, dtype=int)
        n = len(kinds)
        truth = np.zeros((n, n_kinds))
        truth[np.arange(n), kinds] = 1.0
        self.weights = np.zeros((rows.width, n_kinds))
        self.bias = np.zeros(n_kinds)
        self.history = []
        for _ in range(self.rounds):
            p = softmax(self.scores(rows))
            error = p - truth  # the slope of the loss by every score
            slope = np.column_stack([rows.t_dot(error[:, k]) for k in range(n_kinds)]) / n
            self.weights -= self.step * (slope + self.l2 * self.weights)
            self.bias -= self.step * error.mean(axis=0)
            self.history.append(float(-np.log(np.clip(p[np.arange(n), kinds], 1e-12, 1)).mean()))
        return self

    def probabilities(self, rows) -> np.ndarray:
        """One row per message, one column per kind."""
        return softmax(self.scores(rows))

    def settings(self) -> dict:
        return {"step": self.step, "rounds": self.rounds, "l2": self.l2}

    def params(self) -> dict:
        return {"weights": self.weights, "bias": self.bias}

    def set_params(self, params: dict) -> None:
        self.weights = np.asarray(params["weights"], dtype=float)
        self.bias = np.asarray(params["bias"], dtype=float)
