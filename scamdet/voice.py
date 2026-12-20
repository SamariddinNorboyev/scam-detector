"""Voice messages: speech to text with a reused model, then the same text model.

What is said in a voice message is written down by a REUSED speech-to-text
model (Whisper, run on this computer through the faster-whisper package). The
package also brings a small ready-made model that finds where someone speaks
(Silero VAD). These two turn sound into words and do nothing else. Whether the
words are a scam is decided by our own model, exactly as for a typed message.

This part is optional. Without the package or the model files ``load`` returns
None, and the bot keeps saying that it cannot check voice messages yet.

    python -m scamdet.voice                 what is installed and what is missing
    python -m scamdet.voice --install       fetch the speech model (1.6 GB) and check it
    python -m scamdet.voice message.ogg     what was heard, and the bot's answer
    python -m scamdet.voice --measure DIR   word errors on recordings whose text is known

Model folders (never committed):

    models/voice/main    a multilingual Whisper model: finds the language, writes Russian
    models/voice/uzbek   optional: a Whisper model fine-tuned for Uzbek

Each holds the model in CTranslate2 form and about.json, which names it. A
folder without about.json is not used: a reused model has to be named.

Nothing is stored. The sound is read in memory and dropped; the words are used
for one answer.

The model runs on the processor. The package can also use Apple's graphics chip,
which was about twice as fast here, but it calls that way experimental and it
failed now and then in our trials (docs/ROADMAP.md), so it is not used.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import ROOT
from .masking import mask_text
from .text import clean, is_word, tokens

VOICE_DIR = ROOT / "models" / "voice"
MAX_SECONDS = 120  # the speech model runs on the laptop's processor, so long messages are refused
MAX_BYTES = 8 * 1024 * 1024
RATE = 16000  # samples a second, what Whisper reads
THREADS = min(os.cpu_count() or 4, 8)  # the package's own choice is 4; with 8 it was a quarter faster here

# The main model. "repo" is the name the faster-whisper package itself uses for
# "turbo"; Hugging Face now serves it as dropbox-dash/faster-whisper-large-v3-turbo.
MAIN = {
    "name": "Whisper large-v3-turbo",
    "by": "OpenAI; put into CTranslate2 form by Mobius Labs",
    "license": "MIT",
    "repo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "revision": "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
    "sha256": "e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da",  # of model.bin
}
MODEL_FILES = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]

# Whisper gives a chance to each of about a hundred languages, and it often takes
# Uzbek for one of its relatives. So the chances are added up by family.
# Whisper has no sure ear for Uzbek. On 100 Uzbek recordings of the public FLEURS set (12 Dec 2026)
# its first guess was Kazakh 60 times, Tibetan 18 and Azerbaijani 17, and never Uzbek. That is why
# Tibetan ("bo") stands on the Uzbek side: nobody is expected to send this bot Tibetan speech.
UZBEK_SIDE = frozenset({"uz", "tr", "az", "kk", "tk", "tt", "ba", "bo"})
RUSSIAN_SIDE = frozenset({"ru", "uk", "be", "bg"})
# What the main model writes down badly. In the same trial 94% of the Uzbek words came out wrong
# (results/voice-fleurs-uz.md). The bot judges such words all the same (the team's choice, 12 Dec 2026)
# and says that the answer is a rough one. A model for Uzbek in models/voice/uzbek lifts this.
WEAK = frozenset({"uz"})


def pick_language(chances) -> str:
    """Russian when the speech model is sure of it, and Uzbek otherwise.

    ``chances`` are the speech model's chances by language code. It is sure of Russian when it
    hears Russian: 0.98 to 1.00 on the 16 Russian recordings tried. Uzbek speech gets a spread
    of other languages instead, now and then with Belarusian in it, so whatever the model is
    not sure about is taken for Uzbek and never judged as Russian.

    >>> pick_language({"tr": 0.6, "uz": 0.2, "ru": 0.1})
    'uz'
    >>> pick_language([("ru", 0.7), ("uk", 0.2), ("uz", 0.05)])
    'ru'
    >>> pick_language({"ht": 0.31, "be": 0.18, "ps": 0.05})
    'uz'
    >>> pick_language({"en": 1.0})
    'uz'
    """
    chances = dict(chances or ())
    return "ru" if sum(chances.get(code, 0.0) for code in RUSSIAN_SIDE) >= 0.5 else "uz"


def is_ours(chances) -> bool:
    """False only when the speech model is sure of one language that is neither of ours.

    Uzbek speech seldom gets one clear guess from it, so a spread of small chances still counts
    as ours: the words are written down, and what is done with them is decided after that.

    >>> is_ours({"tr": 0.5, "uz": 0.2, "en": 0.3}), is_ours({"en": 0.9, "ru": 0.05})
    (True, False)
    >>> is_ours({"ht": 0.24, "az": 0.18, "be": 0.15})
    True
    """
    ours = UZBEK_SIDE | RUSSIAN_SIDE
    return all(chance < 0.5 for code, chance in dict(chances or ()).items() if code not in ours)


@dataclass
class Heard:
    text: str  # what was said, as the speech model wrote it
    language: str  # "uz" or "ru"; "" when neither was spoken
    seconds: float  # how long the sound is
    took: float  # how long the writing took
    engine: str  # the model that wrote the text
    weak: bool = False  # the model hears this language badly: the answer to these words is a rough one


class TooLong(Exception):
    """The sound is longer than MAX_SECONDS."""


class Ears:
    """Speech to text with one or two Whisper models, on this computer."""

    def __init__(self, main, uzbek=None, decode=None, names: dict | None = None, speech=None) -> None:
        self.main = main  # multilingual: finds the language, writes Russian
        self.uzbek = uzbek  # fine-tuned for Uzbek, if installed
        self.decode = decode  # any sound file -> samples at RATE
        self.names = names or {}
        self.speech = speech  # samples -> is anyone speaking at all?

    def describe(self) -> str:
        """The reused models by name, for the model card."""
        named = [self.names.get("main", "Whisper")]
        if self.uzbek is not None:
            named.append(self.names.get("uzbek", "Whisper (Uzbek)"))
        return ", ".join(named)

    def weak_in(self) -> frozenset:
        """The languages whose words it writes down badly: an answer to them is a rough one."""
        return WEAK if self.uzbek is None else frozenset()

    @staticmethod
    def _write(model, samples, language=None):
        """Start one model on the sound. The words come out as they are asked for."""
        return model.transcribe(
            samples, language=language, beam_size=5,
            vad_filter=True,  # silence is cut out first: Whisper invents words for silence
            condition_on_previous_text=False,  # one wrong word must not pull the next ones after it
        )

    def hear(self, sound: bytes) -> Heard:
        started = time.perf_counter()
        samples = self.decode(io.BytesIO(sound), sampling_rate=RATE)
        seconds = len(samples) / RATE
        if seconds > MAX_SECONDS:
            raise TooLong(seconds)
        engine = self.names.get("main", "main")
        if self.speech is not None and not self.speech(samples):  # nobody speaks: nothing to write
            return Heard("", "", seconds, time.perf_counter() - started, engine)

        parts, info = self._write(self.main, samples)  # this much only finds the language
        chances = getattr(info, "all_language_probs", None) or [(info.language, info.language_probability)]
        language = pick_language(chances) if is_ours(chances) else ""
        if not language:  # sure of another language: it stays as the model wrote it
            pass
        elif language == "uz" and self.uzbek is not None:
            parts, _ = self._write(self.uzbek, samples, "uz")
            engine = self.names.get("uzbek", "uzbek")
        elif info.language != language:  # its first guess was a third language: say which one to write
            parts, _ = self._write(self.main, samples, language)
        text = " ".join(part.text.strip() for part in parts).strip()
        spoken = language
        return Heard(text, spoken, seconds, time.perf_counter() - started, engine, spoken in self.weak_in())


# --- what is installed ---------------------------------------------------------------------


def _has_package() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def _ready(folder: Path) -> bool:
    """A model folder counts once it holds the model and the note that names it."""
    return (folder / "model.bin").exists() and (folder / "about.json").exists()


def _name(folder: Path) -> str:
    """The model's name, from the note written beside it when it was installed."""
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        return str(json.loads((folder / "about.json").read_text(encoding="utf-8"))["name"])
    return folder.name


def missing(folder: Path = VOICE_DIR) -> list[str]:
    """What stands between this computer and voice messages. Empty when all is there."""
    lacks = []
    if not _has_package():
        lacks.append("the faster-whisper package:  pip install -r requirements-voice.txt")
    if not _ready(folder / "main"):
        lacks.append(f"the speech model in {folder / 'main'}:  python -m scamdet.voice --install")
    return lacks


def names(folder: Path = VOICE_DIR) -> dict:
    found = {"main": _name(folder / "main")}
    if _ready(folder / "uzbek"):
        found["uzbek"] = _name(folder / "uzbek")
    return found


def installed(folder: Path = VOICE_DIR) -> str:
    """The names of the installed speech models, or "" when voice is off. Loads nothing."""
    return "" if missing(folder) else ", ".join(names(folder).values())


def same_sound(one, other) -> bool:
    """Two sounds as the model gets them (pitch by time) that differ in at most one frame of time.

    >>> sound = np.arange(12.0).reshape(3, 4)
    >>> shorter = sound.copy()
    >>> shorter[:, 3] = 0
    >>> same_sound(sound, shorter), same_sound(sound, sound + 1), same_sound(sound, sound[:, :3])
    (True, False, False)
    """
    return one.shape == other.shape and int(np.count_nonzero((one != other).any(axis=0))) <= 1


def _one_reading(whisper):
    """The package's model class, changed so that it reads the same sound only once.

    Reading the sound is the slow part, and the package does it twice for the first half
    minute: once to find the language and once to write the words. Here the last reading
    is kept and given back when the same sound comes again, which halves the wait. "The
    same" allows one frame (0.01 s) of difference, because the package cuts the sound one
    frame shorter for writing than for finding the language.
    """

    class OneReading(whisper):
        kept = None  # (the sound as the model gets it, what the model made of it)

        def encode(self, features):
            kept = self.kept
            if kept is None or not same_sound(kept[0], features):
                self.kept = kept = (features, super().encode(features))
            return kept[1]

    return OneReading


def load(folder: Path = VOICE_DIR) -> Ears | None:
    """The ears, or None when the package or the model files are not there."""
    if missing(folder):
        return None
    # only here: the rest of the project runs without the package
    from faster_whisper import WhisperModel, decode_audio
    from faster_whisper.vad import get_speech_timestamps

    whisper = _one_reading(WhisperModel)

    def model(name: str):
        # int8: the weights as whole numbers, a quarter of the memory of the usual form
        return whisper(str(folder / name), device="cpu", compute_type="int8", cpu_threads=THREADS)

    found = names(folder)
    return Ears(
        model("main"), model("uzbek") if "uzbek" in found else None, decode_audio, found,
        speech=lambda samples: bool(get_speech_timestamps(samples)),
    )


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def install(folder: Path = VOICE_DIR) -> Path:
    """Fetch the main speech model (1.6 GB) and check that it is the file this project names.

    Only data files are fetched: the weights in CTranslate2's own form, the
    vocabulary and two settings files. about.json is written after the check,
    so a file that fails it is never used.
    """
    from huggingface_hub import snapshot_download  # comes with faster-whisper

    target = folder / "main"
    snapshot_download(
        MAIN["repo"], revision=MAIN["revision"], local_dir=str(target), allow_patterns=MODEL_FILES,
        token=False,  # the model is public: a login saved on this computer is never sent
    )
    if sha256_of(target / "model.bin") != MAIN["sha256"]:
        raise ValueError(
            f"{target / 'model.bin'} is not the file this project names. Delete {target} and try again."
        )
    about = {key: MAIN[key] for key in ("name", "by", "license", "repo", "revision")}
    (target / "about.json").write_text(json.dumps(about, indent=2) + "\n", encoding="utf-8")
    return target


# --- how well it hears -----------------------------------------------------------------------


def words(text: str) -> list[str]:
    """The words of a text as the text model reads them.

    Both texts go through the same cleaning, so another alphabet, a capital
    letter or a comma is not counted as an error.

    >>> words("Картангиз блокланди!") == words("kartangiz bloklandi")
    True
    """
    return [token for token in tokens(clean(mask_text(text))) if is_word(token)]


def word_errors(said: list[str], heard: list[str]) -> int:
    """The fewest words to change, add or drop to turn what was heard into what was said.

    >>> word_errors("siz yutdingiz kartani yuboring".split(), "siz yuttingiz kartani".split())
    2
    """
    row = list(range(len(heard) + 1))
    for i, said_word in enumerate(said, 1):
        above, row[0] = row[0], i
        for j, heard_word in enumerate(heard, 1):
            above, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, above + (said_word != heard_word))
    return row[-1]


def read_texts(folder: Path) -> list[tuple[Path, str, str]]:
    """texts.tsv of a test folder: file name, what is said, and "uz" or "ru"."""
    listed = []
    for line in (folder / "texts.tsv").read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.split("\t")]
        if len(cells) >= 2 and cells[0] and not cells[0].startswith("#"):
            listed.append((folder / cells[0], cells[1], cells[2] if len(cells) > 2 else ""))
    return listed


def measure(ears: Ears, folder: Path, detector=None) -> dict:
    """Word errors on recordings whose text is known, by language.

    With a detector it also counts how often the text model gives a recording
    the same verdict as its typed text: that is what matters for the bot.
    """
    found: dict = {}
    for path, said, language in read_texts(folder):
        heard = ears.hear(path.read_bytes())
        row = found.setdefault(language or "?", {
            "files": 0, "words": 0, "errors": 0, "language_right": 0, "same_verdict": 0,
            "seconds": 0.0, "took": 0.0, "worst": [],
        })
        said_words, heard_words = words(said), words(heard.text)
        errors = word_errors(said_words, heard_words)
        row["files"] += 1
        row["words"] += len(said_words)
        row["errors"] += errors
        row["language_right"] += heard.language == language
        row["seconds"] += heard.seconds
        row["took"] += heard.took
        if detector is not None:
            row["same_verdict"] += detector.check(said).label == detector.check(heard.text).label
        row["worst"].append((errors / max(len(said_words), 1), path.name, said, heard.text))
    for row in found.values():
        row["worst"] = sorted(row["worst"], reverse=True)[:3]
    return found


def measure_lines(found: dict, engine: str, with_verdicts: bool) -> list[str]:
    """The measurement as a small report."""
    lines = [
        "# Voice messages: how well the reused speech model hears", "",
        f"Speech model: {engine}. Words are compared after the project's own cleaning, so the",
        "alphabet, capitals and punctuation do not count. A number that is said as a word and",
        "written with digits does count as a wrong word.", "",
        "| Language | Recordings | Words | Wrong words | Language found | Same verdict as the typed text | Speed |",
        "|---|---|---|---|---|---|---|",
    ]
    for language, row in sorted(found.items()):
        share = row["errors"] / max(row["words"], 1)
        same = f"{row['same_verdict']} of {row['files']}" if with_verdicts else "–"
        speed = f"{row['took'] / max(row['seconds'], 1e-9):.2f} s per second of sound"
        lines.append(
            f"| {language} | {row['files']} | {row['words']} | {row['errors']} ({share:.0%}) | "
            f"{row['language_right']} of {row['files']} | {same} | {speed} |"
        )
    for language, row in sorted(found.items()):
        lines += ["", f"## Heard worst, {language}", ""]
        for share, name, said, heard in row["worst"]:
            lines += [f"- `{name}`, {share:.0%} of the words wrong", f"  - said: {said}", f"  - heard: {heard}"]
    return lines


# --- the terminal -------------------------------------------------------------------------------


def _install_from_terminal() -> None:
    if not _has_package():
        print("First install the package:  pip install -r requirements-voice.txt")
        raise SystemExit(1)
    print(f"Fetching {MAIN['name']} (1.6 GB) from huggingface.co/{MAIN['repo']} into {VOICE_DIR / 'main'} ...")
    install()
    print(f"Installed and checked: {MAIN['name']}. Start the bot again to switch voice messages on.")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m scamdet.voice",
        description="Voice messages: what is installed, and what a recording says.",
    )
    parser.add_argument("file", nargs="?", help="a recording (.ogg, .wav, .mp3, ...)")
    parser.add_argument("--install", action="store_true", help="fetch the speech model (1.6 GB) and check it")
    parser.add_argument("--measure", metavar="DIR", help="a folder with recordings and texts.tsv")
    parser.add_argument("--out", metavar="FILE", help="with --measure: also write the report to this file")
    args = parser.parse_args()
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout.reconfigure(errors="replace")

    if args.install:
        _install_from_terminal()
        return
    lacks = missing()
    if lacks:
        print("Voice messages are OFF. Missing:")
        for lack in lacks:
            print(f"  - {lack}")
        print("The bot works without them and says that it cannot check voice messages yet.")
        raise SystemExit(1 if args.file or args.measure else 0)
    print(f"Voice messages are ON. Reused speech model: {installed()}.")
    if "uzbek" not in names():
        print("Uzbek speech is judged too, but this model hears it badly: such an answer says it is rough (README).")
    if not args.file and not args.measure:
        return

    from .predict import Detector  # the text model: ours

    ears = load()
    try:
        detector = Detector.load()
    except FileNotFoundError:
        detector = None
    if args.measure:
        found = measure(ears, Path(args.measure), detector)
        report = "\n".join(measure_lines(found, ears.describe(), detector is not None))
        print(report)
        if args.out:
            Path(args.out).write_text(report + "\n", encoding="utf-8")
        return
    heard = ears.hear(Path(args.file).read_bytes())
    spoken = heard.language or "another language"
    print(f"Heard ({spoken}, {heard.seconds:.0f} s of sound, {heard.took:.1f} s to write, {heard.engine}):")
    print(f"  {heard.text or '(no words)'}")
    if heard.weak:
        print("\nThe speech model hears this language badly: the answer is a rough one (README, Voice messages).")
    if detector is not None and heard.text:
        from .check import answer

        print()
        print(answer(detector, heard.text))


if __name__ == "__main__":
    main()
