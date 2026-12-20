"""Hide personal data in a message before it is saved.

Phone numbers, card numbers, links, e-mails and @names are replaced by tags
such as <PHONE> or <URL:site.uz>. A tag keeps what the model needs (that a
number or a link was there, and which site) without keeping the data itself.

The bot (while it collects and while it answers) and the cleaning pipeline all call
``mask_text``, so a message looks the same to the model everywhere.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any, Iterable
from urllib.parse import urlsplit

# File types worth keeping when a link or an attachment points to one.
RISKY_EXTENSIONS = frozenset(
    "apk xapk apks exe msi zip rar 7z jar dmg scr bat cmd".split()
)

# Endings accepted for a link written without "http://" or "www.".
_TLDS = (
    "uz|ru|com|net|org|info|biz|xyz|top|site|online|click|link|me|io|app|shop|"
    "store|pro|club|live|vip|cc|ly|gl|kz|kg|tj|tm|su|co|tv|ws|icu|cfd|sbs|lol|"
    "website|dev|cyou|digital|cloud|tk|ml|ga|cf|gq|uk|eu|asia|mobi|win|bet|"
    "casino|ai|gg|gd|gy|ph|рф"
)

_URL_RE = re.compile(
    rf"""(?ix)
    (?<![\w@.])
    (?:
        (?:https?|ftp|tg)://[^\s<>]+
      | www\.[^\s<>]+
      | (?:[a-z0-9\u0400-\u04ff][a-z0-9\u0400-\u04ff-]*\.)+(?:{_TLDS})\b(?:[/?\#][^\s<>]*)?
    )
    """
)
_EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_USER_RE = re.compile(r"(?<![\w@])@[A-Za-z][A-Za-z0-9_.]{1,30}[A-Za-z0-9_]")

_ACCOUNT_RE = re.compile(r"(?<![\d*])(?:\d{4}[ \-.]?){4}\d{4}(?![\d*])")
_CARD_RE = re.compile(r"(?<![\d*])(?:\d{4}[ \-.]?){3}\d{4}(?![\d*])")
_CARD_HIDDEN_RE = re.compile(
    r"""(?x)
    (?<![\w*])(?:\d{2,6}[ \-]?){1,2}(?:[*xX•][ \-]?){2,10}\d{2,4}(?!\d)   # 8600 12** **** 1234
  | (?<![\w*])[*•]{1,4}[ ]?\d{4}(?![\d\#*])                       # *1234, but not *1234#
    """
)
_PINFL_RE = re.compile(r"(?<!\d)\d{14}(?!\d)")
_PASSPORT_RE = re.compile(r"(?<![A-Za-z])[A-Z]{2}[ ]?\d{7}(?!\d)")

_PHONE_RES = (
    # +998 90 123 45 67, 998901234567, +998(90)123-45-67: any grouping after 998
    re.compile(r"(?<![\w+])\+?998(?:[ \-.()]*\d){9}(?!\d)"),
    # +7 912 345-67-89 and any other number written with a plus (10 to 14 digits)
    re.compile(r"(?<![\w+])\+\d(?:[ \-.()]*\d){9,13}(?!\d)"),
    # 8 (912) 345-67-89
    re.compile(r"(?<![\w+])8[ \-.]?\(?9\d{2}\)?(?:[ \-.]?\d){7}(?!\d)"),
    # (90) 123-45-67, 90 123 45 67, 90.123.45.67: the usual local grouping
    re.compile(r"(?<![\w+])\(?\d{2}\)?[ \-.]\d{3}[ \-.]?\d{2}[ \-.]?\d{2}(?!\d)"),
)
# 901234567, 901 23 45 67, 90 1234567: nine digits in any grouping that start
# like an Uzbek phone number. Round sums such as 500 000 000 are left alone.
_PHONE_LOOSE_RE = re.compile(
    r"(?<![\w+])\(?(?:20|33|50|55|6[1-9]|7\d|88|9\d)\)?(?:[ \-]?\d){7}(?!\d)"
)

_TAG_RE = re.compile(r"(<[A-Z_]+(?::[^<>\s]*)?>)")
_APOSTROPHES = str.maketrans({c: "'" for c in "ʻʼ’‘`´ʹ"})
_INVISIBLE_RE = re.compile(r"[\u200b-\u200f\u2060\ufeff]")
_TRAILING = ".,;:!?)]}»\"'"


def url_tag(url: str) -> str:
    """Turn a link into a tag that keeps only the site name.

    >>> url_tag("https://click-uz.xyz/pay?id=77")
    '<URL:click-uz.xyz>'
    >>> url_tag("t.me/+AbCdEf")
    '<URL:t.me/+>'
    """
    cleaned = url.strip().rstrip(_TRAILING)
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", cleaned):
        cleaned = "http://" + cleaned
    try:
        parts = urlsplit(cleaned)
        host = (parts.hostname or "").lower()
    except ValueError:
        return "<URL>"
    if parts.scheme.lower() == "tg":
        return "<URL:tg>"
    path = parts.path or ""
    if ":" in host or re.fullmatch(r"[\d.]+", host):
        host = "ip"  # a bare address instead of a site name
    else:
        if host.startswith("www."):
            host = host[4:]
        host = re.sub(r"[^\w.\-]", "", host)
        if not host:
            return "<URL>"
        if host in ("t.me", "telegram.me", "telegram.dog"):
            if path.startswith("/+") or path.startswith("/joinchat"):
                return "<URL:t.me/+>"
            return "<URL:t.me/@>" if len(path) > 1 else "<URL:t.me>"
    ext = re.search(r"\.([a-z0-9]{2,5})$", path.lower())
    if ext and ext.group(1) in RISKY_EXTENSIONS:
        return f"<URL:{host}/*.{ext.group(1)}>"
    return f"<URL:{host}>"


def file_tag(file_name: str | None) -> str:
    """Tag for an attached file. Only the file type is kept.

    >>> file_tag("Rasm_2026.APK")
    '<FILE:apk>'
    """
    ext = ""
    if file_name and "." in file_name:
        ext = file_name.rsplit(".", 1)[1].lower()
    if not re.fullmatch(r"[a-z0-9]{1,8}", ext):
        ext = "other"
    return f"<FILE:{ext}>"


def _field(entity: Any, name: str) -> Any:
    if isinstance(entity, dict):
        return entity.get(name)
    return getattr(entity, name, None)


def _text_link(shown: str, url: str | None) -> str:
    """A link hidden behind other text: keep the text and add the real site."""
    real = url_tag(url or "")
    visible = _URL_RE.search(shown)
    if visible and url_tag(visible.group(0)) != real:
        return f"{shown} {real} <LINK_MISMATCH>"
    return f"{shown} {real}"


def _apply_entities(text: str, entities: Iterable[Any] | None) -> str:
    """Use Telegram's own markup (links, mentions, phones) where it exists."""
    if not entities:
        return text
    spans = []
    for entity in entities:
        kind = _field(entity, "type")
        kind = getattr(kind, "value", kind)
        offset, length = _field(entity, "offset"), _field(entity, "length")
        if not isinstance(offset, int) or not isinstance(length, int) or length <= 0:
            continue
        if kind in ("url", "text_link", "mention", "text_mention", "email", "phone_number", "bank_card"):
            spans.append((offset, offset + length, kind, _field(entity, "url")))
    if not spans:
        return text

    raw = text.encode("utf-16-le")  # Telegram counts positions in UTF-16 units
    out, pos = [], 0
    for start, end, kind, url in sorted(spans):
        if start < pos or end * 2 > len(raw):
            continue  # overlaps the previous one, or points outside the text
        out.append(raw[pos * 2 : start * 2].decode("utf-16-le", "replace"))
        piece = raw[start * 2 : end * 2].decode("utf-16-le", "replace")
        if kind == "url":
            out.append(url_tag(piece))
        elif kind == "text_link":
            out.append(_text_link(piece, url))
        elif kind in ("mention", "text_mention"):
            out.append("<USER>")
        elif kind == "email":
            out.append("<EMAIL>")
        elif kind == "phone_number":
            out.append("<PHONE>")
        else:
            out.append("<CARD>")
        pos = end
    out.append(raw[pos * 2 :].decode("utf-16-le", "replace"))
    return "".join(out)


def _url_match(match: re.Match[str]) -> str:
    found = match.group(0)
    link = found.rstrip(_TRAILING)
    return url_tag(link) + found[len(link):]  # the comma or full stop stays


def _loose_phone(match: re.Match[str]) -> str:
    found = match.group(0)
    digits = re.sub(r"\D", "", found)
    return found if digits.endswith("000000") else "<PHONE>"  # 500 000 000 is money


def _outside_tags(text: str, change) -> str:
    """Apply ``change`` to the text between tags, never to a tag itself."""
    parts = _TAG_RE.split(text)
    for i in range(0, len(parts), 2):  # odd items are tags
        parts[i] = change(parts[i])
    return "".join(parts)


def _mask_numbers(part: str) -> str:
    part = _USER_RE.sub("<USER>", part)
    part = _ACCOUNT_RE.sub("<ACCOUNT>", part)
    part = _CARD_RE.sub("<CARD>", part)
    part = _CARD_HIDDEN_RE.sub("<CARD>", part)
    part = _PINFL_RE.sub("<PINFL>", part)
    for phone_re in _PHONE_RES:
        part = phone_re.sub("<PHONE>", part)
    part = _PHONE_LOOSE_RE.sub(_loose_phone, part)
    return _PASSPORT_RE.sub("<PASSPORT>", part)


def mask_text(text: str, entities: Iterable[Any] | None = None) -> str:
    """Return ``text`` with personal data replaced by tags.

    ``entities`` is the optional Telegram markup of the message (objects or
    dicts with ``type``, ``offset``, ``length`` and, for hidden links, ``url``).

    >>> mask_text("Yutuq! +998 90 123 45 67 ga yozing: https://yutuq-uz.top/a?b=1")
    'Yutuq! <PHONE> ga yozing: <URL:yutuq-uz.top>'
    """
    text = _apply_entities(text or "", entities)
    text = _outside_tags(text, lambda part: _EMAIL_RE.sub("<EMAIL>", part))
    text = _outside_tags(text, lambda part: _URL_RE.sub(_url_match, part))
    return _outside_tags(text, _mask_numbers).strip()


def normalize_for_hash(masked_text: str) -> str:
    """Form used to spot repeats: case, spacing, apostrophes and digits ignored."""
    text = _INVISIBLE_RE.sub("", masked_text).translate(_APOSTROPHES).lower()
    text = re.sub(r"\d", "0", text)
    return re.sub(r"\s+", " ", text).strip()


def text_hash(masked_text: str) -> str:
    return hashlib.sha256(normalize_for_hash(masked_text).encode("utf-8")).hexdigest()


# Public names for the cleaning step, which also has to leave tags untouched.
TAG_RE = _TAG_RE
outside_tags = _outside_tags
