"""Reading the text in a picture. The system's text reader is replaced by a stand-in, except in one test.

All messages here are made up.
"""

import json
import struct
import unittest
import zlib
from pathlib import Path
from unittest import mock

from scamdet import picture
from scamdet.picture import Eyes, NotRead, Seen, tidy


def line(text, x, y, h=0.03):
    return {"text": text, "confidence": 1, "x": x, "y": y, "h": h}


class TidyTests(unittest.TestCase):
    def test_lines_are_put_in_reading_order(self):
        lines = [
            line("yutuq-uz.top/a", 0.07, 0.57),
            line("Tabriklaymiz! Siz 5 000 000 so'm", 0.07, 0.69),
            line("yutdingiz. Kartangiz raqamini yuboring:", 0.07, 0.63),
        ]
        self.assertEqual(
            tidy(lines),
            "Tabriklaymiz! Siz 5 000 000 so'm yutdingiz. Kartangiz raqamini yuboring: yutuq-uz.top/a",
        )

    def test_lines_on_one_row_go_left_to_right(self):
        lines = [line("so'm o'tkazing", 0.50, 0.401), line("Kartaga 200 000", 0.05, 0.40)]
        self.assertEqual(tidy(lines), "Kartaga 200 000 so'm o'tkazing")

    def test_the_status_bar_and_buttons_are_dropped(self):
        lines = [
            line("09:41", 0.05, 0.95), line("5G", 0.80, 0.95), line("87%", 0.90, 0.95), line("<", 0.03, 0.90),
            line("Salom, ertaga dars soat 9 da boshlanadi", 0.07, 0.60),
            line("21.05 ✓✓", 0.75, 0.55), line("9:41 PM", 0.75, 0.50), line("OK", 0.40, 0.10),
            line("9:41 5G 87%", 0.05, 0.97), line("LTE 100%", 0.80, 0.97),
        ]
        self.assertEqual(tidy(lines), "Salom, ertaga dars soat 9 da boshlanadi")

    def test_a_label_of_the_chat_app_alone_on_a_line_is_dropped(self):
        lines = [
            line("Aziz aka", 0.05, 0.90), line("online", 0.05, 0.87), line("Bugun", 0.45, 0.80),
            line("SMS kodni hech kimga aytmang", 0.07, 0.60), line("Xabar", 0.05, 0.05),
            line("SMS", 0.05, 0.84), line("Сообщение", 0.30, 0.05), line("Message", 0.60, 0.05),
        ]
        self.assertEqual(tidy(lines), "Aziz aka SMS kodni hech kimga aytmang")  # inside a message it stays

    def test_numbers_inside_a_message_are_kept(self):
        lines = [line("Kodingiz:", 0.07, 0.60), line("482913", 0.07, 0.55), line("5 000 000", 0.07, 0.50)]
        self.assertEqual(tidy(lines), "Kodingiz: 482913 5 000 000")

    def test_nothing_in_gives_nothing_out(self):
        self.assertEqual(tidy([]), "")
        self.assertEqual(tidy([{"text": "  "}, {}]), "")


class EyesTests(unittest.TestCase):
    def test_the_picture_is_handed_over_as_a_file_and_then_deleted(self):
        handed = {}

        def tool(path):
            handed["path"], handed["bytes"] = Path(path), Path(path).read_bytes()
            return json.dumps({"lines": [line("Assalomu alaykum, qalaysiz", 0.1, 0.5), line("12:30", 0.8, 0.4)]})

        seen = Eyes(run=tool, name="Text reader (test)").read(b"a picture")
        self.assertEqual(seen, Seen("Assalomu alaykum, qalaysiz", 2, seen.took))
        self.assertEqual(handed["bytes"], b"a picture")
        self.assertFalse(handed["path"].exists())
        self.assertFalse(handed["path"].parent.exists())  # the whole temporary folder is gone

    def test_the_file_is_deleted_when_the_tool_fails(self):
        handed = {}

        def tool(path):
            handed["path"] = Path(path)
            raise RuntimeError("the tool broke")

        with self.assertRaises(RuntimeError):
            Eyes(run=tool).read(b"a picture")
        self.assertFalse(handed["path"].parent.exists())

    def test_an_answer_without_lines_is_an_error(self):
        for answer in ("", "not json", json.dumps({"error": "no such file"}), json.dumps(["lines"])):
            with self.subTest(answer=answer), self.assertRaises(NotRead):
                Eyes(run=lambda path, answer=answer: answer).read(b"a picture")

    def test_a_picture_that_is_too_big_is_not_handed_over(self):
        tool = mock.Mock()
        with mock.patch.object(picture, "MAX_BYTES", 4), self.assertRaises(NotRead):
            Eyes(run=tool).read(b"12345")
        tool.assert_not_called()

    def test_the_tool_is_named(self):
        self.assertEqual(Eyes(name="Text reader (test)").describe(), "Text reader (test)")
        self.assertIn("Apple Vision", Eyes().describe())  # reused: always named

    def test_a_failed_run_of_the_tool_is_an_error(self):
        done = mock.Mock(returncode=1, stdout="")
        with mock.patch.object(picture.subprocess, "run", return_value=done) as run, self.assertRaises(NotRead):
            picture._run_tool("/nowhere/picture")
        command = run.call_args.args[0]
        self.assertEqual(command[:3], [str(picture.RUNNER), "-l", "JavaScript"])
        self.assertEqual(command[-2:], list(picture.LANGUAGES))
        self.assertEqual(run.call_args.kwargs["timeout"], picture.SECONDS)


class LoadTests(unittest.TestCase):
    def test_no_reader_on_a_system_without_the_tool(self):
        with mock.patch.object(picture.sys, "platform", "linux"):
            self.assertIsNone(picture.load())
        with mock.patch.object(picture.sys, "platform", "darwin"), \
                mock.patch.object(picture, "RUNNER", Path("/nowhere/osascript")):
            self.assertIsNone(picture.load())

    def test_the_blank_picture_is_a_real_png(self):
        blank = picture.blank()
        self.assertTrue(blank.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", blank[16:24])
        self.assertEqual((width, height), (64, 64))
        start = blank.index(b"IDAT") + 4
        length = struct.unpack(">I", blank[start - 8:start - 4])[0]
        self.assertEqual(len(zlib.decompress(blank[start:start + length])), height * (1 + 3 * width))

    @unittest.skipUnless(picture.load(), "the text reader that is part of macOS is not here")
    def test_the_real_tool_answers_and_finds_no_text_in_a_blank_picture(self):
        seen = picture.load().read(picture.blank())
        self.assertEqual((seen.text, seen.lines), ("", 0))


if __name__ == "__main__":
    unittest.main()
