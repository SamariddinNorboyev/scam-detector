"""What the bot says about one message, as plain text. No Telegram calls here.

    render      the answer: verdict, kind of scam, reasons, links, file, advice
    heard_text  the answer to a voice message: what was heard, then the same answer
    seen_text   the answer to a picture: the text that was read in it, then the same answer
    how_text    how the model read the message, step by step
    model_text  what the model is and how it scored on messages it never saw
    help_text   how to use the bot

The same functions make the answers of ``python -m scamdet.check``.
"""

from __future__ import annotations

from ..collect.bot import MAX_SHOWN, defang
from ..predict import Detector, Verdict
from ..voice import MAX_SECONDS
from .texts import TEXTS

MAX_STEP = 280  # characters of one cleaning step that are shown
MAX_HEARD = 700  # characters of a voice message's words that are shown


def _shown(t: dict, reason: str) -> str:
    """A deciding word as it is shown: tags get plain names, dots cannot make a link.

    >>> _shown(TEXTS["uz"], "<FILE:apk>"), _shown(TEXTS["uz"], "yutuq.top")
    ('.apk fayl', 'yutuq[.]top')
    """
    if reason.startswith("<"):
        name, _, inside = reason.strip("<>").partition(":")
        return t.get(f"tag_{name}", reason).format(ext=inside)
    return reason.replace(".", "[.]")


def _percent(chance: float | None) -> int:
    return round((chance or 0) * 100)


def render(
    verdict: Verdict, t: dict, sample: bool | str, group: bool = False,
    file_lines: list[str] | None = None,
) -> str:
    """The whole answer as text. In a group it starts with a warning instead of a verdict.

    ``sample`` is the detector's ``warning``: the name of the note for a test model, or nothing.
    """
    lines = []
    judged = verdict.label != "unknown"
    percent = _percent(verdict.probability)
    if not judged:
        if not group:
            lines.append(t[verdict.note])
    elif group:
        if verdict.label == "scam":
            lines.append(t["group_warn"].format(p=percent))
    else:
        lines.append(t[f"head_{verdict.label}"].format(p=percent))

    if verdict.scam_type:
        lines.append(t["kind_line"].format(kind=t[f"type_{verdict.scam_type}"]))
    if verdict.reasons:
        lines.append(t["why"].format(words=", ".join(_shown(t, r) for r in verdict.reasons)))
    if verdict.links:
        sites = ", ".join(site.replace(".", "[.]") for site in verdict.links[:3])
        lines.append(t["links"].format(sites=sites))
    if verdict.link_mismatch:
        lines.append(t["mismatch"])
    if verdict.risky_file:
        lines.append(t["file"].format(ext=verdict.risky_file))
        lines += file_lines or []

    if judged and (verdict.label != "normal" or not group):
        advice = t[f"advice_{verdict.label}"]
        if verdict.scam_type:  # advice that fits the kind of scam
            advice = t.get(f"advice_{verdict.scam_type}", advice)
        lines.append(advice)
    if verdict.cut:
        lines.append(t["cut_note"])
    if sample and judged:
        lines.append(t[sample if isinstance(sample, str) else "sample_note"])
    return "\n".join(lines)[:MAX_SHOWN]


def heard_text(
    verdict: Verdict, seconds: float, t: dict, sample: bool, short: bool = False, weak: bool = False
) -> str:
    """The answer to a voice message: the words that were heard, then the usual answer.

    The words are shown masked, like every text the bot repeats. The last line
    says that a reused model did the hearing and that it can mishear. ``weak``:
    the speech model hears this language badly. The words are judged all the
    same (the team's choice), and the last line says that the answer is a rough one.
    """
    heard = verdict.masked if len(verdict.masked) <= MAX_HEARD else verdict.masked[:MAX_HEARD] + "…"
    lines = [t["voice_heard"].format(seconds=max(round(seconds), 1)), f"«{defang(heard)}»", ""]
    lines.append(t["too_short"] if short else render(verdict, t, sample))
    lines += ["", t["voice_weak"] if weak else t["voice_note"]]
    return "\n".join(lines)[:MAX_SHOWN]


def seen_text(verdict: Verdict, t: dict, sample: bool | str, short: bool = False) -> str:
    """The answer to a picture: the text that was read in it, then the usual answer.

    The text is shown masked, like every text the bot repeats. The last line
    says that a reused tool did the reading and that it can misread.
    """
    seen = verdict.masked if len(verdict.masked) <= MAX_HEARD else verdict.masked[:MAX_HEARD] + "…"
    lines = [t["picture_read"], f"«{defang(seen)}»", ""]
    lines.append(t["too_short"] if short else render(verdict, t, sample))
    lines += ["", t["picture_note"]]
    return "\n".join(lines)[:MAX_SHOWN]


def help_text(
    t: dict, voice: bool = False, guest_name: str = "", team: bool = False, rough_uzbek: bool = False,
    pictures: bool = False,
) -> str:
    """/yordam. It names voice messages and pictures only when the bot can hear and read them."""
    key = {(False, False): "help_reads", (True, False): "help_reads_voice",
           (False, True): "help_reads_picture", (True, True): "help_reads_all"}[(voice, pictures)]
    reads = t[key].format(seconds=MAX_SECONDS)
    if voice and rough_uzbek:
        reads += " " + t["voice_rough_uz"]
    text = f"{t['help']}\n\n{reads}"
    if guest_name:
        text += t["help_guest"].format(bot=guest_name)
    return text + (t["help_team"] if team else "")


def how_text(detector: Detector, verdict: Verdict, steps: list[tuple[str, str]], t: dict) -> str:
    """The cleaning steps one by one, then what decided the answer.

    ``steps`` come from ``detector.steps``: they start with the masked text, so
    no live link and no phone number is repeated.
    """
    lines = [t["how_title"], ""]
    for number, (name, text) in enumerate(steps, 1):
        shown = text if len(text) <= MAX_STEP else text[:MAX_STEP] + "…"
        lines += [f"{number}. {t[f'step_{name}']}:", defang(shown)]
    lines.append("")
    if verdict.label == "unknown":
        lines.append(t[verdict.note])
    else:
        lines.append(t["how_model"])
        votes = detector.votes(verdict.masked)
        if votes:
            lines.append(t["how_votes"].format(**{name: _percent(p) for name, p in votes.items()}))
        if verdict.reasons:
            words = ", ".join(_shown(t, reason) for reason in verdict.reasons)
            lines.append(t["how_words"].format(words=words))
        else:
            lines.append(t["how_none"])
        lines.append(t["how_score"].format(
            p=_percent(verdict.probability), scam=_percent(detector.thresholds["scam"]),
            unsure=_percent(detector.thresholds["unsure"]),
        ))
    if detector.warning:
        lines.append(t[detector.warning])
    return "\n".join(lines)[:MAX_SHOWN]


def model_text(
    detector: Detector, t: dict, voice_model: str = "", rough_uzbek: bool = False, picture_tool: str = ""
) -> str:
    """The model card. Every line is read from the model file; a missing fact is left out.

    ``voice_model`` is the name of the reused speech-to-text model when voice
    messages are on, ``picture_tool`` the name of the reused text reader when
    pictures are read. The card names each of them: they are the ready-made parts.
    """
    meta = detector.meta
    lines = [t["model_title"]]
    kind = t.get(f"model_{getattr(detector.model, 'name', '')}")
    if kind:
        lines.append(t["model_kind"].format(kind=kind))
    lines.append(t["model_own_voice"] if voice_model or picture_tool else t["model_own"])

    by_source = meta.get("trained_on") or {}
    public = sum(n for name, n in by_source.items() if str(name).startswith("public:"))
    own = sum(by_source.values()) - public
    if own:
        lines.append(t["model_data"].format(date=meta.get("trained_at", "?"), own=own))
    if public:  # reused data is always named
        lines.append(t["model_public"].format(public=public))

    test = meta.get("app_test") or meta.get("test")
    if test:
        seen = sum(test.get(key, 0) for key in ("tp", "fp", "fn", "tn"))
        lines.append(t["model_test"].format(
            n=seen, precision=_percent(test["precision"]), recall=_percent(test["recall"]),
        ))
    kinds = meta.get("kind_facts") or {}
    if kinds.get("held"):
        lines.append(t["model_kinds"].format(held=kinds["held"], right=kinds["right"]))
    lines.append(t["model_lines"].format(
        **{name: _percent(line) for name, line in detector.thresholds.items()}
    ))
    if voice_model:
        lines.append(t["model_voice"].format(name=voice_model))
        if rough_uzbek:  # said where the reused model is named: it hears Uzbek badly
            lines.append(t["voice_rough_uz"])
    if picture_tool:
        lines.append(t["model_picture"].format(name=picture_tool))
    if detector.warning:
        lines.append(t[detector.warning])
    return "\n".join(lines)
