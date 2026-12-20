"""Logistic regression, by hand.

Every feature gets one weight. A message's score is the sum of its feature
values times their weights, plus a bias. The sigmoid turns the score into a
probability:

    p = sigmoid(x . w + b)

Training is gradient descent on the cross-entropy loss. Its slope is short:

    d loss / d w = x^T (p - y) / n  +  l2 * w
    d loss / d b = mean(p - y)

so each round moves the weights a step against the slope. The l2 term pulls
weights towards zero, which keeps the model from learning the training
messages by heart.

Why the step can be as large as 4: every row has length 1, so the loss can
never curve more than 0.25, and gradient descent is stable for any step
below 2 / 0.25 = 8.
"""

from __future__ import annotations

import numpy as np

from ..metrics import log_loss, sigmoid


class LogisticRegression:
    name = "lr"

    def __init__(self, step: float = 4.0, rounds: int = 400, l2: float = 1e-4) -> None:
        self.step = step  # learning rate
        self.rounds = rounds  # passes over the training set
        self.l2 = l2  # strength of the pull towards zero
        self.weights = np.zeros(0)
        self.bias = 0.0
        self.history: list[float] = []  # the loss after every round

    def fit(self, rows, labels, check=None) -> "LogisticRegression":
        labels = np.asarray(labels, dtype=float)
        n = len(labels)
        self.weights = np.zeros(rows.width)
        self.bias = 0.0
        self.history = []
        for _ in range(self.rounds):
            p = sigmoid(rows.dot(self.weights) + self.bias)
            error = p - labels  # the slope of the loss by the score
            self.weights -= self.step * (rows.t_dot(error) / n + self.l2 * self.weights)
            self.bias -= self.step * float(error.mean())
            self.history.append(log_loss(labels, p))
        return self

    def probability(self, rows) -> np.ndarray:
        return sigmoid(rows.dot(self.weights) + self.bias)

    def settings(self) -> dict:
        return {"step": self.step, "rounds": self.rounds, "l2": self.l2}

    def params(self) -> dict:
        return {"weights": self.weights, "bias": np.array([self.bias])}

    def set_params(self, params: dict) -> None:
        self.weights = np.asarray(params["weights"], dtype=float)
        self.bias = float(np.asarray(params["bias"]).ravel()[0])
