"""The bot's conversations once a model exists, run against a fake Telegram. No network, no token.

All people, numbers and messages here are made up.
"""

import asyncio
import contextlib
import time
import unittest
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import (
    Audio, CallbackQuery, Chat, ChatMemberLeft, ChatMemberMember, ChatMemberUpdated, Document, File,
    Message, PhotoSize, Update, User, Voice,
)

from scamdet.app.answer import help_text
from scamdet.app.bot import Guard, answer_keyboard, build_dispatcher
from scamdet.app.texts import TEXTS
from scamdet.collect.bot import consent_keyboard
from scamdet.collect.storage import Storage
from scamdet.collect.texts import TEXTS as COLLECT
from scamdet.config import Config
from scamdet.picture import Seen
from scamdet.voice import Heard, TooLong
from tests.helpers import NORMAL_UZ, SCAM_RU, SCAM_UZ, SCAM_UZ_CYRL, fake_apk, tiny_detector
from tests.test_bot_flow import NOW, FakeTelegram, person

ALI, VALI = 2001, 2002
GROUP = -100700
UZ, CYRL, RU = TEXTS["uz"], TEXTS["uz_cyrl"], TEXTS["ru"]


class FakeTelegramWithFiles(FakeTelegram):
    """Also hands out one file, the way Telegram does when a bot downloads it."""

    file_bytes = b""

    async def stream_content(self, url, headers=None, timeout=30, chunk_size=65536,
                             raise_for_status=True):
        yield self.file_bytes

    async def make_request(self, bot, method, timeout=None):
        if type(method).__name__ == "GetFile":
            self.sent.append(method)
            return File(file_id=method.file_id, file_unique_id="u", file_path="documents/a.apk")
        return await super().make_request(bot, method, timeout)


class FakeEars:
    """Stands in for the speech model: it "hears" what the test tells it to."""

    def __init__(self, says=SCAM_UZ, language="uz", seconds=12.0, slow=0.0, weak=False):
        self.says, self.language, self.seconds, self.slow = says, language, seconds, slow
        self.weak = weak  # like the real model without a second one for Uzbek
        self.heard, self.at_once, self.most_at_once = [], 0, 0

    def describe(self):
        return "Whisper (test)"

    def weak_in(self):
        return frozenset({"uz"}) if self.weak else frozenset()

    def hear(self, sound):
        self.heard.append(sound)
        self.at_once += 1
        self.most_at_once = max(self.most_at_once, self.at_once)
        try:
            time.sleep(self.slow)
            if isinstance(self.says, Exception):
                raise self.says
            return Heard(self.says, self.language, self.seconds, 0.1, "test", self.language in self.weak_in())
        finally:
            self.at_once -= 1


class FakeEyes:
    """Stands in for the text reader: it "reads" in a picture what the test tells it to."""

    def __init__(self, reads=SCAM_UZ, slow=0.0):
        self.reads, self.slow = reads, slow
        self.seen, self.at_once, self.most_at_once = [], 0, 0

    def describe(self):
        return "Text reader (test)"

    def read(self, picture):
        self.seen.append(picture)
        self.at_once += 1
        self.most_at_once = max(self.most_at_once, self.at_once)
        try:
            time.sleep(self.slow)
            if isinstance(self.reads, Exception):
                raise self.reads
            return Seen(self.reads, 3, 0.1)
        finally:
            self.at_once -= 1


class DetectorBotTests(unittest.IsolatedAsyncioTestCase):
    sample = False

    async def asyncSetUp(self):
        self.cfg = Config(
            bot_token="42:TEST", team_code="TEAMCODE", hash_secret="test-secret",
            db_path=Path(":memory:"), timezone=ZoneInfo("Asia/Tashkent"), report_hour=21,
            scam_target=500, normal_target=1000, daily_limit=5,
        )
        self.db = Storage(":memory:")
        self.telegram = FakeTelegramWithFiles()
        self.bot = Bot("42:TEST", session=self.telegram)
        self.dispatcher = build_dispatcher(self.db, self.cfg, tiny_detector(self.sample))
        self.update_id = 0

    async def asyncTearDown(self):
        self.db.close()

    # --- helpers ----------------------------------------------------------

    def message(self, user_id, text=None, chat_id=None, chat_type="private", lang="uz", **extra):
        self.update_id += 1
        return Message(
            message_id=self.update_id, date=NOW, chat=Chat(id=chat_id or user_id, type=chat_type),
            from_user=person(user_id, lang=lang), text=text, **extra,
        )

    async def feed(self, **update):
        self.update_id += 1
        await self.dispatcher.feed_update(self.bot, Update(update_id=self.update_id, **update))
        return self.telegram.take()

    async def say(self, user_id, text=None, **extra):
        message = self.message(user_id, text, **extra)
        return message, await self.feed(message=message)

    async def tap(self, user_id, button, original, shown_text="shown"):
        """Press a button under a bot message that replies to ``original``."""
        self.update_id += 1
        callback = CallbackQuery(
            id=str(self.update_id), from_user=person(user_id), chat_instance="x",
            data=button.callback_data,
            message=Message(message_id=7000 + self.update_id, date=NOW,
                            chat=Chat(id=user_id, type="private"), text=shown_text,
                            reply_to_message=original),
        )
        return await self.feed(callback_query=callback)

    @staticmethod
    def buttons(method):
        return [b for row in method.reply_markup.inline_keyboard for b in row]

    @staticmethod
    def label_buttons():
        """The label buttons: under an answer to the team, or under one sent before only the team was asked."""
        return [b for row in answer_keyboard(UZ).inline_keyboard for b in row]

    async def join_team(self, user_id):
        asked, sent = await self.say(user_id, "/team TEAMCODE")
        await self.tap(user_id, self.buttons(sent[0])[0], asked, sent[0].text)  # agrees
        await self.say(user_id, "/team TEAMCODE")

    def count(self, table):
        return self.db.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def nothing_stored(self):
        return self.count("contributors") + self.count("messages") + self.count("labels") == 0

    def listen(self, ears):
        """Start the bot again, this time with a speech model."""
        self.dispatcher = build_dispatcher(self.db, self.cfg, tiny_detector(self.sample), ears)
        self.telegram.file_bytes = b"sound"
        return ears

    @staticmethod
    def voice(seconds=12):
        return Voice(file_id="v", file_unique_id="v", duration=seconds, file_size=5)

    def look(self, eyes, ears=None):
        """Start the bot again, this time with a text reader for pictures."""
        self.dispatcher = build_dispatcher(self.db, self.cfg, tiny_detector(self.sample), ears, eyes)
        self.telegram.file_bytes = b"picture"
        return eyes

    @staticmethod
    def photo():
        """A photo the way Telegram hands it over: in several sizes, the largest last."""
        return [
            PhotoSize(file_id="small", file_unique_id="s", width=90, height=160, file_size=3),
            PhotoSize(file_id="large", file_unique_id="l", width=720, height=1280, file_size=9),
        ]

    # --- private chat -------------------------------------------------------

    async def test_start_says_what_the_bot_does(self):
        _, sent = await self.say(ALI, "/start")
        self.assertEqual(sent[0].text, UZ["start"])
        _, sent = await self.say(ALI, "/help", lang="ru")
        self.assertEqual(sent[0].text, help_text(RU))

    async def test_scam_message_gets_a_verdict_with_reasons(self):
        message, sent = await self.say(ALI, SCAM_UZ)
        answer = sent[0]
        self.assertEqual(answer.reply_parameters.message_id, message.message_id)
        self.assertIn("🚨 Firibgarlikka o'xshaydi", answer.text)
        self.assertIn("Nega:", answer.text)
        self.assertIn("yutuq-uz[.]top", answer.text)  # the site is named, but cannot be clicked
        self.assertNotIn("yutuq-uz.top", answer.text)
        self.assertNotIn("123 45 67", answer.text)
        self.assertIn(UZ["advice_scam"], answer.text)
        self.assertNotIn(UZ["fb_ask"], answer.text)  # only the team is asked what the message is
        self.assertEqual([b.text for b in self.buttons(answer)], [UZ["btn_how"]])
        self.assertTrue(self.nothing_stored())

    async def test_only_the_team_is_asked_what_the_message_is(self):
        await self.join_team(ALI)
        original, sent = await self.say(ALI, SCAM_UZ)
        self.assertTrue(sent[0].text.endswith(UZ["fb_ask"]))
        self.assertEqual([b.text for b in self.buttons(sent[0])],
                         [UZ["btn_scam"], UZ["btn_normal"], UZ["btn_how"]])
        sent = await self.tap(ALI, self.buttons(sent[0])[1], original, sent[0].text)
        self.assertIn("Saqlandi ✅ Oddiy xabar", sent[0].text)  # the team has agreed: saved at once
        self.assertEqual(self.count("labels"), 1)
        _, sent = await self.say(VALI, SCAM_UZ)  # anyone else gets the answer alone
        self.assertNotIn(UZ["fb_ask"], sent[0].text)
        self.assertEqual([b.text for b in self.buttons(sent[0])], [UZ["btn_how"]])
        self.assertEqual(self.count("contributors"), 1)

    async def test_declining_consent_keeps_a_person_out_of_the_team(self):
        asked, sent = await self.say(ALI, "/team TEAMCODE")
        sent = await self.tap(ALI, self.buttons(sent[0])[1], asked, sent[0].text)
        self.assertEqual(sent[0].text, UZ["join_declined"])
        self.assertTrue(self.nothing_stored())
        _, sent = await self.say(ALI, SCAM_UZ)
        self.assertEqual([b.text for b in self.buttons(sent[0])], [UZ["btn_how"]])

    async def test_normal_message(self):
        _, sent = await self.say(ALI, NORMAL_UZ)
        self.assertIn("✅ Oddiy xabarga o'xshaydi", sent[0].text)
        self.assertNotIn("Nega:", sent[0].text)

    async def test_answer_is_in_the_language_of_the_message(self):
        _, sent = await self.say(ALI, SCAM_UZ_CYRL)
        self.assertIn("🚨 Фирибгарликка ўхшайди", sent[0].text)
        self.assertIn(CYRL["advice_scam"], sent[0].text)
        _, sent = await self.say(ALI, SCAM_RU)
        self.assertIn("🚨 Похоже на мошенничество", sent[0].text)

    async def test_input_the_bot_cannot_judge(self):
        _, sent = await self.say(ALI, voice=Voice(file_id="v", file_unique_id="v", duration=3))
        self.assertEqual(sent[0].text, UZ["voice_later"])
        photo = [PhotoSize(file_id="p", file_unique_id="p", width=10, height=10)]
        _, sent = await self.say(ALI, photo=photo)
        self.assertEqual(sent[0].text, UZ["only_text"])
        _, sent = await self.say(ALI, "ok rahmat")
        self.assertEqual(sent[0].text, UZ["too_short"])
        _, sent = await self.say(ALI, "Hello my dear friend, how are you doing today?")
        self.assertEqual(sent[0].text, UZ["other_language"])
        self.assertIsNone(sent[0].reply_markup)
        _, sent = await self.say(ALI, "Kecha bozordan qovun, tarvuz, uzum sotib oldik")
        self.assertIn(UZ["unknown_words"], sent[0].text)
        _, sent = await self.say(ALI, "/nimadir")
        self.assertEqual(sent[0].text, help_text(UZ))

    async def test_very_long_message_is_cut_and_said_so(self):
        _, sent = await self.say(ALI, (SCAM_UZ + " ") * 60)
        self.assertIn(UZ["cut_note"], sent[0].text)
        self.assertLessEqual(len(sent[0].text), 4096)

    async def test_app_file_is_opened_and_its_permissions_are_named(self):
        self.telegram.file_bytes = fake_apk(("READ_SMS", "SYSTEM_ALERT_WINDOW", "INTERNET"))
        document = Document(file_id="d", file_unique_id="d", file_name="Rasm_2026.apk", file_size=900)
        _, sent = await self.say(ALI, caption="Bu sizning rasmingizmi? Ko'ring", document=document)
        text = sent[-1].text
        self.assertIn("📦 Bu ilova fayli (.apk)", text)
        self.assertIn(UZ["perms"], text)
        self.assertIn(f"• {UZ['perm_sms_read']}", text)
        self.assertIn(f"• {UZ['perm_overlay']}", text)
        self.assertNotIn(UZ["perm_contacts"], text)

    async def test_app_file_that_cannot_be_read(self):
        self.telegram.file_bytes = b"this is not a zip"
        document = Document(file_id="d", file_unique_id="d", file_name="bank.apk", file_size=17)
        _, sent = await self.say(ALI, caption="Yangi ilovamizni o'rnating", document=document)
        self.assertIn(UZ["perms_unread"], sent[-1].text)

    # --- voice messages ---------------------------------------------------------

    async def test_voice_message_is_written_down_and_judged(self):
        ears = self.listen(FakeEars(SCAM_UZ))
        message, sent = await self.say(ALI, voice=self.voice())
        note, answer = sent[0], sent[-1]
        self.assertEqual(note.text, UZ["voice_wait"])
        self.assertEqual(note.reply_parameters.message_id, message.message_id)
        self.assertEqual(type(answer).__name__, "EditMessageText")  # the note turns into the answer
        self.assertEqual(answer.chat_id, ALI)
        self.assertEqual(ears.heard, [b"sound"])
        self.assertTrue(answer.text.startswith(UZ["voice_heard"].format(seconds=12)))
        self.assertIn("🚨 Firibgarlikka o'xshaydi", answer.text)
        self.assertIn("yutuq-uz[.]top", answer.text)
        self.assertNotIn("123 45 67", answer.text)  # the words are shown masked, like any text
        self.assertTrue(answer.text.endswith(UZ["voice_note"]))  # a reused model heard it, and says so
        self.assertEqual([b.text for b in self.buttons(answer)], [UZ["btn_how"]])
        self.assertTrue(self.nothing_stored())

    async def test_voice_answer_is_in_the_language_that_was_spoken(self):
        self.listen(FakeEars(SCAM_RU, language="ru"))
        _, sent = await self.say(ALI, voice=self.voice())
        self.assertTrue(sent[-1].text.startswith(RU["voice_heard"].format(seconds=12)))
        self.assertIn("🚨 Похоже на мошенничество", sent[-1].text)
        self.assertIn(RU["voice_note"], sent[-1].text)

    async def test_voice_messages_the_bot_cannot_check(self):
        ears = self.listen(FakeEars())
        _, sent = await self.say(ALI, voice=self.voice(seconds=121))
        self.assertEqual(sent[-1].text, UZ["voice_long"].format(seconds=120))
        self.assertEqual(ears.heard, [])  # too long: it is not even fetched
        self.assertNotIn("GetFile", [type(method).__name__ for method in sent])

        for says, key in (("", "voice_empty"), ("... ♪", "voice_empty"), (TooLong(121), "voice_long")):
            with self.subTest(says=says):
                ears.says = says
                _, sent = await self.say(ALI, voice=self.voice())
                self.assertEqual(sent[-1].text, UZ[key].format(seconds=120))
                self.assertIsNone(sent[-1].reply_markup)

        ears.says = RuntimeError(f"cannot decode: {SCAM_UZ}")  # an error that quotes what was said
        with self.assertLogs("scamdet.app.bot", "WARNING") as logged:
            _, sent = await self.say(ALI, voice=self.voice())
        self.assertEqual(sent[-1].text, UZ["voice_failed"])
        self.assertIn("A voice message was not read: RuntimeError", logged.output[0])
        self.assertNotIn("Tabriklaymiz", "\n".join(logged.output))

        ears.says = "ok rahmat"
        _, sent = await self.say(ALI, voice=self.voice())
        self.assertIn("«ok rahmat»", sent[-1].text)
        self.assertIn(UZ["too_short"], sent[-1].text)
        self.assertIsNone(sent[-1].reply_markup)

        ears.says = "Hello my dear friend, how are you doing today?"
        _, sent = await self.say(ALI, voice=self.voice())
        self.assertIn(UZ["other_language"], sent[-1].text)

        ears.language = ""  # neither Uzbek nor Russian was spoken: the answer is in the person's own language
        _, sent = await self.say(ALI, voice=self.voice())
        self.assertTrue(sent[-1].text.startswith(UZ["voice_heard"].format(seconds=12)))
        self.assertIn(UZ["other_language"], sent[-1].text)
        ears.language = "uz"

        self.dispatcher["listener"].waiting = 3  # three are in line already
        _, sent = await self.say(ALI, voice=self.voice())
        self.assertEqual(sent[-1].text, UZ["voice_busy"])
        self.assertTrue(self.nothing_stored())

    async def test_uzbek_voice_is_judged_and_called_rough_without_a_model_for_uzbek(self):
        ears = self.listen(FakeEars(SCAM_UZ, weak=True))
        original, sent = await self.say(ALI, voice=self.voice())
        answer = sent[-1]
        self.assertTrue(answer.text.startswith(UZ["voice_heard"].format(seconds=12)))
        self.assertIn("yutuq-uz[.]top", answer.text)  # what was heard is shown
        self.assertIn("🚨 Firibgarlikka o'xshaydi", answer.text)  # and judged: the team wants an answer
        self.assertTrue(answer.text.endswith(UZ["voice_weak"]))  # which says that it is a rough one
        self.assertNotIn(UZ["voice_note"], answer.text)
        self.assertEqual([b.text for b in self.buttons(answer)], [UZ["btn_how"]])
        _, sent = await self.say(ALI, "/qanday", reply_to_message=original)
        self.assertIn(UZ["how_title"], sent[-1].text)
        self.assertTrue(sent[-1].text.endswith(UZ["voice_weak"]))
        for command in ("/start", "/help", "/model"):  # said wherever voice is named
            _, sent = await self.say(ALI, command)
            self.assertIn(UZ["voice_rough_uz"], sent[0].text, command)

        ears.says, ears.language = SCAM_RU, "ru"  # Russian is heard well: judged as before
        _, sent = await self.say(ALI, voice=self.voice())
        self.assertIn("🚨 Похоже на мошенничество", sent[-1].text)
        self.assertIn(RU["voice_note"], sent[-1].text)
        self.assertTrue(self.nothing_stored())

    async def test_voice_messages_are_written_down_one_at_a_time(self):
        ears = self.listen(FakeEars(NORMAL_UZ, slow=0.05))
        updates = [
            Update(update_id=900 + number, message=self.message(person, voice=self.voice()))
            for number, person in enumerate((ALI, VALI, ALI))
        ]
        await asyncio.gather(*(self.dispatcher.feed_update(self.bot, update) for update in updates))
        sent = self.telegram.take()
        self.assertEqual(len(ears.heard), 3)
        self.assertEqual(ears.most_at_once, 1)  # the speech model takes the whole processor
        answers = [method for method in sent if type(method).__name__ == "EditMessageText"]
        self.assertEqual(len(answers), 3)
        self.assertEqual(len({answer.message_id for answer in answers}), 3)  # each note got its own answer
        self.assertEqual(self.dispatcher["listener"].waiting, 0)

    async def test_voice_in_a_group_is_heard_only_when_someone_asks(self):
        ears = self.listen(FakeEars(SCAM_UZ))
        target = self.message(VALI, chat_id=GROUP, chat_type="supergroup", voice=self.voice())
        self.assertEqual(await self.feed(message=target), [])  # the guard does not listen
        self.assertEqual(ears.heard, [])
        _, sent = await self.say(ALI, "/tekshir", chat_id=GROUP, chat_type="supergroup",
                                 reply_to_message=target)
        self.assertEqual(sent[0].reply_parameters.message_id, target.message_id)
        self.assertEqual(sent[-1].chat_id, GROUP)
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[-1].text)
        self.assertIsNone(sent[-1].reply_markup)

    async def test_how_works_for_a_voice_message(self):
        ears = self.listen(FakeEars(SCAM_UZ))
        original, sent = await self.say(ALI, voice=self.voice())
        sent = await self.tap(ALI, self.buttons(sent[-1])[0], original, sent[-1].text)
        self.assertEqual(type(sent[0]).__name__, "AnswerCallbackQuery")  # at once: a button cannot wait
        self.assertEqual(sent[1].text, UZ["voice_wait"])
        self.assertIn(UZ["how_title"], sent[-1].text)
        self.assertIn(f"1. {UZ['step_mask']}:", sent[-1].text)
        self.assertIn("<PHONE>", sent[-1].text)
        self.assertTrue(sent[-1].text.endswith(UZ["voice_note"]))
        self.assertEqual(len(ears.heard), 2)  # the words were not kept, so it listened again

        target = self.message(ALI, voice=self.voice())
        _, sent = await self.say(ALI, "/qanday", reply_to_message=target)
        self.assertIn(UZ["how_title"], sent[-1].text)
        self.assertTrue(self.nothing_stored())

    async def test_without_a_speech_model_a_voice_message_is_not_checked(self):
        target = self.message(ALI, voice=self.voice())
        for command in ("/qanday", "/tekshir"):
            _, sent = await self.say(ALI, command, reply_to_message=target)
            self.assertEqual([method.text for method in sent], [UZ["voice_later"]])

    async def test_text_written_beside_a_sound_is_judged_as_text(self):
        ears = self.listen(FakeEars(NORMAL_UZ))
        audio = Audio(file_id="a", file_unique_id="a", duration=30)
        _, sent = await self.say(ALI, caption=SCAM_UZ, audio=audio)
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[0].text)
        self.assertEqual(ears.heard, [])
        _, sent = await self.say(ALI, caption="🎵", audio=audio)  # nothing written worth judging: listen
        self.assertIn("✅ Oddiy xabarga o'xshaydi", sent[-1].text)
        self.assertEqual(len(ears.heard), 1)

    async def test_help_start_and_model_card_name_voice_only_when_it_is_on(self):
        _, sent = await self.say(ALI, "/help")
        self.assertIn(UZ["help_reads"], sent[0].text)
        _, sent = await self.say(ALI, "/model")
        self.assertNotIn("🎙", sent[0].text)

        self.listen(FakeEars())
        _, sent = await self.say(ALI, "/start")
        self.assertIn(UZ["start_voice"].format(seconds=120), sent[0].text)
        _, sent = await self.say(ALI, "/help")
        self.assertIn(UZ["help_reads_voice"].format(seconds=120), sent[0].text)
        self.assertNotIn(UZ["help_reads"], sent[0].text)
        _, sent = await self.say(ALI, "/model")
        self.assertIn(UZ["model_voice"].format(name="Whisper (test)"), sent[0].text)  # reused: named
        self.assertIn(UZ["model_own_voice"], sent[0].text)
        self.assertNotIn(UZ["model_own"], sent[0].text)  # "no ready-made model" would not be true now
        self.assertNotIn(UZ["voice_rough_uz"], sent[0].text)  # these ears hear Uzbek too
        self.assertNotIn("{", sent[0].text)

    async def test_sound_sent_as_a_plain_file_is_heard_too(self):
        ears = self.listen(FakeEars(SCAM_UZ))
        sound = Document(file_id="d", file_unique_id="d", file_name="xabar.mp3", mime_type="audio/mpeg",
                         file_size=5)
        _, sent = await self.say(ALI, document=sound)
        self.assertEqual(sent[0].text, UZ["voice_wait"])
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[-1].text)
        self.assertTrue(sent[-1].text.endswith(UZ["voice_note"]))
        self.assertEqual(ears.heard, [b"sound"])
        ears.says = TooLong(121)  # a file carries no length: the speech model's own limit catches it
        _, sent = await self.say(ALI, document=sound)
        self.assertEqual(sent[-1].text, UZ["voice_long"].format(seconds=120))
        _, sent = await self.say(ALI, caption=SCAM_UZ, document=sound)  # written text beside it is judged
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[0].text)
        self.assertEqual(len(ears.heard), 2)

    # --- pictures -----------------------------------------------------------------

    async def test_screenshot_is_read_and_judged(self):
        eyes = self.look(FakeEyes(SCAM_UZ))
        message, sent = await self.say(ALI, photo=self.photo())
        note, answer = sent[0], sent[-1]
        self.assertEqual(note.text, UZ["picture_wait"])
        self.assertEqual(note.reply_parameters.message_id, message.message_id)
        self.assertEqual(type(answer).__name__, "EditMessageText")  # the note turns into the answer
        self.assertEqual(answer.chat_id, ALI)
        fetched = [method.file_id for method in sent if type(method).__name__ == "GetFile"]
        self.assertEqual(fetched, ["large"])  # the largest size: small letters need it
        self.assertEqual(eyes.seen, [b"picture"])
        self.assertTrue(answer.text.startswith(UZ["picture_read"]))
        self.assertIn("🚨 Firibgarlikka o'xshaydi", answer.text)
        self.assertIn("yutuq-uz[.]top", answer.text)
        self.assertNotIn("123 45 67", answer.text)  # the text is shown masked, like any text
        self.assertTrue(answer.text.endswith(UZ["picture_note"]))  # a reused tool read it, and says so
        self.assertEqual([b.text for b in self.buttons(answer)], [UZ["btn_how"]])
        self.assertTrue(self.nothing_stored())

    async def test_picture_answer_is_in_the_language_of_its_text(self):
        eyes = self.look(FakeEyes(SCAM_RU))
        _, sent = await self.say(ALI, photo=self.photo())
        self.assertTrue(sent[-1].text.startswith(RU["picture_read"]))
        self.assertIn("🚨 Похоже на мошенничество", sent[-1].text)
        self.assertTrue(sent[-1].text.endswith(RU["picture_note"]))
        eyes.reads = SCAM_UZ_CYRL
        _, sent = await self.say(ALI, photo=self.photo())
        self.assertTrue(sent[-1].text.startswith(CYRL["picture_read"]))
        self.assertTrue(sent[-1].text.endswith(CYRL["picture_note"]))
        self.assertNotEqual(CYRL["picture_note"], UZ["picture_note"])

    async def test_pictures_the_bot_cannot_read(self):
        eyes = self.look(FakeEyes())
        big = [PhotoSize(file_id="b", file_unique_id="b", width=9000, height=9000, file_size=9 * 1024 * 1024)]
        _, sent = await self.say(ALI, photo=big)
        self.assertEqual(sent[-1].text, UZ["picture_big"])
        self.assertEqual(eyes.seen, [])  # too big: it is not even fetched
        self.assertNotIn("GetFile", [type(method).__name__ for method in sent])

        for reads in ("", "… — ♪"):  # a photo of something, not of a message
            with self.subTest(reads=reads):
                eyes.reads = reads
                _, sent = await self.say(ALI, photo=self.photo())
                self.assertEqual(sent[-1].text, UZ["picture_empty"])
                self.assertIsNone(sent[-1].reply_markup)

        eyes.reads = RuntimeError(f"cannot open: {SCAM_UZ}")  # an error that quotes what was in the picture
        with self.assertLogs("scamdet.app.bot", "WARNING") as logged:
            _, sent = await self.say(ALI, photo=self.photo())
        self.assertEqual(sent[-1].text, UZ["picture_failed"])
        self.assertIn("A picture was not read: RuntimeError", logged.output[0])
        self.assertNotIn("Tabriklaymiz", "\n".join(logged.output))

        eyes.reads = "ok rahmat"
        _, sent = await self.say(ALI, photo=self.photo())
        self.assertIn("«ok rahmat»", sent[-1].text)
        self.assertIn(UZ["too_short"], sent[-1].text)
        self.assertIsNone(sent[-1].reply_markup)

        eyes.reads = "Hello my dear friend, how are you doing today?"
        _, sent = await self.say(ALI, photo=self.photo())
        self.assertTrue(sent[-1].text.startswith(UZ["picture_read"]))  # in the person's own language
        self.assertIn(UZ["other_language"], sent[-1].text)
        self.assertIsNone(sent[-1].reply_markup)  # nothing was judged, so there is nothing to explain

        self.dispatcher["reader"].waiting = 3  # three are in line already
        _, sent = await self.say(ALI, photo=self.photo())
        self.assertEqual(sent[-1].text, UZ["picture_busy"])
        self.assertTrue(self.nothing_stored())

    async def test_pictures_are_read_one_at_a_time(self):
        eyes = self.look(FakeEyes(NORMAL_UZ, slow=0.05))
        updates = [
            Update(update_id=950 + number, message=self.message(person, photo=self.photo()))
            for number, person in enumerate((ALI, VALI, ALI))
        ]
        await asyncio.gather(*(self.dispatcher.feed_update(self.bot, update) for update in updates))
        sent = self.telegram.take()
        self.assertEqual(len(eyes.seen), 3)
        self.assertEqual(eyes.most_at_once, 1)
        answers = [method for method in sent if type(method).__name__ == "EditMessageText"]
        self.assertEqual(len(answers), 3)
        self.assertEqual(len({answer.message_id for answer in answers}), 3)  # each note got its own answer
        self.assertEqual(self.dispatcher["reader"].waiting, 0)

    async def test_picture_in_a_group_is_read_only_when_someone_asks(self):
        eyes = self.look(FakeEyes(SCAM_UZ))
        target = self.message(VALI, chat_id=GROUP, chat_type="supergroup", photo=self.photo())
        self.assertEqual(await self.feed(message=target), [])  # the guard does not read pictures
        self.assertEqual(eyes.seen, [])
        _, sent = await self.say(ALI, "/tekshir", chat_id=GROUP, chat_type="supergroup",
                                 reply_to_message=target)
        self.assertEqual(sent[0].reply_parameters.message_id, target.message_id)
        self.assertEqual(sent[-1].chat_id, GROUP)
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[-1].text)
        self.assertIsNone(sent[-1].reply_markup)

    async def test_how_works_for_a_picture(self):
        eyes = self.look(FakeEyes(SCAM_UZ))
        original, sent = await self.say(ALI, photo=self.photo())
        sent = await self.tap(ALI, self.buttons(sent[-1])[0], original, sent[-1].text)
        self.assertEqual(type(sent[0]).__name__, "AnswerCallbackQuery")  # at once: a button cannot wait
        self.assertEqual(sent[1].text, UZ["picture_wait"])
        self.assertIn(UZ["how_title"], sent[-1].text)
        self.assertIn(f"1. {UZ['step_mask']}:", sent[-1].text)
        self.assertIn("<PHONE>", sent[-1].text)
        self.assertTrue(sent[-1].text.endswith(UZ["picture_note"]))
        self.assertEqual(len(eyes.seen), 2)  # the text was not kept, so the picture was read again

        target = self.message(ALI, photo=self.photo())
        _, sent = await self.say(ALI, "/qanday", reply_to_message=target)
        self.assertIn(UZ["how_title"], sent[-1].text)
        self.assertTrue(self.nothing_stored())

    async def test_without_a_text_reader_a_picture_is_not_read(self):
        target = self.message(ALI, photo=self.photo())
        for command in ("/qanday", "/tekshir"):
            _, sent = await self.say(ALI, command, reply_to_message=target)
            self.assertEqual([method.text for method in sent], [UZ["only_text"]])

    async def test_text_written_beside_a_picture_is_judged_as_text(self):
        eyes = self.look(FakeEyes(NORMAL_UZ))
        _, sent = await self.say(ALI, caption=SCAM_UZ, photo=self.photo())
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[0].text)
        self.assertEqual(eyes.seen, [])
        _, sent = await self.say(ALI, caption="qarang", photo=self.photo())  # nothing worth judging: read it
        self.assertIn("✅ Oddiy xabarga o'xshaydi", sent[-1].text)
        self.assertEqual(len(eyes.seen), 1)

    async def test_picture_sent_as_a_file_is_read_and_an_app_file_is_never_taken_for_one(self):
        eyes = self.look(FakeEyes(SCAM_UZ))
        shot = Document(file_id="d", file_unique_id="d", file_name="skrinshot.png", mime_type="image/png",
                        file_size=5)
        _, sent = await self.say(ALI, document=shot)
        self.assertTrue(sent[-1].text.startswith(UZ["picture_read"]))
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[-1].text)
        self.assertEqual(len(eyes.seen), 1)

        self.telegram.file_bytes = fake_apk()
        app = Document(file_id="a", file_unique_id="a", file_name="rasm.png.apk", mime_type="image/png",
                       file_size=5)
        _, sent = await self.say(ALI, document=app)  # it calls itself a picture: the warning still comes
        self.assertIn(UZ["file"].format(ext="apk"), sent[-1].text)
        self.assertEqual(len(eyes.seen), 1)

    async def test_the_team_is_not_asked_to_label_a_picture(self):
        await self.join_team(ALI)
        self.look(FakeEyes(SCAM_UZ))
        _, sent = await self.say(ALI, photo=self.photo())
        self.assertNotIn(UZ["fb_ask"], sent[-1].text)
        self.assertEqual([b.text for b in self.buttons(sent[-1])], [UZ["btn_how"]])
        self.assertEqual(self.count("messages"), 0)  # a picture and its text are never stored

    async def test_help_start_and_model_card_name_pictures_only_when_they_are_read(self):
        _, sent = await self.say(ALI, "/start")
        self.assertNotIn("🖼", sent[0].text)
        _, sent = await self.say(ALI, "/model")
        self.assertNotIn("🖼", sent[0].text)

        self.look(FakeEyes())
        _, sent = await self.say(ALI, "/start")
        self.assertIn(UZ["start_picture"], sent[0].text)
        _, sent = await self.say(ALI, "/help")
        self.assertEqual(sent[0].text, help_text(UZ, pictures=True))
        self.assertIn(UZ["help_reads_picture"], sent[0].text)
        _, sent = await self.say(ALI, "/nimadir")  # a command the bot does not have: the same help
        self.assertEqual(sent[0].text, help_text(UZ, pictures=True))
        _, sent = await self.say(ALI, "/model")
        self.assertIn(UZ["model_picture"].format(name="Text reader (test)"), sent[0].text)  # reused: named
        self.assertIn(UZ["model_own_voice"], sent[0].text)
        self.assertNotIn(UZ["model_own"], sent[0].text)  # "no ready-made model" would not be true now
        self.assertNotIn("{", sent[0].text)

        self.look(FakeEyes(), FakeEars())  # with voice as well
        _, sent = await self.say(ALI, "/help")
        self.assertIn(UZ["help_reads_all"].format(seconds=120), sent[0].text)
        _, sent = await self.say(ALI, "/model", lang="ru")
        self.assertIn(RU["model_picture"].format(name="Text reader (test)"), sent[0].text)
        self.assertIn(RU["model_voice"].format(name="Whisper (test)"), sent[0].text)

    # --- the person's own answer ----------------------------------------------

    async def test_answer_is_saved_only_after_consent(self):
        original, sent = await self.say(ALI, SCAM_UZ)
        normal_button = self.label_buttons()[1]  # under an answer sent before only the team was asked

        sent = await self.tap(ALI, normal_button, original, sent[0].text)
        question = sent[0]
        self.assertEqual(question.text, UZ["consent"])
        self.assertEqual(question.reply_parameters.message_id, original.message_id)
        self.assertTrue(self.nothing_stored())

        sent = await self.tap(ALI, self.buttons(question)[0], original, question.text)
        self.assertIn("Saqlandi ✅ Oddiy xabar", sent[0].text)
        row = self.db.conn.execute("SELECT text FROM messages").fetchone()
        self.assertIn("<PHONE>", row["text"])
        self.assertNotIn("123 45 67", row["text"])
        self.assertEqual(self.db.conn.execute("SELECT label FROM labels").fetchone()["label"], "normal")

    async def test_declining_stores_nothing(self):
        original, sent = await self.say(ALI, SCAM_UZ)
        sent = await self.tap(ALI, self.label_buttons()[1], original, sent[0].text)
        sent = await self.tap(ALI, self.buttons(sent[0])[1], original, sent[0].text)
        self.assertEqual(sent[0].text, UZ["fb_declined"])
        self.assertTrue(self.nothing_stored())

    async def test_scam_answer_asks_the_kind_and_keeps_the_verdict(self):
        original, sent = await self.say(ALI, SCAM_UZ)
        verdict = sent[0]
        sent = await self.tap(ALI, self.label_buttons()[0], original, verdict.text)
        kinds = self.buttons(sent[0])
        self.assertEqual(kinds[1].text, UZ["type_prize"])
        self.assertEqual(kinds[-1].text, UZ["btn_back"])

        sent = await self.tap(ALI, kinds[1], original, verdict.text)  # no consent yet
        sent = await self.tap(ALI, self.buttons(sent[0])[0], original, sent[0].text)
        self.assertEqual(self.count("labels"), 1)

        # a second message from someone who has agreed is saved at once
        original, sent = await self.say(ALI, SCAM_UZ.replace("yutdingiz", "yutdingiz, yutuq sizniki"))
        verdict = sent[0]
        asked = f"{verdict.text}\n\n{UZ['fb_ask']}"  # the answer as the team sees it
        sent = await self.tap(ALI, self.label_buttons()[0], original, asked)
        sent = await self.tap(ALI, self.buttons(sent[0])[1], original, asked)
        edited = sent[0].text
        self.assertIn("🚨 Firibgarlikka o'xshaydi", edited)
        self.assertNotIn(UZ["fb_ask"], edited)
        self.assertIn("Saqlandi ✅ Firibgarlik: 🎁 Yutuq yoki sovg'a", edited)
        self.assertEqual(self.count("messages"), 2)

    async def test_forget_command_is_there(self):
        _, sent = await self.say(ALI, "/unut")
        self.assertEqual(sent[0].text, UZ["nothing_stored"])

    # --- groups -------------------------------------------------------------------

    async def test_group_guard_warns_once_and_stores_nothing(self):
        message, sent = await self.say(ALI, SCAM_UZ, chat_id=GROUP, chat_type="supergroup")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0].reply_parameters.message_id, message.message_id)
        self.assertIn("⚠️ Ehtiyot bo'ling", sent[0].text)
        self.assertIsNone(sent[0].reply_markup)

        _, sent = await self.say(VALI, SCAM_UZ, chat_id=GROUP, chat_type="supergroup")
        self.assertEqual(sent, [])  # the same text again: stay quiet
        _, sent = await self.say(VALI, NORMAL_UZ, chat_id=GROUP, chat_type="supergroup")
        self.assertEqual(sent, [])
        self.assertTrue(self.nothing_stored())

    async def test_group_guard_ignores_bots_and_commands(self):
        self.update_id += 1
        from_bot = Message(
            message_id=self.update_id, date=NOW, chat=Chat(id=GROUP, type="group"), text=SCAM_UZ,
            from_user=User(id=77, is_bot=True, first_name="Other bot"),
        )
        self.assertEqual(await self.feed(message=from_bot), [])
        _, sent = await self.say(ALI, "/stats", chat_id=GROUP, chat_type="group")
        self.assertEqual(sent, [])

    async def test_group_guard_warns_about_an_app_file(self):
        document = Document(file_id="d", file_unique_id="d", file_name="Foto.apk", file_size=900)
        _, sent = await self.say(ALI, caption=NORMAL_UZ, document=document, chat_id=GROUP,
                                 chat_type="supergroup")
        self.assertEqual(len(sent), 1)
        self.assertIn("📦 Bu ilova fayli (.apk)", sent[0].text)
        self.assertNotIn("Ehtiyot bo'ling", sent[0].text)

    async def test_check_command_judges_the_replied_message(self):
        target = self.message(VALI, SCAM_UZ, chat_id=GROUP, chat_type="supergroup")
        _, sent = await self.say(ALI, "/tekshir", chat_id=GROUP, chat_type="supergroup",
                                 reply_to_message=target)
        self.assertEqual(sent[0].reply_parameters.message_id, target.message_id)
        self.assertIn("🚨 Firibgarlikka o'xshaydi", sent[0].text)
        self.assertIsNone(sent[0].reply_markup)

        _, sent = await self.say(ALI, "/tekshir", chat_id=GROUP, chat_type="supergroup")
        self.assertEqual(sent[0].text, UZ["check_usage"])

    async def test_added_to_a_group_says_hello_once(self):
        me = User(id=42, is_bot=True, first_name="Bot")
        event = ChatMemberUpdated(
            chat=Chat(id=GROUP, type="supergroup"), from_user=person(ALI), date=NOW,
            old_chat_member=ChatMemberLeft(user=me), new_chat_member=ChatMemberMember(user=me),
        )
        sent = await self.feed(my_chat_member=event)
        self.assertEqual(sent[0].text, UZ["group_intro"])
        self.assertEqual(sent[0].chat_id, GROUP)

    # --- guest mode -----------------------------------------------------------------

    async def test_guest_mention_gets_one_answer(self):
        target = self.message(VALI, SCAM_RU, chat_id=-555, chat_type="supergroup")
        summon = self.message(ALI, "@test_bot", chat_id=-555, chat_type="supergroup",
                              reply_to_message=target, guest_query_id="guest-1")
        sent = await self.feed(guest_message=summon)
        self.assertEqual(type(sent[0]).__name__, "AnswerGuestQuery")
        self.assertEqual(sent[0].guest_query_id, "guest-1")
        self.assertIn("🚨 Похоже на мошенничество", sent[0].result.input_message_content.message_text)
        self.assertTrue(self.nothing_stored())

    async def test_guest_mention_without_a_reply_judges_its_own_text(self):
        summon = self.message(ALI, f"@test_bot {SCAM_UZ}", chat_id=-555, chat_type="supergroup",
                              guest_query_id="guest-2")
        sent = await self.feed(guest_message=summon)
        self.assertIn("🚨 Firibgarlikka", sent[0].result.input_message_content.message_text)


    # --- how the model read a message, the model card, the kind of scam --------

    async def test_how_button_shows_the_cleaning_steps(self):
        original, sent = await self.say(ALI, SCAM_UZ)
        sent = await self.tap(ALI, self.buttons(sent[0])[-1], original, sent[0].text)
        shown = sent[0]
        self.assertEqual(shown.reply_parameters.message_id, original.message_id)
        self.assertIn(UZ["how_title"], shown.text)
        self.assertIn(f"1. {UZ['step_mask']}:", shown.text)
        self.assertIn("<PHONE>", shown.text)
        self.assertIn("<URL:yutuq-uz[.]top>", shown.text)  # named, but cannot be clicked
        self.assertNotIn("123 45 67", shown.text)
        self.assertIn(UZ["how_words"].split("{")[0], shown.text)
        self.assertIn(UZ["how_score"].split("{")[0], shown.text)
        self.assertTrue(self.nothing_stored())

    async def test_how_command_needs_a_reply_and_works_in_a_group(self):
        _, sent = await self.say(ALI, "/qanday")
        self.assertEqual(sent[0].text, UZ["how_usage"])
        target = self.message(VALI, SCAM_RU, chat_id=GROUP, chat_type="group")
        _, sent = await self.say(ALI, "/how", chat_id=GROUP, chat_type="group", reply_to_message=target)
        self.assertIn(RU["how_title"], sent[0].text)
        self.assertEqual(sent[0].reply_parameters.message_id, target.message_id)
        _, sent = await self.say(ALI, "/how", reply_to_message=self.message(ALI, NORMAL_UZ))
        self.assertIn(UZ["how_none"], sent[0].text)
        self.assertTrue(self.nothing_stored())

    async def test_model_card_is_read_from_the_model_file(self):
        _, sent = await self.say(ALI, "/model")
        self.assertIn(UZ["model_title"], sent[0].text)
        self.assertIn("Naive Bayes", sent[0].text)
        self.assertIn(UZ["model_own"], sent[0].text)
        self.assertIn(UZ["model_lines"].format(scam=60, unsure=40, group=80), sent[0].text)
        self.assertNotIn("{", sent[0].text)

        self.dispatcher["detector"].meta.update(
            trained_on={"own": 900, "public:uzbek_spam": 1952}, trained_at="2026-12-20 10:00",
            app_test={"precision": 0.9, "recall": 0.8, "tp": 8, "fp": 1, "fn": 2, "tn": 9},
            kind_facts={"trained_on": 300, "held": 50, "right": 40},
        )
        _, sent = await self.say(ALI, "/model", lang="ru")
        self.assertIn(RU["model_data"].format(date="2026-12-20 10:00", own=900), sent[0].text)
        self.assertIn(RU["model_public"].format(public=1952), sent[0].text)  # reused data is named
        self.assertIn(RU["model_test"].format(n=20, precision=90, recall=80), sent[0].text)
        self.assertIn(RU["model_kinds"].format(held=50, right=40), sent[0].text)

    async def test_kind_of_scam_is_named_with_advice_that_fits(self):
        self.dispatcher["detector"] = tiny_detector(self.sample, kinds=True)
        _, sent = await self.say(ALI, SCAM_UZ)
        self.assertIn(UZ["kind_line"].format(kind=UZ["type_prize"]), sent[0].text)
        self.assertIn(UZ["advice_prize"], sent[0].text)
        self.assertNotIn(UZ["advice_scam"], sent[0].text)
        _, sent = await self.say(ALI, NORMAL_UZ)
        self.assertNotIn(UZ["kind_line"].split("{")[0], sent[0].text)
        _, sent = await self.say(ALI, "Ko'ring", document=Document(file_id="f", file_unique_id="u", file_name="a.apk"))
        self.assertIn(UZ["file"].format(ext="apk"), sent[-1].text)  # a rule, with or without a kind

    # --- one bot: language, the team's commands, old buttons, errors -------------

    async def test_language_choice_is_kept_for_commands_not_for_answers(self):
        _, sent = await self.say(ALI, "/til")
        self.assertEqual(sent[0].text, RU["lang_set"])
        _, sent = await self.say(ALI, "/start")
        self.assertTrue(sent[0].text.startswith(RU["start"]))
        _, sent = await self.say(ALI, SCAM_UZ)  # the answer follows the message
        self.assertIn("Firibgarlikka o'xshaydi", sent[0].text)

    async def test_team_commands_work_while_answering(self):
        _, sent = await self.say(VALI, "/team WRONG")  # no consent yet, and a wrong code
        self.assertEqual(sent[0].text, UZ["team_bad"])
        asked, sent = await self.say(ALI, "/team TEAMCODE")  # the right code: consent is asked first
        self.assertEqual(sent[0].text, UZ["consent"])
        self.assertTrue(self.nothing_stored())
        sent = await self.tap(ALI, self.buttons(sent[0])[0], asked, sent[0].text)  # agrees
        self.assertEqual(sent[0].text, UZ["join_agreed"])
        _, sent = await self.say(ALI, "/team WRONG")
        self.assertEqual(sent[0].text, UZ["team_bad"])
        _, sent = await self.say(ALI, "/team TEAMCODE")
        self.assertIn("Jamoaga qo'shildingiz", sent[0].text)
        _, sent = await self.say(ALI, "/hisobot")
        self.assertIn("📊", sent[0].text)
        _, sent = await self.say(ALI, "/yordam")
        self.assertIn("/belgilash", sent[0].text)
        _, sent = await self.say(ALI, "/shu_yer", chat_id=GROUP, chat_type="group")
        self.assertIn("21:00", sent[0].text)
        _, sent = await self.say(VALI, "/shu_yer", chat_id=GROUP, chat_type="group")
        self.assertEqual(sent, [])  # a stranger in a group gets no answer

    async def test_buttons_left_from_collecting_still_work(self):
        agree = consent_keyboard(UZ).inline_keyboard[0][0]
        sent = await self.tap(ALI, agree, None)
        self.assertEqual(sent[0].text, UZ["join_agreed"])  # here nobody is asked for messages any more
        self.assertEqual(self.count("contributors"), 1)

    async def test_unknown_command_gets_the_help(self):
        _, sent = await self.say(ALI, "/nimadir")
        self.assertEqual(sent[0].text, help_text(UZ))

    async def test_a_broken_handler_says_sorry_and_the_bot_goes_on(self):
        detector = self.dispatcher["detector"]
        original, answer = await self.say(ALI, SCAM_UZ)
        how_button = self.buttons(answer[0])[-1]
        broken = RuntimeError(f"could not read: {SCAM_UZ}")  # an error that quotes the message
        with mock.patch.object(detector, "check", side_effect=broken), \
                self.assertLogs("scamdet.app.bot", "ERROR") as logged:
            _, in_private = await self.say(ALI, SCAM_UZ)
            on_button = await self.tap(ALI, how_button, original, answer[0].text)
            _, in_group = await self.say(ALI, SCAM_UZ, chat_id=GROUP, chat_type="group")
        self.assertEqual([m.text for m in in_private], [UZ["error"]])
        self.assertEqual([(type(m).__name__, m.text, m.show_alert) for m in on_button],
                         [("AnswerCallbackQuery", UZ["error"], True)])
        self.assertEqual(in_group, [])  # a group is not told about the bot's own trouble
        written = "\n".join(logged.output)
        self.assertEqual(written.count("A handler failed: RuntimeError"), 3)
        self.assertIn("in on_private_message", written)  # where it broke
        self.assertIn("in on_how", written)
        self.assertIn("in on_group_message", written)
        self.assertNotIn("Tabriklaymiz", written)  # what the person sent is not written down
        _, sent = await self.say(ALI, SCAM_UZ)
        self.assertIn("Firibgarlikka o'xshaydi", sent[0].text)

    async def test_startup_sets_the_commands_and_the_profile(self):
        data = dict(self.dispatcher.workflow_data)
        await self.dispatcher.emit_startup(bot=self.bot, dispatcher=self.dispatcher, **data)
        names = [type(method).__name__ for method in self.telegram.take()]
        self.assertEqual(names.count("SetMyCommands"), 4)  # private and group, Uzbek and Russian
        self.assertEqual(names.count("SetMyDescription"), 2)
        self.assertEqual(names.count("SetMyShortDescription"), 2)
        self.assertEqual(names.count("DeleteMyCommands"), 0)
        task = self.dispatcher["report_task"]
        await self.dispatcher.emit_shutdown(dispatcher=self.dispatcher, **data)
        with contextlib.suppress(asyncio.CancelledError):
            await task
        self.assertTrue(task.cancelled())

    async def test_a_profile_text_telegram_refuses_does_not_stop_the_start(self):
        self.telegram.fail_next = {"SetMyDescription": lambda method: TelegramRetryAfter(method, "slow", 60)}
        data = dict(self.dispatcher.workflow_data)
        await self.dispatcher.emit_startup(bot=self.bot, dispatcher=self.dispatcher, **data)
        names = [type(method).__name__ for method in self.telegram.take()]
        self.assertEqual(names.count("SetMyDescription"), 1)  # the Uzbek one was refused
        self.assertEqual(names.count("SetMyShortDescription"), 2)
        await self.dispatcher.emit_shutdown(dispatcher=self.dispatcher, **data)

    async def test_without_a_model_the_bot_only_collects(self):
        collecting = build_dispatcher(self.db, self.cfg)  # no detector: the first stage
        for text in ("/start", SCAM_UZ):
            self.update_id += 1
            await collecting.feed_update(self.bot, Update(update_id=self.update_id, message=self.message(ALI, text)))
        first, second = self.telegram.take()
        self.assertEqual(first.text, COLLECT["uz"]["consent"])
        self.assertEqual(second.text, COLLECT["uz"]["need_consent"])  # nothing is judged, nothing stored
        self.assertTrue(self.nothing_stored())

    async def test_going_back_to_collecting_takes_the_answering_profile_away(self):
        collecting = build_dispatcher(self.db, self.cfg)
        data = dict(collecting.workflow_data)
        await collecting.emit_startup(bot=self.bot, dispatcher=collecting, **data)
        sent = self.telegram.take()
        names = [type(method).__name__ for method in sent]
        self.assertEqual(names.count("SetMyCommands"), 2)  # private chats only
        self.assertEqual(names.count("DeleteMyCommands"), 2)  # the group menu of the answering stage
        described = [m.description for m in sent if type(m).__name__ == "SetMyDescription"]
        self.assertEqual(described, [COLLECT["uz"]["description"], COLLECT["ru"]["description"]])
        self.assertNotEqual(COLLECT["uz"]["description"], UZ["description"])
        await collecting.emit_shutdown(dispatcher=collecting, **data)
        with contextlib.suppress(asyncio.CancelledError):
            await collecting["report_task"]


class ProfileTextTests(unittest.TestCase):
    def test_profile_texts_fit_telegrams_limits(self):
        for stage, texts in (("collecting", COLLECT), ("answering", TEXTS)):
            for lang in ("uz", "ru"):
                with self.subTest(stage=stage, lang=lang):
                    self.assertLessEqual(len(texts[lang]["description"]), 512)
                    self.assertLessEqual(len(texts[lang]["short_description"]), 120)
        for lang in ("uz", "ru"):
            for key in ("commands_private", "commands_group"):
                for command, described in TEXTS[lang][key]:
                    self.assertRegex(command, r"^[a-z0-9_]{1,32}$")
                    self.assertLessEqual(len(described), 256)
            for command, described in COLLECT[lang]["commands"]:
                self.assertRegex(command, r"^[a-z0-9_]{1,32}$")

    def test_every_language_has_every_phrase(self):
        self.assertEqual(set(TEXTS["uz"]), set(TEXTS["ru"]))
        self.assertEqual(set(TEXTS["uz"]), set(TEXTS["uz_cyrl"]))
        self.assertEqual(set(COLLECT["uz"]), set(COLLECT["ru"]))


class SampleModelTests(DetectorBotTests):
    """With a model trained on made-up messages every verdict carries a warning."""

    sample = True

    async def test_start_says_what_the_bot_does(self):
        _, sent = await self.say(ALI, "/start")
        self.assertTrue(sent[0].text.endswith(UZ["sample_note"]))

    async def test_scam_message_gets_a_verdict_with_reasons(self):
        _, sent = await self.say(ALI, SCAM_UZ)
        self.assertIn(UZ["sample_note"], sent[0].text)


class GuardTests(unittest.TestCase):
    def test_limits_warnings_per_minute_and_repeats(self):
        now = [0.0]
        guard = Guard(per_minute=2, repeat_seconds=600, clock=lambda: now[0])
        self.assertTrue(guard.allow(1, "a"))
        self.assertFalse(guard.allow(1, "a"))  # the same text
        self.assertTrue(guard.allow(1, "b"))
        self.assertFalse(guard.allow(1, "c"))  # third warning within a minute
        self.assertTrue(guard.allow(2, "a"))  # another chat has its own count
        now[0] = 61
        self.assertTrue(guard.allow(1, "c"))
        now[0] = 700
        self.assertTrue(guard.allow(1, "a"))  # long enough ago to say it again


if __name__ == "__main__":
    unittest.main()
