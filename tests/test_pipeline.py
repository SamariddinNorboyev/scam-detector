"""Cleaning, data splitting, features, measures and the three models.

All messages here are made up. The tests check that the parts do what they
say; they do not check how good a model is.
"""

import contextlib
import csv
import importlib.util
import io
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

from scamdet import data, public
from scamdet.features import Rows, Vectorizer
from scamdet.masking import mask_text
from scamdet.metrics import app_thresholds, confusion, log_loss, scores, sigmoid
from scamdet.models import MODELS, Ensemble, LogisticRegression, NaiveBayes, NeuralNet
from scamdet.models.baseline import AlwaysNormal, KeywordRules
from scamdet.models.gradcheck import largest_difference
from scamdet.sample import make_sample
from scamdet.text import clean, detect_language, features, is_piece, pieces, signs, tokens, trace, undo_tricks
from tests.helpers import NORMAL, SCAM


class TextTests(unittest.TestCase):
    def test_cyrillic_and_latin_spellings_become_the_same_text(self):
        self.assertEqual(clean("Табриклаймиз! Сиз ютдингиз"), clean("Tabriklaymiz! Siz yutdingiz"))
        self.assertEqual(clean("Салом", latin=False), "салом")

    def test_digits_apostrophes_and_case(self):
        self.assertEqual(clean("SIZ 5 000 000 soʻm yutdingiz"), "siz 0 000 000 so'm yutdingiz")

    def test_tags_are_kept_whole_and_links_keep_only_their_ending(self):
        text = clean("QO'NG'IROQ <PHONE> <URL:yutuq-uz.top/*.apk> <LINK_MISMATCH>")
        for part in ("<PHONE>", "<URL>", "<TLD:top>", "<FILE:apk>", "<LINK_MISMATCH>", "qo'ng'iroq"):
            self.assertIn(part, text)
        self.assertNotIn("yutuq", text)
        self.assertIn("<PHONE>", tokens(text))

    def test_letter_pieces_mark_the_ends_of_a_word(self):
        found = pieces("karta")
        self.assertIn("_ka", found)
        self.assertIn("rta_", found)
        self.assertTrue(all(3 <= len(piece) <= 5 for piece in found))
        self.assertIn("karta", features("karta <PHONE>", "words"))
        self.assertIn("<PHONE>", features("karta <PHONE>", "pieces"))

    def test_language_of_a_message(self):
        self.assertEqual(detect_language("Salom, bugun uchrashamizmi? Rahmat sizga"), "uz")
        self.assertEqual(detect_language("Ҳурматли мижоз, картангиз блокланди"), "uz_cyrl")
        self.assertEqual(detect_language("Уважаемый клиент, ваша карта заблокирована"), "ru")
        self.assertEqual(detect_language("Please click the link to verify your account"), "other")

    def test_trace_shows_every_step_from_the_original_to_the_clean_text(self):
        raw = "SIZ yutdingiz! +998 90 123 45 67 https://yutuq-uz.top/a"
        steps = trace(raw)
        self.assertEqual(steps[0], ("original", raw))
        self.assertEqual(steps[1], ("mask", mask_text(raw)))
        self.assertEqual(steps[-1][1], clean(mask_text(raw)))
        self.assertNotIn("123 45 67", steps[1][1])


class TrickTests(unittest.TestCase):
    """The cleaning step that undoes what hides a word from a filter."""

    def test_four_tricks_are_undone(self):
        self.assertEqual(undo_tricks("y u t u q"), "yutuq")
        self.assertEqual(undo_tricks("б.о.н.у.с"), "бонус")
        self.assertEqual(undo_tricks("b0nus w1n k4rta"), "bonus win karta")
        self.assertEqual(undo_tricks("saloooom raaahmat"), "salom rahmat")
        self.assertEqual(undo_tricks("b\u043enus"), "bonus")  # a Cyrillic "о"
        self.assertEqual(undo_tricks("\u0441у\u043c"), "сум")  # all Cyrillic already: untouched
        self.assertEqual(undo_tricks("cум"), "сум")  # a Latin "c" in front of Cyrillic "ум"
        self.assertEqual(clean("Ваша ка\u0070та ЗАБЛ\u004fКИРОВАНА"), "vasha karta zablokirovana")

    def test_ordinary_text_is_left_alone(self):
        for text in (
            "salom, ertaga soat 5 da uchrashamiz", "5 000 000 so'm", "и т. д. и т. п.", "s m s kod",
            "ооо namuna", "www", "telegramда yozing", "paymeга o'tkazing", "clickка tashlang",
            "covid19 va mp3", "a. b. c. d.", "<URL> <TLD:top> <PHONE>", "сообщение, алло, касса",
        ):
            self.assertEqual(undo_tricks(text), text, text)

    def test_the_step_can_be_switched_off_and_shows_in_the_trace(self):
        self.assertEqual(clean("B0NUS"), "bonus")
        self.assertEqual(clean("B0NUS", tricks=False), "b0nus")
        self.assertIn(("tricks", "bonus"), trace("B0NUS"))
        self.assertNotIn("tricks", [name for name, _ in trace("B0NUS", tricks=False)])

    def test_signs_tell_how_a_message_is_written(self):
        self.assertEqual(signs("Salom, ertaga dars soat to'qqizda boshlanadi."), [])
        self.assertEqual(signs("TABRIKLAYMIZ! SIZ YUTDINGIZ! Kartani yuboring"), ["<SIGN:caps>", "<SIGN:exclaim>"])
        self.assertEqual(signs("b\u043enus oling"), ["<SIGN:mixed_alphabet>"])
        self.assertEqual(signs("k a r t a ngiz"), ["<SIGN:spaced>"])
        self.assertEqual(signs("b0nus"), ["<SIGN:digit_letter>"])
        self.assertEqual(signs("yutuq\u200b sizniki"), ["<SIGN:hidden_char>"])
        self.assertEqual(signs("🎁🎁🎁 sovg'a"), ["<SIGN:emoji>"])
        self.assertEqual(signs("SMS: <URL:A.B> <PHONE> <CARD>"), [])  # tags are not shouting

    def test_words_and_pieces_together(self):
        both = features("yutuq sizniki <URL> 🎁", "both")
        self.assertEqual([name for name in both if not is_piece(name)], features("yutuq sizniki <URL> 🎁", "words"))
        self.assertEqual([name[1:] for name in both if is_piece(name)], pieces("yutuq") + pieces("sizniki"))
        self.assertIn("~siz", features("siz sizga", "both"))  # the piece inside "sizga" ...
        self.assertEqual(features("siz sizga", "both").count("siz"), 1)  # ... is not the word "siz"
        with self.assertRaises(ValueError):
            features("salom", "sentences")


class DataTests(unittest.TestCase):
    def test_sample_is_the_same_every_time_and_is_masked(self):
        first, second = make_sample(), make_sample()
        self.assertEqual(first, second)
        self.assertEqual({row["label"] for row in first}, {"scam", "normal"})
        self.assertFalse(any("+998" in row["text"] for row in first))

    def test_a_group_of_near_copies_never_sits_in_two_sets(self):
        examples = data.load_sample()
        groups = data.group_near_duplicates(examples)
        train, check, test = data.split(examples, seed=3)
        self.assertEqual(len(train) + len(check) + len(test), len(examples))
        self.assertLess(groups, len(examples))
        in_sets = [{e.group for e in part} for part in (train, check, test)]
        self.assertFalse(in_sets[0] & in_sets[1] or in_sets[0] & in_sets[2] or in_sets[1] & in_sets[2])
        for part in (train, check, test):
            self.assertEqual({e.label for e in part}, {0, 1})
        self.assertEqual([e.text for e in data.split(examples, seed=3)[2]], [e.text for e in test])

    def test_edited_copies_are_one_group(self):
        examples = [
            data.Example("Tabriklaymiz! Siz 5 000 000 so'm yutdingiz, kartangizni yuboring <URL:a.top>", 1),
            data.Example("Tabriklaymiz! Siz 250 000 so'm yutdingiz, kartangizni yuboring <URL:b.xyz>", 1),
            data.Example("Salom, ertaga soat beshda kafeda uchrashamizmi?", 0),
        ]
        self.assertEqual(data.group_near_duplicates(examples), 2)
        self.assertEqual(examples[0].group, examples[1].group)
        self.assertNotEqual(examples[0].group, examples[2].group)

    def test_folds_hold_out_every_message_once(self):
        examples = data.load_sample()
        data.group_near_duplicates(examples)
        held = []
        for train, held_out in data.folds(examples, 5, seed=1):
            self.assertFalse({e.group for e in train} & {e.group for e in held_out})
            held += [id(e) for e in held_out]
        self.assertEqual(sorted(held), sorted(id(e) for e in examples))

    def test_export_is_read_and_unusable_rows_are_counted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "messages.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["id", "text", "label", "scam_type", "n_labels"])
                writer.writerow([1, "Siz yutdingiz <URL:a.top>", "scam", "prize", 2])
                writer.writerow([2, "Salom, qalaysiz bugun?", "normal", "", 1])
                writer.writerow([3, "Bahsli xabar", "disputed", "", 2])
                writer.writerow([4, "Belgilanmagan xabar", "", "", 0])
            examples, left_out = data.load_own(path)
            self.assertEqual([(e.label, e.scam_type, e.n_labels) for e in examples],
                             [(1, "prize", 2), (0, "", 1)])
            self.assertEqual(left_out, Counter({"disputed": 1, "no label": 1}))
            self.assertEqual(data.load_own(Path(folder) / "missing.csv"), ([], Counter()))

    def test_agreement_between_two_labellers(self):
        pairs = [["scam", "scam"], ["normal", "normal"], ["scam", "normal"], ["normal", "normal"]]
        result = data.kappa(pairs)
        self.assertAlmostEqual(result["agreed"], 0.75)
        self.assertAlmostEqual(result["kappa"], 0.5)
        self.assertEqual(data.kappa([]), {"agreed": None, "kappa": None})

    def test_public_sets_are_converted_masked_and_read_back(self):
        with tempfile.TemporaryDirectory() as folder:
            raw, out = Path(folder) / "raw", Path(folder) / "out"
            (raw / "uzbek_spam").mkdir(parents=True)
            (raw / "uz_ru_phishing").mkdir(parents=True)
            (raw / "uzbek_spam" / "train.jsonl").write_text(
                '{"text": "Yutuq! Qo\'ng\'iroq qiling +998 90 123 45 67", "label": "spam"}\n'
                '{"text": "Chegirma! Buyurtma: [link] yoki example.com", "label": "spam"}\n'
                '{"text": "Ertaga dars bo\'ladi", "label": "normal"}\n', encoding="utf-8")
            (raw / "uz_ru_phishing" / "phishing_legitimate_dataset.csv").write_text(
                "text,label\nВаша карта заблокирована: http://ivanov.biz/,0\nЗавтра встреча в пять,1\n"
                "Ваша карта заблокирована: https://www.petrov.ru/,0\nВы выиграли приз,0\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as printed:
                counts = public.convert(raw, out)
                swapped = public.convert(raw, out / "swapped", phishing_label="1")
            self.assertEqual(counts["uzbek_spam"], Counter(scam=2, normal=1))
            # the same template with another made-up site is one message
            self.assertEqual(counts["uz_ru_phishing"], Counter(scam=2, normal=1))
            self.assertEqual(swapped["uz_ru_phishing"], Counter(normal=2, scam=1))
            self.assertIn("4 rows, 3 different after cleaning", printed.getvalue())
            self.assertIn("Are the labels swapped?", printed.getvalue())  # printed for the swapped run
            examples = data.load_public(out)
            self.assertEqual(len(examples), 6)
            self.assertEqual({e.source for e in examples}, {"public:uzbek_spam", "public:uz_ru_phishing"})
            texts = " | ".join(e.text for e in examples)
            self.assertNotIn("123 45 67", texts)
            for made_up in ("[link]", "example", "ivanov", "petrov"):
                self.assertNotIn(made_up, texts)
            self.assertIn("Chegirma! Buyurtma: <URL> yoki <URL>", texts)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.texts = SCAM + NORMAL
        self.vectorizer = Vectorizer(kind="words", min_count=1).fit(self.texts)
        self.rows = self.vectorizer.transform(self.texts)

    def test_sparse_rows_give_the_same_numbers_as_a_full_table(self):
        table = self.rows.dense()
        rng = np.random.default_rng(0)
        weights, per_row = rng.normal(size=self.rows.width), rng.normal(size=len(self.rows))
        np.testing.assert_allclose(self.rows.dot(weights), table @ weights)
        np.testing.assert_allclose(self.rows.t_dot(per_row), table.T @ per_row)
        np.testing.assert_allclose(self.rows.take([2, 0]).dense(), table[[2, 0]])
        np.testing.assert_allclose(np.linalg.norm(table, axis=1), 1.0)

    def test_unknown_words_give_an_empty_row(self):
        self.assertFalse(self.vectorizer.transform(["qwerty zxcvb"]).dense().any())
        self.assertEqual(self.vectorizer.known_share("qwerty zxcvb"), (0.0, 0))
        share, known = self.vectorizer.known_share("Tabriklaymiz qwerty")
        self.assertEqual((share, known), (0.5, 1))

    def test_rare_words_are_dropped_and_the_vocabulary_is_limited(self):
        twice = Vectorizer(kind="words", min_count=2).fit(self.texts)
        self.assertIn("yuboring", twice.vocabulary)
        self.assertNotIn("bloklandi", twice.vocabulary)
        self.assertEqual(len(Vectorizer(kind="words", min_count=1, max_features=5).fit(self.texts).vocabulary), 5)

    def test_letter_pieces_know_a_word_with_a_new_ending(self):
        by_pieces = Vectorizer(kind="pieces", min_count=1).fit(self.texts)
        self.assertGreater(by_pieces.known_share("kartangizdagi")[0], 0.5)
        self.assertEqual(self.vectorizer.known_share("kartangizdagi")[1], 0)

    def test_signs_are_counted_only_when_asked_for(self):
        shouting = "DIQQAT!!! SIZ YUTDINGIZ, KARTANGIZNI YUBORING"
        plain = Vectorizer(kind="words", min_count=1).fit([shouting, "salom dunyo"])
        with_signs = Vectorizer(kind="words", min_count=1, signs=True).fit([shouting, "salom dunyo"])
        self.assertNotIn("<SIGN:caps>", plain.vocabulary)
        self.assertIn("<SIGN:caps>", with_signs.vocabulary)
        self.assertIn("<SIGN:exclaim>", with_signs.vocabulary)
        again = Vectorizer.from_state(with_signs.state(), with_signs.idf)
        self.assertEqual((again.signs, again.tricks, again.kind), (True, True, "words"))
        np.testing.assert_allclose(again.transform([shouting]).dense(), with_signs.transform([shouting]).dense())

    def test_words_and_pieces_weigh_the_same_in_one_row(self):
        texts = ["Tabriklaymiz siz yutdingiz <URL>", "Kartangiz bloklandi <URL>", "salom dunyo", "siz yutdingiz"]
        both = Vectorizer(kind="both", min_count=1).fit(texts)
        row = both.transform(["Tabriklaymiz siz yutdingiz <URL>"]).dense()[0]
        of_pieces = both.piece_columns
        self.assertAlmostEqual(float((row ** 2).sum()), 1.0)
        self.assertAlmostEqual(float((row[of_pieces] ** 2).sum()), 0.5)  # half of the row each
        self.assertAlmostEqual(float((row[~of_pieces] ** 2).sum()), 0.5)
        only_a_tag = both.transform(["<URL>"]).dense()[0]  # no pieces at all: still length 1
        self.assertAlmostEqual(float((only_a_tag ** 2).sum()), 1.0)
        # in a plain row the pieces would hold almost everything
        plain = Vectorizer(kind="pieces", min_count=1).fit(texts).transform(texts[:1]).dense()[0]
        self.assertGreater(int((plain > 0).sum()), 10 * int((row[~of_pieces] > 0).sum()))

        small = Vectorizer(kind="both", min_count=1, max_features=3).fit(texts)  # the limit is per half
        self.assertEqual((int((~small.piece_columns).sum()), int(small.piece_columns.sum())), (3, 3))
        again = Vectorizer.from_state(both.state(), both.idf)
        np.testing.assert_allclose(again.transform(texts).dense(), both.transform(texts).dense())

    def test_a_disguised_word_is_known_only_with_the_tricks_step(self):
        texts = ["bonus oling", "salom dunyo"]
        with_step = Vectorizer(kind="words", min_count=1).fit(texts)
        without = Vectorizer(kind="words", min_count=1, tricks=False).fit(texts)
        self.assertEqual(with_step.known_share("b0nus oling")[1], 2)
        self.assertEqual(without.known_share("b0nus oling")[1], 1)

    def test_saved_state_gives_the_same_rows(self):
        copy = Vectorizer.from_state(self.vectorizer.state(), self.vectorizer.idf)
        np.testing.assert_allclose(copy.transform(self.texts).dense(), self.rows.dense())


class MetricTests(unittest.TestCase):
    def test_counts_and_measures(self):
        truth, said = np.array([1, 1, 0, 0, 1]), np.array([0.9, 0.2, 0.8, 0.1, 0.7])
        self.assertEqual(confusion(truth, said >= 0.5), (2, 1, 1, 1))
        found = scores(truth, said)
        self.assertAlmostEqual(found["precision"], 2 / 3)
        self.assertAlmostEqual(found["recall"], 2 / 3)
        self.assertAlmostEqual(found["f1"], 2 / 3)
        self.assertAlmostEqual(found["accuracy"], 0.6)
        self.assertEqual(scores(truth, said, threshold=0.95)["f1"], 0.0)  # nothing called scam

    def test_loss_and_sigmoid_stay_finite(self):
        np.testing.assert_allclose(sigmoid(np.array([-1000.0, 0.0, 1000.0])), [0, 0.5, 1], atol=1e-9)
        self.assertLess(log_loss(np.array([1.0, 0.0]), np.array([1.0, 0.0])), 1e-6)
        self.assertTrue(np.isfinite(log_loss(np.array([1.0, 0.0]), np.array([0.0, 1.0]))))

    def test_app_lines_are_in_order(self):
        truth = np.array([0] * 10 + [1] * 10)
        said = np.concatenate([np.linspace(0.02, 0.4, 10), np.linspace(0.6, 0.99, 10)])
        lines = app_thresholds(truth, said)
        self.assertLess(lines["unsure"], lines["scam"])
        self.assertLess(lines["scam"], lines["group"])
        self.assertEqual(scores(truth, said, lines["scam"])["f1"], 1.0)


class ModelTests(unittest.TestCase):
    def setUp(self):
        texts = SCAM + NORMAL
        self.labels = np.array([1.0] * len(SCAM) + [0.0] * len(NORMAL))
        self.rows = Vectorizer(kind="words", min_count=1).fit(texts).transform(texts)

    def make(self, name):
        return {
            "nb": NaiveBayes(), "lr": LogisticRegression(), "nn": NeuralNet(hidden=8, rounds=40),
            "mix": Ensemble(nn={"hidden": 8, "rounds": 40}),
        }[name]

    def test_each_model_learns_the_training_messages_and_can_be_saved(self):
        for name, kind in MODELS.items():
            with self.subTest(model=name):
                model = self.make(name).fit(self.rows, self.labels)
                said = model.probability(self.rows)
                self.assertTrue(((said >= 0) & (said <= 1)).all())
                self.assertEqual(scores(self.labels, said)["accuracy"], 1.0)
                again = self.make(name).fit(self.rows, self.labels)
                np.testing.assert_allclose(again.probability(self.rows), said)  # no hidden randomness
                loaded = kind(**model.settings())
                loaded.set_params(model.params())
                np.testing.assert_allclose(loaded.probability(self.rows), said)

    def test_naive_bayes_by_hand(self):
        # two messages, two features: scam has only feature 0, normal only feature 1
        rows = Rows(np.array([0, 1, 2]), np.array([0, 1]), np.array([1.0, 1.0]), 2)
        model = NaiveBayes(smoothing=1.0).fit(rows, np.array([1.0, 0.0]))
        np.testing.assert_allclose(model.params()["weights"], [np.log(2), -np.log(2)])
        np.testing.assert_allclose(model.probability(rows), [2 / 3, 1 / 3])

    def test_backpropagation_matches_measured_slopes(self):
        self.assertLess(largest_difference(), 1e-6)
        self.assertLess(largest_difference(seed=5, features=4, hidden=3, messages=9), 1e-6)

    def test_logistic_regression_loss_goes_down(self):
        model = LogisticRegression(rounds=50).fit(self.rows, self.labels)
        self.assertLess(model.history[-1], model.history[0])

    def test_network_stops_early_and_keeps_its_best_pass(self):
        model = NeuralNet(hidden=8, rounds=40, patience=3).fit(
            self.rows, self.labels, check=(self.rows, self.labels)
        )
        self.assertTrue(1 <= model.best_round <= len(model.history) <= 40)
        self.assertAlmostEqual(
            log_loss(self.labels, model.probability(self.rows)), min(model.history), places=6
        )

    def test_baselines(self):
        texts = [clean("Siz yutdingiz! <URL:a.top>"), clean("Salom, qalaysiz?"), clean("Chek <FILE:apk>")]
        np.testing.assert_array_equal(AlwaysNormal().probability(texts), [0, 0, 0])
        np.testing.assert_array_equal(KeywordRules().probability(texts), [1, 0, 1])


@unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Matplotlib is not installed")
class ChartTests(unittest.TestCase):
    def test_charts_are_written_as_pictures(self):
        from scamdet.charts import bar_chart, line_chart

        with tempfile.TemporaryDirectory() as folder:
            bars, line = Path(folder) / "bars.png", Path(folder) / "line.png"
            bar_chart(bars, ["1  Always normal", "3  Naive Bayes"], [0.0, 0.8], "Title", "F1")
            line_chart(line, [50, 100, 150], [0.5, 0.7, 0.8], "Title", "Messages", "F1")
            for path in (bars, line):
                self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
