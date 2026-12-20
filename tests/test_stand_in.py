"""The stand-in data: made-up messages plus an equal number of public ones."""

from __future__ import annotations

import csv
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scamdet import bot as entry
from scamdet import check, data
from scamdet.app.texts import TEXTS
from scamdet.collect.storage import SCAM_TYPES
from scamdet.sample import make_sample
from scamdet.sample_more import make_more
from scamdet.text import detect_language
from tests.helpers import SCAM_UZ, tiny_detector

_SYLLABLES = ("ba", "da", "fa", "ga", "ha", "ja", "ka", "la", "ma", "na",
              "pa", "ra", "sa", "ta", "va", "za", "bo", "do", "fo", "go")


def word(n: int) -> str:
    """A different made-up word for every number below 8000, letters only."""
    return _SYLLABLES[n % 20] + _SYLLABLES[n // 20 % 20] + _SYLLABLES[n // 400 % 20]


def write_public(folder: Path, count: int) -> None:
    """A fake public set: ``count`` messages (fewer than 1000) that share no word, half of them scam."""
    with (folder / "fake_set.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["text", "label"])
        for n in range(count):
            text = " ".join(word(n + shift) for shift in (0, 1000, 2000, 3000))
            writer.writerow([text, "scam" if n % 2 else "normal"])


class MoreMadeUpMessagesTests(unittest.TestCase):
    def test_rows_are_whole_and_new(self):
        rows = make_more()
        texts = [row["text"] for row in rows]
        self.assertGreater(len(rows), 350)
        self.assertEqual(len(texts), len(set(texts)))  # a template with nothing to fill in gives one row
        self.assertFalse(set(texts) & {row["text"] for row in make_sample()})
        self.assertEqual([text for text in texts if "{" in text or "}" in text], [])  # every blank is filled
        self.assertEqual({row["label"] for row in rows}, {"scam", "normal"})
        self.assertTrue(all(row["scam_type"] in SCAM_TYPES for row in rows if row["label"] == "scam"))
        self.assertTrue(all(row["scam_type"] == "" for row in rows if row["label"] == "normal"))
        self.assertEqual(rows, make_more())  # the same every time

    def test_each_message_is_in_the_language_it_is_filed_under(self):
        wrong = [row["text"] for row in make_more() if detect_language(row["text"]) != row["lang"]]
        self.assertEqual(wrong, [])

    def test_both_classes_in_every_language(self):
        counts = Counter((row["lang"], row["label"]) for row in make_more())
        for lang in ("uz", "uz_cyrl", "ru"):
            self.assertGreater(counts[lang, "scam"], 30)
            self.assertGreater(counts[lang, "normal"], 30)


class StandInDataTests(unittest.TestCase):
    def setUp(self):
        self.made_up = len(data.load_sample()) + len(data.load_more())

    def test_public_messages_are_added_in_equal_number(self):
        with tempfile.TemporaryDirectory() as folder:
            write_public(Path(folder), self.made_up + 200)
            own, rest = data.load_stand_in(0, Path(folder))
        self.assertEqual(Counter(example.source for example in own),
                         Counter({"sample": self.made_up, "public:fake_set": self.made_up}))
        self.assertEqual(len(rest), 200)  # what is left over is kept apart
        self.assertFalse({example.text for example in own} & {example.text for example in rest})

    def test_a_small_public_set_is_used_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            write_public(Path(folder), 40)
            own, rest = data.load_stand_in(0, Path(folder))
        self.assertEqual(sum(example.source == "public:fake_set" for example in own), 40)
        self.assertEqual(rest, [])

    def test_without_public_sets_only_made_up_messages_remain(self):
        with tempfile.TemporaryDirectory() as folder:
            own, rest = data.load_stand_in(0, Path(folder))
        self.assertEqual(Counter(example.source for example in own), Counter({"sample": self.made_up}))
        self.assertEqual(rest, [])


class StandInWarningTests(unittest.TestCase):
    def test_a_stand_in_model_says_what_it_learnt_from(self):
        uz = TEXTS["uz"]
        detector = tiny_detector(sample=True)
        self.assertEqual(detector.warning, "sample_note")
        detector.meta["stand_in"] = True
        self.assertEqual(detector.warning, "stand_in_note")
        shown = check.answer(detector, SCAM_UZ)
        self.assertTrue(shown.endswith(uz["stand_in_note"]))
        self.assertNotIn(uz["sample_note"], shown)
        self.assertEqual(check.answer(detector, SCAM_UZ, how=True).count(uz["stand_in_note"]), 1)
        self.assertIn("STAND-IN", entry.stage_text(detector))
        self.assertNotIn("SAMPLE", entry.stage_text(detector))

    def test_a_model_trained_on_collected_messages_carries_no_warning(self):
        detector = tiny_detector()
        self.assertEqual(detector.warning, "")
        self.assertNotIn("⚠️", check.answer(detector, SCAM_UZ))

    def test_every_language_has_the_note(self):
        for lang in ("uz", "uz_cyrl", "ru"):
            self.assertTrue(TEXTS[lang]["stand_in_note"].startswith("⚠️"))
        self.assertNotEqual(TEXTS["uz"]["stand_in_note"], TEXTS["uz_cyrl"]["stand_in_note"])


if __name__ == "__main__":
    unittest.main()
