"""Three own models vote.

Naive Bayes, logistic regression and the network read the same features and
each gives its chance of scam. The answer is the average of the three:

    p = (p_naive_bayes + p_logistic + p_network) / 3

The three make different mistakes: Naive Bayes is quick to shout, logistic
regression is careful, the network sees combinations. An average is wrong
only when most of them are wrong together.

Nothing new is learnt here. Each member is trained exactly as it is on its own.
"""

from __future__ import annotations

import numpy as np

from .logistic import LogisticRegression
from .naive_bayes import NaiveBayes
from .neural_net import NeuralNet


class Ensemble:
    name = "mix"

    def __init__(self, nb: dict | None = None, lr: dict | None = None, nn: dict | None = None) -> None:
        """Each argument holds the settings of one member, as its ``settings()`` gives them."""
        self.members = [
            NaiveBayes(**(nb or {})), LogisticRegression(**(lr or {})), NeuralNet(**(nn or {})),
        ]

    def fit(self, rows, labels, check=None) -> "Ensemble":
        for member in self.members:
            member.fit(rows, labels, check=check)
        return self

    def member_probabilities(self, rows) -> dict:
        """What each member says, by its name: used to show the vote."""
        return {member.name: member.probability(rows) for member in self.members}

    def probability(self, rows) -> np.ndarray:
        return np.mean([member.probability(rows) for member in self.members], axis=0)

    def without_check(self) -> "Ensemble":
        """A fresh copy for training with no check set: the network runs the passes it needed here."""
        settings = self.settings()
        settings["nn"]["rounds"] = max(self.members[2].best_round, 1)
        return Ensemble(**settings)

    def settings(self) -> dict:
        return {member.name: member.settings() for member in self.members}

    def params(self) -> dict:
        return {
            f"{member.name}_{name}": value
            for member in self.members for name, value in member.params().items()
        }

    def set_params(self, params: dict) -> None:
        for member in self.members:
            start = member.name + "_"
            member.set_params(
                {name[len(start):]: value for name, value in params.items() if name.startswith(start)}
            )
