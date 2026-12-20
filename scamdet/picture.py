"""Reading the text in a picture, for example a screenshot of a message.

The reading is NOT the team's work. It is done by the text recognition that is
part of macOS (Apple's Vision framework), started through the system's own script
runner. Nothing is downloaded or installed for it, and the picture stays on the
laptop: it is written to a private temporary folder, read and deleted.

What comes back is plain text. Whether that text is a scam is decided by the
project's own model, exactly like for a typed message.

The tool has no Uzbek among its languages. Uzbek in Latin letters is read letter
by letter. In Uzbek Cyrillic the letters ў қ ғ ҳ come back as у к г х. What
that does to the answers was tried on made-up screenshots: results/picture-trial.md.

    python -m scamdet.picture                  is the text reader here?
    python -m scamdet.picture screenshot.png   what it reads in one picture
"""

from __future__ import annotations

import json
import platform
import re
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from dataclasses import dataclass
from pathlib import Path

RUNNER = Path("/usr/bin/osascript")  # the script runner that is part of macOS
SCRIPT = Path(__file__).with_name("picture_macos.js")
LANGUAGES = ("ru-RU", "en-US")  # the tool's own names; plain Latin letters cover Uzbek in Latin
MAX_BYTES = 8 * 1024 * 1024
SECONDS = 90  # the very first reading on this laptop took 47 seconds; the ones after it under one
MIN_SIGNS = 3  # a line with fewer letters and digits is a battery, a signal or a button, not a message

_CLOCK_RE = re.compile(r"^\d{1,2}[:.]\d{2}(\s?[AaPp]\.?[Mm]\.?)?\W*$")
_STATUS_RE = re.compile(r"^(\d{1,3}%|[2-5]G\+?|LTE|VoLTE|Wi-?Fi)$", re.IGNORECASE)  # battery, signal
# Words that chat apps put around a message: the input box, the sender's status, the day. One of them
# alone on a line is dropped. The list is a guess from a few apps, not a full one. It was added after
# the first run of the trial, where "SMS" and "Xabar" beside a message changed two answers.
_LABELS = frozenset({
    "message", "сообщение", "xabar", "sms", "mms", "sms/mms", "imessage", "text message",
    "online", "в сети", "last seen recently", "bot", "бот",
    "today", "сегодня", "bugun", "yesterday", "вчера", "kecha",
})


class NotRead(Exception):
    """The tool gave no answer for a picture."""


@dataclass(frozen=True)
class Seen:
    text: str  # every kept line, top to bottom, as one text
    lines: int  # how many lines the tool found, the dropped ones included
    took: float  # seconds


def tidy(lines: list[dict]) -> str:
    """The lines of a picture as one text, in reading order.

    The tool gives each line with the place of its box: ``x`` and ``y`` of the
    bottom-left corner and the height ``h``, all between 0 and 1. Lines on one
    row go left to right. A line that has fewer than three letters and digits,
    or that is only a clock time, a battery and signal mark or a label of the
    chat app, is dropped: in a screenshot that is the frame around the message.
    """
    def middle(line: dict) -> float:
        return float(line.get("y", 0)) + float(line.get("h", 0)) / 2

    rows: list[list[dict]] = []
    for line in sorted(lines, key=middle, reverse=True):
        height = float(line.get("h", 0)) or 0.01
        if rows and abs(middle(rows[-1][0]) - middle(line)) < 0.6 * height:
            rows[-1].append(line)
        else:
            rows.append([line])
    kept = []
    for row in rows:
        for line in sorted(row, key=lambda line: float(line.get("x", 0))):
            text = " ".join(str(line.get("text", "")).split())
            if sum(sign.isalnum() for sign in text) >= MIN_SIGNS and not _frame(text):
                kept.append(text)
    return " ".join(kept)


def _frame(text: str) -> bool:
    """A line that belongs to the app around a message, not to the message."""
    if _CLOCK_RE.match(text) or text.casefold() in _LABELS:
        return True
    return all(_STATUS_RE.match(token) or _CLOCK_RE.match(token) for token in text.split())


def blank() -> bytes:
    """A small white picture with nothing in it (PNG): something to try the tool on."""
    width = height = 64

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    row = b"\x00" + b"\xff" * (3 * width)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(row * height))
        + chunk(b"IEND", b"")
    )


def _run_tool(path: str) -> str:
    """Start the system's text recognition on one file. Its answer is JSON."""
    done = subprocess.run(
        [str(RUNNER), "-l", "JavaScript", str(SCRIPT), path, *LANGUAGES],
        capture_output=True, encoding="utf-8", errors="replace", timeout=SECONDS, check=False,
    )
    if done.returncode != 0:
        raise NotRead(f"the text reader stopped with code {done.returncode}")
    return done.stdout


class Eyes:
    """Reads the text in a picture with a tool that is not ours. ``run`` is that tool: a path in, JSON out."""

    def __init__(self, run=_run_tool, name: str = "") -> None:
        self._run, self.name = run, name

    def describe(self) -> str:
        """The name of the reused tool, for /model and the terminal."""
        return self.name or "Apple Vision text recognition (part of macOS)"

    def read(self, picture: bytes) -> Seen:
        """The text in one picture. The picture is kept only while the tool reads it."""
        if len(picture) > MAX_BYTES:
            raise NotRead("the picture is too big")
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="scamdet-picture-") as folder:
            path = Path(folder) / "picture"
            path.write_bytes(picture)
            answer = self._run(str(path))
        try:
            lines = json.loads(answer)["lines"]
        except (ValueError, KeyError, TypeError):
            raise NotRead("the text reader gave no lines") from None
        return Seen(tidy(lines), len(lines), time.monotonic() - started)


def load() -> Eyes | None:
    """The reader, when this system has the tool: macOS with its script runner. Otherwise None."""
    if sys.platform != "darwin" or not RUNNER.exists() or not SCRIPT.exists():
        return None
    release = platform.mac_ver()[0]
    return Eyes(name=f"Apple Vision text recognition (part of macOS {release})" if release else "")


def main() -> None:
    eyes = load()
    if eyes is None:
        print("No text reader for pictures here: it needs macOS. The bot says that it cannot read pictures yet.")
        return
    if len(sys.argv) < 2:
        seen = eyes.read(blank())
        print(f"The text reader is here: {eyes.describe()}. A blank picture took {seen.took:.1f} s.")
        return
    seen = eyes.read(Path(sys.argv[1]).read_bytes())
    print(f"{seen.lines} lines found in {seen.took:.1f} s. The text:")
    print(seen.text)


if __name__ == "__main__":
    main()
