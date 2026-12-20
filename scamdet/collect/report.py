"""The count report, and the loop that posts it to the team group once a day."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from ..config import Config
from .storage import Storage
from .texts import TEXTS

log = logging.getLogger(__name__)


def start_of_today(cfg: Config, now: datetime | None = None) -> str:
    """Start of the local day, as the UTC text the database compares against."""
    now = now or datetime.now(cfg.timezone)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(timezone.utc).isoformat(timespec="seconds")


def build_stats_text(db: Storage, cfg: Config, lang: str, now: datetime | None = None) -> str:
    t = TEXTS.get(lang, TEXTS["uz"])
    now = now or datetime.now(cfg.timezone)
    numbers = db.stats(start_of_today(cfg, now))
    agreement = "—"
    if numbers["double"]:
        agreement = f"{round(100 * numbers['agreed'] / numbers['double'])}%"
    lines = [
        t["stats"].format(
            date=now.strftime("%d.%m.%Y"),
            scam_target=cfg.scam_target,
            normal_target=cfg.normal_target,
            agreement=agreement,
            **{k: v for k, v in numbers.items() if k != "team"},
        )
    ]
    lines += [t["stats_member"].format(**member) for member in numbers["team"]]
    return "\n".join(lines)


async def maybe_send_report(bot, db: Storage, cfg: Config, now: datetime | None = None) -> bool:
    """Post today's report to the team group once, after the report hour."""
    chat_id = db.get_setting("team_chat_id")
    if not chat_id:
        return False
    now = now or datetime.now(cfg.timezone)
    today = now.date().isoformat()
    if now.hour < cfg.report_hour or db.get_setting("last_report_date") == today:
        return False
    lang = db.get_setting("team_lang") or "uz"
    await bot.send_message(int(chat_id), build_stats_text(db, cfg, lang, now))
    db.set_setting("last_report_date", today)
    return True


async def daily_report_loop(bot, db: Storage, cfg: Config) -> None:
    """Check once a minute, so a laptop that slept still sends the report."""
    while True:
        try:
            await maybe_send_report(bot, db, cfg)
        except Exception:  # the loop must survive a network error
            log.exception("daily report failed")
        await asyncio.sleep(60)
