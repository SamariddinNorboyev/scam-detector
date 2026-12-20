"""The charts for the report. Matplotlib is used only in this file.

One colour for the data, dark grey for text, light grey for the grid.
Every chart shows one series, so the title says what is plotted and there is
no legend.
"""

from __future__ import annotations

from pathlib import Path

INK, SOFT_INK, GRID, SERIES = "#191919", "#666666", "#e6e6e6", "#257de0"


def _pyplot():
    import matplotlib

    matplotlib.use("Agg")  # draw to files, no window needed
    import matplotlib.pyplot as plt

    return plt


def _style(ax, title: str, note: str) -> None:
    """Quiet axes, the title on the left and, under it, a note that travels with the picture."""
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=SOFT_INK, length=0, labelsize=9)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", color=INK, fontsize=11, fontweight="bold", pad=26 if note else 12)
    if note:
        ax.text(0, 1.0, note, transform=ax.transAxes, va="bottom", ha="left", color=INK, fontsize=9)


def bar_chart(
    path: Path, names: list[str], values: list[float], title: str, x_label: str,
    note: str = "", width: float = 7.6,
) -> None:
    """Horizontal bars from 0 to 1, one per name, with the value at the tip."""
    plt = _pyplot()
    fig, ax = plt.subplots(figsize=(width, 0.4 * len(names) + 1.6), dpi=160)
    positions = list(range(len(names)))[::-1]  # the first name on top
    ax.barh(positions, values, height=0.36, color=SERIES)
    for position, value in zip(positions, values):
        ax.text(value + 0.012, position, f"{value:.2f}", va="center", ha="left", color=INK, fontsize=9)
    ax.set_yticks(positions, names)
    for label in ax.get_yticklabels():
        label.set_color(INK)
    ax.set_xlim(0, 1.1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_xlabel(x_label, color=SOFT_INK, fontsize=9)
    _style(ax, title, note)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def line_chart(
    path: Path, xs: list[float], ys: list[float], title: str, x_label: str, y_label: str,
    note: str = "",
) -> None:
    """One line from left to right, with the last value written at its end."""
    plt = _pyplot()
    fig, ax = plt.subplots(figsize=(7.6, 3.6), dpi=160)
    ax.plot(xs, ys, color=SERIES, linewidth=2, marker="o", markersize=6)
    ax.annotate(
        f"{ys[-1]:.2f}", (xs[-1], ys[-1]), textcoords="offset points", xytext=(8, 0),
        va="center", color=INK, fontsize=9,
    )
    ax.set_ylim(0, 1.05)
    ax.set_xlim(0, max(xs) * 1.08)
    ax.set_xticks(xs)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_xlabel(x_label, color=SOFT_INK, fontsize=9)
    ax.set_ylabel(y_label, color=SOFT_INK, fontsize=9)
    _style(ax, title, note)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
