"""Train and compare every approach, pick the best one and save it.

    python -m scamdet.train            on your collected messages (data/raw/messages.csv)
    python -m scamdet.train --sample   on made-up messages, to try the code
    python -m scamdet.train --quick    skip cross-validation and the learning curve
    python -m scamdet.train --sample --public   also try experiments 7 and 8 on the sample
    python -m scamdet.train --stand-in  no messages of your own yet: on the public sets and the
                                        made-up messages together, saved as the bot's model

It writes
    results/table.md               the comparison table, why the winner won, the kind-of-scam
                                   model and the hidden-words test
    results/log.csv                every single training run
    results/data_summary.md        what the data is
    results/cleaning_examples.md   every cleaning step, before and after
    results/errors.md              every wrong answer on the test set
    results/*.png                  three charts
    models/model.npz               the chosen model, loaded by the bot

With --sample everything goes to results/sample/ and models/sample_model.npz.
With --stand-in the results go to results/stand-in/ and the model to models/model.npz. That
model is marked: it has seen no collected message, and the bot says so under every answer.

How a winner is chosen: every approach is trained on the training set and
measured on the check set. The best F1 on the check set wins, and within one
point the simpler approach wins. The test set is used for nothing except the
numbers in the table.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import numpy as np

from . import data
from .attack import disguise
from .collect.storage import SCAM_TYPES
from .config import ROOT
from .features import Vectorizer
from .metrics import app_thresholds, scores
from .models import Ensemble, LogisticRegression, NaiveBayes, NeuralNet, Softmax
from .models.baseline import KEYWORDS, AlwaysNormal, KeywordRules
from .models.gradcheck import largest_difference
from .predict import MODEL_PATH, SAMPLE_MODEL_PATH, Detector, save_model, trained_on_text
from .sample import CLEANING_EXAMPLES
from .text import STEPS, clean, trace

RESULTS = ROOT / "results"
PUBLIC_PART = "Public sets (training only)"
MIN_PER_CLASS = 30  # fewer scam or normal messages than this cannot be split sensibly
WITHIN = 0.01  # "within one point": the simpler approach wins inside this gap
MIN_KINDS = 20  # fewer scam messages with a kind than this: no kind-of-scam model


def texts(part) -> list[str]:
    return [example.text for example in part]


def labels(part) -> np.ndarray:
    return np.array([example.label for example in part], dtype=float)


@dataclass
class Row:
    """One line of the comparison table."""

    number: str
    approach: str
    changed: str
    check: dict | None = None  # measures on the check set
    test: dict | None = None  # measures on the test set
    cv: tuple[float, float] | None = None  # 5-fold F1: mean and spread
    settings: dict = field(default_factory=dict)
    note: str = ""
    selectable: bool = False  # may this row become the final model?
    selected: bool = False
    # kept so the winner can be saved and studied
    vectorizer: Vectorizer | None = None
    model: object = None
    recipe: tuple | None = None  # (make_model, features_args, training examples)


class Bench:
    """The data parts and the log that all experiments share."""

    def __init__(self, train, check, test, public, seed: int, quick: bool,
                 no_public: str = "public sets not downloaded", stand_in: bool = False) -> None:
        self.train, self.check, self.test, self.public = train, check, test, public
        self.seed, self.quick, self.no_public, self.stand_in = seed, quick, no_public, stand_in
        self.log: list[dict] = []
        self._tables: dict = {}

    def tables(self, train, features_args: dict):
        """Vocabulary learnt on ``train`` and the three sets as feature rows (cached)."""
        key = (id(train), tuple(sorted(features_args.items())))
        if key not in self._tables:
            vectorizer = Vectorizer(**features_args).fit(texts(train))
            self._tables[key] = (
                vectorizer,
                vectorizer.transform(texts(train)),
                vectorizer.transform(texts(self.check)),
                vectorizer.transform(texts(self.test)),
            )
        return self._tables[key]

    def attempt(self, number: str, make_model, features_args: dict, train) -> dict:
        """Train one model and measure it on the check set. Every attempt is logged."""
        vectorizer, x_train, x_check, x_test = self.tables(train, features_args)
        started = time.perf_counter()
        model = make_model().fit(x_train, labels(train), check=(x_check, labels(self.check)))
        seconds = time.perf_counter() - started
        check = scores(labels(self.check), model.probability(x_check))
        self.log.append({
            "row": number, "model": model.name, "features": features_args["kind"],
            "latin": features_args.get("latin", True),
            "vocabulary_limit": features_args.get("max_features", 20000),
            "vocabulary_size": len(vectorizer.vocabulary),
            "settings": json.dumps(model.settings()), "train_messages": len(train),
            "check_f1": round(check["f1"], 4), "check_precision": round(check["precision"], 4),
            "check_recall": round(check["recall"], 4), "seconds": round(seconds, 2),
        })
        return {"vectorizer": vectorizer, "model": model, "check": check, "x_test": x_test,
                "make_model": make_model, "features": features_args}

    def best_of(
        self, number: str, approach: str, changed: str, choices: list[tuple], train=None,
        selectable: bool = True, with_cv: bool = True,
    ) -> Row:
        """Try every (make_model, features_args) choice, keep the best on the check set."""
        train = self.train if train is None else train
        tried = [self.attempt(number, make, args, train) for make, args in choices]
        best = max(tried, key=lambda one: one["check"]["f1"])  # the first wins a tie
        row = Row(
            number, approach, changed, check=best["check"],
            test=scores(labels(self.test), best["model"].probability(best["x_test"])),
            settings={**best["model"].settings(), "vocabulary": len(best["vectorizer"].vocabulary)},
            selectable=selectable, vectorizer=best["vectorizer"], model=best["model"],
            recipe=(best["make_model"], best["features"], train),
        )
        if with_cv and not self.quick:
            row.cv = self.cross_validate(best["make_model"], best["features"], best["model"])
        return row

    def cross_validate(self, make_model, features_args: dict, fitted) -> tuple[float, float]:
        """F1 on five held-out parts of the training and check sets together."""
        make = make_model
        if isinstance(fitted, NeuralNet):  # no check set inside a fold: use the pass count it found
            settings = {**fitted.settings(), "rounds": max(fitted.best_round, 1)}
            make = lambda: NeuralNet(**settings)  # noqa: E731
        elif isinstance(fitted, Ensemble):
            make = fitted.without_check
        found = []
        for fold_train, held_out in data.folds(self.train + self.check, 5, self.seed):
            vectorizer = Vectorizer(**features_args).fit(texts(fold_train))
            model = make().fit(vectorizer.transform(texts(fold_train)), labels(fold_train))
            said = model.probability(vectorizer.transform(texts(held_out)))
            found.append(scores(labels(held_out), said)["f1"])
        return float(np.mean(found)), float(np.std(found))


# --- the experiments ----------------------------------------------------------------


def run_experiments(bench: Bench) -> list[Row]:
    rows = []
    clean_check = [clean(t) for t in texts(bench.check)]
    clean_test = [clean(t) for t in texts(bench.test)]
    for number, approach, changed, baseline in (
        ("1", 'Always "normal"', "", AlwaysNormal()),
        ("2", "Keyword rules", f"Hand-written list of {len(KEYWORDS)} signs", KeywordRules()),
    ):
        rows.append(Row(
            number, approach, changed,
            check=scores(labels(bench.check), baseline.probability(clean_check)),
            test=scores(labels(bench.test), baseline.probability(clean_test)),
        ))

    words = {"kind": "words", "latin": True, "max_features": 20000}
    row3 = bench.best_of("3", "Naive Bayes (own)", "Words", [
        (lambda s=s: NaiveBayes(smoothing=s), words) for s in (0.1, 0.5, 1.0)
    ])
    rows.append(row3)
    rows.append(bench.best_of("4", "Logistic regression (own)", "Words", [
        (lambda l2=l2: LogisticRegression(l2=l2), words) for l2 in (1e-5, 1e-4, 1e-3)
    ]))
    row5 = bench.best_of("5", "Logistic regression (own)", "Letter pieces, 3 to 5 letters", [
        (lambda l2=l2: LogisticRegression(l2=l2), {"kind": "pieces", "latin": True, "max_features": size})
        for size in (5000, 20000) for l2 in (1e-5, 1e-4, 1e-3)
    ])
    rows.append(row5)
    make5, pieces, _ = row5.recipe

    rows.append(bench.best_of(
        "6", "Logistic regression (own)", "As 5, without the Cyrillic-to-Latin step",
        [(make5, {**pieces, "latin": False})], with_cv=False,
    ))

    # in a stand-in run half of the data already comes from the public sets: 7 and 8 take the rest
    only_public, added = (
        ("As 5, trained only on the rest of the public sets", "As 5, the rest of the public sets added")
        if bench.stand_in else
        ("As 5, trained only on the public sets", "As 5, public sets added to our messages")
    )
    if bench.public:
        rows.append(bench.best_of(
            "7", "Logistic regression (own)", only_public,
            [(make5, pieces)], train=bench.public, selectable=False, with_cv=False,
        ))
        rows.append(bench.best_of(
            "8", "Logistic regression (own)", added,
            [(make5, pieces)], train=bench.train + bench.public, with_cv=False,
        ))
    else:
        missing = bench.no_public
        rows.append(Row("7", "Logistic regression (own)", only_public, note=missing))
        rows.append(Row("8", "Logistic regression (own)", added, note=missing))

    networks = [
        bench.best_of(
            f"9{letter}", "Neural network (own)", f"Letter pieces, {hidden} hidden units",
            [(lambda h=hidden: NeuralNet(hidden=h, seed=bench.seed), pieces)], with_cv=False,
        )
        for letter, hidden in zip("abc", (32, 64, 128))
    ]
    if not bench.quick:  # cross-validate only the best network: it is the slow one
        best = max(networks, key=lambda row: row.check["f1"])
        best.cv = bench.cross_validate(best.recipe[0], best.recipe[1], best.model)
    rows += networks

    rows.append(library_row(bench, row5))

    # everything together: the words of 4, the letter pieces of 5 and how the message is written
    both = {"kind": "both", "latin": True, "max_features": 20000, "signs": True}
    row11 = bench.best_of(
        "11", "Logistic regression (own)",
        "Words (as 4) and letter pieces (as 5) weighted equally, plus style signs",
        [(lambda l2=l2: LogisticRegression(l2=l2), both) for l2 in (1e-5, 1e-4, 1e-3)],
    )
    rows.append(row11)
    # each member votes with the settings that won its own row
    best_network = max(networks, key=lambda row: row.check["f1"])
    members = {
        "nb": row3.model.settings(), "lr": row11.model.settings(),
        "nn": best_network.model.settings(),
    }
    rows.append(bench.best_of(
        "12", "Three own models voting",
        "Naive Bayes, logistic regression and network on the features of 11, answers averaged",
        [(lambda: Ensemble(**members), both)],
    ))
    return rows


def library_row(bench: Bench, row5: Row) -> Row:
    """Row 10: scikit-learn's logistic regression on our features. Comparison only."""
    row = Row("10", "Logistic regression (scikit-learn)", "Same features as 5, library code")
    try:
        from scipy.sparse import csr_matrix
        from sklearn.linear_model import LogisticRegression as LibraryLR
    except ImportError:
        row.note = "scikit-learn is not installed (pip install -r requirements-train.txt)"
        return row
    _, features_args, train = row5.recipe
    _, x_train, x_check, x_test = bench.tables(train, features_args)

    def as_library(rows):
        return csr_matrix((rows.values, rows.cols, rows.start), shape=(len(rows), rows.width))

    # same loss as ours: C = 1 / (l2 * n)
    library = LibraryLR(C=1.0 / (row5.model.l2 * len(train)), max_iter=5000)
    library.fit(as_library(x_train), labels(train))
    row.check = scores(labels(bench.check), library.predict_proba(as_library(x_check))[:, 1])
    row.test = scores(labels(bench.test), library.predict_proba(as_library(x_test))[:, 1])
    row.note = "comparison only, never selected"
    return row


def choose(rows: list[Row]) -> Row:
    """Best F1 on the check set. Within one point, the earlier (simpler) row wins."""
    candidates = [row for row in rows if row.selectable and row.check]
    best = max(row.check["f1"] for row in candidates)
    winner = next(row for row in candidates if row.check["f1"] >= best - WITHIN)
    winner.selected = True
    return winner


# --- studies of the winner ------------------------------------------------------------


def learning_curve(bench: Bench, winner: Row) -> list[tuple[int, float]]:
    """F1 on the check set when training on a fifth, two fifths ... of our own messages.

    If the winner was also trained on the public sets, those stay in every
    point: the chart shows what the collected messages add.
    """
    make_model, features_args, train = winner.recipe
    always = [e for e in train if e.source.startswith("public:")]
    by_group: dict = {}
    for example in train:
        if not example.source.startswith("public:"):
            by_group.setdefault(example.group, []).append(example)
    groups = list(by_group.values())
    np.random.default_rng(bench.seed).shuffle(groups)
    points = []
    for share in (0.2, 0.4, 0.6, 0.8, 1.0):
        own = [e for group in groups[: max(2, round(share * len(groups)))] for e in group]
        part = always + own
        if len({e.label for e in part}) < 2:
            continue
        vectorizer = Vectorizer(**features_args).fit(texts(part))
        x_check = vectorizer.transform(texts(bench.check))
        model = make_model().fit(vectorizer.transform(texts(part)), labels(part), check=(x_check, labels(bench.check)))
        points.append((len(own), scores(labels(bench.check), model.probability(x_check))["f1"]))
    return points


def recall_by_type(bench: Bench, winner: Row) -> list[tuple[str, int, float]]:
    """For each scam type in the check and test sets: how many, and the share caught."""
    scam = [e for e in bench.check + bench.test if e.label == 1]
    if not scam:
        return []
    said = winner.model.probability(winner.vectorizer.transform(texts(scam))) >= 0.5
    found = []
    for kind in sorted({e.scam_type or "not given" for e in scam}):
        hits = [bool(s) for e, s in zip(scam, said) if (e.scam_type or "not given") == kind]
        found.append((kind, len(hits), sum(hits) / len(hits)))
    return found


def train_kind_model(bench: Bench, winner: Row):
    """A second model that names the kind of a scam. Returns (model, facts) or (None, {}).

    It reads the same features as the winner and learns only from scam messages
    of the winner's training set that carry a kind. Public sets carry none.
    """
    typed = [e for e in winner.recipe[2] if e.label == 1 and e.scam_type in SCAM_TYPES]
    kinds = sorted({e.scam_type for e in typed})
    if len(typed) < MIN_KINDS or len(kinds) < 2:
        return None, {}
    number = {kind: i for i, kind in enumerate(kinds)}
    model = Softmax().fit(
        winner.vectorizer.transform(texts(typed)),
        np.array([number[e.scam_type] for e in typed]), len(kinds),
    )
    held = [e for e in bench.check + bench.test if e.label == 1 and e.scam_type in number]
    facts = {"kinds": kinds, "trained_on": len(typed), "held": len(held), "right": 0,
             "most_common": 0, "by_kind": []}
    if held:
        said = model.probabilities(winner.vectorizer.transform(texts(held))).argmax(axis=1)
        hits = [kinds[i] == e.scam_type for i, e in zip(said, held)]
        common = max(kinds, key=lambda kind: sum(e.scam_type == kind for e in typed))
        facts["right"] = int(sum(hits))
        facts["most_common"] = sum(e.scam_type == common for e in held)
        facts["by_kind"] = [
            (kind, sum(e.scam_type == kind for e in held),
             sum(hit for hit, e in zip(hits, held) if e.scam_type == kind))
            for kind in kinds
        ]
    return model, facts


def hidden_words_test(bench: Bench, winner: Row) -> dict:
    """Scam messages of the test set, rewritten with hiding tricks: how many are still caught?

    The winner is trained twice, with and without the cleaning step that undoes
    the tricks. Both read the same messages, as sent and disguised (attack.py).
    """
    scam = [e for e in bench.test if e.label == 1]
    rng = random.Random(bench.seed)
    half = [disguise(e.text, rng, share=0.5) for e in scam]
    every = [disguise(e.text, rng, share=1.0) for e in scam]
    make_model, features_args, train = winner.recipe
    found = {"scam": len(scam)}
    for name, tricks in (("without", False), ("with", True)):
        if tricks == winner.vectorizer.tricks:
            vectorizer, model = winner.vectorizer, winner.model
        else:
            vectorizer = Vectorizer(**{**features_args, "tricks": tricks}).fit(texts(train))
            x_check = vectorizer.transform(texts(bench.check))
            model = make_model().fit(
                vectorizer.transform(texts(train)), labels(train), check=(x_check, labels(bench.check))
            )
        found[name] = {
            key: int((model.probability(vectorizer.transform(messages)) >= 0.5).sum())
            for key, messages in (("as_sent", texts(scam)), ("half", half), ("every", every))
        }
    return found


# --- writing the results -----------------------------------------------------------------


def _short(path: Path) -> str:
    """A path as it is shown: from the project folder when it lies inside it."""
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def _number(value, digits: int = 2) -> str:
    return "–" if value is None else f"{value:.{digits}f}"


def _cell(text: str, limit: int = 300) -> str:
    """Make a message safe for a table cell."""
    text = " ".join(text.split()).replace("|", "\\|")
    return text if len(text) <= limit else text[:limit] + "…"


def model_size(row: Row) -> int:
    return int(sum(np.asarray(value).size for value in row.model.params().values()))


def write_table(out: Path, rows: list[Row], winner: Row, info: dict) -> None:
    lines = ["# Results", ""]
    if info.get("stand_in"):
        lines += ["**STAND-IN DATA. The team collected none of these messages: about half are made up and "
                  "half come from public sets made by other people. The numbers compare the approaches on "
                  "that data. They say nothing about real messages.**", ""]
    elif info["sample"]:
        lines += ["**SAMPLE DATA. These messages are made up. The numbers below show that the code "
                  "runs, nothing more. They are not a result of the project.**", ""]
    lines += [
        f"Made by `{info['command']}` on {info['trained_at']}. Seed {info['seed']}.", "",
        "## Comparison", "",
        "| # | Approach | What changed | Check F1 | Test F1 | Test precision | Test recall | "
        "Test accuracy | 5-fold F1 | Selected |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        check, test = row.check or {}, row.test or {}
        cv = f"{row.cv[0]:.2f} ± {row.cv[1]:.2f}" if row.cv else "–"
        lines.append(
            f"| {row.number} | {row.approach} | {row.changed or '–'} | {_number(check.get('f1'))} | "
            f"{_number(test.get('f1'))} | {_number(test.get('precision'))} | "
            f"{_number(test.get('recall'))} | {_number(test.get('accuracy'))} | {cv} | "
            f"{'✔' if row.selected else ''} |"
        )
    notes = [f"- Row {row.number}: {row.note}." for row in rows if row.note]
    lines += [
        "",
        "- F1, precision and recall are for the scam class, at the 0.5 line.",
        f"- Every row is measured on the same {len(info['test_labels'])} test messages "
        f"({int(sum(info['test_labels']))} scam). The check set has {info['check_size']} messages.",
        "- The winner is chosen on the check set only. The test set decides nothing.",
        "- 5-fold F1: the same approach trained five times, each time measured on a fifth of the "
        "training and check messages it did not see. Mean ± spread.",
        *notes, "",
        "## Why this one", "",
        info["why"], "",
        "## The final model in the app", "",
        f"- Row {winner.number}: {winner.approach}, {winner.changed.lower() or 'no change'}.",
        f"- It learnt from {trained_on_text(info['trained_on'])}.",
        f"- Settings: `{json.dumps(winner.settings)}`. It holds {model_size(winner):,} numbers.",
        f"- The app says \"scam\" from {info['thresholds']['scam']:.2f}, \"not sure\" from "
        f"{info['thresholds']['unsure']:.2f}, and the group guard speaks from "
        f"{info['thresholds']['group']:.2f}. These lines were chosen on the check set.",
        f"- On the test set at the app's scam line: precision {info['app_test']['precision']:.2f}, "
        f"recall {info['app_test']['recall']:.2f}, F1 {info['app_test']['f1']:.2f} "
        f"({info['app_test']['fp']} false alarms, {info['app_test']['fn']} missed).",
        *[f"- The same on the {name} alone ({part['n']} of the test messages): precision "
          f"{part['precision']:.2f}, recall {part['recall']:.2f}, F1 {part['f1']:.2f}."
          for name, part in info.get("test_by_source", {}).items()],
        f"- Gradient check of the network's backpropagation: largest gap {info['gradient_gap']:.1e}.", "",
    ]
    lines += kind_lines(info["kinds"]) + hidden_lines(info["hidden"])
    if info["charts"]:
        lines += ["## Charts", ""] + [f"![{name}]({name})" for name in info["charts"]] + [""]
    (out / "table.md").write_text("\n".join(lines), encoding="utf-8")


def kind_lines(facts: dict) -> list[str]:
    lines = ["## What kind of scam", ""]
    if not facts:
        return lines + [
            f"No second model: it needs at least {MIN_KINDS} scam messages with a kind, "
            "of two kinds or more, in the training set.", "",
        ]
    lines += [
        "After the first model says \"scam\", a second model of our own (softmax regression, "
        "`scamdet/models/softmax.py`) names the kind, so the bot can give advice that fits. "
        f"It learnt from the {facts['trained_on']} scam messages of the training set that carry a kind.", "",
    ]
    if facts["held"]:
        lines += [
            f"On the {facts['held']} scam messages of the check and test sets it named the right "
            f"kind for {facts['right']} ({facts['right'] / facts['held']:.0%}). Always naming the most "
            f"common kind would be right for {facts['most_common']} "
            f"({facts['most_common'] / facts['held']:.0%}).", "",
            "| Kind | Messages | Named right |", "|---|---|---|",
        ]
        lines += [f"| {kind} | {n} | {right} |" for kind, n, right in facts["by_kind"]]
        lines.append("")
    return lines


def hidden_lines(found: dict) -> list[str]:
    n = found["scam"]
    return [
        "## Hidden words", "",
        "Scammers change how a word is written so that a filter no longer knows it: `b0nus`, "
        "`k a r t a`, a Cyrillic \"о\" inside a Latin word. `scamdet/attack.py` rewrites the "
        f"{n} scam messages of the test set that way: once about half of the longer words in "
        "each, once every longer word. The final model is trained twice: with and without the "
        "cleaning step that undoes the tricks.", "",
        "| The model reads the text | Caught as sent | Half of the words disguised | "
        "Every word disguised |", "|---|---|---|---|",
        *(
            f"| {name} | {found[key]['as_sent']} of {n} | {found[key]['half']} of {n} | "
            f"{found[key]['every']} of {n} |"
            for key, name in (("without", "without the step that undoes the tricks"),
                              ("with", "with it (the final model)"))
        ), "",
        "The disguise is our own and the step was written against these four tricks. The table "
        "shows that the step does its job, not that every trick of a real scammer is covered.", "",
    ]


def why_text(rows: list[Row], winner: Row) -> str:
    candidates = [row for row in rows if row.selectable and row.check]
    best = max(candidates, key=lambda row: row.check["f1"])
    text = (
        f"Row {winner.number} ({winner.approach}, {winner.changed.lower()}) is the final model. "
        f"Its F1 on the check set is {winner.check['f1']:.2f}."
    )
    if best is not winner:
        text += (
            f" Row {best.number} scored {best.check['f1']:.2f}, which is within one point, so the "
            f"simpler approach was kept: it holds {model_size(winner):,} numbers against "
            f"{model_size(best):,}."
        )
    else:
        text += " No other row that may be selected scored higher."
    floor = next(row for row in rows if row.number == "2")
    text += (
        f" The hand-written keyword rules reach {floor.check['f1']:.2f} on the same messages, "
        "which is what a model has to beat to be worth having."
    )
    return text


def write_log(out: Path, log: list[dict]) -> None:
    with (out / "log.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(log[0]))
        writer.writeheader()
        writer.writerows(log)


def write_data_summary(out: Path, parts: dict, info: dict) -> None:
    lines = ["# Data summary", ""]
    if info.get("stand_in"):
        lines += ["**STAND-IN DATA: made-up messages and messages from public sets. None was collected "
                  "by the team.**", ""]
    elif info["sample"]:
        lines += ["**SAMPLE DATA: made-up messages, not collected ones.**", ""]
    lines += ["| Set | Messages | Scam | Normal | Groups |", "|---|---|---|---|---|"]
    for name, part in parts.items():
        s = data.summary(part)
        groups = "–" if name == PUBLIC_PART else s["groups"]  # public messages are not grouped
        lines.append(f"| {name} | {s['total']} | {s['scam']} | {s['normal']} | {groups} |")
    whole = data.summary(parts["Training"] + parts["Check"] + parts["Test"])
    lines += [
        "",
        "A group is a set of near-identical messages. A group never sits in two sets.", "",
        f"- Languages: {_counts(whole['by_lang'])}",
        f"- Scam types: {_counts(whole['by_type'])}",
    ]
    if len(whole["by_source"]) > 1:
        lines.append(f"- Where they come from: {_counts(whole['by_source'])}")
    if not info["sample"]:
        lines.append(f"- Messages with two or more labels: {whole['two_labels']} of {whole['total']}")
    if info["left_out"]:
        lines.append(f"- Left out of training: {_counts(info['left_out'])}")
    agreed = info["agreement"]
    if agreed.get("pairs"):
        lines.append(
            f"- Two people labelled {agreed['pairs']} messages. They agreed on "
            f"{agreed['agreed']:.0%}. Cohen's kappa: {agreed['kappa']:.2f}."
        )
    elif not info["sample"]:
        lines.append("- Agreement between two labellers: no message has two labels yet.")
    if parts.get(PUBLIC_PART):
        by_source = data.summary(parts[PUBLIC_PART])["by_source"]
        used = ("These are the ones left over after the mix above took its half. They are used for "
                "training in rows 7 and 8 only." if info.get("stand_in") else
                "They are used for training in rows 7 and 8 only, never for checking or testing.")
        lines.append(
            f"- Public sets: {_counts({name.removeprefix('public:'): n for name, n in by_source.items()})}. "
            f"Made by other people, each different message counted once. {used}"
        )
    (out / "data_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _counts(counts: dict) -> str:
    return ", ".join(f"{name} {n}" for name, n in sorted(counts.items(), key=lambda kv: -kv[1])) or "none"


def write_cleaning_examples(out: Path, train, sample: bool) -> None:
    what = {"original": "As it was sent", "mask": "Personal data and links become tags"}
    what.update({name: description for name, description, _ in STEPS})
    lines = [
        "# Cleaning, step by step", "",
        "Each table shows one message after every step that changed it. The six messages "
        "below are made up, because real ones are stored only after masking.", "",
    ]
    for raw in CLEANING_EXAMPLES:
        lines += ["| Step | What it does | Text |", "|---|---|---|"]
        previous = None
        for name, text in trace(raw):
            if text != previous:
                lines.append(f"| {name} | {what[name]} | {_cell(text)} |")
            previous = text
        lines.append("")
    if not sample:
        lines += ["## From the collected messages", "", "| As stored (masked) | As the model reads it |", "|---|---|"]
        lines += [f"| {_cell(e.text)} | {_cell(clean(e.text))} |" for e in train[:8]]
        lines.append("")
    (out / "cleaning_examples.md").write_text("\n".join(lines), encoding="utf-8")


def write_errors(out: Path, bench: Bench, winner: Row) -> None:
    said = winner.model.probability(winner.vectorizer.transform(texts(bench.test)))
    wrong = [(e, p) for e, p in zip(bench.test, said) if (p >= 0.5) != bool(e.label)]
    lines = [
        "# Wrong answers on the test set", "",
        f"The final model (row {winner.number}) got {len(wrong)} of {len(bench.test)} test "
        "messages wrong at the 0.5 line. Read each one and write down why: that is the error "
        "analysis.", "",
        "| Truth | Model said | Chance of scam | Type | Message (masked) | Why? |",
        "|---|---|---|---|---|---|",
    ]
    for example, p in sorted(wrong, key=lambda pair: -abs(pair[1] - 0.5)):
        truth = "scam" if example.label else "normal"
        lines.append(
            f"| {truth} | {'scam' if p >= 0.5 else 'normal'} | {p:.2f} | "
            f"{example.scam_type or '–'} | {_cell(example.text)} | |"
        )
    (out / "errors.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _chart_name(row: Row) -> str:
    name = f"{row.number}  {row.approach.replace(' (own)', '')}"
    if row.changed:
        name += f": {row.changed}"
    return name + ("  ← selected" if row.selected else "")


def write_charts(out: Path, rows: list[Row], curve, by_type, sample: bool, stand_in: bool = False) -> list[str]:
    note = ("STAND-IN: made-up messages and public sets. Says nothing about real messages." if stand_in
            else "SAMPLE: made-up messages. Not a result of the project." if sample else "")
    ours = "stand-in" if stand_in else "our own"
    try:
        from .charts import bar_chart, line_chart
        made = []
        scored = [row for row in rows if row.test]
        bar_chart(
            out / "f1_by_experiment.png", [_chart_name(row) for row in scored],
            [row.test["f1"] for row in scored],
            "F1 for the scam class on the test set, by experiment",
            "F1 (every model is the project's own code, except row 10)", note=note, width=10.5,
        )
        made.append("f1_by_experiment.png")
        if len(curve) >= 2:
            line_chart(
                out / "learning_curve.png", [n for n, _ in curve], [f1 for _, f1 in curve],
                f"F1 on the check set against the number of {ours} training messages",
                f"{ours.capitalize()} messages used for training", "F1 for the scam class", note=note,
            )
            made.append("learning_curve.png")
        if by_type:
            bar_chart(
                out / "recall_by_type.png", [f"{kind} (n={n})" for kind, n, _ in by_type],
                [recall for _, _, recall in by_type],
                "Share of scam messages caught, by scam type (check and test sets)", "Recall",
                note=note,
            )
            made.append("recall_by_type.png")
        return made
    except ImportError:
        print("  no charts: Matplotlib is not installed (pip install -r requirements-train.txt)")
        return []


# --- the whole run ---------------------------------------------------------------------------


def run(sample: bool = False, quick: bool = False, seed: int = 0, out: Path | None = None,
        model_path: Path | None = None, with_public: bool = False, stand_in: bool = False,
        public_dir: Path | None = None) -> dict:
    """Train, compare, choose and save.

    ``stand_in``: the team has no messages of its own yet, so the data is the made-up sample and
    the public sets in equal weight. The model becomes the bot's model, and it is marked.
    """
    made_up = sample or stand_in  # nothing in the data was collected by the team
    out = out or (RESULTS / "stand-in" if stand_in else RESULTS / "sample" if sample else RESULTS)
    if stand_in and model_path is None and MODEL_PATH.exists() and not Detector.load(MODEL_PATH).is_sample:
        raise SystemExit(
            f"{_short(MODEL_PATH)} was trained on your own collected messages, and a stand-in model "
            "would replace it.\nMove that file away first if that is what you want."
        )
    model_path = model_path or (SAMPLE_MODEL_PATH if sample and not stand_in else MODEL_PATH)
    rest: list = []
    if stand_in:
        own, rest = data.load_stand_in(seed, public_dir or data.PUBLIC_DIR)
        left_out, agreed = {}, {}
        if not any(example.source.startswith("public:") for example in own):
            raise SystemExit("The public sets are not on this computer yet. Fetch them first:\n"
                             "  python -m scamdet.public --download")
    elif sample:
        own, left_out, agreed = data.load_sample(), {}, {}
    else:
        own, left_out = data.load_own()
        agreed = data.agreement()
    scam = sum(e.label for e in own)
    if scam < MIN_PER_CLASS or len(own) - scam < MIN_PER_CLASS:
        raise SystemExit(
            f"Not enough labelled messages yet: {scam} scam and {len(own) - scam} normal "
            f"(at least {MIN_PER_CLASS} of each are needed).\n"
            "Collect more with the bot and run  python -m scamdet.collect.export  again.\n"
            "Until then the bot can answer with a stand-in model, trained on the public sets and\n"
            "made-up messages:  python -m scamdet.train --stand-in\n"
            "Or try the code on made-up messages only:  python -m scamdet.train --sample"
        )

    print(f"{len(own)} messages: {scam} scam, {len(own) - scam} normal")
    groups = data.group_near_duplicates(own)
    train, check, test = data.split(own, seed)
    use_public = with_public or not sample
    public = rest if stand_in else data.load_public(seed=seed) if use_public else []
    print(f"{groups} groups of near-identical messages -> training {len(train)}, "
          f"check {len(check)}, test {len(test)}; public {len(public)}")

    bench = Bench(
        train, check, test, public, seed, quick,
        no_public="no public messages are left over: all of them are in the mix" if stand_in
        else "public sets not downloaded (python -m scamdet.public --download)" if use_public
        else "not part of a sample run (add --public to try it)",
        stand_in=stand_in,
    )
    rows = run_experiments(bench)
    winner = choose(rows)
    for row in rows:
        shown = f"check F1 {row.check['f1']:.2f}, test F1 {row.test['f1']:.2f}" if row.check else row.note
        print(f"  {row.number:>3} {row.approach:34} {row.changed[:42]:42} {shown}{'  <- selected' if row.selected else ''}")

    x_check = winner.vectorizer.transform(texts(check))
    thresholds = app_thresholds(labels(check), winner.model.probability(x_check))
    said_test = winner.model.probability(winner.vectorizer.transform(texts(test)))
    curve = [] if quick else learning_curve(bench, winner)
    by_type = recall_by_type(bench, winner)
    kind_model, kind_facts = train_kind_model(bench, winner)
    hidden = hidden_words_test(bench, winner)

    out.mkdir(parents=True, exist_ok=True)
    command = "python -m scamdet.train" + (" --stand-in" if stand_in else " --sample" if sample else "") + \
        (" --public" if sample and with_public and not stand_in else "") + (" --quick" if quick else "")
    halves = {}  # in a stand-in run: the two halves of the test set, each on its own
    for name, part in (("made-up messages", [e for e in test if e.source == "sample"]),
                       ("public-set messages", [e for e in test if e.source.startswith("public:")])):
        if stand_in and part:
            said = winner.model.probability(winner.vectorizer.transform(texts(part)))
            halves[name] = {"n": len(part), **scores(labels(part), said, thresholds["scam"])}
    info = {
        "sample": made_up, "stand_in": stand_in, "test_by_source": halves,
        "seed": seed, "trained_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "command": command, "trained_on": data.summary(winner.recipe[2])["by_source"],
        "thresholds": thresholds, "why": why_text(rows, winner),
        "app_test": scores(labels(test), said_test, thresholds["scam"]),
        "gradient_gap": largest_difference(), "left_out": dict(left_out), "agreement": agreed,
        "test_labels": labels(test).tolist(), "check_size": len(check),
        "kinds": kind_facts, "hidden": hidden,
    }
    info["charts"] = write_charts(out, rows, curve, by_type, made_up, stand_in)
    write_table(out, rows, winner, info)
    write_log(out, bench.log)
    parts = {"Training": train, "Check": check, "Test": test}
    if public:
        parts[PUBLIC_PART] = public
    write_data_summary(out, parts, info)
    write_cleaning_examples(out, train, made_up)
    write_errors(out, bench, winner)

    save_model(model_path, winner.vectorizer, winner.model, {
        "sample": made_up, "stand_in": stand_in, "trained_at": info["trained_at"], "seed": seed,
        "row": winner.number, "approach": winner.approach, "changed": winner.changed,
        "thresholds": thresholds, "data": data.summary(own),
        "trained_on": info["trained_on"],
        "check": winner.check, "test": winner.test, "app_test": info["app_test"],
        "kind_facts": {key: kind_facts[key] for key in ("trained_on", "held", "right")} if kind_facts else {},
        "hidden": hidden,
    }, kind_model, kind_facts.get("kinds"))
    print(f"Selected row {winner.number}. Model saved to {_short(model_path)}")
    print(f"Table, log, charts and wrong answers are in {_short(out)}/")
    return {"rows": rows, "winner": winner, "out": out, "model_path": model_path, "info": info,
            "test": test}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train, compare and save the scam model.")
    parser.add_argument("--sample", action="store_true", help="use made-up messages, to try the code")
    parser.add_argument("--quick", action="store_true", help="skip cross-validation and the learning curve")
    parser.add_argument("--public", action="store_true",
                        help="with --sample: also use the public sets, to try experiments 7 and 8")
    parser.add_argument("--stand-in", action="store_true",
                        help="no messages of your own yet: use the public sets and the made-up messages "
                             "together, and save the model as the bot's model")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    if args.stand_in and args.sample:
        parser.error("--stand-in and --sample do not go together")
    run(sample=args.sample, quick=args.quick, seed=args.seed, with_public=args.public,
        stand_in=args.stand_in)


if __name__ == "__main__":
    main()
