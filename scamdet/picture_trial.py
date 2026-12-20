"""How well does the reused text reader read screenshots? A trial on made-up ones.

    python -m scamdet.picture_trial      writes results/picture-trial.md

The screenshots are drawn here: made-up messages (scamdet/sample_more.py) set as a
chat bubble on a phone-sized page with a status bar, a sender line and an input box,
drawn by Google Chrome without a window and saved as JPEG in the size Telegram hands
a phone screenshot over. They are clean pictures: not photos of a screen and not
screenshots that people took. So the trial shows what the tool does to the letters
and whether the model's answer stays the same. It does not show how the bot does on
real screenshots.

Needs macOS (the text reader, and sips for JPEG) and Google Chrome. The bot does not use this file.
"""

from __future__ import annotations

import html
import random
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from . import picture
from .predict import MODEL_PATH, Detector
from .sample_more import NORMAL, SCAM, _fill_more

CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
OUT = Path(__file__).resolve().parent.parent / "results" / "picture-trial.md"
WIDTH, HEIGHT = 590, 1280  # what Telegram makes of a 1170 x 2532 phone screenshot
PER_CLASS = 8  # messages of each class in each script
SCRIPTS = {"uz": "Uzbek, Latin", "uz_cyrl": "Uzbek, Cyrillic", "ru": "Russian"}

_PAGE = """<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;height:100%;background:{back};font-family:{font};color:{ink}}}
.status{{display:flex;justify-content:space-between;padding:14px 26px;font-size:17px;font-weight:600}}
.top{{background:{bar};padding:14px 22px;font-size:21px;font-weight:600}}
.top small{{display:block;font-size:15px;font-weight:400;color:{soft}}}
.b{{margin:28px 18px;max-width:440px;background:{bubble};border-radius:18px;padding:14px 18px;
font-size:{size}px;line-height:1.35}}
.t{{display:block;text-align:right;font-size:14px;color:{soft};margin-top:6px}}
.input{{position:absolute;left:18px;right:18px;bottom:26px;background:{bar};border-radius:22px;
padding:12px 18px;font-size:18px;color:{soft}}}
</style><div class="status"><span>9:41</span><span>5G 87%</span></div>
<div class="top">{sender}<small>{seen}</small></div>
<div class="b">{text}<span class="t">09:41</span></div><div class="input">{box}</div>"""

_LOOKS = (
    {"back": "#17212b", "bar": "#242f3d", "bubble": "#182533", "ink": "#ffffff", "soft": "#8a9aa9",
     "font": '-apple-system,"Helvetica Neue",Arial,sans-serif', "size": 21, "seen": "last seen recently",
     "box": "Message"},
    {"back": "#ffffff", "bar": "#f1f1f4", "bubble": "#e9e9eb", "ink": "#111111", "soft": "#77777c",
     "font": '"Helvetica Neue",Arial,sans-serif', "size": 23, "seen": "SMS", "box": "Xabar"},
)
_SENDERS = ("+998 90 000 00 00", "Aziz aka")  # a made-up number and a made-up name


def messages(seed: int = 5) -> list[dict]:
    """Made-up messages with their numbers and links still in them, the way they would look on a phone."""
    rng = random.Random(seed)
    rows = []
    for label, table in (("scam", SCAM), ("normal", NORMAL)):
        for script, templates in table.items():
            for item in rng.sample(templates, PER_CLASS):
                template = item[1] if label == "scam" else item
                rows.append({"label": label, "script": script, "text": _fill_more(template, rng)})
    return rows


def draw(text: str, number: int, folder: Path) -> bytes:
    """One screenshot as JPEG. Two looks and two kinds of sender take turns."""
    look = _LOOKS[number % 2]
    page = _PAGE.format(text=html.escape(text), sender=_SENDERS[(number // 2) % 2], **look)
    (folder / "page.html").write_text(page, encoding="utf-8")
    png, jpeg = folder / "shot.png", folder / "shot.jpg"
    subprocess.run(
        [str(CHROME), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
         f"--user-data-dir={folder / 'profile'}", "--hide-scrollbars", "--virtual-time-budget=2000",
         f"--window-size={WIDTH},{HEIGHT}", f"--screenshot={png}", (folder / "page.html").as_uri()],
        capture_output=True, timeout=120, check=True,
    )
    subprocess.run(["/usr/bin/sips", "-s", "format", "jpeg", "-s", "formatOptions", "75", str(png), "--out",
                    str(jpeg)], capture_output=True, timeout=60, check=True)
    return jpeg.read_bytes()


def wrong_letters(said: str, read: str) -> int:
    """The fewest letter changes that turn some part of ``read`` into ``said``.

    The read text also holds what is around the message (the sender, the input
    box), so the message is looked for inside it.

    >>> wrong_letters("so'm yutdingiz", "Aziz aka som yutdingiz Message")
    1
    """
    said, read = " ".join(said.split()), " ".join(read.split())
    previous = [0] * (len(read) + 1)
    for i, a in enumerate(said, 1):
        current = [i]
        for j, b in enumerate(read, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (a != b)))
        previous = current
    return min(previous)


def run(detector: Detector, eyes) -> list[dict]:
    rows = messages()
    with tempfile.TemporaryDirectory(prefix="scamdet-trial-") as folder:
        for number, row in enumerate(rows):
            seen = eyes.read(draw(row["text"], number, Path(folder)))
            typed, shown = detector.check(row["text"]), detector.check(seen.text)
            row.update(
                read=seen.text, took=seen.took, wrong=wrong_letters(row["text"], seen.text),
                letters=len(" ".join(row["text"].split())),
                typed=typed.label, typed_p=typed.probability, shown=shown.label, shown_p=shown.probability,
            )
            print(f"{number + 1}/{len(rows)}", end="\r", file=sys.stderr)
    return rows


def report(rows: list[dict], detector: Detector, eyes) -> str:
    by_script = defaultdict(list)
    for row in rows:
        by_script[row["script"]].append(row)

    def line(name: str, group: list[dict]) -> str:
        scams = [row for row in group if row["typed"] == "scam"]
        normal = [row for row in group if row["typed"] == "normal"]
        return (
            f"| {name} | {len(group)} | {100 * sum(r['wrong'] for r in group) / sum(r['letters'] for r in group):.1f}% "
            f"| {sum(r['wrong'] == 0 for r in group)} of {len(group)} "
            f"| {sum(r['typed'] == r['shown'] for r in group)} of {len(group)} "
            f"| {sum(r['shown'] == 'scam' for r in scams)} of {len(scams)} "
            f"| {sum(r['shown'] == 'normal' for r in normal)} of {len(normal)} |"
        )

    took = sorted(row["took"] for row in rows)
    lines = [
        "# Screenshot reading: a trial on made-up screenshots",
        "",
        f"Made by `python -m scamdet.picture_trial` on {datetime.now():%Y-%m-%d %H:%M}.",
        "",
        "**What this is.** The text in a picture is read by a tool that is not ours: "
        f"{eyes.describe()}. This trial shows what that tool does to the letters, and whether our model "
        "gives a picture of a message the same answer as the typed message.",
        "",
        "**What this is not.** The screenshots were drawn by a script: made-up messages "
        "(`scamdet/sample_more.py`) as a chat bubble with a status bar, a sender line and an input box, "
        f"saved as JPEG, {WIDTH} x {HEIGHT}. They are clean. No photo of a screen, no screenshot that a "
        "person took and no picture sent through Telegram itself was tried. The model is the stand-in "
        f"model (row {detector.meta.get('row', '?')}, trained {detector.meta.get('trained_at', '?')}), so "
        "\"the same answer\" means the same as that model gives the typed text, right or wrong.",
        "",
        "| Script | Pictures | Letters read wrong | Read without a wrong letter | Same answer as typed "
        "| Typed \"scam\" still \"scam\" | Typed \"normal\" still \"normal\" |",
        "|---|---|---|---|---|---|---|",
        *(line(SCRIPTS[script], by_script[script]) for script in SCRIPTS),
        line("All", rows),
        "",
        f"One reading took {took[len(took) // 2]:.1f} s in the middle case and {took[-1]:.1f} s at most. "
        "The very first reading on this laptop, before the trial, took 47 s.",
        "",
        "**This is the second run.** In the first run, on the same 48 pictures, 46 got the same answer "
        "as the typed message: every typed \"scam\" stayed \"scam\", and two ordinary messages moved, one "
        "to \"scam\" and one to \"not sure\". The words \"SMS\" and \"Xabar\" that the drawn pictures carry "
        "around the message did it. Since then such labels are dropped when they stand alone on a line "
        "(`scamdet/picture.py`). The list of labels was made after looking at these very pictures, so the "
        "second run flatters it: a real app has labels that are not on the list.",
        "",
        "## What the tool gets wrong",
        "",
        "It has no Uzbek among its languages. Uzbek in Latin letters is read letter by letter. In Uzbek "
        "Cyrillic the letters ў қ ғ ҳ come back as у к г х, so those words reach the model changed.",
        "",
        "## Pictures that got another answer than the typed message",
        "",
    ]
    changed = [row for row in rows if row["typed"] != row["shown"]]
    if not changed:
        lines.append("None.")
    for row in changed:
        lines += [
            f"- {SCRIPTS[row['script']]}, made-up {row['label']} message. Typed: {row['typed']} "
            f"({row['typed_p']:.2f}). From the picture: {row['shown']} ({row['shown_p']:.2f}).",
            f"  - Message: {row['text']}",
            f"  - Read: {row['read']}",
        ]
    return "\n".join(lines) + "\n"


def main() -> None:
    eyes = picture.load()
    if eyes is None or not CHROME.exists():
        sys.exit("This trial needs macOS (the text reader) and Google Chrome.")
    detector = Detector.load(MODEL_PATH)
    OUT.write_text(report(run(detector, eyes), detector, eyes), encoding="utf-8")
    print(f"Written: {OUT}")


if __name__ == "__main__":
    main()
