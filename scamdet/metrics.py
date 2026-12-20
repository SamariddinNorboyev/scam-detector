"""The measures, written by hand.

    precision = of the messages we called scam, how many were scam
    recall    = of the real scam messages, how many we caught
    F1        = 2 * precision * recall / (precision + recall)

F1 for the scam class is the main measure. Accuracy is shown too, but with two
normal messages for every scam, answering "normal" every time already scores
about 67%.
"""

from __future__ import annotations

import numpy as np


def sigmoid(score: np.ndarray) -> np.ndarray:
    """Squeeze any number into 0..1. Clipped so that exp() cannot overflow."""
    return 1.0 / (1.0 + np.exp(-np.clip(score, -35.0, 35.0)))


def log_loss(truth: np.ndarray, probability: np.ndarray) -> float:
    """Cross-entropy: small when the right answers got high probability."""
    p = np.clip(probability, 1e-12, 1 - 1e-12)
    return float(-np.mean(truth * np.log(p) + (1 - truth) * np.log(1 - p)))


def confusion(truth, said) -> tuple[int, int, int, int]:
    """(caught scam, false alarms, missed scam, normal left alone)."""
    truth, said = np.asarray(truth).astype(bool), np.asarray(said).astype(bool)
    return (
        int(np.sum(truth & said)), int(np.sum(~truth & said)),
        int(np.sum(truth & ~said)), int(np.sum(~truth & ~said)),
    )


def scores(truth, probability, threshold: float = 0.5) -> dict:
    """All measures for one model on one set of messages."""
    tp, fp, fn, tn = confusion(truth, np.asarray(probability) >= threshold)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    total = tp + fp + fn + tn
    return {
        "precision": precision, "recall": recall, "f1": f1,
        "accuracy": (tp + tn) / total if total else 0.0,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


_STEPS = [round(0.05 * i, 2) for i in range(1, 20)]  # 0.05, 0.10, ... 0.95


def app_thresholds(truth, probability) -> dict:
    """The three numbers the app uses, chosen on the check set.

    scam   from here the answer is "scam": the step with the best F1, kept
           between 0.30 and 0.70
    unsure from here to ``scam`` the answer is "not sure"
    group  the group guard speaks only from here: the first step where at
           least 97% of its warnings on the check set were right, never
           below 0.80
    """
    best = max(_STEPS, key=lambda step: (scores(truth, probability, step)["f1"], -abs(step - 0.5)))
    scam = min(max(best, 0.30), 0.70)
    group = 0.95
    for step in _STEPS:
        result = scores(truth, probability, step)
        if step >= max(0.80, scam + 0.10) and result["tp"] and result["precision"] >= 0.97:
            group = step
            break
    return {"scam": scam, "unsure": round(max(scam - 0.20, 0.10), 2), "group": group}
