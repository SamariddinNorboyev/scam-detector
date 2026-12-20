"""A neural network with one hidden layer, by hand.

    hidden = tanh(x W1 + b1)            every hidden unit mixes all features
    p      = sigmoid(hidden . w2 + b2)  the units vote for "scam"

Logistic regression can only add up features. The hidden layer lets the
network use combinations, for example "a link AND a sum of money".

Backpropagation is the chain rule, walked from the answer back to the input:

    d_score  = (p - y) / m                      slope of the loss by the output score
    d_w2     = hidden^T d_score
    d_hidden = d_score * w2 * (1 - hidden^2)    because tanh'(a) = 1 - tanh(a)^2
    d_W1     = x^T d_hidden

gradcheck.py proves these formulas by measuring the same slopes directly.

Training is gradient descent on small batches. After every pass the loss on
the check set is measured, and the weights from the best pass are kept
(early stopping), because a network this size can learn the training
messages by heart.
"""

from __future__ import annotations

import numpy as np

from ..metrics import log_loss, sigmoid


def forward(params: dict, table: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """From a table of feature rows to (hidden layer, probability of scam)."""
    hidden = np.tanh(table @ params["w1"] + params["b1"])
    return hidden, sigmoid(hidden @ params["w2"] + params["b2"][0])


def loss_and_gradients(params: dict, table: np.ndarray, labels: np.ndarray, l2: float):
    """The loss on one batch and its slope by every weight (backpropagation)."""
    m = len(labels)
    hidden, p = forward(params, table)
    loss = log_loss(labels, p) + 0.5 * l2 * (
        np.sum(params["w1"] ** 2) + np.sum(params["w2"] ** 2)
    )
    d_score = (p - labels) / m
    d_hidden = np.outer(d_score, params["w2"]) * (1 - hidden**2)
    gradients = {
        "w1": table.T @ d_hidden + l2 * params["w1"],
        "b1": d_hidden.sum(axis=0),
        "w2": hidden.T @ d_score + l2 * params["w2"],
        "b2": np.array([d_score.sum()]),
    }
    return loss, gradients


class NeuralNet:
    name = "nn"

    def __init__(
        self, hidden: int = 64, step: float = 1.0, rounds: int = 60, batch: int = 32,
        l2: float = 1e-5, patience: int = 6, seed: int = 0,
    ) -> None:
        self.hidden = hidden  # number of hidden units
        self.step = step  # learning rate
        self.rounds = rounds  # most passes over the training set
        self.batch = batch  # messages per update
        self.l2 = l2
        self.patience = patience  # stop after this many passes without improvement
        self.seed = seed
        self._params: dict = {}
        self.history: list[float] = []  # check-set loss after every pass
        self.best_round = 0  # the pass whose weights were kept

    def fit(self, rows, labels, check=None) -> "NeuralNet":
        labels = np.asarray(labels, dtype=float)
        rng = np.random.default_rng(self.seed)
        self._params = {
            # small random numbers, so every unit starts different
            "w1": rng.normal(0.0, 0.1, (rows.width, self.hidden)),
            "b1": np.zeros(self.hidden),
            "w2": rng.normal(0.0, 1.0 / np.sqrt(self.hidden), self.hidden),
            "b2": np.zeros(1),
        }
        self.history = []
        best, best_loss, waited = None, np.inf, 0
        for _ in range(self.rounds):
            order = rng.permutation(len(labels))
            for at in range(0, len(order), self.batch):
                chosen = order[at : at + self.batch]
                table = rows.take(chosen).dense()
                _, gradients = loss_and_gradients(self._params, table, labels[chosen], self.l2)
                for name in self._params:
                    self._params[name] -= self.step * gradients[name]
            if check is None:
                continue
            check_rows, check_labels = check
            check_loss = log_loss(np.asarray(check_labels, dtype=float), self.probability(check_rows))
            self.history.append(check_loss)
            if check_loss < best_loss - 1e-4:
                best = {name: value.copy() for name, value in self._params.items()}
                best_loss, waited = check_loss, 0
                self.best_round = len(self.history)
            else:
                waited += 1
                if waited >= self.patience:
                    break
        if best is not None:
            self._params = best
        return self

    def probability(self, rows) -> np.ndarray:
        out = np.zeros(len(rows))
        for at in range(0, len(rows), 256):  # in parts, to keep memory small
            part = np.arange(at, min(at + 256, len(rows)))
            out[part] = forward(self._params, rows.take(part).dense())[1]
        return out

    def settings(self) -> dict:
        return {
            "hidden": self.hidden, "step": self.step, "rounds": self.rounds,
            "batch": self.batch, "l2": self.l2, "patience": self.patience, "seed": self.seed,
        }

    def params(self) -> dict:
        return dict(self._params)

    def set_params(self, params: dict) -> None:
        self._params = {name: np.asarray(value, dtype=float) for name, value in params.items()}
        self.hidden = len(self._params["b1"])
