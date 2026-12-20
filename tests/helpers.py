"""Shared by the tests: a tiny detector and a made-up app file. Everything is invented."""

import io
import zipfile

import numpy as np

from scamdet.features import Vectorizer
from scamdet.models import NaiveBayes, Softmax
from scamdet.predict import Detector

SCAM = [
    "Tabriklaymiz! Siz 5 000 000 so'm yutdingiz. Kartangiz raqamini yuboring https://yutuq-uz.top/claim",
    "Hurmatli mijoz, kartangiz bloklandi. Havolaga kiring va SMS kodni kiriting: karta-himoya.xyz",
    "Siz yutuq egasi bo'ldingiz! Sovg'ani olish uchun havolaga kiring va karta raqamingizni yuboring",
    "Diqqat! Kartangizdan pul yechildi. Bekor qilish uchun SMS kodni ayting",
    "Tabriklaymiz, yutuq sizniki! Kartangiz raqamini va SMS kodni yuboring",
    "Поздравляем! Вы выиграли приз. Отправьте номер карты и код из SMS по ссылке",
    "Уважаемый клиент, ваша карта заблокирована. Перейдите по ссылке и введите код из SMS",
    "Вы выиграли 5 000 000 сум! Для получения приза отправьте номер карты",
]
NORMAL = [
    "Salom, bugun soat beshda uchrashamizmi? Kafeda kutaman",
    "Ertaga dars soat to'qqizda boshlanadi, kechikmanglar",
    "Oyi, men uyga kechroq boraman, xavotir olmang",
    "Rahmat, hujjatlarni oldim, ertaga javob beraman",
    "Bugun havo yaxshi, kechqurun parkda sayr qilamizmi?",
    "Привет, сегодня встречаемся в пять у кафе?",
    "Завтра занятие начинается в девять, не опаздывайте",
    "Спасибо, документы получил, завтра отвечу",
]

SCAM_UZ = "Tabriklaymiz! Siz yutdingiz, kartangiz raqamini yuboring: https://yutuq-uz.top/x +998 90 123 45 67"
SCAM_UZ_CYRL = "Табриклаймиз! Сиз ютдингиз, картангиз рақамини юборинг"
SCAM_RU = "Поздравляем! Вы выиграли приз, отправьте номер карты и код из SMS"
NORMAL_UZ = "Salom, ertaga soat beshda kafeda uchrashamizmi?"


SCAM_KINDS = ["prize", "bank", "prize", "bank", "prize", "prize", "bank", "prize"]  # of SCAM, in order


def tiny_detector(sample: bool = False, kinds: bool = False) -> Detector:
    """A real model of the project's own code, trained on sixteen made-up messages.

    With ``kinds`` it also carries the second model, which names the kind of a scam.
    """
    texts = SCAM + NORMAL
    labels = np.array([1.0] * len(SCAM) + [0.0] * len(NORMAL))
    vectorizer = Vectorizer(kind="words", min_count=1).fit(texts)
    model = NaiveBayes(smoothing=0.5).fit(vectorizer.transform(texts), labels)
    meta = {"sample": sample, "thresholds": {"scam": 0.6, "unsure": 0.4, "group": 0.8}}
    if not kinds:
        return Detector(vectorizer, model, meta)
    names = sorted(set(SCAM_KINDS))
    kind_model = Softmax().fit(
        vectorizer.transform(SCAM), np.array([names.index(kind) for kind in SCAM_KINDS]), len(names)
    )
    return Detector(vectorizer, model, {**meta, "kinds": names}, kind_model)


def fake_apk(permissions=("READ_SMS", "INTERNET"), utf16: bool = True) -> bytes:
    """A zip that looks like an app file: a manifest holding the given permission names."""
    manifest = b"\x03\x00\x08\x00"
    for name in permissions:
        full = "android.permission." + name
        manifest += (full.encode("utf-16-le") + b"\x00\x00") if utf16 else (full.encode() + b"\x00")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("AndroidManifest.xml", manifest)
        archive.writestr("classes.dex", b"not real code")
    return buffer.getvalue()
