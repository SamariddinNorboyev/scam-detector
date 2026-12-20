"""Handlers of the collecting stage: the bot before a model is trained.

A person agrees once, then forwards or pastes messages. Each message is
masked, saved and gets buttons for its label. Team members also label other
people's messages, so every message ends up with two labels.

Nothing is collected in groups. The sender of a forwarded message is not kept.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
import logging
import re
import sqlite3

from aiogram import Bot, Dispatcher, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramRetryAfter
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeAllPrivateChats,
    CallbackQuery,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
    User,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from ..config import Config
from ..masking import file_tag, mask_text, text_hash
from .report import build_stats_text, daily_report_loop, start_of_today
from .storage import SCAM_TYPES, Storage
from .texts import CONSENT_VERSION, TEXTS

log = logging.getLogger(__name__)

MAX_SHOWN = 3500  # Telegram allows 4096 characters in one message
MIN_WORDS = 3  # shorter messages teach the model nothing, unless they carry a link or a file
NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


class ConsentCb(CallbackData, prefix="c"):
    ok: int


class LabelCb(CallbackData, prefix="l"):
    mode: str  # "o" = my own message, "q" = the team's labelling queue
    mid: int
    v: str  # s scam, n normal, d delete, e edit, k skip, p personal data


class TypeCb(CallbackData, prefix="t"):
    mode: str
    mid: int
    t: str  # one of SCAM_TYPES, or "back"


class ForgetCb(CallbackData, prefix="f"):
    ok: int


def user_key(secret: str, user_id: int) -> str:
    """A stable code for a Telegram user that cannot be turned back into the id."""
    return hmac.new(secret.encode(), str(user_id).encode(), hashlib.sha256).hexdigest()[:40]


def _app_lang(user: User) -> str:
    return "ru" if (user.language_code or "").lower().startswith("ru") else "uz"


def _find(db: Storage, cfg: Config, user: User) -> sqlite3.Row | None:
    """The person's record, or None. Nothing is stored about a person before they agree."""
    return db.find_contributor(user_key(cfg.hash_secret, user.id))


def _create(db: Storage, cfg: Config, user: User) -> sqlite3.Row:
    return db.contributor(user_key(cfg.hash_secret, user.id), _app_lang(user))


def _texts(user: User, person: sqlite3.Row | None) -> dict:
    return TEXTS[person["lang"] if person else _app_lang(user)]


def _is_team(person: sqlite3.Row | None) -> bool:
    return bool(person and person["is_team"])


def _agreed(person: sqlite3.Row | None) -> bool:
    return bool(person and person["consent_at"])


# --- keyboards ---------------------------------------------------------------


def consent_keyboard(t: dict) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t["btn_agree"], callback_data=ConsentCb(ok=1))
    kb.button(text=t["btn_decline"], callback_data=ConsentCb(ok=0))
    return kb.as_markup()


def label_keyboard(t: dict, mid: int, mode: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t["btn_scam"], callback_data=LabelCb(mode=mode, mid=mid, v="s"))
    kb.button(text=t["btn_normal"], callback_data=LabelCb(mode=mode, mid=mid, v="n"))
    if mode == "o":
        kb.button(text=t["btn_delete"], callback_data=LabelCb(mode=mode, mid=mid, v="d"))
        kb.adjust(2, 1)
    else:
        kb.button(text=t["btn_skip"], callback_data=LabelCb(mode=mode, mid=mid, v="k"))
        kb.button(text=t["btn_personal"], callback_data=LabelCb(mode=mode, mid=mid, v="p"))
        kb.adjust(2, 1, 1)
    return kb.as_markup()


def type_keyboard(t: dict, mid: int, mode: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for scam_type in SCAM_TYPES:
        kb.button(text=t[f"type_{scam_type}"], callback_data=TypeCb(mode=mode, mid=mid, t=scam_type))
    kb.button(text=t["btn_back"], callback_data=TypeCb(mode=mode, mid=mid, t="back"))
    kb.adjust(1)
    return kb.as_markup()


def change_keyboard(t: dict, mid: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t["btn_change"], callback_data=LabelCb(mode="o", mid=mid, v="e"))
    return kb.as_markup()


def forget_keyboard(t: dict) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=t["btn_forget"], callback_data=ForgetCb(ok=1))
    kb.button(text=t["btn_cancel"], callback_data=ForgetCb(ok=0))
    return kb.as_markup()


# --- helpers -----------------------------------------------------------------


async def _edit(callback: CallbackQuery, text: str, markup: InlineKeyboardMarkup | None = None) -> None:
    """Replace the message the button sits under; send a new one if it is too old."""
    if isinstance(callback.message, Message):
        with contextlib.suppress(TelegramBadRequest):  # "message is not modified"
            await callback.message.edit_text(
                text, reply_markup=markup, link_preview_options=NO_PREVIEW
            )
    else:
        await callback.bot.send_message(callback.from_user.id, text, reply_markup=markup)


async def _edit_buttons(callback: CallbackQuery, fallback_text: str, markup: InlineKeyboardMarkup) -> None:
    """Swap only the buttons under a message."""
    if isinstance(callback.message, Message):
        with contextlib.suppress(TelegramBadRequest):  # "message is not modified"
            await callback.message.edit_reply_markup(reply_markup=markup)
    else:
        await callback.bot.send_message(callback.from_user.id, fallback_text, reply_markup=markup)


def defang(text: str) -> str:
    """Make site names unclickable when a collected message is shown to the team.

    >>> defang("Yutuq: <URL:yutuq-uz.top>")
    'Yutuq: <URL:yutuq-uz[.]top>'
    """
    return re.sub(r"<URL:[^<>]*>", lambda m: m.group(0).replace(".", "[.]"), text)


async def _reply(message: Message, text: str, markup: InlineKeyboardMarkup | None = None) -> Message:
    """Reply, waiting once if Telegram says the bot is writing too fast. Returns what was sent."""
    try:
        return await message.reply(text, reply_markup=markup)
    except TelegramRetryAfter as slow_down:
        await asyncio.sleep(min(slow_down.retry_after, 30) + 0.5)
        return await message.reply(text, reply_markup=markup)


def masked_content(message: Message) -> tuple[str, str | None]:
    """The masked text of a message and the type of its attached file, if any."""
    masked = mask_text(
        message.text or message.caption or "", message.entities or message.caption_entities
    )
    file_ext = None
    if message.document:
        tag = file_tag(message.document.file_name)
        file_ext = tag[6:-1]
        masked = f"{masked} {tag}".strip()
    return masked, file_ext


def forward_facts(message: Message, cfg: Config) -> tuple[str | None, str | None]:
    """How a message was forwarded and the day it was first sent. Never who sent it."""
    if not message.forward_origin:
        return None, None
    kind = message.forward_origin.type
    day = message.forward_origin.date.astimezone(cfg.timezone).date().isoformat()
    return str(getattr(kind, "value", kind)), day


def _label_name(t: dict, label: str, scam_type: str | None = None) -> str:
    name = t[f"label_{label}"]
    if label == "scam" and scam_type:
        name += f": {t[f'type_{scam_type}']}"
    return name


async def _send_next(bot: Bot, chat_id: int, db: Storage, person: sqlite3.Row) -> None:
    t = TEXTS[person["lang"]]
    row, left = db.next_for_labelling(person["id"])
    if row is None:
        await bot.send_message(chat_id, t["queue_empty"])
        return
    await bot.send_message(
        chat_id,
        t["queue_item"].format(left=left, text=defang(row["text"][:MAX_SHOWN])),
        reply_markup=label_keyboard(t, row["id"], "q"),
        link_preview_options=NO_PREVIEW,
    )


# --- commands ----------------------------------------------------------------


async def cmd_start(message: Message, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, message.from_user)
    t = _texts(message.from_user, person)
    if _agreed(person):
        await message.answer(t["ready"])
    else:
        await message.answer(t["consent"], reply_markup=consent_keyboard(t))


async def cmd_help(message: Message, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, message.from_user)
    t = _texts(message.from_user, person)
    await message.answer(t["help"] + (t["help_team"] if _is_team(person) else ""))


async def cmd_lang(message: Message, db: Storage, cfg: Config) -> None:
    person = _create(db, cfg, message.from_user)  # the choice has to be remembered
    lang = "ru" if person["lang"] == "uz" else "uz"
    db.set_lang(person["id"], lang)
    await message.answer(TEXTS[lang]["lang_set"])


async def cmd_forget(message: Message, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, message.from_user)
    t = _texts(message.from_user, person)
    if person is None:
        await message.answer(t["nothing_stored"])
    else:
        await message.answer(t["forget_confirm"], reply_markup=forget_keyboard(t))


async def cmd_team(message: Message, command: CommandObject, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, message.from_user)
    t = _texts(message.from_user, person)
    code = (command.args or "").strip()
    if not code:
        await message.answer(t["team_usage"])
    elif not _agreed(person):
        await message.answer(t["need_consent"])
    elif not cfg.team_code or not hmac.compare_digest(code.encode(), cfg.team_code.encode()):
        await message.answer(t["team_bad"])
    else:
        name = (message.from_user.first_name or "?")[:40]
        db.make_team(person["id"], name)
        await message.answer(t["team_ok"].format(name=name))


async def cmd_label(message: Message, bot: Bot, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, message.from_user)
    if not _is_team(person):
        await message.answer(_texts(message.from_user, person)["team_only"])
        return
    await _send_next(bot, message.chat.id, db, person)


async def cmd_stats(message: Message, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, message.from_user)
    if not _is_team(person):
        await message.answer(_texts(message.from_user, person)["team_only"])
        return
    await message.answer(build_stats_text(db, cfg, person["lang"]))


async def cmd_here(message: Message, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, message.from_user)
    t = _texts(message.from_user, person)
    if not _is_team(person):
        await message.answer(t["team_only"])
    elif message.chat.type == "private":
        await message.answer(t["here_private"])
    else:
        db.set_setting("team_chat_id", str(message.chat.id))
        db.set_setting("team_lang", person["lang"])
        await message.answer(t["here_ok"].format(hour=cfg.report_hour))


# --- collecting --------------------------------------------------------------


async def on_private_message(message: Message, db: Storage, cfg: Config) -> None:
    """Any private message that is not a known command: save it and ask its label."""
    person = _find(db, cfg, message.from_user)
    t = _texts(message.from_user, person)
    text = message.text or message.caption or ""
    if text.startswith("/"):
        await message.answer(t["help"] + (t["help_team"] if _is_team(person) else ""))
        return
    if not _agreed(person):
        await message.answer(t["need_consent"])
        return

    masked, file_ext = masked_content(message)
    if not masked:
        await _reply(message, t["unsupported"])
        return
    if len(masked.split()) < MIN_WORDS and "<" not in masked:
        await _reply(message, t["too_short"])
        return
    if db.submissions_count(person["id"], start_of_today(cfg)) >= cfg.daily_limit:
        await _reply(message, t["limit"])
        return

    fwd_kind, orig_date = forward_facts(message, cfg)
    mid, is_new = db.add_submission(
        person["id"], masked, text_hash(masked), file_ext, fwd_kind, orig_date
    )
    await _reply(
        message, t["ask_label"] if is_new else t["ask_label_dup"], label_keyboard(t, mid, "o")
    )


# --- buttons -----------------------------------------------------------------


async def on_consent(callback: CallbackQuery, callback_data: ConsentCb, db: Storage, cfg: Config) -> None:
    if callback_data.ok:
        person = _create(db, cfg, callback.from_user)
        db.give_consent(person["id"], CONSENT_VERSION)
        await _edit(callback, TEXTS[person["lang"]]["agreed"])
    else:
        person = _find(db, cfg, callback.from_user)
        await _edit(callback, _texts(callback.from_user, person)["declined"])
    await callback.answer()


async def on_forget(callback: CallbackQuery, callback_data: ForgetCb, db: Storage, cfg: Config) -> None:
    person = _find(db, cfg, callback.from_user)
    t = _texts(callback.from_user, person)
    if person is None:
        await _edit(callback, t["nothing_stored"])
    elif callback_data.ok:
        db.forget(person["id"])
        await _edit(callback, t["forgot"])
    else:
        await _edit(callback, t["forget_cancelled"])
    await callback.answer()


def _allowed(db: Storage, person: sqlite3.Row | None, mode: str, mid: int) -> str | None:
    """Why this person may not press this button, or None if they may."""
    if person is None:
        return "not_yours"
    if db.message(mid) is None:
        return "gone"
    if mode == "q":
        if not person["is_team"]:
            return "not_yours"
        return "already" if db.has_label(mid, person["id"]) else None
    return None if db.has_submission(mid, person["id"]) else "not_yours"


async def _finish(
    callback: CallbackQuery, bot: Bot, db: Storage, person: sqlite3.Row, mode: str, mid: int,
    result: str,
) -> None:
    """Show what was saved. In the team queue, bring the next message at once."""
    t = TEXTS[person["lang"]]
    if mode == "q":
        shown = callback.message.text if isinstance(callback.message, Message) else ""
        await _edit(callback, f"{shown}\n\n— {result}".strip())
        await callback.answer()
        await _send_next(bot, callback.from_user.id, db, person)
    else:
        count = db.submissions_count(person["id"])
        await _edit(callback, t["saved"].format(label=result, count=count), change_keyboard(t, mid))
        await callback.answer()


async def on_label(
    callback: CallbackQuery, callback_data: LabelCb, bot: Bot, db: Storage, cfg: Config
) -> None:
    person = _find(db, cfg, callback.from_user)
    t = _texts(callback.from_user, person)
    mode, mid, choice = callback_data.mode, callback_data.mid, callback_data.v
    problem = _allowed(db, person, mode, mid)
    if problem == "already":  # a second tap on a message that is already labelled
        await callback.answer()
        return
    if problem:
        await callback.answer(t[problem], show_alert=True)
        return

    if choice == "s":  # scam: ask which kind
        await _edit_buttons(callback, t["ask_type"], type_keyboard(t, mid, mode))
        await callback.answer(t["ask_type"])
    elif choice == "n":
        db.set_label(mid, person["id"], "normal")
        await _finish(callback, bot, db, person, mode, mid, _label_name(t, "normal"))
    elif choice == "e" and mode == "o":  # change my answer
        await _edit(callback, t["ask_label"], label_keyboard(t, mid, "o"))
        await callback.answer()
    elif choice == "d" and mode == "o":
        db.remove_submission(mid, person["id"])
        await _edit(callback, t["deleted"])
        await callback.answer()
    elif choice == "k" and mode == "q":
        db.skip(mid, person["id"])
        await _finish(callback, bot, db, person, mode, mid, t["queue_skipped"])
    elif choice == "p" and mode == "q":
        db.flag_review(mid)
        await _finish(callback, bot, db, person, mode, mid, t["queue_flagged"])
    else:
        await callback.answer()


async def on_type(
    callback: CallbackQuery, callback_data: TypeCb, bot: Bot, db: Storage, cfg: Config
) -> None:
    person = _find(db, cfg, callback.from_user)
    t = _texts(callback.from_user, person)
    mode, mid, scam_type = callback_data.mode, callback_data.mid, callback_data.t
    problem = _allowed(db, person, mode, mid)
    if problem == "already":  # a second tap on a message that is already labelled
        await callback.answer()
        return
    if problem:
        await callback.answer(t[problem], show_alert=True)
        return
    if scam_type == "back":
        await _edit_buttons(callback, t["ask_label"], label_keyboard(t, mid, mode))
        await callback.answer()
    elif scam_type in SCAM_TYPES:
        db.set_label(mid, person["id"], "scam", scam_type)
        await _finish(callback, bot, db, person, mode, mid, _label_name(t, "scam", scam_type))
    else:
        await callback.answer()


# --- wiring ------------------------------------------------------------------


def build_router() -> Router:
    router = Router(name="collect")
    private = F.chat.type == "private"

    router.message.register(cmd_start, CommandStart(), private)
    router.message.register(cmd_help, Command("yordam", "help"), private)
    router.message.register(cmd_lang, Command("til", "lang"), private)
    router.message.register(cmd_forget, Command("unut", "forget"), private)
    router.message.register(cmd_team, Command("team", "jamoa"), private)
    router.message.register(cmd_label, Command("belgilash", "label"), private)
    router.message.register(cmd_stats, Command("hisobot", "stats"))
    router.message.register(cmd_here, Command("shu_yer", "here"))
    router.message.register(on_private_message, private)

    router.callback_query.register(on_consent, ConsentCb.filter())
    router.callback_query.register(on_forget, ForgetCb.filter())
    router.callback_query.register(on_label, LabelCb.filter())
    router.callback_query.register(on_type, TypeCb.filter())
    return router


async def set_profile(*calls) -> None:
    """What people read about the bot. Telegram limits how often it may change, so a refusal is not an error."""
    for call in calls:
        with contextlib.suppress(TelegramAPIError):
            await call


async def on_startup(bot: Bot, dispatcher: Dispatcher, db: Storage, cfg: Config) -> None:
    for lang, code in (("uz", None), ("ru", "ru")):
        commands = [BotCommand(command=c, description=d) for c, d in TEXTS[lang]["commands"]]
        await bot.set_my_commands(
            commands, scope=BotCommandScopeAllPrivateChats(), language_code=code
        )
        # the group menu and the profile may be left from the answering stage
        await set_profile(
            bot.delete_my_commands(scope=BotCommandScopeAllGroupChats(), language_code=code),
            bot.set_my_description(TEXTS[lang]["description"], language_code=code),
            bot.set_my_short_description(TEXTS[lang]["short_description"], language_code=code),
        )
    dispatcher["report_task"] = asyncio.create_task(daily_report_loop(bot, db, cfg))
    me = await bot.me()
    log.info("Bot @%s is collecting. Stop it with Ctrl+C.", me.username)


async def on_shutdown(dispatcher: Dispatcher) -> None:
    task = dispatcher.get("report_task")
    if task:
        task.cancel()


def build_dispatcher(db: Storage, cfg: Config) -> Dispatcher:
    dispatcher = Dispatcher(db=db, cfg=cfg)
    dispatcher.include_router(build_router())
    dispatcher.startup.register(on_startup)
    dispatcher.shutdown.register(on_shutdown)
    return dispatcher
