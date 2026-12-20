"""Run the bot:  python -m scamdet.bot

One bot, one token, two stages.

  Collecting  There is no trained model yet (no models/model.npz). People agree,
              send messages and label them. The bot judges nothing, so that no
              answer of a model can colour a label.
  Answering   A trained model exists. The bot answers with a verdict and its
              reasons, guards groups, and still collects what people confirm.

    python -m scamdet.bot            the stage follows from whether models/model.npz exists
    python -m scamdet.bot --sample   answer with the sample model (made-up messages), to try the bot
    python -m scamdet.bot --collect  collect only, even though a model exists

The model is loaded from its file once, at the start. Nothing is trained here.
While answering, voice messages are checked too if a speech-to-text model is
installed (python -m scamdet.voice says whether it is), and the text in a
screenshot is read if the system has a text reader (python -m scamdet.picture).
To change the stage, stop the bot (Ctrl+C) and start it again.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError, TelegramUnauthorizedError
from aiogram.utils.token import TokenValidationError

from . import picture, voice
from .app.bot import build_dispatcher
from .collect.storage import Storage
from .config import ENV_PATH, load_config
from .predict import MODEL_PATH, SAMPLE_MODEL_PATH, Detector


def stop(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def pick_detector(sample: bool = False, collect: bool = False) -> Detector | None:
    """The model to answer with, or None for the collecting stage."""
    if collect:
        return None
    if sample:
        if not SAMPLE_MODEL_PATH.exists():
            stop("There is no sample model yet. Make one first:\n  python -m scamdet.train --sample")
        return Detector.load(SAMPLE_MODEL_PATH)
    return Detector.load(MODEL_PATH) if MODEL_PATH.exists() else None


def stage_text(detector: Detector | None) -> str:
    if detector is None:
        return ("Stage: COLLECTING. People agree, send messages and label them; nothing is judged.\n"
                "       (No trained model yet. To try the answers:  python -m scamdet.bot --sample)")
    if detector.warning == "stand_in_note":
        return (f"Stage: ANSWERING with the STAND-IN model (row {detector.meta.get('row', '?')}, "
                f"trained {detector.meta.get('trained_at', '?')}).\n"
                "       It learnt from made-up messages and public sets, not from messages you collected, "
                "and every answer says so.")
    if detector.is_sample:
        return ("Stage: ANSWERING with the SAMPLE model. It learnt from made-up messages, and every "
                "answer says so.")
    return (f"Stage: ANSWERING with the trained model (row {detector.meta.get('row', '?')}, "
            f"trained {detector.meta.get('trained_at', '?')}).")


def pick_ears(detector: Detector | None):
    """The speech-to-text model, if it is installed. Only the answering stage listens."""
    if detector is None:
        return None
    try:
        return voice.load()
    except Exception as error:  # the model files are someone else's: a broken one must not stop the bot
        print(f"The speech model did not load ({type(error).__name__}).", file=sys.stderr)
        return None


def pick_eyes(detector: Detector | None):
    """The text reader for pictures, if this system has one. It is tried once, so that ON means it works."""
    if detector is None:
        return None
    try:
        eyes = picture.load()
        if eyes is not None:
            eyes.read(picture.blank())  # also gets the slow first reading out of the way
        return eyes
    except Exception as error:  # the tool is not ours: its trouble must not stop the bot
        print(f"The text reader for pictures did not answer ({type(error).__name__}).", file=sys.stderr)
        return None


def picture_text(eyes) -> str:
    if eyes is None:
        return "Pictures: OFF.  (python -m scamdet.picture says why)"
    return f"Pictures: ON. The text in a screenshot is read by a reused tool: {eyes.describe()}."


def voice_text(ears) -> str:
    if ears is None:
        return "Voice messages: OFF.  (python -m scamdet.voice says what is missing)"
    text = f"Voice messages: ON. The words are written down by a reused speech model: {ears.describe()}."
    if "uz" in getattr(ears, "weak_in", frozenset)():
        text += " Uzbek speech is judged too, but this model hears it badly: such an answer says it is rough."
    return text


async def run(sample: bool = False, collect: bool = False) -> None:
    cfg = load_config()
    settings = (("BOT_TOKEN", cfg.bot_token), ("TEAM_CODE", cfg.team_code), ("HASH_SECRET", cfg.hash_secret))
    missing = [name for name, value in settings if not value]
    if missing == ["BOT_TOKEN"]:
        stop(f"BOT_TOKEN is empty in {ENV_PATH.name}. Open the file, paste your token from @BotFather "
             "after BOT_TOKEN= and save it.")
    if missing:
        stop(
            f"Settings are missing in {ENV_PATH.name}: {', '.join(missing)}.\n"
            "1. Run:  python -m scamdet.setup   (it adds what is missing and changes nothing else)\n"
            f"2. Open {ENV_PATH.name} and paste your token from @BotFather after BOT_TOKEN="
        )
    detector = pick_detector(sample, collect)
    try:
        bot = Bot(cfg.bot_token)
    except TokenValidationError:
        stop(f"BOT_TOKEN in {ENV_PATH.name} does not look like a token. Copy it again "
             "from @BotFather, with no spaces.")
    print(stage_text(detector))
    ears = pick_ears(detector)
    eyes = pick_eyes(detector)
    if detector is not None:
        print(voice_text(ears))
        print(picture_text(eyes))
    db = Storage(cfg.db_path)
    try:
        await build_dispatcher(db, cfg, detector, ears, eyes).start_polling(bot)
    except TelegramUnauthorizedError:
        stop(f"Telegram refused BOT_TOKEN from {ENV_PATH.name}. Copy it again from @BotFather.")
    except TelegramNetworkError:
        stop("Telegram cannot be reached. Check the internet connection and start the bot again.")
    finally:
        db.close()
        await bot.session.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m scamdet.bot", description="Run the scam detector bot.")
    parser.add_argument("--sample", action="store_true",
                        help="answer with the sample model, trained on made-up messages")
    parser.add_argument("--collect", action="store_true",
                        help="collect only, even though a trained model exists")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(run(sample=args.sample, collect=args.collect))


if __name__ == "__main__":
    main()
