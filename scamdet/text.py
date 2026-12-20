"""Cleaning: from a message as it was sent to the text the model reads.

Each step is one small function, so every step can be shown with a
before-and-after example and an experiment can switch one off.

    original     Tabriklaymiz! SIZ 5 000 000 so‘m yutdingiz: https://yutuq-uz.top/a
    mask         Tabriklaymiz! SIZ 5 000 000 so‘m yutdingiz: <URL:yutuq-uz.top>
    links        Tabriklaymiz! SIZ 5 000 000 so‘m yutdingiz: <URL> <TLD:top>
    apostrophes  Tabriklaymiz! SIZ 5 000 000 so'm yutdingiz: <URL> <TLD:top>
    lower        tabriklaymiz! siz 5 000 000 so'm yutdingiz: <URL> <TLD:top>
    tricks       (b0nus -> bonus, k a r t a -> karta, a Cyrillic "о" in a Latin word -> "o")
    digits       tabriklaymiz! siz 0 000 000 so'm yutdingiz: <URL> <TLD:top>

The first step (mask) lives in masking.py, because the bot runs it while collecting
before anything is saved.
"""

from __future__ import annotations

import re

from .masking import TAG_RE, mask_text, outside_tags

_APOSTROPHES = str.maketrans({c: "'" for c in "ʻʼ’‘`´ʹ"})
_INVISIBLE_RE = re.compile(r"[​-‏⁠﻿]")
_URL_TAG_RE = re.compile(r"<URL:([^<>\s]*)>")

# One table for Uzbek Cyrillic and Russian. After it, "тўлов" and "to'lov"
# are the same word for the model.
_CYRILLIC = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "'", "ы": "i", "ь": "", "э": "e", "ю": "yu",
    "я": "ya", "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
}
_CYRILLIC_VOWELS = frozenset("аеёиоуыэюяў")


# --- the steps ---------------------------------------------------------------


def simplify_links(text: str) -> str:
    """Keep that a link was there and how its site name ends, not the site itself.

    >>> simplify_links("Kiring: <URL:yutuq-uz.top> yoki <URL:t.me/+>")
    'Kiring: <URL> <TLD:top> yoki <URL> <TG_INVITE>'
    >>> simplify_links("<URL:click-uz.xyz/*.apk>")
    '<URL> <TLD:xyz> <FILE:apk>'
    """

    def change(match: re.Match[str]) -> str:
        site, _, file_type = match.group(1).partition("/*.")
        extra = f" <FILE:{file_type}>" if file_type else ""
        if site == "t.me/+":
            return "<URL> <TG_INVITE>"
        if site == "t.me/@":
            return "<URL> <TG_NAME>"
        if site in ("t.me", "tg"):
            return "<URL> <TG>"
        if site == "ip":
            return "<URL> <IP>" + extra
        ending = site.rsplit(".", 1)[1] if "." in site else ""
        ending = re.sub(r"[^a-z0-9Ѐ-ӿ]", "", ending)
        return ("<URL> <TLD:" + ending + ">" if ending else "<URL>") + extra

    return _URL_TAG_RE.sub(change, text)


def unify_apostrophes(text: str) -> str:
    """oʻ, o` and o‘ all become o'. Invisible characters are removed.

    >>> unify_apostrophes("so‘m, toʻlov, o`zbek")
    "so'm, to'lov, o'zbek"
    """
    return _INVISIBLE_RE.sub("", text).translate(_APOSTROPHES)


def lower_case(text: str) -> str:
    """Small letters everywhere, except inside tags.

    >>> lower_case("DIQQAT! <URL> <TLD:top>")
    'diqqat! <URL> <TLD:top>'
    """
    return outside_tags(text, str.lower)


# --- tricks that hide a word ---------------------------------------------------

# Letters that look alike in the two alphabets (Cyrillic, Latin). Swapping one
# makes a word new for a filter while a person reads it as before.
LOOK_ALIKE = (
    ("а", "a"), ("е", "e"), ("о", "o"), ("р", "p"), ("с", "c"), ("у", "y"),
    ("х", "x"), ("к", "k"), ("м", "m"), ("т", "t"), ("в", "b"), ("н", "h"),
)
_AS_LATIN = str.maketrans({cyrillic: latin for cyrillic, latin in LOOK_ALIKE})
_AS_CYRILLIC = str.maketrans({latin: cyrillic for cyrillic, latin in LOOK_ALIKE})
_CYRILLIC_TWINS = frozenset(cyrillic for cyrillic, _ in LOOK_ALIKE)
_LATIN_TWINS = frozenset(latin for _, latin in LOOK_ALIKE)

_LETTERS_RE = re.compile(r"[^\W\d_]+")
# four or more single letters with one space or dot between them; the first and the last
# must not touch a letter, a digit or an apostrophe ("so'm y u t u q" keeps its "m")
_SPACED_RE = re.compile(r"(?<![^\W_])(?<!')[^\W\d_](?:[ .\-_*•·][^\W\d_]){3,}(?![^\W_])(?!')")
_DIGIT_IN_WORD_RE = re.compile(r"(?<=[^\W\d_])[0134](?=[^\W\d_])")
_STRETCHED_RE = re.compile(r"([^\W\d_])\1{2,}")
_DIGIT_AS_LATIN = {"0": "o", "1": "i", "3": "e", "4": "a"}
_DIGIT_AS_CYRILLIC = {"0": "о", "3": "з", "4": "ч"}


def _is_cyrillic(letter: str) -> bool:
    return "Ѐ" <= letter <= "ӿ"


def one_alphabet(word: str) -> str:
    """A word that mixes the alphabets with look-alike letters gets one alphabet back.

    A Latin name with a Cyrillic ending ("Clickка") is a real mix and is left alone:
    the foreign letters must sit inside the word, not only at its end.
    """
    cyrillic = [i for i, c in enumerate(word) if _is_cyrillic(c)]
    latin = [i for i, c in enumerate(word) if "a" <= c <= "z"]
    if not cyrillic or not latin:
        return word
    for few, many, twins, table in (
        (latin, cyrillic, _LATIN_TWINS, _AS_CYRILLIC),
        (cyrillic, latin, _CYRILLIC_TWINS, _AS_LATIN),
    ):
        inside = few[0] < many[-1]
        if len(few) <= len(many) and inside and all(word[i] in twins for i in few):
            return word.translate(table)
    return word


def _digit_to_letter(match: re.Match[str]) -> str:
    before = match.string[match.start() - 1]
    table = _DIGIT_AS_CYRILLIC if _is_cyrillic(before) else _DIGIT_AS_LATIN
    return table.get(match.group(0), match.group(0))


def _unstretch(match: re.Match[str]) -> str:
    word = match.group(0)
    return word if len(set(word)) == 1 else _STRETCHED_RE.sub(r"\1", word)  # "ооо" stays


def undo_tricks(text: str) -> str:
    """Undo four tricks that hide a word from a filter. The text must already be lower case.

    Letters written apart, a digit put for a letter, a look-alike letter from
    the other alphabet, and stretched letters.

    >>> undo_tricks("y u t u q, b0nus, saloooom, ooo namuna")
    'yutuq, bonus, salom, ooo namuna'
    >>> undo_tricks("b\u043enus")  # a Cyrillic "о" inside a Latin word
    'bonus'
    >>> undo_tricks("\u043a\u0430p\u0442\u0430") == "\u043a\u0430\u0440\u0442\u0430"  # a Latin "p" inside "карта"
    True
    >>> undo_tricks("telegramда, 5 000 000 so'm, <URL> <TLD:top>")  # nothing to undo
    "telegramда, 5 000 000 so'm, <URL> <TLD:top>"
    """

    def change(part: str) -> str:
        part = _SPACED_RE.sub(lambda m: re.sub(r"[ .\-_*•·]", "", m.group(0)), part)
        part = _LETTERS_RE.sub(lambda m: one_alphabet(m.group(0)), part)
        part = _DIGIT_IN_WORD_RE.sub(_digit_to_letter, part)
        return _LETTERS_RE.sub(_unstretch, part)

    return outside_tags(text, change)


def to_latin(text: str) -> str:
    """Cyrillic letters become Latin ones. The text must already be lower case.

    >>> to_latin("ютуқ, тўлов, ер, <PHONE>")
    "yutuq, to'lov, yer, <PHONE>"
    """

    def change(part: str) -> str:
        out, previous = [], " "
        for letter in part:
            starts_syllable = not previous.isalpha() or previous in _CYRILLIC_VOWELS or previous in "ьъ"
            if letter == "е" and starts_syllable:
                out.append("ye")
            else:
                out.append(_CYRILLIC.get(letter, letter))
            previous = letter
        return "".join(out)

    return outside_tags(text, change)


def zero_digits(text: str) -> str:
    """Every digit becomes 0: the model should learn "a sum", not one sum.

    >>> zero_digits("5 000 000 so'm, kod 4821")
    "0 000 000 so'm, kod 0000"
    """
    return outside_tags(text, lambda part: re.sub(r"\d", "0", part))


def squeeze_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# (name, what it does, function). "latin" is the step experiment 6 switches off,
# "tricks" the one the hidden-words test switches off.
STEPS = (
    ("links", "A link keeps only its ending", simplify_links),
    ("apostrophes", "All apostrophe signs become one", unify_apostrophes),
    ("lower", "Small letters", lower_case),
    ("tricks", "Tricks that hide a word are undone", undo_tricks),
    ("latin", "Cyrillic letters become Latin", to_latin),
    ("digits", "Every digit becomes 0", zero_digits),
    ("spaces", "Extra spaces removed", squeeze_spaces),
)


def clean(masked_text: str, latin: bool = True, tricks: bool = True) -> str:
    """All steps after masking.

    >>> clean("Табриклаймиз! Сиз 5 000 000 сўм ютдингиз: <URL:yutuq-uz.top>")
    "tabriklaymiz! siz 0 000 000 so'm yutdingiz: <URL> <TLD:top>"
    >>> clean("K A R T A N G I Z bl0klandi!!!")
    'kartangiz bloklandi!!!'
    """
    text = masked_text
    for name, _, step in STEPS:
        if (name == "latin" and not latin) or (name == "tricks" and not tricks):
            continue
        text = step(text)
    return text


def trace(raw_text: str, entities=None, latin: bool = True, tricks: bool = True) -> list[tuple[str, str]]:
    """The text after every step, for before-and-after examples."""
    text = raw_text
    shown = [("original", text)]
    text = mask_text(text, entities)
    shown.append(("mask", text))
    for name, _, step in STEPS:
        if (name == "latin" and not latin) or (name == "tricks" and not tricks):
            continue
        text = step(text)
        shown.append((name, text))
    return shown


# --- from clean text to features ----------------------------------------------

# a tag, or a word (letters and digits, apostrophes inside or at the end), or an emoji
_TOKEN_RE = re.compile(
    r"<[A-Z_]+(?::[^<>\s]*)?>"
    r"|[^\W_]+(?:'[^\W_]+)*'?"
    r"|[\U0001F000-\U0001FAFF☀-➿]"
)


def tokens(clean_text: str) -> list[str]:
    """Split clean text into tags, words and emoji.

    >>> tokens("siz 0 000 so'm yutdingiz 🎁: <URL> <TLD:top>")
    ['siz', '0', '000', "so'm", 'yutdingiz', '🎁', '<URL>', '<TLD:top>']
    """
    return _TOKEN_RE.findall(clean_text)


def is_word(token: str) -> bool:
    return not token.startswith("<") and (token[0].isalnum() or token[0] == "'")


def pieces(word: str, shortest: int = 3, longest: int = 5) -> list[str]:
    """Letter pieces of one word, with "_" marking where the word starts and ends.

    A misspelt or glued word still shares most of its pieces with the right one.

    >>> pieces("yutuq", 3, 4)
    ['_yu', 'yut', 'utu', 'tuq', 'uq_', '_yut', 'yutu', 'utuq', 'tuq_']
    """
    marked = f"_{word}_"
    return [
        marked[i : i + size]
        for size in range(shortest, longest + 1)
        for i in range(len(marked) - size + 1)
    ]


PIECE_MARK = "~"  # no word, tag or emoji starts with it


def is_piece(feature: str) -> bool:
    """In kind "both": is this feature a letter piece, and not a whole word, tag or emoji?"""
    return feature.startswith(PIECE_MARK)


def features(clean_text: str, kind: str = "pieces") -> list[str]:
    """The things the model counts in one message.

    kind "words": whole words. kind "pieces": letter pieces of every word.
    kind "both": every word gives its pieces and itself. There a piece carries
    a "~" in front, so that the piece "siz" (also inside "sizga") and the word
    "siz" stay two different things to count.
    Tags and emoji are kept whole in all three.

    >>> features("siz yutdingiz <URL>", "words")
    ['siz', 'yutdingiz', '<URL>']
    >>> features("siz <URL>", "both")
    ['~_si', '~siz', '~iz_', '~_siz', '~siz_', '~_siz_', 'siz', '<URL>']
    """
    if kind not in ("words", "pieces", "both"):
        raise ValueError(f"unknown kind of features: {kind}")
    found = []
    for token in tokens(clean_text):
        if kind == "words" or not is_word(token):
            found.append(token)
        elif kind == "pieces":
            found.extend(pieces(token))
        else:
            found.extend(PIECE_MARK + piece for piece in pieces(token))
            found.append(token)
    return found


_EMOJI_RE = re.compile(r"[\U0001F000-\U0001FAFF☀-➿]")


def signs(masked_text: str) -> list[str]:
    """How a message is written, not what it says. Read from the text before cleaning.

    Each sign is one more thing the model can count, next to words and pieces.

    >>> signs("DIQQAT!!! SIZ YUTDINGIZ, b0nus oling 🎁🎁🎁")
    ['<SIGN:caps>', '<SIGN:exclaim>', '<SIGN:emoji>', '<SIGN:digit_letter>']
    >>> signs("Salom, ertaga soat beshda uchrashamizmi?")
    []
    """
    plain = TAG_RE.sub(" ", masked_text)
    letters = [c for c in plain if c.isalpha()]
    found = []
    if len(letters) >= 20 and sum(c.isupper() for c in letters) >= 0.3 * len(letters):
        found.append("<SIGN:caps>")  # shouting
    if plain.count("!") >= 2:
        found.append("<SIGN:exclaim>")
    if len(_EMOJI_RE.findall(plain)) >= 3:
        found.append("<SIGN:emoji>")
    if _INVISIBLE_RE.search(plain):
        found.append("<SIGN:hidden_char>")  # characters that take no space on the screen
    low = plain.translate(_APOSTROPHES).lower()
    if _SPACED_RE.search(low):
        found.append("<SIGN:spaced>")
    if _LETTERS_RE.sub(lambda m: one_alphabet(m.group(0)), low) != low:
        found.append("<SIGN:mixed_alphabet>")
    if _DIGIT_IN_WORD_RE.search(low):
        found.append("<SIGN:digit_letter>")
    return found


# --- which language is it? (a rule, not the model) -----------------------------

_UZ_CYRILLIC_WORDS = frozenset(
    "ва учун билан сиз бу ҳам эмас керак сизнинг бўлди йўқ бор сўм раҳмат салом кун "
    "сизга шу мен сен биз эртага бугун кеча соат яна нима пул дарс ойи ака хабар".split()
)
_UZ_CYRILLIC_ENDINGS = ("миз", "нинг", "лар", "ган", "япти", "моқда", "ингиз", "асан", "аман", "айми", "санми")
_RU_WORDS = frozenset(
    "и в не на что вы для это как по ваш ваша вам или если с к от за мы ты он она "
    "привет спасибо пожалуйста карта сум завтра сегодня нужно".split()
)
_RU_ENDINGS = ("ть", "тся", "ого", "его", "ение", "ый", "ий", "ая", "ые", "ую", "ешь", "ёшь", "ите")
_UZ_LATIN_WORDS = frozenset(
    "va uchun bilan siz bu ham emas kerak sizning bo'ldi yo'q bor so'm rahmat salom "
    "kun sizga shu men sen biz ga da ni".split()
)
_EN_WORDS = frozenset(
    "the and you your is are to of for with this that have has will please click "
    "account we our from was been not can".split()
)


def detect_language(text: str) -> str:
    """"uz" (Latin), "uz_cyrl", "ru" or "other".

    >>> detect_language("Табриклаймиз! Сиз ютуқ ютиб олдингиз")
    'uz_cyrl'
    >>> detect_language("Поздравляем! Вы выиграли приз")
    'ru'
    >>> detect_language("Tabriklaymiz, siz yutdingiz")
    'uz'
    >>> detect_language("Congratulations, you have won the prize")
    'other'
    >>> detect_language("Это ты на фото? Посмотри https://bonus-kapital.click/Foto.apk")
    'ru'
    """
    low = unify_apostrophes(TAG_RE.sub(" ", mask_text(text))).lower()  # links do not count
    letters = [c for c in low if c.isalpha()]
    if not letters:
        return "other"
    words = [t for t in tokens(low) if is_word(t)]
    cyrillic = sum("Ѐ" <= c <= "ӿ" for c in letters)
    if cyrillic * 2 >= len(letters):
        uzbek = sum(low.count(c) for c in "ўқғҳ") + sum(
            w in _UZ_CYRILLIC_WORDS or w.endswith(_UZ_CYRILLIC_ENDINGS) for w in words
        )
        russian = sum(low.count(c) for c in "ыщь") + sum(
            w in _RU_WORDS or w.endswith(_RU_ENDINGS) for w in words
        )
        return "uz_cyrl" if uzbek > russian else "ru"
    uzbek = low.count("o'") + low.count("g'") + sum(w in _UZ_LATIN_WORDS for w in words)
    english = sum(w in _EN_WORDS for w in words)
    return "other" if english >= 2 and english > uzbek else "uz"
