"""Voice messages: the part that turns sound into words, with a stand-in for the speech model.

The real model is over a gigabyte and is not needed here: these tests check
what our own code does with it. All phrases are made up.
"""

import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from scamdet import voice
from scamdet.voice import RATE, Ears, Heard, TooLong
from tests.helpers import NORMAL_UZ, SCAM_RU, SCAM_UZ, tiny_detector


class FakeWhisper:
    """Answers the way faster-whisper's WhisperModel.transcribe does: lazy parts, and what it found."""

    def __init__(self, text, chances=None):
        self.text, self.chances = text, chances
        self.calls, self.read = [], 0

    def transcribe(self, samples, language=None, **options):
        self.calls.append({"language": language, **options})
        chances = self.chances if language is None else None  # chances exist only when it had to guess
        top = max(chances, key=lambda pair: pair[1]) if chances else (language, 1.0)
        info = SimpleNamespace(language=top[0], language_probability=top[1], all_language_probs=chances)

        def parts():
            self.read += 1  # counted only when someone asks for the words
            for piece in self.text.split("|"):
                yield SimpleNamespace(text=f" {piece} ")

        return parts(), info


def ears(main, uzbek=None, seconds=3, speech=None):
    decoded = []

    def decode(file, sampling_rate):
        decoded.append((file.read(), sampling_rate))
        return [0.0] * (seconds * RATE)

    made = Ears(main, uzbek, decode, {"main": "Main", "uzbek": "Uzbek"}, speech)
    made.decoded = decoded
    return made


class EarsTests(unittest.TestCase):
    def test_russian_is_written_by_the_main_model(self):
        main = FakeWhisper("Поздравляем!|Вы выиграли приз", [("ru", 0.9), ("uz", 0.05)])
        uzbek = FakeWhisper("unused")
        made = ears(main, uzbek)
        heard = made.hear(b"sound")
        self.assertEqual((heard.text, heard.language, heard.engine),
                         ("Поздравляем! Вы выиграли приз", "ru", "Main"))
        self.assertEqual(heard.seconds, 3)
        self.assertEqual(made.decoded, [(b"sound", RATE)])  # the bytes are read in memory
        self.assertEqual((len(main.calls), uzbek.calls), (1, []))

    def test_uzbek_goes_to_the_uzbek_model_and_the_main_one_only_finds_the_language(self):
        main = FakeWhisper("türkçe gibi", [("tr", 0.5), ("uz", 0.3), ("ru", 0.1)])  # takes Uzbek for Turkish
        uzbek = FakeWhisper("siz yutdingiz")
        heard = ears(main, uzbek).hear(b"sound")
        self.assertEqual((heard.text, heard.language, heard.engine), ("siz yutdingiz", "uz", "Uzbek"))
        self.assertEqual(uzbek.calls[0]["language"], "uz")
        self.assertEqual(main.read, 0)  # its words were never asked for, so it did not write any

    def test_without_an_uzbek_model_the_main_one_is_told_which_language_to_write(self):
        main = FakeWhisper("siz yutdingiz", [("tr", 0.6), ("uz", 0.3)])
        heard = ears(main).hear(b"sound")
        self.assertEqual([call["language"] for call in main.calls], [None, "uz"])
        self.assertEqual((heard.language, heard.engine), ("uz", "Main"))

        sure = FakeWhisper("siz yutdingiz", [("uz", 0.8), ("tr", 0.1)])
        ears(sure).hear(b"sound")
        self.assertEqual([call["language"] for call in sure.calls], [None])  # its own guess was Uzbek

    def test_another_language_is_written_down_but_not_called_ours(self):
        main = FakeWhisper("Hello, your card is blocked", [("en", 0.96), ("ru", 0.01), ("uz", 0.001)])
        heard = ears(main).hear(b"sound")
        self.assertEqual((heard.text, heard.language), ("Hello, your card is blocked", ""))
        self.assertEqual([call["language"] for call in main.calls], [None])  # left as the model wrote it

        unsure = FakeWhisper("siz yutdingiz", [("tr", 0.3), ("uz", 0.25), ("en", 0.2), ("fa", 0.25)])
        self.assertEqual(ears(unsure).hear(b"sound").language, "uz")  # sure of no language: taken for Uzbek

    def test_uzbek_is_marked_weak_until_it_has_its_own_model(self):
        guess = [("kk", 0.6), ("bo", 0.2), ("az", 0.1)]  # how Whisper took Uzbek speech when measured
        alone = ears(FakeWhisper("siz yutdingiz", guess))
        heard = alone.hear(b"sound")
        self.assertEqual((heard.language, heard.weak, alone.weak_in()), ("uz", True, voice.WEAK))
        both = ears(FakeWhisper("x", guess), FakeWhisper("siz yutdingiz"))
        heard = both.hear(b"sound")
        self.assertEqual((heard.language, heard.weak, both.weak_in()), ("uz", False, frozenset()))
        self.assertFalse(ears(FakeWhisper("вы выиграли", [("ru", 0.9)])).hear(b"sound").weak)
        other = ears(FakeWhisper("hello", [("en", 0.9)])).hear(b"sound")
        self.assertEqual((other.language, other.weak), ("", False))
        # Tibetan is one of its wrong guesses for Uzbek, and a spread of small chances is no other language
        self.assertEqual(ears(FakeWhisper("x", [("bo", 0.7), ("kk", 0.2)])).hear(b"sound").language, "uz")
        self.assertEqual(ears(FakeWhisper("x", [("ht", 0.24), ("az", 0.18)])).hear(b"sound").language, "uz")
        # a little Belarusian in the spread does not make it Russian: only a sure guess is judged
        unsure = ears(FakeWhisper("x", [("ht", 0.31), ("be", 0.18), ("ps", 0.05)])).hear(b"sound")
        self.assertEqual((unsure.language, unsure.weak), ("uz", True))

    def test_silence_is_cut_and_one_wrong_word_does_not_pull_the_next(self):
        main = FakeWhisper("salom", [("uz", 0.9)])
        ears(main).hear(b"sound")
        self.assertTrue(main.calls[0]["vad_filter"])
        self.assertFalse(main.calls[0]["condition_on_previous_text"])

    def test_too_long_and_no_speech(self):
        main = FakeWhisper("salom", [("uz", 0.9)])
        with self.assertRaises(TooLong):
            ears(main, seconds=voice.MAX_SECONDS + 1).hear(b"sound")
        heard = ears(main, speech=lambda samples: False).hear(b"sound")
        self.assertEqual((heard.text, heard.language), ("", ""))
        self.assertEqual(main.calls, [])  # nobody speaks: the model is not asked at all
        self.assertEqual(ears(main, speech=lambda samples: True).hear(b"sound").text, "salom")

    def test_the_card_names_every_model_in_use(self):
        self.assertEqual(ears(FakeWhisper("")).describe(), "Main")
        self.assertEqual(ears(FakeWhisper(""), FakeWhisper("")).describe(), "Main, Uzbek")


class InstalledTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def model(self, name, about=True):
        folder = self.folder / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "model.bin").write_bytes(b"weights")
        if about:
            (folder / "about.json").write_text(json.dumps({"name": f"Model {name}"}), encoding="utf-8")

    def test_voice_is_off_until_the_package_and_a_named_model_are_there(self):
        with mock.patch.object(voice, "_has_package", return_value=False):
            lacks = voice.missing(self.folder)
            self.assertEqual(len(lacks), 2)
            self.assertIn("pip install -r requirements-voice.txt", lacks[0])
            self.assertIn("python -m scamdet.voice --install", lacks[1])
            self.assertIsNone(voice.load(self.folder))
            self.assertEqual(voice.installed(self.folder), "")
        with mock.patch.object(voice, "_has_package", return_value=True):
            self.assertEqual(len(voice.missing(self.folder)), 1)
            self.model("main", about=False)
            self.assertEqual(len(voice.missing(self.folder)), 1)  # a model nobody named is not used
            self.model("main")
            self.assertEqual(voice.missing(self.folder), [])
            self.assertEqual(voice.installed(self.folder), "Model main")
            self.model("uzbek")
            self.assertEqual(voice.installed(self.folder), "Model main, Model uzbek")

    def test_load_reads_the_models_from_their_folders_on_the_processor(self):
        class PackageModel:  # what the package's WhisperModel is to our code: a class with encode
            def __init__(self, path, **how):
                self.name, self.how, self.readings = Path(path).name, how, 0

            def encode(self, features):
                self.readings += 1
                return f"reading {self.readings}"

        package = types.ModuleType("faster_whisper")
        package.WhisperModel = PackageModel
        package.decode_audio = object()
        vad = types.ModuleType("faster_whisper.vad")
        vad.get_speech_timestamps = mock.Mock(return_value=[])
        self.model("main")
        with mock.patch.dict(sys.modules, {"faster_whisper": package, "faster_whisper.vad": vad}), \
                mock.patch.object(voice, "_has_package", return_value=True):
            made = voice.load(self.folder)
            self.assertIsInstance(made.main, PackageModel)
            self.assertEqual(made.main.how, {"device": "cpu", "compute_type": "int8", "cpu_threads": voice.THREADS})
            self.assertEqual((made.main.name, made.uzbek, made.describe()), ("main", None, "Model main"))
            self.assertIs(made.decode, package.decode_audio)
            self.assertFalse(made.speech("samples"))  # no stretch of speech was found
            vad.get_speech_timestamps.return_value = [{"start": 0, "end": 16000}]
            self.assertTrue(made.speech("samples"))

            # the slow part, reading the sound, is done once for the language and the words
            sound = np.arange(12.0).reshape(3, 4)
            shorter = sound.copy()
            shorter[:, 3] = 0  # the package cuts one frame off before writing
            self.assertEqual(made.main.encode(sound), "reading 1")
            self.assertEqual(made.main.encode(shorter), "reading 1")
            self.assertEqual(made.main.encode(sound + 1), "reading 2")  # another sound is read anew
            self.assertEqual(made.main.encode(sound), "reading 3")  # only the last reading is kept
            self.assertEqual(made.main.readings, 3)

            self.model("uzbek")
            made = voice.load(self.folder)
            self.assertEqual((made.uzbek.name, made.describe()), ("uzbek", "Model main, Model uzbek"))
            made.main.encode(sound)
            self.assertEqual(made.uzbek.encode(sound), "reading 1")  # each model keeps its own reading

    def test_install_fetches_only_named_files_and_uses_the_model_only_if_it_is_the_right_file(self):
        def fetch(repo, revision, local_dir, allow_patterns, token):
            Path(local_dir).mkdir(parents=True, exist_ok=True)
            (Path(local_dir) / "model.bin").write_bytes(b"weights")
            return local_dir

        hub = types.ModuleType("huggingface_hub")
        hub.snapshot_download = mock.Mock(side_effect=fetch)
        with mock.patch.dict(sys.modules, {"huggingface_hub": hub}), \
                mock.patch.object(voice, "_has_package", return_value=True):
            with self.assertRaises(ValueError):  # the pinned checksum is not the one of these bytes
                voice.install(self.folder)
            self.assertEqual(len(voice.missing(self.folder)), 1)  # fetched, but not used

            right = voice.sha256_of(self.folder / "main" / "model.bin")
            with mock.patch.dict(voice.MAIN, {"sha256": right}):
                voice.install(self.folder)
            self.assertEqual(voice.missing(self.folder), [])
            self.assertEqual(voice.installed(self.folder), voice.MAIN["name"])
        hub.snapshot_download.assert_called_with(
            voice.MAIN["repo"], revision=voice.MAIN["revision"],
            local_dir=str(self.folder / "main"), allow_patterns=voice.MODEL_FILES, token=False,
        )
        about = json.loads((self.folder / "main" / "about.json").read_text(encoding="utf-8"))
        self.assertEqual(about["license"], "MIT")
        # every file is asked for by its full name; only the vocabulary's ending may differ
        self.assertEqual([name for name in voice.MODEL_FILES if "*" in name], ["vocabulary.*"])


class StandInEars:
    """Hears each recording as the text written in the file itself."""

    def describe(self):
        return "Stand-in"

    def hear(self, sound):
        text, _, language = sound.decode("utf-8").partition("#")
        return Heard(text, language or "uz", 10.0, 2.0, "stand-in")


class MeasureTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        heard = {
            "a.ogg": SCAM_UZ + "#uz",  # heard exactly
            "b.ogg": "Salom, ertaga soat oltida kafeda#uz",  # one word wrong, one dropped
            "c.ogg": SCAM_RU + "#uz",  # the words are right, the language is not
        }
        for name, text in heard.items():
            (self.folder / name).write_bytes(text.encode("utf-8"))
        (self.folder / "texts.tsv").write_text(
            "# file\ttext\tlanguage\n\n"
            f"a.ogg\t{SCAM_UZ}\tuz\n"
            f"b.ogg\t{NORMAL_UZ}\tuz\n"
            f"c.ogg\t{SCAM_RU}\tru\n",
            encoding="utf-8",
        )

    def test_another_alphabet_or_a_comma_is_not_an_error(self):
        self.assertEqual(voice.words("Siz YUTDINGIZ, kartangiz!"), ["siz", "yutdingiz", "kartangiz"])
        self.assertEqual(voice.words("Сиз ютдингиз"), voice.words("siz yutdingiz"))
        self.assertEqual(voice.word_errors([], ["a", "b"]), 2)
        self.assertEqual(voice.word_errors(["a", "b", "c"], ["a", "b", "c"]), 0)
        self.assertEqual(voice.word_errors(["a", "b", "c"], ["b", "c"]), 1)

    def test_word_errors_and_verdicts_are_counted_by_language(self):
        found = voice.measure(StandInEars(), self.folder, tiny_detector())
        uzbek, russian = found["uz"], found["ru"]
        self.assertEqual((uzbek["files"], uzbek["language_right"]), (2, 2))
        self.assertEqual(uzbek["words"], len(voice.words(SCAM_UZ)) + len(voice.words(NORMAL_UZ)))
        self.assertEqual(uzbek["errors"], 2)
        self.assertEqual(uzbek["same_verdict"], 2)
        self.assertEqual((russian["files"], russian["errors"], russian["language_right"]), (1, 0, 0))
        self.assertEqual(uzbek["worst"][0][1], "b.ogg")  # the recording that was heard worst comes first

        report = "\n".join(voice.measure_lines(found, "Stand-in", with_verdicts=True))
        self.assertIn("Speech model: Stand-in.", report)
        self.assertIn("| 2 of 2 | 2 of 2 | 0.20 s per second of sound |", report)
        self.assertIn("| ru | 1 |", report)
        self.assertIn("0 of 1", report)  # the language was found wrong
        self.assertIn("- `b.ogg`", report)
        self.assertNotIn("2 of 2 | 2 of 2", "\n".join(voice.measure_lines(found, "x", with_verdicts=False)))


class CommandLineTests(unittest.TestCase):
    def run_main(self, *arguments):
        printed = io.StringIO()
        with mock.patch("sys.argv", ["voice", *arguments]), contextlib.redirect_stdout(printed):
            try:
                voice.main()
                code = 0
            except SystemExit as stopped:
                code = stopped.code
        return code, printed.getvalue()

    def test_it_says_what_is_missing(self):
        with mock.patch.object(voice, "missing", return_value=["the package", "the model"]):
            code, printed = self.run_main()
            self.assertEqual(code, 0)  # off is not an error: the bot works without it
            self.assertIn("Voice messages are OFF", printed)
            self.assertIn("  - the model", printed)
            self.assertEqual(self.run_main("message.ogg")[0], 1)
        with mock.patch.object(voice, "_has_package", return_value=False):
            code, printed = self.run_main("--install")
            self.assertEqual(code, 1)
            self.assertIn("pip install -r requirements-voice.txt", printed)

    def test_a_recording_is_written_down_and_judged(self):
        with tempfile.TemporaryDirectory() as folder:
            recording = Path(folder) / "message.ogg"
            recording.write_bytes(SCAM_UZ.encode("utf-8"))
            with mock.patch.object(voice, "missing", return_value=[]), \
                    mock.patch.object(voice, "installed", return_value="Stand-in"), \
                    mock.patch.object(voice, "load", return_value=StandInEars()), \
                    mock.patch("scamdet.predict.Detector.load", return_value=tiny_detector()):
                code, printed = self.run_main(str(recording))
                self.assertEqual(code, 0)
                self.assertIn("Voice messages are ON. Reused speech model: Stand-in.", printed)
                self.assertIn("Heard (uz, 10 s of sound, 2.0 s to write, stand-in):", printed)
                self.assertIn("Firibgarlikka o'xshaydi", printed)

                (Path(folder) / "texts.tsv").write_text(f"message.ogg\t{SCAM_UZ}\tuz\n", encoding="utf-8")
                out = Path(folder) / "voice.md"
                code, printed = self.run_main("--measure", folder, "--out", str(out))
                self.assertEqual(code, 0)
                self.assertIn("| uz | 1 |", printed)
                self.assertIn("1 of 1 | 1 of 1", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
