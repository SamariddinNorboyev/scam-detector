"""The models. Each one is written by hand with NumPy only.

Every model that answers "scam or not" has the same three methods:

    fit(rows, labels, check=None)   learn from training messages
    probability(rows)               chance of scam for every row, 0..1
    params() / set_params(...)      its numbers, for saving and loading

Softmax answers a different question (which kind of scam) and has
probabilities(rows) instead: one chance per kind.
"""

from .ensemble import Ensemble
from .logistic import LogisticRegression
from .naive_bayes import NaiveBayes
from .neural_net import NeuralNet
from .softmax import Softmax

MODELS = {"nb": NaiveBayes, "lr": LogisticRegression, "nn": NeuralNet, "mix": Ensemble}

__all__ = ["MODELS", "Ensemble", "LogisticRegression", "NaiveBayes", "NeuralNet", "Softmax"]
