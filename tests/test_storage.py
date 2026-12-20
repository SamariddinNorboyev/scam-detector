import csv
import tempfile
import unittest
from pathlib import Path

from scamdet.collect.export import export
from scamdet.collect.storage import Storage, resolve
from scamdet.masking import text_hash


def add(db: Storage, cid: int, text: str, **extra) -> tuple[int, bool]:
    return db.add_submission(cid, text, text_hash(text), **extra)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db = Storage(":memory:")
        self.ali = self.db.contributor("key-ali")["id"]
        self.vali = self.db.contributor("key-vali")["id"]
        self.guli = self.db.contributor("key-guli")["id"]

    def tearDown(self):
        self.db.close()

    def test_resolve(self):
        self.assertEqual(resolve(2, 0), "scam")
        self.assertEqual(resolve(1, 2), "normal")
        self.assertEqual(resolve(1, 1), "disputed")
        self.assertEqual(resolve(0, 0), "unlabelled")

    def test_contributor_is_created_once(self):
        self.assertEqual(self.db.contributor("key-ali")["id"], self.ali)
        self.assertIsNone(self.db.find_contributor("nobody"))

    def test_repeat_is_not_stored_twice(self):
        first, new1 = add(self.db, self.ali, "Kod: 111111")
        second, new2 = add(self.db, self.vali, "kod: 222222")
        self.assertEqual(first, second)
        self.assertTrue(new1)
        self.assertFalse(new2)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        self.assertEqual(self.db.submissions_count(self.vali), 1)

    def test_label_can_be_changed(self):
        mid, _ = add(self.db, self.ali, "Yutuq!")
        self.db.set_label(mid, self.ali, "scam", "prize")
        self.db.set_label(mid, self.ali, "normal")
        row = self.db.conn.execute("SELECT label, scam_type FROM labels").fetchone()
        self.assertEqual((row["label"], row["scam_type"]), ("normal", None))

    def test_wrong_labels_are_refused(self):
        mid, _ = add(self.db, self.ali, "Salom")
        with self.assertRaises(ValueError):
            self.db.set_label(mid, self.ali, "spam")
        with self.assertRaises(ValueError):
            self.db.set_label(mid, self.ali, "scam", "unknown-type")
        with self.assertRaises(ValueError):
            self.db.set_label(mid, self.ali, "scam")

    def test_queue_gives_disputed_first_then_one_label_then_none(self):
        no_label, _ = add(self.db, self.ali, "hech kim belgilamagan")
        one_label, _ = add(self.db, self.ali, "bitta belgi")
        disputed, _ = add(self.db, self.ali, "bahsli xabar")
        done, _ = add(self.db, self.ali, "ikki belgi bir xil")
        self.db.set_label(one_label, self.ali, "normal")
        self.db.set_label(disputed, self.ali, "scam", "other")
        self.db.set_label(disputed, self.vali, "normal")
        self.db.set_label(done, self.ali, "normal")
        self.db.set_label(done, self.vali, "normal")

        order = []
        while True:
            row, left = self.db.next_for_labelling(self.guli)
            if row is None:
                break
            order.append(row["id"])
            self.db.set_label(row["id"], self.guli, "normal")
        self.assertEqual(order, [disputed, one_label, no_label])
        self.assertNotIn(done, order)

    def test_queue_skips_own_labels_skipped_and_flagged(self):
        mine, _ = add(self.db, self.ali, "men belgilaganman")
        skipped, _ = add(self.db, self.vali, "otkazib yuborilgan")
        flagged, _ = add(self.db, self.vali, "shaxsiy malumot bor")
        waiting, _ = add(self.db, self.vali, "navbatda")
        self.db.set_label(mine, self.ali, "normal")
        self.db.skip(skipped, self.ali)
        self.db.flag_review(flagged)
        row, left = self.db.next_for_labelling(self.ali)
        self.assertEqual((row["id"], left), (waiting, 1))

    def test_remove_submission_keeps_other_senders_copy(self):
        mid, _ = add(self.db, self.ali, "umumiy xabar")
        add(self.db, self.vali, "umumiy xabar")
        self.db.set_label(mid, self.ali, "scam", "bank")
        self.db.remove_submission(mid, self.ali)
        self.assertIsNotNone(self.db.message(mid))
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM labels").fetchone()[0], 0)
        self.db.remove_submission(mid, self.vali)
        self.assertIsNone(self.db.message(mid))

    def test_forget_deletes_everything_of_one_person_only(self):
        own, _ = add(self.db, self.ali, "faqat alining xabari")
        shared, _ = add(self.db, self.ali, "umumiy xabar")
        add(self.db, self.vali, "umumiy xabar")
        other, _ = add(self.db, self.vali, "valining xabari")
        self.db.set_label(own, self.ali, "normal")
        self.db.set_label(other, self.ali, "normal")
        self.db.set_label(own, self.vali, "normal")  # a label on a message that will go

        removed = self.db.forget(self.ali)

        self.assertEqual(removed, 1)
        self.assertIsNone(self.db.message(own))
        self.assertIsNotNone(self.db.message(shared))
        self.assertIsNotNone(self.db.message(other))
        self.assertIsNone(self.db.find_contributor("key-ali"))
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM labels").fetchone()[0], 0)

    def test_stats(self):
        scam, _ = add(self.db, self.ali, "yutuq xabari")
        normal, _ = add(self.db, self.ali, "bank kodi")
        disputed, _ = add(self.db, self.vali, "bahsli")
        add(self.db, self.vali, "belgilanmagan")
        flagged, _ = add(self.db, self.vali, "shaxsiy")
        self.db.set_label(scam, self.ali, "scam", "prize")
        self.db.set_label(scam, self.vali, "scam", "prize")
        self.db.set_label(normal, self.ali, "normal")
        self.db.set_label(disputed, self.ali, "scam", "other")
        self.db.set_label(disputed, self.vali, "normal")
        self.db.flag_review(flagged)
        self.db.make_team(self.ali, "Ali")

        numbers = self.db.stats("2000-01-01T00:00:00+00:00")
        self.assertEqual(
            {k: numbers[k] for k in ("total", "today", "scam", "normal", "unlabelled",
                                     "disputed", "double", "agreed", "review")},
            {"total": 5, "today": 5, "scam": 1, "normal": 1, "unlabelled": 1,
             "disputed": 1, "double": 2, "agreed": 1, "review": 1},
        )
        self.assertEqual(numbers["team"], [{"name": "Ali", "sent": 2, "labelled": 3}])
        self.assertEqual(self.db.stats("2999-01-01T00:00:00+00:00")["today"], 0)

    def test_export(self):
        scam, _ = add(self.db, self.ali, "Yutuq! <URL:x.top>", file_ext="apk", fwd_kind="user",
                      orig_date="2026-12-01")
        add(self.db, self.vali, "Yutuq! <URL:x.top>")
        flagged, _ = add(self.db, self.vali, "shaxsiy malumot")
        self.db.set_label(scam, self.ali, "scam", "prize")
        self.db.set_label(scam, self.vali, "scam", "apk")
        self.db.set_label(scam, self.guli, "scam", "prize")
        self.db.set_label(flagged, self.vali, "normal")
        self.db.flag_review(flagged)

        with tempfile.TemporaryDirectory() as folder:
            counts = export(self.db, Path(folder))
            with open(Path(folder) / "messages.csv", encoding="utf-8", newline="") as handle:
                messages = list(csv.DictReader(handle))
            with open(Path(folder) / "labels.csv", encoding="utf-8", newline="") as handle:
                labels = list(csv.DictReader(handle))

        self.assertEqual(dict(counts), {"scam": 1})
        self.assertEqual(len(messages), 1)
        row = messages[0]
        self.assertEqual(
            (row["text"], row["label"], row["scam_type"], row["n_labels"], row["n_senders"],
             row["file_ext"], row["fwd_kind"], row["orig_date"]),
            ("Yutuq! <URL:x.top>", "scam", "prize", "3", "2", "apk", "user", "2026-12-01"),
        )
        self.assertEqual(len(labels), 3)
        self.assertEqual({l["labeller"] for l in labels}, {"L1", "L2", "L3"})

    def test_settings(self):
        self.assertIsNone(self.db.get_setting("team_chat_id"))
        self.db.set_setting("team_chat_id", "-100")
        self.db.set_setting("team_chat_id", "-200")
        self.assertEqual(self.db.get_setting("team_chat_id"), "-200")


if __name__ == "__main__":
    unittest.main()
