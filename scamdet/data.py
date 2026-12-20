"""Load labelled messages, group near-identical ones and split them.

The split is made by groups, not by single messages. A scam is often sent
thousands of times with a different sum or link. If one copy sat in the
training set and another in the test set, the test would only measure memory.
"""

from __future__ import annotations

import csv
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from .config import ROOT
from .sample import make_sample
from .sample_more import make_more
from .text import clean, detect_language, tokens

RAW_DIR = ROOT / "data" / "raw"
PUBLIC_DIR = ROOT / "data" / "public"

SAME_MESSAGE = 0.7  # two messages sharing this part of their words are one group
PUBLIC_LIMIT = 4000  # at most this many messages from one public set


@dataclass
class Example:
    text: str  # masked text, as the bot exports it
    label: int  # 1 scam, 0 normal
    source: str = "own"  # "own", "sample" or "public:<name>"
    scam_type: str = ""
    lang: str = ""
    group: int = -1  # near-identical messages share a number
    n_labels: int = 1


# --- loading -------------------------------------------------------------------


def load_own(path: Path = RAW_DIR / "messages.csv") -> tuple[list[Example], Counter]:
    """Messages exported by the bot. Returns them and what was left out."""
    examples, left_out = [], Counter()
    if not path.exists():
        return examples, left_out
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            label, text = row.get("label", ""), (row.get("text") or "").strip()
            if label not in ("scam", "normal"):
                left_out[label or "no label"] += 1  # disputed or not labelled yet
            elif not text:
                left_out["empty"] += 1
            else:
                examples.append(Example(
                    text=text, label=int(label == "scam"), source="own",
                    scam_type=row.get("scam_type") or "", lang=detect_language(text),
                    n_labels=int(row.get("n_labels") or 1),
                ))
    return examples, left_out


def load_sample(seed: int = 7) -> list[Example]:
    """The made-up messages from sample.py. For trying the code only."""
    return [
        Example(text=row["text"], label=int(row["label"] == "scam"), source="sample",
                scam_type=row["scam_type"], lang=row["lang"], n_labels=2)
        for row in make_sample(seed)
    ]


def load_more(seed: int = 11) -> list[Example]:
    """More made-up messages, from sample_more.py. Only the stand-in run uses them."""
    return [
        Example(text=row["text"], label=int(row["label"] == "scam"), source="sample",
                scam_type=row["scam_type"], lang=row["lang"], n_labels=2)
        for row in make_more(seed)
    ]


def load_public(folder: Path = PUBLIC_DIR, seed: int = 0) -> list[Example]:
    """Public sets prepared by ``python -m scamdet.public``. Empty if not downloaded.

    Exact repeats are dropped (one public set is made from a few templates).
    """
    examples = []
    for path in sorted(folder.glob("*.csv")) if folder.exists() else []:
        seen, rows = set(), []
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                text = (row.get("text") or "").strip()
                key = clean(text)
                if text and row.get("label") in ("scam", "normal") and key not in seen:
                    seen.add(key)
                    rows.append((text, int(row["label"] == "scam")))
        random.Random(seed).shuffle(rows)
        examples += [
            Example(text=text, label=label, source=f"public:{path.stem}", lang=detect_language(text))
            for text, label in rows[:PUBLIC_LIMIT]
        ]
    return examples


def load_stand_in(seed: int = 0, folder: Path = PUBLIC_DIR) -> tuple[list[Example], list[Example]]:
    """Messages to learn from while the team has collected none of its own.

    The made-up sample and about as many messages from the public sets. The weight
    is equal on purpose: when all the public messages are added, they outnumber the
    sample six to one and the model gets worse on the sample's kinds of scam.
    Returns that mix, and the public messages left over, which experiments 7 and 8
    train on. Near-identical public messages stay together, so nothing left over
    repeats a message of the mix.
    """
    sample, public = load_sample() + load_more(), load_public(folder, seed)
    group_near_duplicates(public)
    by_group: dict[int, list[Example]] = defaultdict(list)
    for example in public:
        by_group[example.group].append(example)
    groups = list(by_group.values())
    random.Random(seed).shuffle(groups)
    picked: list[Example] = []
    rest: list[Example] = []
    for group in groups:
        (picked if len(picked) < len(sample) else rest).extend(group)
    return sample + picked, rest


def agreement(path: Path = RAW_DIR / "labels.csv") -> dict:
    """How often two people gave the same label, and Cohen's kappa.

    Kappa is the agreement above what two people guessing would reach:
    kappa = (agreed - by_chance) / (1 - by_chance).
    """
    by_message = defaultdict(list)
    if path.exists():
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                by_message[row["message_id"]].append(row["label"])
    pairs = [labels[:2] for labels in by_message.values() if len(labels) >= 2]
    return {"pairs": len(pairs), **kappa(pairs)}


def kappa(pairs: list[list[str]]) -> dict:
    if not pairs:
        return {"agreed": None, "kappa": None}
    n = len(pairs)
    agreed = sum(a == b for a, b in pairs) / n
    first = sum(a == "scam" for a, _ in pairs) / n
    second = sum(b == "scam" for _, b in pairs) / n
    by_chance = first * second + (1 - first) * (1 - second)
    value = 1.0 if by_chance == 1 else (agreed - by_chance) / (1 - by_chance)
    return {"agreed": agreed, "kappa": value}


# --- near-identical messages ------------------------------------------------------


_NUMBER_RE = re.compile(r"0(?:[ .,]?0)*")


def _shingles(text: str) -> frozenset:
    """The words of a message and its pairs of neighbouring words.

    Numbers and link endings are evened out first: the same message is often
    sent again with another sum and another site.
    """
    words = [w for w in tokens(_NUMBER_RE.sub("0", clean(text))) if not w.startswith("<TLD:")]
    return frozenset(words) | frozenset(zip(words, words[1:]))


def group_near_duplicates(examples: list[Example], threshold: float = SAME_MESSAGE) -> int:
    """Give near-identical messages the same ``group`` number. Returns the number of groups.

    Two messages are near-identical when the words and word pairs they share
    are at least ``threshold`` of all their words and word pairs (Jaccard).
    Groups are joined through chains: if A is like B and B like C, all three
    are one group.
    """
    keys = [_shingles(example.text) for example in examples]
    order = sorted(range(len(examples)), key=lambda i: len(keys[i]))
    parent = list(range(len(examples)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for position, i in enumerate(order):
        a = keys[i]
        if not a:
            continue
        for j in order[position + 1 :]:
            b = keys[j]
            if len(a) < threshold * len(b):
                break  # every later message is longer still: it cannot match
            shared = len(a & b)
            if shared >= threshold * (len(a) + len(b) - shared):
                parent[find(i)] = find(j)

    numbers: dict[int, int] = {}
    for i, example in enumerate(examples):
        example.group = numbers.setdefault(find(i), len(numbers))
    return len(numbers)


# --- splitting ---------------------------------------------------------------------


def _groups_by_label(examples: list[Example], rng: random.Random) -> dict[int, list[list[Example]]]:
    members = defaultdict(list)
    for example in examples:
        members[example.group].append(example)
    by_label: dict[int, list[list[Example]]] = {0: [], 1: []}
    for group in members.values():
        scam_share = sum(e.label for e in group) / len(group)
        by_label[int(scam_share >= 0.5)].append(group)
    for groups in by_label.values():
        rng.shuffle(groups)
    return by_label


def split(
    examples: list[Example], seed: int = 0, check: float = 0.2, test: float = 0.2
) -> tuple[list[Example], list[Example], list[Example]]:
    """Training, check and test sets (60/20/20). A group never sits in two sets.

    Scam groups and normal groups are dealt out separately, so each set keeps
    about the same share of scam.
    """
    rng = random.Random(seed)
    train, check_set, test_set = [], [], []
    for groups in _groups_by_label(examples, rng).values():
        total = sum(len(group) for group in groups)
        in_test = in_check = 0
        for group in groups:
            if in_test + len(group) <= test * total + 0.5:
                test_set += group
                in_test += len(group)
            elif in_check + len(group) <= check * total + 0.5:
                check_set += group
                in_check += len(group)
            else:
                train += group
    return train, check_set, test_set


def folds(examples: list[Example], k: int = 5, seed: int = 0) -> list[tuple[list[Example], list[Example]]]:
    """k ways to cut the examples into a training part and a held-out part, by groups."""
    rng = random.Random(seed)
    parts: list[list[Example]] = [[] for _ in range(k)]
    for groups in _groups_by_label(examples, rng).values():
        for group in sorted(groups, key=len, reverse=True):
            min(parts, key=len).extend(group)  # the emptiest part takes the next group
    return [
        ([e for j, part in enumerate(parts) if j != i for e in part], parts[i])
        for i in range(k)
    ]


def summary(examples: list[Example]) -> dict:
    """Counts for the data summary: by label, language, scam type and source."""
    return {
        "total": len(examples),
        "scam": sum(e.label for e in examples),
        "normal": sum(1 - e.label for e in examples),
        "groups": len({e.group for e in examples}),
        "two_labels": sum(e.n_labels >= 2 for e in examples),
        "by_lang": dict(Counter(e.lang for e in examples)),
        "by_type": dict(Counter(e.scam_type or "not given" for e in examples if e.label)),
        "by_source": dict(Counter(e.source for e in examples)),
    }
