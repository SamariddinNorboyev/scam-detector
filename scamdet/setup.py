"""Create the .env file with fresh secrets, or fill in one that exists:  python -m scamdet.setup

The bot token is left empty. Paste your own token from @BotFather into .env.
A file that already exists keeps every value it has: only a missing team code
or secret is added. The secrets are written to the file only and are not printed.
"""

from __future__ import annotations

import os
import re
import secrets
from pathlib import Path

from .config import ENV_PATH, read_env_file

_TEMPLATE = """# Settings of the scam detector. Never commit this file.

# Token from @BotFather. Paste it after the = sign.
BOT_TOKEN=

# A team member sends "/team {team_code}" to the bot to join the team.
TEAM_CODE={team_code}

# Hides Telegram user ids. If you change it, /forget stops finding old data.
HASH_SECRET={hash_secret}

# Optional
# REPORT_HOUR=21
# SCAM_TARGET=500
# NORMAL_TARGET=1000
"""
_TOKEN_LINES = "\n# Token from @BotFather. Paste it after the = sign.\nBOT_TOKEN=\n"

_CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I


def _fresh() -> dict[str, str]:
    return {
        "TEAM_CODE": "".join(secrets.choice(_CODE_LETTERS) for _ in range(8)),
        "HASH_SECRET": secrets.token_hex(32),
    }


def _template(fresh: dict[str, str]) -> str:
    return _TEMPLATE.format(team_code=fresh["TEAM_CODE"], hash_secret=fresh["HASH_SECRET"])


def _has(values: dict[str, str], name: str) -> str:
    return values.get("SCAMDET_" + name) or values.get(name) or ""


def fill_in(path: Path) -> list[str]:
    """Add what an existing file lacks, and return the names that were added.

    A file copied from the example, or made empty by hand, has no team code and
    no secret. No value the file already has is changed.
    """
    text = path.read_text(encoding="utf-8")
    values, fresh = read_env_file(path), _fresh()
    added = []
    if not text.strip():
        text, added = _template(fresh), list(fresh)
    else:
        for name, value in fresh.items():
            if _has(values, name):
                continue
            empty = re.compile(rf"^[ \t]*{name}[ \t]*=[ \t'\"]*\r?$", re.MULTILINE)  # "NAME=" with nothing after it
            if empty.search(text):
                text = empty.sub(f"{name}={value}", text, count=1)
            else:
                text = text.rstrip("\n") + f"\n{name}={value}\n"
            added.append(name)
        if "BOT_TOKEN" not in values and "SCAMDET_BOT_TOKEN" not in values:  # nowhere to paste the token yet
            text = text.rstrip("\n") + "\n" + _TOKEN_LINES
            added.append("an empty BOT_TOKEN line")
    if added:
        # written beside the file and swapped in, private, so that half a file never stands in its place
        spare = path.with_name(path.name + ".new")
        handle = os.open(spare, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(spare, path)
    return added


def main(path: Path = ENV_PATH) -> None:
    try:
        # created private from the first moment, and never written over
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        added = fill_in(path)
        if added:
            print(f"{path.name} already exists. Added what it lacked: {', '.join(added)}. Nothing else changed.")
        else:
            print(f"{path.name} already exists. Nothing changed.")
        if _has(read_env_file(path), "BOT_TOKEN"):
            print("BOT_TOKEN is set. Start the bot:  python -m scamdet.bot")
        else:
            print("BOT_TOKEN is still empty. Open the file and paste your bot token after BOT_TOKEN=")
            print("Then start the bot:  python -m scamdet.bot")
        return
    with os.fdopen(handle, "w", encoding="utf-8") as file:
        file.write(_template(_fresh()))
    print(f"Created {path.name}. Open it and paste your bot token after BOT_TOKEN=")
    print("The team code for your teammates is in the same file.")
    print("Then start the bot:  python -m scamdet.bot")


if __name__ == "__main__":
    main()
