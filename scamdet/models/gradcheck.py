"""Is the backpropagation right? Compare it with slopes measured directly.

For every single weight: move it up and down by a tiny amount, look at how
the loss changes, and compare that measured slope with the one the
backpropagation formulas give. If the formulas are right the two agree to
many decimal places.

    python -m scamdet.models.gradcheck
"""

from __future__ import annotations

import numpy as np

from .neural_net import loss_and_gradients


def measured_gradients(loss, params: dict, tiny: float = 1e-5) -> dict:
    """The slope of ``loss()`` by every number in ``params``, by trying it out."""
    measured = {}
    for name, value in params.items():
        slope = np.zeros_like(value)
        for position in np.ndindex(value.shape):
            kept = value[position]
            value[position] = kept + tiny
            up = loss()
            value[position] = kept - tiny
            down = loss()
            value[position] = kept
            slope[position] = (up - down) / (2 * tiny)
        measured[name] = slope
    return measured


def largest_difference(seed: int = 0, features: int = 7, hidden: int = 5, messages: int = 6) -> float:
    """Largest relative gap between backpropagation and the measured slopes."""
    rng = np.random.default_rng(seed)
    params = {
        "w1": rng.normal(0, 0.5, (features, hidden)),
        "b1": rng.normal(0, 0.5, hidden),
        "w2": rng.normal(0, 0.5, hidden),
        "b2": rng.normal(0, 0.5, 1),
    }
    table = rng.normal(0, 1, (messages, features))
    labels = rng.integers(0, 2, messages).astype(float)
    l2 = 0.01
    _, by_formula = loss_and_gradients(params, table, labels, l2)
    by_trial = measured_gradients(
        lambda: loss_and_gradients(params, table, labels, l2)[0], params
    )
    gap = 0.0
    for name in params:
        a, b = by_formula[name], by_trial[name]
        gap = max(gap, float(np.max(np.abs(a - b) / np.maximum(1e-8, np.abs(a) + np.abs(b)))))
    return gap


if __name__ == "__main__":
    gap = largest_difference()
    print(f"Largest relative gap between backpropagation and measured slopes: {gap:.2e}")
    print("The formulas are right." if gap < 1e-6 else "Something is wrong in the formulas.")
