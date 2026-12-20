"""The bot once a model is trained: it answers.

Private chat: a person forwards or pastes a message and gets an answer with the
reasons. Nothing is stored, unless the person presses a button under the answer
and agrees: then the masked message and the person's own label go to the dataset.
A button under the answer, or /qanday as a reply, shows how the model read the
message. /model shows what the model is.

Group: the bot speaks only when it is very sure, or when someone replies to a
message with /tekshir. Nothing is stored from groups.

Guest Mode: someone mentions the bot in a reply in any chat and gets one answer.

Voice messages: when a speech-to-text model is installed (scamdet/voice.py), the
bot writes down what is said and judges the words like a typed message. That
model is reused; the answer says so. The sound and the words are not kept.
Uzbek speech is judged too (the team's choice, 12 Dec 2026), although the speech
model in use got most Uzbek words wrong when it was measured: such an answer
says that it is a rough one.

Pictures: on a system with a text reader (scamdet/picture.py, the one that is
part of macOS) the bot reads the text in a screenshot and judges it like a typed
message. The reader is reused; the answer says so. The picture and its text are
not kept. In a group a picture is read only when someone asks with /tekshir.

The team's commands (/team, /belgilash, /hisobot, /shu_yer), /til and /unut are
the same handlers as in the collecting stage (collect/bot.py), and the buttons
left from that stage keep working: it is one bot.

With no trained model there is nothing to answer with, so ``build_dispatcher``
returns the collecting stage instead.
"""

from __future__ import annotations

import asyncio
import contextlib
import hmac
import io
import logging
import re
import time
import traceback
from collections import defaultdict, deque
from pathlib import Path

import aiohttp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
    CallbackQuery,
    ChatMemberUpdated,
    ErrorEvent,
    InlineKeyboardMarkup,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
    User,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .. import apk
from ..collect.bot import (
    MIN_WORDS,
    NO_PREVIEW,
    ConsentCb,
    ForgetCb,
    LabelCb,
    TypeCb,
    _agreed,
    _app_lang,
    _create,
    _edit,
    _edit_buttons,
    _find,
    _is_team,
    _label_name,
    _reply,
    cmd_forget,
    cmd_here,
    cmd_label,
    cmd_lang,
    cmd_stats,
    cmd_team,
    consent_keyboard,
    forward_facts,
    masked_content,
    on_forget,
    on_label,
    on_shutdown,
    on_type,
    set_profile,
)
from ..collect.bot import build_dispatcher as collecting_dispatcher
from ..collect.report import daily_report_loop, start_of_today
from ..collect.storage import SCAM_TYPES, Storage
from ..collect.texts import CONSENT_VERSION
from ..config import Config
from ..masking import text_hash
from ..picture import MAX_BYTES as MAX_PICTURE
from ..picture import Seen
from ..predict import Detector, Verdict
from ..text import detect_language
from ..voice import MAX_BYTES, MAX_SECONDS, Heard, TooLong
from .answer import (  # noqa: F401  (_shown is re-exported)
    _shown,
    heard_text,
    help_text,
    how_text,
    model_text,
    render,
    seen_text,
)
from .texts import TEXTS

log = logging.getLogger(__name__)

GROUPS = {"group", "supergroup"}
_DOWNLOADS = asyncio.Semaphore(2)  # app files are read in memory, so only two at a time
_MENTION_RE = re.compile(r"@\w+")


class AnswerCb(CallbackData, prefix="da"):
    v: str  # s scam, n normal, b back to these two buttons


class KindCb(CallbackData, prefix="dk"):
    t: str  # one of SCAM_TYPES


class AgreeCb(CallbackData, prefix="dc"):
    ok: int
    v: str = "n"  # the answer that waits for the consent
    t: str = ""  # its scam type, when v is "s"


class HowCb(CallbackData, prefix="dh"):
    """The button "how did you decide?" under an answer."""


class Guard:
    """Keeps the bot quiet in a group: a few warnings a minute, none twice for one text."""

    def __init__(self, per_minute: int = 5, repeat_seconds: float = 600, clock=time.monotonic):
        self.per_minute, self.repeat_seconds, self.clock = per_minute, repeat_seconds, clock
        self._recent: dict[int, deque] = defaultdict(deque)

    def allow(self, chat_id: int, key: str) -> bool:
        now, recent = self.clock(), self._recent[chat_id]
        while recent and now - recent[0][0] > self.repeat_seconds:
            recent.popleft()
        if any(seen == key for _, seen in recent):
            return False
        if sum(1 for when, _ in recent if now - when < 60) >= self.per_minute:
            return False
        recent.append((now, key))
        return True


class NotHeard(Exception):
    """A voice message that cannot be checked. ``key`` names the text that says why."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


class NotSeen(Exception):
    """A picture that cannot be read. ``key`` names the text that says why."""

    def __init__(self, key: str) -> None:
        super().__init__(key)
        self.key = key


class Listener:
    """Writes down voice messages, one at a time: the speech model takes the whole processor."""

    def __init__(self, ears, most: int = 3) -> None:
        self.ears = ears  # scamdet.voice.Ears, or anything with hear(bytes) and describe()
        # the speech model in use hears Uzbek badly: said wherever voice is named, and under such an answer
        self.rough_uzbek = "uz" in getattr(ears, "weak_in", frozenset)()
        self.most, self.waiting = most, 0  # how many may be in line, the one being heard included
        self._turn = asyncio.Lock()

    async def hear(self, bot: Bot, sound) -> Heard:
        """The words said in a voice message, an audio file or a round video. Nothing is kept."""
        # a sound sent as a plain file carries no length: the speech model's own limit catches a long one
        if (getattr(sound, "duration", None) or 0) > MAX_SECONDS or (sound.file_size or 0) > MAX_BYTES:
            raise NotHeard("voice_long")
        if self.waiting >= self.most:
            raise NotHeard("voice_busy")
        self.waiting += 1
        try:
            async with self._turn:
                buffer = await bot.download(sound, destination=io.BytesIO())
                heard = await asyncio.to_thread(self.ears.hear, buffer.getvalue())
        except TooLong:
            raise NotHeard("voice_long") from None
        except Exception as error:  # a broken file, or the speech model's own trouble: the bot goes on
            log.warning("A voice message was not read: %s at %s", type(error).__name__, _where(error))
            raise NotHeard("voice_failed") from None
        finally:
            self.waiting -= 1
        if not any(sign.isalnum() for sign in heard.text):  # silence, music, "..."
            raise NotHeard("voice_empty")
        return heard


class Reader:
    """Reads the text in pictures, one at a time. The picture and its text are not kept."""

    def __init__(self, eyes, most: int = 3) -> None:
        self.eyes = eyes  # scamdet.picture.Eyes, or anything with read(bytes) and describe()
        self.most, self.waiting = most, 0  # how many may be in line, the one being read included
        self._turn = asyncio.Lock()

    async def read(self, bot: Bot, picture) -> Seen:
        """The text in a photo, or in a picture sent as a file."""
        if (picture.file_size or 0) > MAX_PICTURE:
            raise NotSeen("picture_big")
        if self.waiting >= self.most:
            raise NotSeen("picture_busy")
        self.waiting += 1
        try:
            async with self._turn:
                buffer = await bot.download(picture, destination=io.BytesIO())
                seen = await asyncio.to_thread(self.eyes.read, buffer.getvalue())
        except Exception as error:  # a broken file, or the tool's own trouble: the bot goes on
            log.warning("A picture was not read: %s at %s", type(error).__name__, _where(error))
            raise NotSeen("picture_failed") from None
        finally:
            self.waiting -= 1
        if not any(sign.isalnum() for sign in seen.text):  # a photo of something, not of a message
            raise NotSeen("picture_empty")
        return seen


# --- what the bot says about one message ----------------------------------------------


def _content(message: Message) -> tuple[str, list | None, str | None]:
    """The text of a message, its entities and the name of its attached file."""
    return (
        message.text or message.caption or "",
        message.entities or message.caption_entities,
        message.document.file_name if message.document else None,
    )


def _texts(language: str, user: User | None) -> dict:
    """Answer in the language of the checked message; if unknown, in the app's language."""
    if language in TEXTS:
        return TEXTS[language]
    return TEXTS[_app_lang(user) if user else "uz"]


def _own_texts(db: Storage, cfg: Config, user: User | None) -> dict:
    """For commands: the language the person chose with /til, else the one of their app."""
    if user is None:
        return TEXTS["uz"]
    person = _find(db, cfg, user)
    return TEXTS[person["lang"] if person else _app_lang(user)]


def _too_short(verdict: Verdict) -> bool:
    return len(verdict.masked.split()) < MIN_WORDS and "<" not in verdict.masked


def _sound(message: Message):
    """What is said in a message: a voice message, an audio file (also one sent as a plain file), a round video."""
    document = message.document
    if document is not None and (document.mime_type or "").startswith("audio/"):
        return document
    return message.voice or message.audio or message.video_note


def _picture(message: Message):
    """A picture in a message: a photo (Telegram sends several sizes, the largest last) or one sent as a file."""
    document = message.document
    if document is not None and (document.mime_type or "").startswith("image/"):
        return document
    return message.photo[-1] if message.photo else None


def _bare(message: Message, verdict: Verdict) -> bool:
    """No written text worth judging came with the message."""
    if message.document is not None:  # a file's name is part of the judged text, so only the caption counts
        return not verdict.risky_file and len((message.caption or "").split()) < MIN_WORDS
    return verdict.note == "empty" or _too_short(verdict)


def _said(message: Message, verdict: Verdict) -> bool:
    """Something said, with no written text worth judging beside it."""
    return bool(_sound(message)) and _bare(message, verdict)


def _pictured(message: Message, verdict: Verdict) -> bool:
    """A picture, with no written text worth judging beside it."""
    return _picture(message) is not None and _bare(message, verdict)


async def _file_lines(bot: Bot, message: Message, t: dict) -> list[str]:
    """Look inside an attached .apk and list what it asks for. A rule, not the model."""
    document = message.document
    if not document or not (document.file_name or "").lower().endswith(".apk"):
        return []
    if (document.file_size or 0) > apk.MAX_APK_BYTES:
        return [t["perms_unread"]]
    try:
        async with _DOWNLOADS:
            buffer = await bot.download(document, destination=io.BytesIO())
            kinds = apk.risky_kinds(buffer.getvalue())
    except (TelegramAPIError, aiohttp.ClientError, asyncio.TimeoutError, OSError):
        return [t["perms_unread"]]
    if kinds is None:
        return [t["perms_unread"]]
    if not kinds:
        return [t["perms_none"]]
    return [t["perms"]] + [f"• {t[f'perm_{kind}']}" for kind in kinds]


# --- keyboards ---------------------------------------------------------------------------


def answer_keyboard(t: dict) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t["btn_scam"], callback_data=AnswerCb(v="s"))
    kb.button(text=t["btn_normal"], callback_data=AnswerCb(v="n"))
    kb.button(text=t["btn_how"], callback_data=HowCb())
    kb.adjust(2, 1)
    return kb.as_markup()


def how_keyboard(t: dict) -> InlineKeyboardMarkup:
    """Under an answer that asks for no label: to a person outside the team, to a voice message, to a picture."""
    kb = InlineKeyboardBuilder()
    kb.button(text=t["btn_how"], callback_data=HowCb())
    return kb.as_markup()


def kind_keyboard(t: dict) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for scam_type in SCAM_TYPES:
        kb.button(text=t[f"type_{scam_type}"], callback_data=KindCb(t=scam_type))
    kb.button(text=t["btn_back"], callback_data=AnswerCb(v="b"))
    kb.adjust(1)
    return kb.as_markup()


def agree_keyboard(t: dict, label: str, scam_type: str | None) -> InlineKeyboardMarkup:
    answer = {"v": "s" if label == "scam" else "n", "t": scam_type or ""}
    kb = InlineKeyboardBuilder()
    kb.button(text=t["btn_agree"], callback_data=AgreeCb(ok=1, **answer))
    kb.button(text=t["btn_decline"], callback_data=AgreeCb(ok=0, **answer))
    return kb.as_markup()


# --- private chat --------------------------------------------------------------------------


async def cmd_start(
    message: Message, detector: Detector, db: Storage, cfg: Config, listener: Listener | None = None,
    reader: Reader | None = None,
) -> None:
    t = _own_texts(db, cfg, message.from_user)
    text = t["start"]
    if listener is not None:
        text += "\n" + t["start_voice"].format(seconds=MAX_SECONDS)
        if listener.rough_uzbek:
            text += " " + t["voice_rough_uz"]
    if reader is not None:
        text += "\n" + t["start_picture"]
    await message.answer(text + (f"\n\n{t[detector.warning]}" if detector.warning else ""))


async def cmd_help(
    message: Message, db: Storage, cfg: Config, guest_name: str = "", listener: Listener | None = None,
    reader: Reader | None = None,
) -> None:
    t = _own_texts(db, cfg, message.from_user)
    team = _is_team(_find(db, cfg, message.from_user))
    rough_uzbek = listener is not None and listener.rough_uzbek
    await message.answer(
        help_text(t, listener is not None, guest_name, team, rough_uzbek, pictures=reader is not None)
    )


async def cmd_model(
    message: Message, detector: Detector, db: Storage, cfg: Config, listener: Listener | None = None,
    reader: Reader | None = None,
) -> None:
    """/model: what the model is, what it learnt from and how it scored. Every reused part is named."""
    reused = listener.ears.describe() if listener is not None else ""
    rough_uzbek = listener is not None and listener.rough_uzbek
    reads = reader.eyes.describe() if reader is not None else ""
    own = _own_texts(db, cfg, message.from_user)
    await message.answer(model_text(detector, own, reused, rough_uzbek, picture_tool=reads))


# --- voice messages -------------------------------------------------------------------------


async def _show(
    bot: Bot, note: Message, target: Message, text: str, markup: InlineKeyboardMarkup | None = None
) -> None:
    """Turn the "I am listening" note into the answer. If the note is gone, answer anew."""
    try:
        await bot.edit_message_text(
            text, chat_id=note.chat.id, message_id=note.message_id, reply_markup=markup
        )
    except TelegramBadRequest:
        await _reply(target, text, markup)


async def _listen(
    bot: Bot, target: Message, detector: Detector, listener: Listener, app: dict
) -> tuple[Message, Heard, Verdict] | None:
    """Write down what is said in ``target`` and judge the words.

    Returns the note to turn into the answer, what was heard and the verdict.
    None when there are no words: then the note already says why.
    """
    note = await _reply(target, app["voice_wait"])
    try:
        heard = await listener.hear(bot, _sound(target))
    except NotHeard as reason:
        await _show(bot, note, target, app[reason.key].format(seconds=MAX_SECONDS))
        return None
    return note, heard, detector.check(heard.text)


async def _answer_voice(
    asked: Message, target: Message, bot: Bot, detector: Detector, listener: Listener | None,
    app: dict, own: bool,
) -> None:
    """Judge what is said in ``target``. ``own``: the person sent it to the bot themselves."""
    if listener is None:
        await _reply(asked, app["voice_later"])
        return
    found = await _listen(bot, target, detector, listener, app)
    if found:
        note, heard, verdict = found
        # a voice has no alphabet: the language that was spoken, or the person's own if it was neither
        t = TEXTS.get(heard.language, app)
        short = _too_short(verdict)
        body = heard_text(verdict, heard.seconds, t, detector.warning, short, heard.weak)
        plain = short  # nothing was judged, so there is nothing to explain
        await _show(bot, note, target, body, how_keyboard(t) if own and not plain else None)


# --- pictures ---------------------------------------------------------------------------------


async def _look(
    bot: Bot, target: Message, detector: Detector, reader: Reader, app: dict
) -> tuple[Message, Seen, Verdict] | None:
    """Read the text in the picture of ``target`` and judge it.

    Returns the note to turn into the answer, what was read and the verdict.
    None when no text was read: then the note already says why.
    """
    note = await _reply(target, app["picture_wait"])
    try:
        seen = await reader.read(bot, _picture(target))
    except NotSeen as reason:
        await _show(bot, note, target, app[reason.key])
        return None
    return note, seen, detector.check(seen.text)


async def _answer_picture(
    asked: Message, target: Message, bot: Bot, detector: Detector, reader: Reader | None,
    app: dict, own: bool,
) -> None:
    """Judge the text in the picture of ``target``. ``own``: the person sent it to the bot themselves."""
    if reader is None:
        await _reply(asked, app["only_text"])
        return
    found = await _look(bot, target, detector, reader, app)
    if found:
        note, _, verdict = found
        # the language of the text in the picture, or the person's own if it is neither of ours
        t = TEXTS.get(verdict.language, app)
        short = _too_short(verdict)
        body = seen_text(verdict, t, detector.warning, short)
        plain = short or verdict.label == "unknown"  # nothing was judged, so there is nothing to explain
        await _show(bot, note, target, body, how_keyboard(t) if own and not plain else None)


# --- how the model read a message -------------------------------------------------------------


async def _send_how(
    target: Message, detector: Detector, user: User | None, own: dict,
    bot: Bot, listener: Listener | None, reader: Reader | None = None,
) -> None:
    """Reply to ``target`` with the way the model read it."""
    text, entities, file_name = _content(target)
    verdict = detector.check(text, entities, file_name)
    if _said(target, verdict):  # the words have to be written down again: they were not kept
        if listener is None:
            await _reply(target, own["voice_later"])
            return
        found = await _listen(bot, target, detector, listener, own)
        if found:
            note, heard, verdict = found
            t = TEXTS.get(heard.language, own)
            caution = t["voice_weak" if heard.weak else "voice_note"]
            body = f"{how_text(detector, verdict, detector.steps(heard.text), t)}\n{caution}"
            await _show(bot, note, target, body)
        return
    if _pictured(target, verdict):  # the text has to be read again: it was not kept
        if reader is None:
            await _reply(target, own["only_text"])
            return
        found = await _look(bot, target, detector, reader, own)
        if found:
            note, seen, verdict = found
            t = TEXTS.get(verdict.language, own)
            body = f"{how_text(detector, verdict, detector.steps(seen.text), t)}\n{t['picture_note']}"
            await _show(bot, note, target, body)
        return
    if verdict.note == "empty":
        await _reply(target, own["only_text"])
        return
    t = _texts(verdict.language, user)
    await _reply(target, how_text(detector, verdict, detector.steps(text, entities), t))


async def cmd_how(
    message: Message, bot: Bot, detector: Detector, db: Storage, cfg: Config,
    listener: Listener | None = None, reader: Reader | None = None,
) -> None:
    """/qanday written as a reply: show how the model read the message that was replied to."""
    own = _own_texts(db, cfg, message.from_user)
    if message.reply_to_message is None:
        await _reply(message, own["how_usage"])
    else:
        await _send_how(message.reply_to_message, detector, message.from_user, own, bot, listener, reader)


# --- the team's commands, shared with the collecting stage -------------------------------


async def team_join(message: Message, command: CommandObject, db: Storage, cfg: Config) -> None:
    """/team CODE. Only the team is asked for labels here, so consent is asked when someone joins."""
    code = (command.args or "").strip()
    if not code or _agreed(_find(db, cfg, message.from_user)):
        await cmd_team(message, command, db, cfg)
        return
    own = _own_texts(db, cfg, message.from_user)
    if not cfg.team_code or not hmac.compare_digest(code.encode(), cfg.team_code.encode()):
        await message.answer(own["team_bad"])
    else:  # the right code: consent first, then the person sends the code once more
        await message.answer(own["consent"], reply_markup=consent_keyboard(own))


async def on_join_consent(callback: CallbackQuery, callback_data: ConsentCb, db: Storage, cfg: Config) -> None:
    """The answer to the consent question of /team, or to one left from the collecting stage."""
    if callback_data.ok:
        person = _create(db, cfg, callback.from_user)
        db.give_consent(person["id"], CONSENT_VERSION)
    own = _own_texts(db, cfg, callback.from_user)
    await _edit(callback, own["join_agreed" if callback_data.ok else "join_declined"])
    await callback.answer()


def _stranger_in_group(message: Message, db: Storage, cfg: Config) -> bool:
    """In a group the team's commands are for the team only; anyone else gets no answer."""
    if message.chat.type == "private":
        return False
    return not (message.from_user and _is_team(_find(db, cfg, message.from_user)))


async def team_stats(message: Message, db: Storage, cfg: Config) -> None:
    if not _stranger_in_group(message, db, cfg):
        await cmd_stats(message, db, cfg)


async def team_here(message: Message, db: Storage, cfg: Config) -> None:
    if not _stranger_in_group(message, db, cfg):
        await cmd_here(message, db, cfg)


async def on_private_message(
    message: Message, bot: Bot, detector: Detector, db: Storage, cfg: Config,
    listener: Listener | None = None, reader: Reader | None = None,
) -> None:
    """Any private message that is not a known command: judge it."""
    app = _own_texts(db, cfg, message.from_user)
    text, entities, file_name = _content(message)
    if text.startswith("/"):  # a command this bot does not have
        await cmd_help(message, db, cfg, listener=listener, reader=reader)
        return
    verdict = detector.check(text, entities, file_name)
    t = _texts(verdict.language, message.from_user)
    if _said(message, verdict):
        await _answer_voice(message, message, bot, detector, listener, app, own=True)
    elif _pictured(message, verdict):
        await _answer_picture(message, message, bot, detector, reader, app, own=True)
    elif verdict.note == "empty":
        await _reply(message, app["only_text"])
    elif _too_short(verdict):
        await _reply(message, t["too_short"])
    else:
        body = render(verdict, t, detector.warning, file_lines=await _file_lines(bot, message, t))
        if verdict.note == "other_language":
            await _reply(message, body)
        elif message.from_user and _is_team(_find(db, cfg, message.from_user)):
            # only the team is asked what the message really is
            await _reply(message, f"{body}\n\n{t['fb_ask']}", answer_keyboard(t))
        else:
            await _reply(message, body, how_keyboard(t))


# --- the person's own answer, saved only with consent -------------------------------------


def _original(callback: CallbackQuery) -> Message | None:
    """The message that was checked: the bot's answer is a reply to it."""
    shown = callback.message
    return shown.reply_to_message if isinstance(shown, Message) else None


def _button_texts(callback: CallbackQuery) -> dict:
    original = _original(callback)
    language = detect_language(_content(original)[0]) if original else "other"
    return _texts(language, callback.from_user)


async def on_answer(callback: CallbackQuery, callback_data: AnswerCb, db: Storage, cfg: Config) -> None:
    t = _button_texts(callback)
    if callback_data.v == "s":  # scam: ask which kind
        await _edit_buttons(callback, t["ask_type"], kind_keyboard(t))
        await callback.answer(t["ask_type"])
    elif callback_data.v == "b":
        await _edit_buttons(callback, t["fb_ask"], answer_keyboard(t))
        await callback.answer()
    else:
        await _save_or_ask(callback, db, cfg, t, "normal", None)


async def on_kind(callback: CallbackQuery, callback_data: KindCb, db: Storage, cfg: Config) -> None:
    if callback_data.t in SCAM_TYPES:
        await _save_or_ask(callback, db, cfg, _button_texts(callback), "scam", callback_data.t)
    else:
        await callback.answer()


async def _save_or_ask(
    callback: CallbackQuery, db: Storage, cfg: Config, t: dict, label: str, scam_type: str | None
) -> None:
    """Save the answer if the person has agreed before. Otherwise ask for consent first."""
    original = _original(callback)
    if original is None:
        await callback.answer(t["fb_gone"], show_alert=True)
        return
    person = _find(db, cfg, callback.from_user)
    if _agreed(person):
        await _save(callback, db, cfg, t, person, original, label, scam_type, keep_answer=True)
    else:  # the question is a reply to the checked message, so the message can be found again
        await original.reply(t["consent"], reply_markup=agree_keyboard(t, label, scam_type))
        await callback.answer()


async def _save(
    callback: CallbackQuery, db: Storage, cfg: Config, t: dict, person, original: Message,
    label: str, scam_type: str | None, keep_answer: bool,
) -> None:
    masked, file_ext = masked_content(original)
    if not masked:
        await callback.answer(t["fb_gone"], show_alert=True)
        return
    if db.submissions_count(person["id"], start_of_today(cfg)) >= cfg.daily_limit:
        await callback.answer(t["limit"], show_alert=True)
        return
    fwd_kind, orig_date = forward_facts(original, cfg)
    mid, _ = db.add_submission(person["id"], masked, text_hash(masked), file_ext, fwd_kind, orig_date)
    db.set_label(mid, person["id"], label, scam_type)

    saved = t["fb_saved"].format(label=_label_name(t, label, scam_type))
    shown = (callback.message.text or "") if keep_answer else ""
    answer = shown.removesuffix(t["fb_ask"]).rstrip()
    await _edit(callback, f"{answer}\n\n{saved}".strip())
    await callback.answer()


async def on_agree(callback: CallbackQuery, callback_data: AgreeCb, db: Storage, cfg: Config) -> None:
    t = _button_texts(callback)
    label = "scam" if callback_data.v == "s" else "normal"
    scam_type = callback_data.t or None
    if not callback_data.ok:
        await _edit(callback, t["fb_declined"])
        await callback.answer()
        return
    original = _original(callback)
    if original is None or (label == "scam" and scam_type not in SCAM_TYPES):
        await callback.answer(t["fb_gone"], show_alert=True)
        return
    person = _create(db, cfg, callback.from_user)
    db.give_consent(person["id"], CONSENT_VERSION)
    await _save(callback, db, cfg, t, person, original, label, scam_type, keep_answer=False)


async def on_how(
    callback: CallbackQuery, bot: Bot, detector: Detector, db: Storage, cfg: Config,
    listener: Listener | None = None, reader: Reader | None = None,
) -> None:
    """The button "how did you decide?": explain the message the answer replies to."""
    original = _original(callback)
    if original is None:
        await callback.answer(_button_texts(callback)["fb_gone"], show_alert=True)
        return
    own = _own_texts(db, cfg, callback.from_user)
    # a voice message is written down again and a picture read again: a button cannot wait that long
    slow = bool(_sound(original) or _picture(original))
    if slow:
        await callback.answer()
    await _send_how(original, detector, callback.from_user, own, bot, listener, reader)
    if not slow:
        await callback.answer()


async def on_old_button(callback: CallbackQuery) -> None:
    """A button this bot no longer knows."""
    await callback.answer()


def _where(error: BaseException) -> str:
    """The places in this project's code that the error passed through, the deepest last."""
    frames = traceback.extract_tb(error.__traceback__)
    own = [frame for frame in frames if "scamdet" in Path(frame.filename).parts] or frames[-3:]
    return ", ".join(f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}" for frame in own[-4:])


async def on_error(event: ErrorEvent) -> bool:
    """Something broke inside a handler: note it, tell the person, keep the bot running.

    The log gets the kind of error and the place in the code. It does not get the
    error's own text, which may quote the message a person sent.
    """
    log.error("A handler failed: %s at %s", type(event.exception).__name__, _where(event.exception))
    update = event.update
    with contextlib.suppress(TelegramAPIError):
        if update.callback_query:
            text = TEXTS[_app_lang(update.callback_query.from_user)]["error"]
            await update.callback_query.answer(text, show_alert=True)
        elif update.message and update.message.chat.type == "private" and update.message.from_user:
            await update.message.answer(TEXTS[_app_lang(update.message.from_user)]["error"])
    return True


# --- groups -----------------------------------------------------------------------------------


async def on_group_message(message: Message, detector: Detector, guard: Guard) -> None:
    """Warn about a message only when very sure, or when it carries a risky file."""
    sender = message.from_user
    if sender and sender.is_bot and message.sender_chat is None:
        return
    text, entities, file_name = _content(message)
    if text.startswith("/"):
        return
    verdict = detector.check(text, entities, file_name)
    if verdict.note == "empty" or _too_short(verdict):
        return
    sure = verdict.label == "scam" and verdict.probability >= detector.thresholds["group"]
    if not (sure or verdict.risky_file):
        return
    if not guard.allow(message.chat.id, text_hash(verdict.masked)):
        return
    t = _texts(verdict.language, sender)
    await _reply(message, render(verdict, t, detector.warning, group=True))


async def cmd_check(
    message: Message, bot: Bot, detector: Detector, db: Storage, cfg: Config,
    listener: Listener | None = None, reader: Reader | None = None,
) -> None:
    """/tekshir written as a reply: judge the message that was replied to."""
    target = message.reply_to_message
    app = _own_texts(db, cfg, message.from_user)
    if target is None:
        await _reply(message, app["check_usage"])
        return
    verdict = detector.check(*_content(target))
    t = _texts(verdict.language, message.from_user)
    if _said(target, verdict):  # a voice message is listened to only when someone asks
        await _answer_voice(message, target, bot, detector, listener, app, own=False)
    elif _pictured(target, verdict):  # and a picture is read only when someone asks
        await _answer_picture(message, target, bot, detector, reader, app, own=False)
    elif verdict.note == "empty":
        await _reply(message, app["only_text"])
    elif _too_short(verdict):
        await _reply(message, t["too_short"])
    else:
        body = render(verdict, t, detector.warning, file_lines=await _file_lines(bot, target, t))
        await _reply(target, body)


async def on_added_to_group(event: ChatMemberUpdated, bot: Bot) -> None:
    """Say once what the bot does when it is added to a group."""
    came = event.old_chat_member.status in ("left", "kicked")
    stays = event.new_chat_member.status in ("member", "administrator")
    if event.chat.type in GROUPS and came and stays:
        await bot.send_message(event.chat.id, TEXTS[_app_lang(event.from_user)]["group_intro"])


# --- guest mode ---------------------------------------------------------------------------------


async def on_guest_message(message: Message, detector: Detector) -> None:
    """The bot was mentioned in a chat it is not in. One answer, nothing stored."""
    target = message.reply_to_message
    if target is not None:
        content = _content(target)
    else:  # no reply: judge the text that came with the mention
        content = (_MENTION_RE.sub(" ", message.text or message.caption or "").strip(), None, None)
    verdict = detector.check(*content)
    t = _texts(verdict.language, message.from_user)
    if verdict.note == "empty":
        body = t["only_text"]
    elif _too_short(verdict):
        body = t["too_short"]
    else:
        body = render(verdict, t, detector.warning)
    await message.answer_guest_query(
        InlineQueryResultArticle(
            id="answer", title=t["guest_title"],
            input_message_content=InputTextMessageContent(
                message_text=body, link_preview_options=NO_PREVIEW
            ),
        )
    )


# --- wiring ----------------------------------------------------------------------------------------


def build_router() -> Router:
    router = Router(name="answering")
    private = F.chat.type == "private"

    router.message.register(cmd_start, CommandStart(), private)
    router.message.register(cmd_help, Command("yordam", "help"), private)
    router.message.register(cmd_model, Command("model", "haqida", "about"), private)
    router.message.register(cmd_lang, Command("til", "lang"), private)
    router.message.register(cmd_forget, Command("unut", "forget"), private)
    router.message.register(team_join, Command("team", "jamoa"), private)
    router.message.register(cmd_label, Command("belgilash", "label"), private)
    router.message.register(team_stats, Command("hisobot", "stats"))
    router.message.register(team_here, Command("shu_yer", "here"))
    router.message.register(cmd_check, Command("tekshir", "check"))
    router.message.register(cmd_how, Command("qanday", "how"))
    router.message.register(on_private_message, private)
    router.message.register(on_group_message, F.chat.type.in_(GROUPS))
    router.my_chat_member.register(on_added_to_group)
    router.guest_message.register(on_guest_message)

    router.callback_query.register(on_answer, AnswerCb.filter())
    router.callback_query.register(on_kind, KindCb.filter())
    router.callback_query.register(on_agree, AgreeCb.filter())
    router.callback_query.register(on_how, HowCb.filter())
    router.callback_query.register(on_forget, ForgetCb.filter())
    # consent asked by /team, buttons left from the collecting stage, and the team's labelling queue
    router.callback_query.register(on_join_consent, ConsentCb.filter())
    router.callback_query.register(on_label, LabelCb.filter())
    router.callback_query.register(on_type, TypeCb.filter())
    router.callback_query.register(on_old_button)
    return router


async def on_startup(bot: Bot, dispatcher: Dispatcher, detector: Detector, db: Storage, cfg: Config) -> None:
    for lang, code in (("uz", None), ("ru", "ru")):
        for key, scope in (
            ("commands_private", BotCommandScopeAllPrivateChats()),
            ("commands_group", BotCommandScopeAllGroupChats()),
        ):
            commands = [BotCommand(command=c, description=d) for c, d in TEXTS[lang][key]]
            await bot.set_my_commands(commands, scope=scope, language_code=code)
        await set_profile(
            bot.set_my_description(TEXTS[lang]["description"], language_code=code),
            bot.set_my_short_description(TEXTS[lang]["short_description"], language_code=code),
        )
    dispatcher["report_task"] = asyncio.create_task(daily_report_loop(bot, db, cfg))
    me = await bot.me()
    if getattr(me, "supports_guest_queries", False):
        dispatcher["guest_name"] = me.username
    model = {"": "the trained model", "sample_note": "the SAMPLE model (made-up messages)",
             "stand_in_note": "the STAND-IN model (made-up messages and public sets)"}[detector.warning]
    voice = "on" if dispatcher.get("listener") else "off"
    pictures = "on" if dispatcher.get("reader") else "off"
    log.info("Bot @%s is answering with %s. Voice messages: %s. Pictures: %s. Stop it with Ctrl+C.",
             me.username, model, voice, pictures)


def build_dispatcher(
    db: Storage, cfg: Config, detector: Detector | None = None, ears=None, eyes=None
) -> Dispatcher:
    """The whole bot. With no model it only collects; with one it answers and still collects.

    ``ears`` is the speech-to-text model (scamdet.voice.load()). Without it the
    bot says that it cannot check voice messages yet. ``eyes`` is the text reader
    for pictures (scamdet.picture.load()). Without it the bot asks for the text.
    """
    if detector is None:
        dispatcher = collecting_dispatcher(db, cfg)
    else:
        listener = Listener(ears) if ears is not None else None
        reader = Reader(eyes) if eyes is not None else None
        dispatcher = Dispatcher(
            db=db, cfg=cfg, detector=detector, guard=Guard(), listener=listener, reader=reader
        )
        dispatcher.include_router(build_router())
        dispatcher.startup.register(on_startup)
        dispatcher.shutdown.register(on_shutdown)
    dispatcher.errors.register(on_error)
    return dispatcher
