"""Load the saved model and judge one message. The bot uses this.

Nothing here trains anything. The model file is written by
``python -m scamdet.train`` and only read here.

Some parts of an answer are rules, not the model, and the app says so:
which sites the links lead to, the fixed warning for an app file (.apk),
and the refusal to judge a language the model was not trained on.

The file can hold a second, smaller model that names the kind of a scam
(prize, bank, app file ...). It is asked only after the first one said "scam".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .config import ROOT
from .features import Vectorizer
from .masking import RISKY_EXTENSIONS, TAG_RE, file_tag, mask_text
from .models import MODELS, Softmax
from .text import detect_language, trace

MODEL_PATH = ROOT / "models" / "model.npz"
SAMPLE_MODEL_PATH = ROOT / "models" / "sample_model.npz"  # trained on made-up messages

MAX_CHARS = 4000  # longer input is cut
MAX_REASON_WORDS = 60  # words tried when looking for the reasons
DEFAULT_THRESHOLDS = {"scam": 0.60, "unsure": 0.40, "group": 0.90}
KIND_LINE = 0.5  # the kind of a scam is named only when its chance reaches this
APP_FILES = frozenset({"apk", "apks", "xapk", "apkm"})


# --- the model file ---------------------------------------------------------------


def trained_on_text(by_source: dict) -> str:
    """Whose messages a model learnt from, in words. Reused public sets are always named.

    >>> trained_on_text({"own": 900, "public:uzbek_spam": 1952, "public:uz_ru_phishing": 27})
    '900 collected messages and 1979 messages from public sets made by other people (uzbek_spam 1952, uz_ru_phishing 27)'
    >>> trained_on_text({"sample": 184})
    '184 made-up sample messages'
    """
    public = {str(name)[len("public:"):]: n for name, n in by_source.items() if str(name).startswith("public:")}
    ours = sum(n for name, n in by_source.items() if not str(name).startswith("public:"))
    parts = []
    if ours:
        parts.append(f"{ours} {'made-up sample' if 'sample' in by_source else 'collected'} messages")
    if public:
        named = ", ".join(f"{name} {n}" for name, n in public.items())
        parts.append(f"{sum(public.values())} messages from public sets made by other people ({named})")
    return " and ".join(parts) or "no messages"


def save_model(
    path: Path, vectorizer: Vectorizer, model, info: dict,
    kind_model: Softmax | None = None, kinds: list[str] | None = None,
) -> None:
    """One file: the vocabulary, the weights and what is known about the training.

    ``kind_model`` is the optional second model that names the kind of a scam;
    ``kinds`` are the names of its answers, in the order of its columns.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "model": model.name, "settings": model.settings(),
        "vectorizer": vectorizer.state(), **info,
    }
    arrays = {f"param_{name}": value for name, value in model.params().items()}
    if kind_model is not None and kinds:
        meta["kinds"] = list(kinds)
        meta["kind_settings"] = kind_model.settings()
        arrays.update({f"kind_{name}": value for name, value in kind_model.params().items()})
    np.savez_compressed(
        path, meta=np.array(json.dumps(meta, ensure_ascii=False)), idf=vectorizer.idf, **arrays
    )


def load_model(path: Path):
    """Returns (vectorizer, model, meta, kind_model). No code is run from the file."""

    def numbers(file, start: str) -> dict:
        return {name[len(start):]: file[name] for name in file.files if name.startswith(start)}

    with np.load(path, allow_pickle=False) as file:
        meta = json.loads(str(file["meta"]))
        vectorizer = Vectorizer.from_state(meta["vectorizer"], file["idf"])
        model = MODELS[meta["model"]](**meta["settings"])
        model.set_params(numbers(file, "param_"))
        kind_model = None
        if meta.get("kinds"):
            kind_model = Softmax(**meta.get("kind_settings", {}))
            kind_model.set_params(numbers(file, "kind_"))
    return vectorizer, model, meta, kind_model


# --- one answer -------------------------------------------------------------------


@dataclass
class Verdict:
    label: str  # "scam", "unsure", "normal", or "unknown" when the model cannot judge
    probability: float | None = None  # chance of scam, 0..1
    reasons: list[str] = field(default_factory=list)  # words that pushed towards scam
    scam_type: str = ""  # the kind of scam, when the answer is "scam" and the kind is clear
    links: list[str] = field(default_factory=list)  # the real sites of the links (rule)
    risky_file: str = ""  # "apk" and the like, from a file or a link (rule)
    link_mismatch: bool = False  # the shown address differs from the real one (rule)
    language: str = "other"
    note: str = ""  # "", "empty", "other_language" or "unknown_words"
    cut: bool = False  # the input was longer than MAX_CHARS
    masked: str = ""  # the text after personal data was hidden


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return np.log(p / (1 - p))


def _tidy(chunk: str) -> str:
    """How a reason is shown: a tag by its kind, a word without punctuation."""
    tag = TAG_RE.search(chunk)
    if tag:
        name = tag.group(1)
        if name.startswith("<URL"):
            return "<URL>"
        return name
    return chunk.strip(".,;:!?()[]{}«»\"“”…-—")


class Detector:
    def __init__(self, vectorizer: Vectorizer, model, meta: dict, kind_model: Softmax | None = None) -> None:
        self.vectorizer, self.model, self.meta = vectorizer, model, meta
        self.kind_model, self.kinds = kind_model, list(meta.get("kinds", []))
        self.thresholds = {**DEFAULT_THRESHOLDS, **meta.get("thresholds", {})}

    @classmethod
    def load(cls, path: Path | None = None) -> "Detector":
        """The trained model, or the sample model if there is no trained one yet."""
        if path is None:
            path = MODEL_PATH if MODEL_PATH.exists() else SAMPLE_MODEL_PATH
        if not path.exists():
            raise FileNotFoundError(
                "No model file yet. Train one first:\n"
                "  python -m scamdet.train            (on your collected messages)\n"
                "  python -m scamdet.train --sample   (on made-up messages, to try the app)"
            )
        return cls(*load_model(path))

    @property
    def is_sample(self) -> bool:
        """True when the model did not learn from messages the team collected (made up, or a stand-in mix)."""
        return bool(self.meta.get("sample"))

    @property
    def warning(self) -> str:
        """Which warning goes under every answer of this model: the name of a text, or "" for none."""
        if not self.is_sample:
            return ""
        return "stand_in_note" if self.meta.get("stand_in") else "sample_note"

    def probability_of(self, masked_texts: list[str]) -> np.ndarray:
        return self.model.probability(self.vectorizer.transform(masked_texts))

    def check(self, text: str | None, entities=None, file_name: str | None = None) -> Verdict:
        raw = text or ""
        cut = len(raw) > MAX_CHARS
        masked = mask_text(raw[:MAX_CHARS], None if cut else entities)
        if file_name:
            masked = f"{masked} {file_tag(file_name)}".strip()

        verdict = Verdict(label="unknown", cut=cut, masked=masked)
        if not masked:
            verdict.note = "empty"
            return verdict

        # rules: what the links and files are
        for inside in re.findall(r"<URL:([^<>\s]*)>", masked):
            site, _, file_type = inside.partition("/*.")
            if site not in verdict.links:
                verdict.links.append(site)
            if file_type in RISKY_EXTENSIONS:
                verdict.risky_file = file_type
        attached = re.search(r"<FILE:([a-z0-9]+)>", masked)
        if attached and attached.group(1) in RISKY_EXTENSIONS:
            verdict.risky_file = attached.group(1)
        verdict.link_mismatch = "<LINK_MISMATCH>" in masked

        # rule: do not judge what the model was not trained on
        verdict.language = detect_language(masked)
        has_letters = any(c.isalpha() for c in TAG_RE.sub(" ", masked))
        share, known = self.vectorizer.known_share(masked)
        if verdict.language == "other" and has_letters:
            verdict.note = "other_language"
            return verdict
        if known < 2 or share < 0.2:
            verdict.note = "unknown_words"
            return verdict

        probability = float(self.probability_of([masked])[0])
        verdict.probability = probability
        if probability >= self.thresholds["scam"]:
            verdict.label = "scam"
        elif probability >= self.thresholds["unsure"]:
            verdict.label = "unsure"
        else:
            verdict.label = "normal"
        if verdict.label != "normal":
            verdict.reasons = self.reasons(masked, probability)
        if verdict.label == "scam":
            verdict.scam_type = self.kind_of(masked, verdict.risky_file)
        return verdict

    def kind_of(self, masked: str, risky_file: str = "") -> str:
        """The kind of a scam: a rule for app files, the second model for everything else.

        Returns "" when there is no second model or it is not sure enough.
        """
        if risky_file in APP_FILES:
            return "apk"
        if self.kind_model is None or not self.kinds:
            return ""
        chances = self.kind_model.probabilities(self.vectorizer.transform([masked]))[0]
        best = int(chances.argmax())
        sure = chances[best] >= KIND_LINE and self.kinds[best] != "other"
        return self.kinds[best] if sure else ""

    def steps(self, text: str | None, entities=None) -> list[tuple[str, str]]:
        """The text after every cleaning step that changed it, starting with the masked text.

        The text as it was sent is left out: it may hold a live link or a phone number.
        """
        raw = text or ""
        cut = len(raw) > MAX_CHARS
        every = trace(raw[:MAX_CHARS], None if cut else entities, self.vectorizer.latin, self.vectorizer.tricks)
        shown: list[tuple[str, str]] = []
        for name, after in every[1:]:
            if not shown or after != shown[-1][1]:
                shown.append((name, after))
        return shown

    def votes(self, masked: str) -> dict:
        """When three models vote: what each of them said. Empty for a single model."""
        if not hasattr(self.model, "member_probabilities"):
            return {}
        said = self.model.member_probabilities(self.vectorizer.transform([masked]))
        return {name: float(chance[0]) for name, chance in said.items()}

    def reasons(self, masked: str, probability: float, limit: int = 4) -> list[str]:
        """The words that pushed the answer towards scam, strongest first.

        Each word is taken out in turn and the message is judged again. The
        words whose removal lowers the score most are the reasons. This works
        the same way for every kind of model.
        """
        chunks = masked.split()
        distinct = list(dict.fromkeys(chunks))[:MAX_REASON_WORDS]
        if len(distinct) < 2:
            return [_tidy(c) for c in distinct if _tidy(c)]
        without = [" ".join(c for c in chunks if c != chunk) for chunk in distinct]
        drops = _logit(np.array([probability])) - _logit(self.probability_of(without))
        found = []
        for drop, chunk in sorted(zip(drops, distinct), key=lambda pair: -pair[0]):
            shown = _tidy(chunk)
            if drop < 0.15 or len(found) == limit:
                break
            if shown and shown not in found:
                found.append(shown)
        return found
