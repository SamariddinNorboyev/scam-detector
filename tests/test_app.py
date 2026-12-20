"""The app file reader, the judging code, the training run and the terminal check.

All messages here are made up.
"""

import contextlib
import io
import random
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from unittest import mock

import numpy as np

from scamdet import apk, check, data, train
from scamdet.app.texts import TEXTS
from scamdet.attack import disguise
from scamdet.features import Vectorizer
from scamdet.masking import mask_text
from scamdet.models import MODELS, Ensemble, Softmax
from scamdet.predict import MAX_CHARS, Detector, save_model
from scamdet.text import clean
from tests.helpers import NORMAL, NORMAL_UZ, SCAM, SCAM_KINDS, SCAM_UZ, fake_apk, tiny_detector


class ApkTests(unittest.TestCase):
    def test_permissions_are_found_in_both_text_forms(self):
        names = ("READ_SMS", "BIND_ACCESSIBILITY_SERVICE", "INTERNET")
        for utf16 in (True, False):
            self.assertEqual(apk.risky_kinds(fake_apk(names, utf16)), ["sms_read", "screen"])

    def test_a_longer_name_is_not_taken_for_a_shorter_one(self):
        self.assertEqual(apk.risky_kinds(fake_apk(("READ_SMS_LOG_OF_SOMETHING", "CAMERA"))), [])
        self.assertTrue(apk.asks_for(b'<uses-permission android:name="android.permission.SEND_SMS"/>', "SEND_SMS"))

    def test_files_that_cannot_be_read(self):
        self.assertIsNone(apk.risky_kinds(b"not a zip at all"))
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("classes.dex", b"x")
        self.assertIsNone(apk.risky_kinds(buffer.getvalue()))  # no manifest inside
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("AndroidManifest.xml", b"\x00" * (apk.MAX_MANIFEST_BYTES + 1))
        self.assertIsNone(apk.risky_kinds(buffer.getvalue()))  # a manifest that is far too large


class PredictTests(unittest.TestCase):
    def setUp(self):
        self.detector = tiny_detector()

    def test_scam_message_gets_reasons_and_its_link_site(self):
        verdict = self.detector.check(SCAM_UZ)
        self.assertEqual(verdict.label, "scam")
        self.assertEqual(verdict.links, ["yutuq-uz.top"])
        self.assertIn("<PHONE>", verdict.masked)
        self.assertTrue(verdict.reasons)
        self.assertTrue(all(reason in verdict.masked for reason in verdict.reasons))
        self.assertEqual(self.detector.check(NORMAL_UZ).label, "normal")
        self.assertEqual(self.detector.check(NORMAL_UZ).reasons, [])

    def test_app_lines_decide_the_label(self):
        chance = self.detector.check(SCAM_UZ).probability
        self.detector.thresholds = {"scam": chance + 0.01, "unsure": chance - 0.01, "group": 0.99}
        self.assertEqual(self.detector.check(SCAM_UZ).label, "unsure")
        self.detector.thresholds = {"scam": 0.999, "unsure": chance + 0.01, "group": 0.999}
        self.assertEqual(self.detector.check(SCAM_UZ).label, "normal")

    def test_rules_about_files_and_links_do_not_need_the_model(self):
        self.assertEqual(self.detector.check(NORMAL_UZ, file_name="Rasm.APK").risky_file, "apk")
        self.assertEqual(self.detector.check("Ko'ring: https://fayl-uz.top/Rasm.apk").risky_file, "apk")
        self.assertEqual(self.detector.check(NORMAL_UZ, file_name="hisobot.pdf").risky_file, "")

    def test_input_the_model_cannot_judge(self):
        for text, note in (("", "empty"), (None, "empty"), ("   ", "empty"),
                           ("Please verify your account and click the link", "other_language"),
                           ("Kecha bozordan qovun, tarvuz, uzum sotib oldik", "unknown_words")):
            verdict = self.detector.check(text)
            self.assertEqual((verdict.label, verdict.note, verdict.probability), ("unknown", note, None))

    def test_long_input_is_cut(self):
        verdict = self.detector.check((SCAM_UZ + " ") * 60)
        self.assertTrue(verdict.cut)
        self.assertEqual(verdict.label, "scam")
        self.assertFalse(self.detector.check(SCAM_UZ).cut)

    def test_model_file_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "models" / "m.npz"
            info = {"sample": True, "thresholds": {"scam": 0.7, "unsure": 0.5, "group": 0.95}}
            save_model(path, self.detector.vectorizer, self.detector.model, info)
            loaded = Detector.load(path)
            np.testing.assert_allclose(loaded.probability_of(SCAM), self.detector.probability_of(SCAM))
            self.assertTrue(loaded.is_sample)
            self.assertEqual(loaded.thresholds["scam"], 0.7)
            with self.assertRaises(FileNotFoundError) as missing:
                Detector.load(Path(folder) / "none.npz")
            self.assertIn("python -m scamdet.train", str(missing.exception))

    def test_kind_of_scam_is_named_only_for_scam_and_only_when_sure(self):
        detector = tiny_detector(kinds=True)
        self.assertEqual(detector.check(SCAM_UZ).scam_type, "prize")
        self.assertEqual(detector.check(SCAM[1]).scam_type, "bank")
        self.assertEqual(detector.check(NORMAL_UZ).scam_type, "")
        self.assertEqual(tiny_detector().check(SCAM_UZ).scam_type, "")  # no second model
        self.assertEqual(tiny_detector().check(SCAM_UZ, file_name="Rasm.apk").scam_type, "apk")  # a rule
        with mock.patch("scamdet.predict.KIND_LINE", 1.01):
            self.assertEqual(detector.check(SCAM_UZ).scam_type, "")

    def test_kind_model_is_saved_in_the_same_file(self):
        detector = tiny_detector(kinds=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "m.npz"
            save_model(path, detector.vectorizer, detector.model, detector.meta,
                       detector.kind_model, detector.kinds)
            loaded = Detector.load(path)
        self.assertEqual(loaded.kinds, ["bank", "prize"])
        self.assertEqual([loaded.check(text).scam_type for text in SCAM], SCAM_KINDS)

    def test_steps_start_with_the_masked_text(self):
        steps = self.detector.steps(SCAM_UZ)
        self.assertEqual(steps[0][0], "mask")
        self.assertNotIn("123 45 67", " ".join(text for _, text in steps))
        self.assertEqual(len({text for _, text in steps}), len(steps))  # only steps that changed it
        self.assertEqual(self.detector.steps(""), [("mask", "")])


class ModelTests(unittest.TestCase):
    """The two models added for the bot: the kind of scam, and the vote of three."""

    def setUp(self):
        self.vectorizer = Vectorizer(kind="both", min_count=1, signs=True).fit(SCAM + NORMAL)
        self.rows = self.vectorizer.transform(SCAM + NORMAL)
        self.labels = np.array([1.0] * len(SCAM) + [0.0] * len(NORMAL))

    def test_softmax_learns_three_kinds_and_its_chances_add_up_to_one(self):
        kinds = np.array([0] * 8 + [1] * 4 + [2] * 4)
        model = Softmax().fit(self.rows, kinds, 3)
        chances = model.probabilities(self.rows)
        np.testing.assert_allclose(chances.sum(axis=1), 1.0)
        self.assertEqual(chances.argmax(axis=1).tolist(), kinds.tolist())
        self.assertLess(model.history[-1], model.history[0])  # the loss went down

    def test_softmax_slope_matches_the_measured_one(self):
        """The same check the network gets: nudge a weight and watch the loss."""
        kinds = np.array([0] * 8 + [1] * 4 + [2] * 4)
        model = Softmax(rounds=3, l2=0.0).fit(self.rows, kinds, 3)
        truth = np.eye(3)[kinds]

        def loss():
            p = model.probabilities(self.rows)
            return float(-np.log(p[np.arange(len(kinds)), kinds]).mean())

        by_formula = self.rows.t_dot((model.probabilities(self.rows) - truth)[:, 1]) / len(kinds)
        column = int(np.abs(by_formula).argmax())
        kept = model.weights[column, 1]
        model.weights[column, 1] = kept + 1e-5
        up = loss()
        model.weights[column, 1] = kept - 1e-5
        down = loss()
        model.weights[column, 1] = kept
        self.assertAlmostEqual((up - down) / 2e-5, by_formula[column], places=6)

    def test_the_vote_is_the_average_of_its_three_members(self):
        mix = Ensemble().fit(self.rows, self.labels, check=(self.rows, self.labels))
        said = mix.member_probabilities(self.rows)
        self.assertEqual(sorted(said), ["lr", "nb", "nn"])
        np.testing.assert_allclose(mix.probability(self.rows), np.mean(list(said.values()), axis=0))
        self.assertTrue(((mix.probability(self.rows) >= 0.5) == self.labels.astype(bool)).all())

        again = MODELS["mix"](**mix.settings())  # the way a saved model is rebuilt
        again.set_params(mix.params())
        np.testing.assert_allclose(again.probability(self.rows), mix.probability(self.rows))
        self.assertEqual(mix.without_check().settings()["nn"]["rounds"], max(mix.members[2].best_round, 1))

    def test_a_voting_model_round_trips_through_its_file_and_shows_the_vote(self):
        mix = Ensemble().fit(self.rows, self.labels, check=(self.rows, self.labels))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "m.npz"
            save_model(path, self.vectorizer, mix, {"sample": True})
            loaded = Detector.load(path)
        np.testing.assert_allclose(loaded.probability_of(SCAM), mix.probability(self.vectorizer.transform(SCAM)))
        votes = loaded.votes(loaded.check(SCAM_UZ).masked)
        self.assertEqual(sorted(votes), ["lr", "nb", "nn"])
        self.assertEqual(tiny_detector().votes("salom"), {})
        self.assertIn(TEXTS["uz"]["how_votes"].split("{")[0], check.answer(loaded, SCAM_UZ, how=True))

    def test_a_model_file_from_before_the_new_steps_is_read_as_it_was_trained(self):
        state = self.vectorizer.state()
        for key in ("tricks", "signs"):
            del state[key]
        old = Vectorizer.from_state(state, self.vectorizer.idf)
        self.assertEqual((old.tricks, old.signs), (False, False))


class HiddenWordsTests(unittest.TestCase):
    def test_the_cleaning_step_undoes_most_of_the_disguise(self):
        rng = random.Random(1)
        same = 0
        for text in [mask_text(text) for text in SCAM] * 5:
            hidden = disguise(text, rng, share=1.0)
            self.assertNotEqual(hidden, text)
            same += clean(hidden) == clean(text)
            self.assertNotEqual(clean(hidden, tricks=False), clean(text))
        # not all 40: a word written apart next to a one-letter word ("к а р т ы и") reads as one
        self.assertGreater(same, 25)

    def test_tags_are_never_disguised(self):
        hidden = disguise("Kiring: <URL:karta-himoya.xyz> <PHONE> <FILE:apk>", random.Random(0), share=1.0)
        for tag in ("<URL:karta-himoya.xyz>", "<PHONE>", "<FILE:apk>"):
            self.assertIn(tag, hidden)

    def test_same_seed_gives_the_same_disguise(self):
        self.assertEqual(disguise(SCAM_UZ, random.Random(5)), disguise(SCAM_UZ, random.Random(5)))


class TerminalCheckTests(unittest.TestCase):
    """python -m scamdet.check prints what the bot would answer."""

    def test_answers_like_the_bot(self):
        detector = tiny_detector(sample=True, kinds=True)
        shown = check.answer(detector, SCAM_UZ)
        self.assertIn("🚨 Firibgarlikka o'xshaydi", shown)
        self.assertIn(TEXTS["uz"]["advice_prize"], shown)
        self.assertIn("yutuq-uz[.]top", shown)
        self.assertIn(TEXTS["uz"]["sample_note"], shown)
        self.assertIn("✅", check.answer(detector, NORMAL_UZ))
        self.assertEqual(check.answer(detector, "   ", lang="ru"), TEXTS["ru"]["only_text"])
        self.assertEqual(check.answer(detector, "Please click the link to verify your account"),
                         TEXTS["uz"]["other_language"])

    def test_how_adds_the_steps_and_says_sample_once(self):
        shown = check.answer(tiny_detector(sample=True), SCAM_UZ, how=True)
        self.assertIn(TEXTS["uz"]["how_title"], shown)
        self.assertIn("<PHONE>", shown)
        self.assertEqual(shown.count(TEXTS["uz"]["sample_note"]), 1)

    def test_command_line(self):
        printed = io.StringIO()
        with mock.patch.object(check.Detector, "load", return_value=tiny_detector()), \
                mock.patch("sys.argv", ["check", "Salom,", "ertaga", "soat", "beshda", "uchrashamizmi?"]), \
                contextlib.redirect_stdout(printed):
            check.main()
        self.assertIn("Oddiy xabarga o'xshaydi", printed.getvalue())

    def test_the_model_card_names_the_speech_model_when_one_is_installed(self):
        for installed, own in (("", "model_own"), ("Whisper (test)", "model_own_voice")):
            printed = io.StringIO()
            with mock.patch.object(check.Detector, "load", return_value=tiny_detector()), \
                    mock.patch.object(check.voice, "installed", return_value=installed), \
                    mock.patch("sys.argv", ["check", "--model"]), contextlib.redirect_stdout(printed):
                check.main()
            self.assertIn(TEXTS["uz"][own], printed.getvalue())
            self.assertEqual("Whisper (test)" in printed.getvalue(), bool(installed))


class TrainTests(unittest.TestCase):
    """One whole training run on the made-up sample, written to a temporary folder."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.out = Path(cls.folder.name) / "results"
        cls.model_path = Path(cls.folder.name) / "model.npz"
        with contextlib.redirect_stdout(io.StringIO()):
            cls.result = train.run(sample=True, quick=True, out=cls.out, model_path=cls.model_path)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_every_result_file_is_written(self):
        for name in ("table.md", "log.csv", "data_summary.md", "cleaning_examples.md", "errors.md"):
            self.assertTrue((self.out / name).stat().st_size > 0, name)
        table = (self.out / "table.md").read_text(encoding="utf-8")
        self.assertIn("SAMPLE DATA", table)
        for number in ("1", "2", "3", "4", "5", "6", "7", "8", "9a", "9b", "9c", "10", "11", "12"):
            self.assertIn(f"\n| {number} | ", table)
        examples = (self.out / "cleaning_examples.md").read_text(encoding="utf-8")
        self.assertIn("<PHONE>", examples)
        self.assertIn("| tricks | Tricks that hide a word are undone |", examples)

    def test_the_kind_model_and_the_hidden_words_test_are_reported_and_saved(self):
        table = (self.out / "table.md").read_text(encoding="utf-8")
        info = self.result["info"]
        self.assertIn("## What kind of scam", table)
        self.assertIn("## Hidden words", table)
        kinds, hidden = info["kinds"], info["hidden"]
        self.assertEqual(sum(n for _, n, _ in kinds["by_kind"]), kinds["held"])
        self.assertEqual(sum(right for _, _, right in kinds["by_kind"]), kinds["right"])
        scam_in_test = sum(example.label for example in self.result["test"])
        self.assertEqual(hidden["scam"], scam_in_test)
        for key in ("without", "with"):
            self.assertLessEqual(max(hidden[key].values()), scam_in_test)
        self.assertGreaterEqual(hidden["with"]["every"], hidden["without"]["every"])

        detector = Detector.load(self.model_path)
        self.assertEqual(detector.kinds, kinds["kinds"])
        self.assertEqual(detector.meta["kind_facts"]["right"], kinds["right"])
        self.assertTrue(detector.vectorizer.tricks)
        self.assertIn(TEXTS["uz"]["model_title"], check.model_text(detector, TEXTS["uz"]))

    def test_exactly_one_model_row_is_selected(self):
        selected = [row for row in self.result["rows"] if row.selected]
        self.assertEqual(len(selected), 1)
        self.assertIn(selected[0].number, {"3", "4", "5", "6", "9a", "9b", "9c", "11", "12"})
        self.assertIn(f"Row {selected[0].number} ", self.result["info"]["why"])

    def test_every_row_is_measured_on_the_same_test_messages(self):
        sizes = {
            sum(row.test[key] for key in ("tp", "fp", "fn", "tn"))
            for row in self.result["rows"] if row.test
        }
        self.assertEqual(len(sizes), 1)

    def test_saved_model_is_marked_as_sample_and_answers(self):
        detector = Detector.load(self.model_path)
        self.assertTrue(detector.is_sample)
        self.assertEqual(detector.meta["row"], self.result["winner"].number)
        self.assertLess(detector.thresholds["unsure"], detector.thresholds["scam"])
        self.assertIn(detector.check(SCAM_UZ).label, ("scam", "unsure", "normal", "unknown"))

    def test_same_seed_gives_the_same_numbers(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            again = train.run(sample=True, quick=True, out=Path(folder) / "r",
                              model_path=Path(folder) / "m.npz")
        first = [(row.number, row.check and row.check["f1"]) for row in self.result["rows"]]
        self.assertEqual(first, [(row.number, row.check and row.check["f1"]) for row in again["rows"]])

    def test_public_sets_fill_rows_7_and_8_and_never_reach_the_test_set(self):
        extra = [data.Example(text, 1, source="public:made_up") for text in SCAM] + \
                [data.Example(text, 0, source="public:made_up") for text in NORMAL]
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(data, "load_public", return_value=extra):
            result = train.run(sample=True, quick=True, with_public=True, out=Path(folder) / "r",
                               model_path=Path(folder) / "m.npz")
            summary = (Path(folder) / "r" / "data_summary.md").read_text(encoding="utf-8")
        rows = {row.number: row for row in result["rows"]}
        self.assertIsNotNone(rows["7"].test)
        self.assertIsNotNone(rows["8"].test)
        self.assertFalse(rows["7"].selectable)  # a model that saw none of our messages is never chosen
        self.assertEqual(rows["7"].test["tp"] + rows["7"].test["fn"], rows["5"].test["tp"] + rows["5"].test["fn"])
        self.assertIn("Public sets (training only)", summary)
        table = result["info"]["trained_on"]
        self.assertTrue(all(not name.startswith("public:") for name in table) or result["winner"].number == "8")
        self.assertEqual(self.result["rows"][6].note, "not part of a sample run (add --public to try it)")

    def test_too_few_kinds_means_no_second_model(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(train, "MIN_KINDS", 10**6):
            result = train.run(sample=True, quick=True, out=Path(folder) / "r",
                               model_path=Path(folder) / "m.npz")
            table = (Path(folder) / "r" / "table.md").read_text(encoding="utf-8")
            detector = Detector.load(Path(folder) / "m.npz")
        self.assertEqual(result["info"]["kinds"], {})
        self.assertIn("No second model", table)
        self.assertEqual((detector.kinds, detector.kind_model), ([], None))

    def test_within_one_point_the_simpler_row_wins(self):
        def row(number, f1, selectable=True):
            return train.Row(number, "approach", "", check={"f1": f1}, selectable=selectable)

        self.assertEqual(train.choose([row("3", 0.900), row("5", 0.905), row("9a", 0.909)]).number, "3")
        self.assertEqual(train.choose([row("3", 0.90), row("5", 0.92)]).number, "5")
        self.assertEqual(train.choose([row("2", 0.99, selectable=False), row("4", 0.80)]).number, "4")

    def test_too_few_messages_stops_with_instructions(self):
        few = [data.Example("Siz yutdingiz", 1), data.Example("Salom, qalaysiz", 0)]
        with mock.patch.object(data, "load_own", return_value=(few, Counter())), \
                mock.patch.object(data, "agreement", return_value={}), \
                self.assertRaises(SystemExit) as stopped:
            train.run(sample=False, out=self.out / "none", model_path=self.out / "none.npz")
        self.assertIn("Not enough labelled messages", str(stopped.exception))
        self.assertFalse((self.out / "none.npz").exists())


if __name__ == "__main__":
    unittest.main()
