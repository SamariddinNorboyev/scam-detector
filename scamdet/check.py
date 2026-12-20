"""Ask the model in the terminal. No bot, no token, no internet.

    python -m scamdet.check "Tabriklaymiz! Siz yutdingiz, kartangiz raqamini yuboring"
    python -m scamdet.check --how "..."   also show how the model read the message
    python -m scamdet.check --model       what the model is and how it scored (the bot's /model)
    python -m scamdet.check               type messages one after another; an empty line ends

It prints what the bot would answer in a private chat. With no trained model it
uses the sample model, and every answer says so.

This is also the fallback for the live demo: it runs with Wi-Fi off.
"""

from __future__ import annotations

import argparse
import contextlib
import sys

from . import voice
from .app.answer import how_text, model_text, render
from .app.texts import TEXTS
from .predict import MODEL_PATH, Detector


def answer(detector: Detector, text: str, how: bool = False, lang: str = "uz") -> str:
    """The bot's answer to one message. ``lang`` is used when the message has no language of its own."""
    verdict = detector.check(text)
    t = TEXTS.get(verdict.language, TEXTS[lang])
    if verdict.note == "empty":
        return TEXTS[lang]["only_text"]
    if not how:
        return render(verdict, t, detector.warning)
    # the "how" part ends with the sample note, so the first part leaves it out
    return render(verdict, t, sample=False) + "\n\n" + how_text(detector, verdict, detector.steps(text), t)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m scamdet.check", description="Ask the scam model about a message.")
    parser.add_argument("text", nargs="*", help="the message; leave empty to type several")
    parser.add_argument("--how", action="store_true", help="also show how the model read it")
    parser.add_argument("--model", action="store_true", help="show the model card and stop")
    parser.add_argument("--lang", choices=("uz", "ru"), default="uz",
                        help="language of the answers that are not about a message")
    args = parser.parse_args()
    with contextlib.suppress(AttributeError, ValueError):
        sys.stdout.reconfigure(errors="replace")  # a console that cannot show an emoji prints "?" and goes on
    try:
        detector = Detector.load()
    except FileNotFoundError as missing:
        raise SystemExit(str(missing))
    if not MODEL_PATH.exists():
        print("No trained model yet: this is the SAMPLE model, trained on made-up messages.\n")
    if args.model:
        print(model_text(detector, TEXTS[args.lang], voice.installed()))
        return
    if args.text:
        print(answer(detector, " ".join(args.text), args.how, args.lang))
        return
    print("Type or paste a message and press Enter. An empty line ends.")
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            break
        if not text:
            break
        print(answer(detector, text, args.how, args.lang), end="\n\n")


if __name__ == "__main__":
    main()
