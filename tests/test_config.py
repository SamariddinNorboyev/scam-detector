import contextlib
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError

from scamdet import bot as entry
from scamdet import setup
from scamdet.config import ROOT, load_config, read_env_file
from scamdet.predict import save_model
from tests.helpers import tiny_detector


class ConfigTests(unittest.TestCase):
    def write(self, folder: str, text: str) -> Path:
        path = Path(folder) / "settings.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def test_read_settings_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.write(folder, "# comment\n\nBOT_TOKEN = 1:abc \nTEAM_CODE='XY'\nbroken line\n")
            self.assertEqual(read_env_file(path), {"BOT_TOKEN": "1:abc", "TEAM_CODE": "XY"})
            self.assertEqual(read_env_file(Path(folder) / "missing.txt"), {})

    def test_defaults_and_overrides(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = load_config(self.write(folder, "BOT_TOKEN=1:abc\nREPORT_HOUR=20\n"))
            self.assertEqual((cfg.bot_token, cfg.report_hour), ("1:abc", 20))
            self.assertEqual((cfg.scam_target, cfg.normal_target), (500, 1000))
            self.assertEqual(cfg.db_path, ROOT / "data" / "collect.sqlite3")
            self.assertEqual(str(cfg.timezone), "Asia/Tashkent")
            self.assertFalse(hasattr(cfg, "detector_token"))  # one bot, one token
            with mock.patch.dict("os.environ", {"SCAMDET_REPORT_HOUR": "7"}):
                self.assertEqual(load_config(self.write(folder, "REPORT_HOUR=20\n")).report_hour, 7)


class SetupTests(unittest.TestCase):
    """The setup command, pointed at a file in a temporary folder."""

    def run_setup(self, path: Path) -> str:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            setup.main(path)
        return printed.getvalue()

    def test_creates_a_private_file_with_fresh_secrets(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            printed = self.run_setup(path)
            cfg = load_config(path)
            self.assertEqual(cfg.bot_token, "")
            self.assertRegex(cfg.team_code, r"^[A-HJ-NP-Z2-9]{8}$")
            self.assertRegex(cfg.hash_secret, r"^[0-9a-f]{64}$")
            self.assertNotIn(cfg.team_code, printed)
            self.assertNotIn(cfg.hash_secret, printed)
            self.assertIn("BOT_TOKEN=", printed)
            self.assertIn("python -m scamdet.bot", printed)
            self.assertNotIn("DETECTOR_BOT_TOKEN", path.read_text(encoding="utf-8"))
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_never_writes_over_an_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            self.run_setup(path)
            before = path.read_text(encoding="utf-8")
            printed = self.run_setup(path)
            self.assertEqual(path.read_text(encoding="utf-8"), before)
            self.assertIn("already exists", printed)

    def test_a_copy_of_the_example_is_filled_in(self):
        example = Path(__file__).resolve().parent.parent / ".env.example"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            path.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
            printed = self.run_setup(path)
            cfg, text = load_config(path), path.read_text(encoding="utf-8")
            self.assertEqual(cfg.bot_token, "")
            self.assertRegex(cfg.team_code, r"^[A-HJ-NP-Z2-9]{8}$")
            self.assertRegex(cfg.hash_secret, r"^[0-9a-f]{64}$")
            self.assertIn("# Optional", text)  # the rest of the file stays
            self.assertEqual(text.count("TEAM_CODE="), 1)
            self.assertIn("TEAM_CODE, HASH_SECRET", printed)
            self.assertIn("BOT_TOKEN is still empty", printed)
            self.assertNotIn(cfg.team_code, printed)
            self.assertNotIn(cfg.hash_secret, printed)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(os.listdir(folder), ["settings.txt"])  # no spare file is left behind

    def test_what_an_existing_file_has_is_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            path.write_text("BOT_TOKEN=42:TEST\nTEAM_CODE=OURCODE\n# REPORT_HOUR=20\n", encoding="utf-8")
            printed = self.run_setup(path)
            cfg = load_config(path)
            self.assertEqual((cfg.bot_token, cfg.team_code), ("42:TEST", "OURCODE"))
            self.assertRegex(cfg.hash_secret, r"^[0-9a-f]{64}$")
            self.assertIn("Added what it lacked: HASH_SECRET.", printed)
            self.assertIn("BOT_TOKEN is set", printed)
            self.assertNotIn("42:TEST", printed)
            self.assertNotIn(cfg.hash_secret, printed)
            before = path.read_text(encoding="utf-8")
            self.assertIn("Nothing changed", self.run_setup(path))  # complete now: a second run leaves it alone
            self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_an_empty_file_and_one_without_a_token_line_get_what_they_lack(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            path.write_text("\n", encoding="utf-8")
            self.run_setup(path)
            cfg = load_config(path)
            self.assertTrue(cfg.team_code and cfg.hash_secret)
            self.assertIn("\nBOT_TOKEN=\n", path.read_text(encoding="utf-8"))

            path.write_text("TEAM_CODE=OURCODE\nHASH_SECRET=s\n", encoding="utf-8")
            printed = self.run_setup(path)
            self.assertIn("an empty BOT_TOKEN line", printed)
            self.assertEqual(load_config(path).hash_secret, "s")
            self.assertIn("\nBOT_TOKEN=\n", path.read_text(encoding="utf-8"))

    def test_every_run_makes_new_secrets(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = Path(folder) / "a.txt", Path(folder) / "b.txt"
            self.run_setup(first)
            self.run_setup(second)
            self.assertNotEqual(load_config(first).hash_secret, load_config(second).hash_secret)
            self.assertNotEqual(load_config(first).team_code, load_config(second).team_code)

    def test_pasted_token_is_read_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            self.run_setup(path)
            text = path.read_text(encoding="utf-8")
            path.write_text(text.replace("BOT_TOKEN=", "BOT_TOKEN= 42:TEST "), encoding="utf-8")
            self.assertEqual(load_config(path).bot_token, "42:TEST")


class EntryPointTests(unittest.IsolatedAsyncioTestCase):
    """python -m scamdet.bot, without ever reaching Telegram."""

    async def test_missing_token_explains_what_to_do(self):
        with tempfile.TemporaryDirectory() as folder:
            empty = load_config(Path(folder) / "missing.txt")
        errors = io.StringIO()
        with mock.patch.object(entry, "load_config", return_value=empty), \
                contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as stopped:
            await entry.run()
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("python -m scamdet.setup", errors.getvalue())
        self.assertIn("BOT_TOKEN=", errors.getvalue())
        self.assertIn("BOT_TOKEN, TEAM_CODE, HASH_SECRET", errors.getvalue())  # names what is missing

    async def test_only_the_token_missing_asks_for_the_token_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            path.write_text("BOT_TOKEN=\nTEAM_CODE=X\nHASH_SECRET=s\n", encoding="utf-8")
            cfg = load_config(path)
        errors = io.StringIO()
        with mock.patch.object(entry, "load_config", return_value=cfg), \
                contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as stopped:
            await entry.run()
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("BOT_TOKEN is empty", errors.getvalue())
        self.assertNotIn("scamdet.setup", errors.getvalue())

    async def test_a_token_that_is_not_a_token_is_explained(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            path.write_text("BOT_TOKEN=not a token\nTEAM_CODE=X\nHASH_SECRET=s\n", encoding="utf-8")
            cfg = load_config(path)
        errors = io.StringIO()
        with mock.patch.object(entry, "load_config", return_value=cfg), \
                mock.patch.object(entry, "pick_detector", return_value=None), \
                contextlib.redirect_stderr(errors), self.assertRaises(SystemExit):
            await entry.run()
        self.assertIn("does not look like a token", errors.getvalue())

    async def test_a_refused_token_and_no_internet_are_explained(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            path.write_text("BOT_TOKEN=42:TEST\nTEAM_CODE=X\nHASH_SECRET=s\nDB_PATH=" +
                            str(Path(folder) / "db.sqlite3") + "\n", encoding="utf-8")
            cfg = load_config(path)
            for error, said in (
                (TelegramUnauthorizedError(method=None, message="Unauthorized"), "Telegram refused BOT_TOKEN"),
                (TelegramNetworkError(method=None, message="no route"), "Telegram cannot be reached"),
            ):
                polling = mock.Mock()
                polling.start_polling = mock.AsyncMock(side_effect=error)
                errors, printed = io.StringIO(), io.StringIO()
                with mock.patch.object(entry, "load_config", return_value=cfg), \
                        mock.patch.object(entry, "pick_detector", return_value=None), \
                        mock.patch.object(entry, "build_dispatcher", return_value=polling), \
                        contextlib.redirect_stderr(errors), contextlib.redirect_stdout(printed), \
                        self.assertRaises(SystemExit) as stopped:
                    await entry.run()
                self.assertEqual(stopped.exception.code, 1)
                self.assertIn(said, errors.getvalue())
                self.assertIn("COLLECTING", printed.getvalue())
                self.assertNotIn("42:TEST", errors.getvalue() + printed.getvalue())  # the token is never printed

    def test_the_stage_follows_from_the_model_file(self):
        with tempfile.TemporaryDirectory() as folder:
            trained, sample = Path(folder) / "model.npz", Path(folder) / "sample_model.npz"
            with mock.patch.object(entry, "MODEL_PATH", trained), \
                    mock.patch.object(entry, "SAMPLE_MODEL_PATH", sample):
                self.assertIsNone(entry.pick_detector())  # no model yet: collect
                self.assertIn("COLLECTING", entry.stage_text(None))
                errors = io.StringIO()
                with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit):
                    entry.pick_detector(sample=True)
                self.assertIn("python -m scamdet.train --sample", errors.getvalue())

                made_up = tiny_detector(sample=True)
                save_model(sample, made_up.vectorizer, made_up.model, made_up.meta)
                self.assertIsNone(entry.pick_detector())  # a sample model never starts the answering stage
                self.assertTrue(entry.pick_detector(sample=True).is_sample)
                self.assertIn("SAMPLE", entry.stage_text(entry.pick_detector(sample=True)))

                real = tiny_detector()
                save_model(trained, real.vectorizer, real.model, {**real.meta, "row": "4"})
                self.assertFalse(entry.pick_detector().is_sample)
                self.assertIn("row 4", entry.stage_text(entry.pick_detector()))
                self.assertIsNone(entry.pick_detector(collect=True))

    def test_voice_is_listened_to_only_while_answering_and_only_if_the_speech_model_loads(self):
        ears = mock.Mock()
        ears.describe.return_value = "Whisper (test)"
        ears.weak_in.return_value = frozenset()
        with mock.patch.object(entry.voice, "load", return_value=ears) as load:
            self.assertIsNone(entry.pick_ears(None))  # collecting: nothing is judged, nothing is heard
            load.assert_not_called()
            self.assertIs(entry.pick_ears(tiny_detector()), ears)
        self.assertIn("ON", entry.voice_text(ears))
        self.assertIn("reused speech model: Whisper (test)", entry.voice_text(ears))
        self.assertNotIn("hears it badly", entry.voice_text(ears))
        ears.weak_in.return_value = frozenset({"uz"})  # no speech model for Uzbek: the start line says so
        self.assertIn("Uzbek speech is judged too, but this model hears it badly", entry.voice_text(ears))
        self.assertIn("OFF", entry.voice_text(None))
        self.assertIn("python -m scamdet.voice", entry.voice_text(None))

        errors = io.StringIO()  # a broken speech model does not stop the bot
        with mock.patch.object(entry.voice, "load", side_effect=RuntimeError("bad weights")), \
                contextlib.redirect_stderr(errors):
            self.assertIsNone(entry.pick_ears(tiny_detector()))
        self.assertIn("did not load (RuntimeError)", errors.getvalue())

    def test_pictures_are_read_only_while_answering_and_only_if_the_text_reader_answers(self):
        eyes = mock.Mock()
        eyes.describe.return_value = "Text reader (test)"
        with mock.patch.object(entry.picture, "load", return_value=eyes) as load:
            self.assertIsNone(entry.pick_eyes(None))  # collecting: nothing is judged, nothing is read
            load.assert_not_called()
            self.assertIs(entry.pick_eyes(tiny_detector()), eyes)
        eyes.read.assert_called_once_with(entry.picture.blank())  # tried once, so that ON means it works
        self.assertIn("ON", entry.picture_text(eyes))
        self.assertIn("reused tool: Text reader (test)", entry.picture_text(eyes))
        self.assertIn("OFF", entry.picture_text(None))
        self.assertIn("python -m scamdet.picture", entry.picture_text(None))

        with mock.patch.object(entry.picture, "load", return_value=None):  # not macOS: no reader, no error
            self.assertIsNone(entry.pick_eyes(tiny_detector()))

        errors = io.StringIO()  # a text reader that does not answer does not stop the bot
        eyes.read.side_effect = RuntimeError("no answer")
        with mock.patch.object(entry.picture, "load", return_value=eyes), contextlib.redirect_stderr(errors):
            self.assertIsNone(entry.pick_eyes(tiny_detector()))
        self.assertIn("did not answer (RuntimeError)", errors.getvalue())

    async def test_the_start_says_whether_voice_is_on(self):
        polling = mock.Mock()
        polling.start_polling = mock.AsyncMock()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.txt"
            path.write_text("BOT_TOKEN=42:TEST\nTEAM_CODE=X\nHASH_SECRET=s\nDB_PATH=" +
                            str(Path(folder) / "db.sqlite3") + "\n", encoding="utf-8")
            cfg = load_config(path)
            for detector, said in ((tiny_detector(), "Voice messages: OFF"), (None, "COLLECTING")):
                printed = io.StringIO()
                with mock.patch.object(entry, "load_config", return_value=cfg), \
                        mock.patch.object(entry, "pick_detector", return_value=detector), \
                        mock.patch.object(entry.voice, "load", return_value=None), \
                        mock.patch.object(entry.picture, "load", return_value=None), \
                        mock.patch.object(entry, "build_dispatcher", return_value=polling) as build, \
                        contextlib.redirect_stdout(printed):
                    await entry.run()
                self.assertIn(said, printed.getvalue())
                self.assertEqual("Voice messages" in printed.getvalue(), detector is not None)
                self.assertEqual("Pictures: OFF" in printed.getvalue(), detector is not None)
                self.assertIsNone(build.call_args.args[3])  # no ears were handed to the bot
                self.assertIsNone(build.call_args.args[4])  # and no eyes


if __name__ == "__main__":
    unittest.main()
