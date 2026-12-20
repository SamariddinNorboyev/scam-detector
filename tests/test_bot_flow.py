"""The bot's conversations, run against a fake Telegram. No network, no token.

All people, numbers and messages here are made up.
"""

import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter
from aiogram.types import (
    BotFullInfo, CallbackQuery, Chat, Document, Message, MessageOriginHiddenUser, Update, User,
)

from scamdet.collect.bot import build_dispatcher, user_key
from scamdet.collect.report import build_stats_text, maybe_send_report
from scamdet.collect.storage import Storage
from scamdet.collect.texts import TEXTS
from scamdet.config import Config

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)
ALI, VALI, GULI = 1001, 1002, 1003
GROUP = -100500
UZ, RU = TEXTS["uz"], TEXTS["ru"]


class FakeTelegram(BaseSession):
    """Records what the bot sends instead of sending it."""

    def __init__(self):
        super().__init__()
        self.sent = []
        self.fail_next = {}  # method name -> the error to raise once

    async def close(self):
        pass

    async def stream_content(self, url, headers=None, timeout=30, chunk_size=65536,
                             raise_for_status=True):
        yield b""

    async def make_request(self, bot, method, timeout=None):
        name = type(method).__name__
        if name in self.fail_next:
            raise self.fail_next.pop(name)(method)
        self.sent.append(method)
        if name == "GetMe":
            return BotFullInfo.model_construct(  # only the names matter here
                id=42, is_bot=True, first_name="Bot", username="test_collect_bot",
                active_usernames=None,
            )
        if name == "SendMessage":
            return Message(message_id=9000 + len(self.sent), date=NOW,
                           chat=Chat(id=method.chat_id, type="private"), text=method.text)
        return True

    def take(self):
        """Everything sent since the last call."""
        sent, self.sent = self.sent, []
        return sent


def person(user_id, name="Ali", lang="uz"):
    return User(id=user_id, is_bot=False, first_name=name, language_code=lang)


class BotFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.cfg = Config(
            bot_token="42:TEST", team_code="TEAMCODE", hash_secret="test-secret",
            db_path=Path(":memory:"), timezone=ZoneInfo("Asia/Tashkent"), report_hour=21,
            scam_target=500, normal_target=1000, daily_limit=5,
        )
        self.db = Storage(":memory:")
        self.telegram = FakeTelegram()
        self.bot = Bot("42:TEST", session=self.telegram)
        self.dispatcher = build_dispatcher(self.db, self.cfg)
        self.update_id = 0

    async def asyncTearDown(self):
        self.db.close()

    # --- helpers ----------------------------------------------------------

    async def say(self, user_id, text=None, chat_id=None, chat_type="private", lang="uz",
                  name="Ali", **extra):
        self.update_id += 1
        message = Message(
            message_id=self.update_id, date=NOW,
            chat=Chat(id=chat_id or user_id, type=chat_type),
            from_user=person(user_id, name, lang), text=text, **extra,
        )
        await self.dispatcher.feed_update(self.bot, Update(update_id=self.update_id, message=message))
        return self.telegram.take()

    async def tap(self, user_id, button, shown_text="shown", lang="uz"):
        """Press an inline button (``button`` is the button object or its data)."""
        self.update_id += 1
        data = button if isinstance(button, str) else button.callback_data
        callback = CallbackQuery(
            id=str(self.update_id), from_user=person(user_id, lang=lang), chat_instance="x",
            data=data,
            message=Message(message_id=7000 + self.update_id, date=NOW,
                            chat=Chat(id=user_id, type="private"), text=shown_text),
        )
        await self.dispatcher.feed_update(
            self.bot, Update(update_id=self.update_id, callback_query=callback)
        )
        return self.telegram.take()

    @staticmethod
    def buttons(method):
        return [b for row in method.reply_markup.inline_keyboard for b in row]

    def button(self, method, text):
        return next(b for b in self.buttons(method) if b.text == text)

    async def agree(self, user_id, lang="uz"):
        sent = await self.say(user_id, "/start", lang=lang)
        await self.tap(user_id, self.buttons(sent[0])[0], lang=lang)

    def count(self, table):
        return self.db.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def everything_stored(self):
        return "\n".join(self.db.conn.iterdump())

    # --- consent ----------------------------------------------------------

    async def test_nothing_is_stored_before_consent(self):
        sent = await self.say(ALI, "/start")
        self.assertEqual(sent[0].text, UZ["consent"])
        self.assertEqual([b.text for b in self.buttons(sent[0])], [UZ["btn_agree"], UZ["btn_decline"]])

        sent = await self.say(ALI, "Tabriklaymiz, siz yutdingiz!")
        self.assertEqual(sent[0].text, UZ["need_consent"])
        self.assertEqual(self.count("contributors") + self.count("messages"), 0)

    async def test_decline_stores_nothing(self):
        sent = await self.say(ALI, "/start")
        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_decline"]))
        self.assertEqual(sent[0].text, UZ["declined"])
        self.assertEqual(self.count("contributors"), 0)

    async def test_agree_then_start_again(self):
        sent = await self.say(ALI, "/start")
        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_agree"]))
        self.assertEqual(sent[0].text, UZ["agreed"])
        row = self.db.find_contributor(user_key("test-secret", ALI))
        self.assertIsNotNone(row["consent_at"])
        self.assertEqual((await self.say(ALI, "/start"))[0].text, UZ["ready"])

    async def test_russian_app_language_gets_russian(self):
        sent = await self.say(VALI, "/start", lang="ru")
        self.assertEqual(sent[0].text, RU["consent"])

    # --- collecting -------------------------------------------------------

    async def test_scam_message_is_masked_saved_and_labelled(self):
        await self.agree(ALI)
        sent = await self.say(
            ALI, "Siz 5 000 000 so'm yutdingiz! +998 90 123 45 67 ga yozing: https://yutuq.top/a?u=1",
            forward_origin=MessageOriginHiddenUser(date=NOW, sender_user_name="Somebody Private"),
        )
        self.assertEqual(sent[0].text, UZ["ask_label"])
        message = self.db.conn.execute("SELECT * FROM messages").fetchone()
        self.assertEqual(
            message["text"], "Siz 5 000 000 so'm yutdingiz! <PHONE> ga yozing: <URL:yutuq.top>"
        )
        self.assertEqual((message["fwd_kind"], message["orig_date"]), ("hidden_user", "2026-12-11"))

        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_scam"]))
        self.assertEqual(type(sent[0]).__name__, "EditMessageReplyMarkup")
        sent = await self.tap(ALI, self.button(sent[0], UZ["type_prize"]))
        self.assertEqual(
            sent[0].text,
            UZ["saved"].format(label=f"{UZ['label_scam']}: {UZ['type_prize']}", count=1),
        )
        label = self.db.conn.execute("SELECT label, scam_type FROM labels").fetchone()
        self.assertEqual((label["label"], label["scam_type"]), ("scam", "prize"))

        stored = self.everything_stored()
        for secret in ("90 123 45 67", "901234567", "Somebody Private", str(ALI), "a?u=1"):
            self.assertNotIn(secret, stored)

    async def test_change_answer_and_delete(self):
        await self.agree(ALI)
        sent = await self.say(ALI, "Tasdiqlash kodi: 4821")
        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_normal"]))
        self.assertEqual(sent[0].text, UZ["saved"].format(label=UZ["label_normal"], count=1))
        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_change"]))
        self.assertEqual(sent[0].text, UZ["ask_label"])
        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_delete"]))
        self.assertEqual(sent[0].text, UZ["deleted"])
        self.assertEqual(self.count("messages") + self.count("labels"), 0)

    async def test_back_from_the_type_list(self):
        await self.agree(ALI)
        sent = await self.say(ALI, "Ovoz bering iltimos")
        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_scam"]))
        sent = await self.tap(ALI, self.button(sent[0], UZ["btn_back"]))
        self.assertEqual(
            [b.text for b in self.buttons(sent[0])],
            [UZ["btn_scam"], UZ["btn_normal"], UZ["btn_delete"]],
        )
        self.assertEqual(self.count("labels"), 0)

    async def test_repeat_from_another_person(self):
        await self.agree(ALI)
        await self.agree(VALI)
        await self.say(ALI, "Kod: 111111. Hech kimga bermang")
        sent = await self.say(VALI, "kod: 222222. hech kimga bermang")
        self.assertEqual(sent[0].text, UZ["ask_label_dup"])
        self.assertEqual((self.count("messages"), self.count("submissions")), (1, 2))

    async def test_file_with_caption(self):
        await self.agree(ALI)
        await self.say(ALI, caption="Bu sizmisiz?",
                       document=Document(file_id="f", file_unique_id="u", file_name="Rasm.APK"))
        message = self.db.conn.execute("SELECT text, file_ext FROM messages").fetchone()
        self.assertEqual((message["text"], message["file_ext"]), ("Bu sizmisiz? <FILE:apk>", "apk"))

    async def test_message_without_text_is_refused(self):
        await self.agree(ALI)
        sent = await self.say(ALI)  # a sticker or a photo: no text at all
        self.assertEqual(sent[0].text, UZ["unsupported"])
        self.assertEqual(self.count("messages"), 0)

    async def test_daily_limit(self):
        await self.agree(ALI)
        for i in range(5):
            await self.say(ALI, f"xabar raqam {'a' * (i + 1)}")
        sent = await self.say(ALI, "yana bitta xabar")
        self.assertEqual(sent[0].text, UZ["limit"])
        self.assertEqual(self.count("messages"), 5)

    async def test_someone_else_cannot_press_my_buttons(self):
        await self.agree(ALI)
        await self.agree(VALI)
        sent = await self.say(ALI, "Bu mening xabarim edi")
        answer = await self.tap(VALI, self.button(sent[0], UZ["btn_normal"]))
        self.assertEqual((answer[0].text, answer[0].show_alert), (UZ["not_yours"], True))
        self.assertEqual(self.count("labels"), 0)

    async def test_too_short_messages_are_refused_unless_they_carry_a_link_or_file(self):
        await self.agree(ALI)
        self.assertEqual((await self.say(ALI, "Salom, yaxshimisiz"))[0].text, UZ["too_short"])
        self.assertEqual(self.count("messages"), 0)
        self.assertEqual((await self.say(ALI, "Kiring: https://yutuq.top"))[0].text, UZ["ask_label"])
        await self.say(ALI, document=Document(file_id="f", file_unique_id="u", file_name="a.apk"))
        self.assertEqual(self.count("messages"), 2)

    async def test_reply_waits_when_telegram_says_slow_down(self):
        await self.agree(ALI)
        self.telegram.fail_next["SendMessage"] = lambda method: TelegramRetryAfter(
            method=method, message="Too Many Requests", retry_after=0
        )
        sent = await self.say(ALI, "Bu juda uzun xabar emas")
        self.assertEqual(sent[-1].text, UZ["ask_label"])
        self.assertEqual(self.count("messages"), 1)

    async def test_second_tap_on_the_same_button_is_harmless(self):
        await self.agree(ALI)
        sent = await self.say(ALI, "Ovoz bering, jiyanim tanlovda")
        self.telegram.fail_next["EditMessageReplyMarkup"] = lambda method: TelegramBadRequest(
            method=method, message="Bad Request: message is not modified"
        )
        answer = await self.tap(ALI, self.button(sent[0], UZ["btn_scam"]))
        self.assertEqual(type(answer[-1]).__name__, "AnswerCallbackQuery")

    async def test_unknown_command_shows_help(self):
        sent = await self.say(ALI, "/nimadir")
        self.assertEqual(sent[0].text, UZ["help"])

    async def test_groups_are_not_collected(self):
        await self.agree(ALI)
        sent = await self.say(ALI, "Guruhdagi oddiy gap", chat_id=GROUP, chat_type="supergroup")
        self.assertEqual(sent, [])
        self.assertEqual(self.count("messages"), 0)

    # --- language and forgetting -----------------------------------------

    async def test_language_switch(self):
        await self.agree(ALI)
        self.assertEqual((await self.say(ALI, "/til"))[0].text, RU["lang_set"])
        self.assertEqual((await self.say(ALI, "/help"))[0].text, RU["help"])
        self.assertEqual((await self.say(ALI, "/lang"))[0].text, UZ["lang_set"])

    async def test_forget_removes_everything(self):
        await self.agree(ALI)
        sent = await self.say(ALI, "Bu yutuq haqida xabar")
        await self.tap(ALI, self.button(sent[0], UZ["btn_normal"]))

        sent = await self.say(ALI, "/unut")
        self.assertEqual(sent[0].text, UZ["forget_confirm"])
        cancelled = await self.tap(ALI, self.button(sent[0], UZ["btn_cancel"]))
        self.assertEqual(cancelled[0].text, UZ["forget_cancelled"])
        self.assertEqual(self.count("messages"), 1)

        done = await self.tap(ALI, self.button(sent[0], UZ["btn_forget"]))
        self.assertEqual(done[0].text, UZ["forgot"])
        for table in ("contributors", "messages", "submissions", "labels"):
            self.assertEqual(self.count(table), 0, table)
        self.assertEqual((await self.say(ALI, "/forget"))[0].text, UZ["nothing_stored"])

    # --- team -------------------------------------------------------------

    async def join_team(self, user_id, name):
        await self.agree(user_id)
        return await self.say(user_id, "/team TEAMCODE", name=name)

    async def test_team_code(self):
        self.assertEqual((await self.say(ALI, "/team TEAMCODE"))[0].text, UZ["need_consent"])
        await self.agree(ALI)
        self.assertEqual((await self.say(ALI, "/team"))[0].text, UZ["team_usage"])
        self.assertEqual((await self.say(ALI, "/team WRONG"))[0].text, UZ["team_bad"])
        self.assertEqual((await self.say(ALI, "/label"))[0].text, UZ["team_only"])
        sent = await self.say(ALI, "/team TEAMCODE", name="Ali")
        self.assertEqual(sent[0].text, UZ["team_ok"].format(name="Ali"))
        self.assertIn(UZ["help_team"], (await self.say(ALI, "/yordam"))[0].text)

    async def test_second_labels_from_the_queue(self):
        await self.agree(ALI)
        first = await self.say(ALI, "Kartangiz bloklandi, kodni ayting")
        await self.tap(ALI, self.button(first[0], UZ["btn_scam"]))
        await self.tap(ALI, f"t:o:1:bank")
        await self.say(ALI, "Ertaga dars soat 9 da")  # left without a label

        await self.join_team(VALI, "Vali")
        sent = await self.say(VALI, "/belgilash")
        self.assertEqual(
            sent[0].text, UZ["queue_item"].format(left=2, text="Kartangiz bloklandi, kodni ayting")
        )
        # scam -> type -> the next message arrives by itself
        await self.tap(VALI, self.button(sent[0], UZ["btn_scam"]), shown_text=sent[0].text)
        sent = await self.tap(VALI, "t:q:1:bank", shown_text=sent[0].text)
        self.assertTrue(sent[0].text.endswith(f"— {UZ['label_scam']}: {UZ['type_bank']}"))
        self.assertEqual(
            sent[-1].text, UZ["queue_item"].format(left=1, text="Ertaga dars soat 9 da")
        )
        sent = await self.tap(VALI, self.button(sent[-1], UZ["btn_normal"]), shown_text="x")
        self.assertEqual(sent[-1].text, UZ["queue_empty"])

        numbers = self.db.stats("2000-01-01T00:00:00+00:00")
        self.assertEqual((numbers["scam"], numbers["normal"], numbers["double"], numbers["agreed"]),
                         (1, 1, 1, 1))

    async def test_skip_and_personal_data_flag(self):
        await self.agree(ALI)
        await self.say(ALI, "Hurmatli Falonchi Pistonchiyev, qarzingiz bor")
        await self.say(ALI, "Juda tushunarsiz bir xabar")
        await self.join_team(VALI, "Vali")
        sent = await self.say(VALI, "/label")
        sent = await self.tap(VALI, self.button(sent[0], UZ["btn_personal"]), shown_text="x")
        self.assertTrue(sent[0].text.endswith(UZ["queue_flagged"]))
        sent = await self.tap(VALI, self.button(sent[-1], UZ["btn_skip"]), shown_text="x")
        self.assertEqual(sent[-1].text, UZ["queue_empty"])
        self.assertEqual(self.db.stats("2000-01-01T00:00:00+00:00")["review"], 1)
        self.assertEqual(self.db.export_rows()[0][0]["text"], "Juda tushunarsiz bir xabar")

    async def test_queue_shows_links_unclickable_and_ignores_a_double_tap(self):
        await self.agree(ALI)
        await self.say(ALI, "Yutuqni oling: https://yutuq-uz.top/claim")
        await self.say(ALI, "Ertaga dars soat 9 da")
        await self.join_team(VALI, "Vali")
        sent = await self.say(VALI, "/label")
        self.assertIn("<URL:yutuq-uz[.]top>", sent[0].text)
        self.assertTrue(sent[0].link_preview_options.is_disabled)
        self.assertIn("<URL:yutuq-uz.top>", self.db.message(1)["text"])  # stored as it was

        normal = self.button(sent[0], UZ["btn_normal"])
        first = await self.tap(VALI, normal, shown_text="x")
        second = await self.tap(VALI, normal, shown_text="x")
        self.assertEqual(sum(type(m).__name__ == "SendMessage" for m in first), 1)
        self.assertEqual([type(m).__name__ for m in second], ["AnswerCallbackQuery"])
        self.assertEqual(self.count("labels"), 1)

    async def test_outsider_cannot_use_team_buttons(self):
        await self.agree(ALI)
        await self.say(ALI, "Qandaydir oddiy bir xabar")
        await self.agree(GULI)
        answer = await self.tap(GULI, "l:q:1:n")
        self.assertEqual(answer[0].text, UZ["not_yours"])
        self.assertEqual(self.count("labels"), 0)

    async def test_daily_report_goes_to_the_team_group_once(self):
        await self.join_team(ALI, "Ali")
        self.assertEqual((await self.say(ALI, "/shu_yer"))[0].text, UZ["here_private"])
        outsider = await self.say(GULI, "/here@test_collect_bot", chat_id=GROUP, chat_type="supergroup")
        self.assertEqual(outsider[-1].text, UZ["team_only"])  # [0] is the bot asking its own name
        self.assertEqual(self.count("contributors"), 1)  # the outsider left no trace

        sent = await self.say(ALI, "/shu_yer@test_collect_bot", chat_id=GROUP, chat_type="supergroup")
        self.assertEqual(sent[-1].text, UZ["here_ok"].format(hour=21))

        tashkent = ZoneInfo("Asia/Tashkent")
        early = datetime(2026, 12, 11, 20, 59, tzinfo=tashkent)
        late = datetime(2026, 12, 11, 21, 5, tzinfo=tashkent)
        self.assertFalse(await maybe_send_report(self.bot, self.db, self.cfg, early))
        self.assertTrue(await maybe_send_report(self.bot, self.db, self.cfg, late))
        report = self.telegram.take()[-1]
        self.assertEqual(report.chat_id, GROUP)
        self.assertEqual(report.text, build_stats_text(self.db, self.cfg, "uz", late))
        self.assertIn("• Ali:", report.text)
        self.assertFalse(await maybe_send_report(self.bot, self.db, self.cfg, late))
        next_day = datetime(2026, 12, 12, 21, 0, tzinfo=tashkent)
        self.assertTrue(await maybe_send_report(self.bot, self.db, self.cfg, next_day))

    async def test_stats_command(self):
        await self.join_team(ALI, "Ali")
        sent = await self.say(ALI, "Siz katta yutuq yutdingiz!")
        await self.tap(ALI, self.button(sent[0], UZ["btn_normal"]))
        text = (await self.say(ALI, "/hisobot"))[0].text
        self.assertIn("1 / 1000", text)
        self.assertIn("• Ali: yubordi 1, belgiladi 1", text)


if __name__ == "__main__":
    unittest.main()
