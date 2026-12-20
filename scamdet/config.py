"""Settings, read from the .env file in the project folder.

The .env file holds the bot token and two secrets. It is listed in .gitignore
and must never be committed. ``python -m scamdet.setup`` creates it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"


def read_env_file(path: Path) -> dict[str, str]:
    """Read KEY=VALUE lines. Empty lines and lines starting with # are skipped."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("'\"")
    return values


@dataclass(frozen=True)
class Config:
    bot_token: str
    team_code: str  # a member sends "/team CODE" to the bot to join the team
    hash_secret: str  # turns a Telegram user id into a code that cannot be reversed
    db_path: Path
    timezone: ZoneInfo
    report_hour: int  # the daily count is posted to the team group at this hour
    scam_target: int
    normal_target: int
    daily_limit: int  # messages one person may send per day


def load_config(env_path: Path = ENV_PATH) -> Config:
    env = read_env_file(env_path)
    env.update({k: v for k, v in os.environ.items() if k.startswith("SCAMDET_")})

    def get(name: str, default: str = "") -> str:
        return env.get("SCAMDET_" + name, env.get(name, default))

    db_path = Path(get("DB_PATH", "data/collect.sqlite3"))
    if not db_path.is_absolute():
        db_path = ROOT / db_path
    return Config(
        bot_token=get("BOT_TOKEN"),
        team_code=get("TEAM_CODE"),
        hash_secret=get("HASH_SECRET"),
        db_path=db_path,
        timezone=ZoneInfo(get("TIMEZONE", "Asia/Tashkent")),
        report_hour=int(get("REPORT_HOUR", "21")),
        scam_target=int(get("SCAM_TARGET", "500")),
        normal_target=int(get("NORMAL_TARGET", "1000")),
        daily_limit=int(get("DAILY_LIMIT", "300")),
    )
