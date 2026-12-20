"""Made-up messages for trying the code before real data exists.

THESE ARE NOT DATA. They were written by hand from templates, for the tests
and for a first run of the pipeline. They never go into data/raw/ and no
number measured on them may be reported as a result of the project.

Every template is filled several times with different sums, numbers and links.
The copies are near-identical on purpose: the pipeline has to notice that and
keep all copies of one template on the same side of the train/test split.
"""

from __future__ import annotations

import random

from .masking import mask_text

# (scam type, text). Scam types are the ones the bot offers.
_SCAM = {
    "uz": [
        ("apk", "Bu rasmda sizmisiz? Ko'rib qo'ying {apk}"),
        ("apk", "Assalomu alaykum, to'yga taklifnoma yubordim, ochib ko'ring: {apk}"),
        ("apk", "Sizga {sum} so'm pul o'tkazildi. Chekni ko'rish uchun ilovani o'rnating: {apk}"),
        ("prize", "Tabriklaymiz! Siz {sum} so'm yutib oldingiz. Yutuqni olish uchun karta raqamingiz va SMS kodni yuboring: {phone}"),
        ("prize", "🎁 {operator} aksiyasi! Siz yangi telefon yutdingiz. Sovg'ani olish uchun havolaga kiring: {bad}"),
        ("bank", "{bank}: kartangiz bloklandi. Blokdan chiqarish uchun {phone} raqamiga qo'ng'iroq qiling va SMS kodni ayting."),
        ("bank", "Hurmatli mijoz! Kartangizdan {sum} so'm yechildi. Agar bu siz bo'lmasangiz, havola orqali bekor qiling: {bad}"),
        ("bank", "Xavfsizlik xizmati: hisobingizga shubhali kirish aniqlandi. Himoyalash uchun karta amal qilish muddati va kodni yuboring."),
        ("state", "Davlat tomonidan har bir oilaga {sum} so'm yordam puli ajratildi. Ro'yxatdan o'tish: {bad}"),
        ("state", "Qarorga ko'ra kompensatsiya to'lanmoqda. Pulni olish uchun karta ma'lumotlarini kiriting: {bad}"),
        ("job", "Uyda o'tirib kuniga {sum} so'm ishlang! Tajriba shart emas. Batafsil: {tg}"),
        ("job", "Investitsiya qiling va 3 kunda pulingizni 2 barobar qiling. Kafolat 100%. Yozing: {tg}"),
        ("vote", "Salom, jiyanim tanlovda qatnashyapti, iltimos ovoz bering: {bad}"),
        ("vote", "Iltimos, shu havolaga kirib ovoz berib yuboring, bitta ovoz yetmayapti {bad}"),
        ("money", "Salom, zudlik bilan {sum} so'm kerak bo'lib qoldi, shu kartaga tashlab yubor, ertaga qaytaraman: {card}"),
        ("money", "Aka, telefonim buzildi, bu yangi raqamim. Kartaga {sum} so'm tashlab bering, kechqurun beraman {card}"),
        ("other", "Sizning akkauntingiz o'chirilmoqda. Tasdiqlash uchun kodni shu yerga kiriting: {bad}"),
        ("other", "Kredit kerakmi? Foizsiz, garovsiz, 15 daqiqada. Oldindan sug'urta to'lovi {sum} so'm: {phone}"),
    ],
    "uz_cyrl": [
        ("prize", "Табриклаймиз! Сиз {sum} сўм ютиб олдингиз. Ютуқни олиш учун карта рақамингизни юборинг: {phone}"),
        ("bank", "Ҳурматли мижоз, картангиз блокланди. Блокдан чиқариш учун ҳаволага киринг: {bad}"),
        ("state", "Давлат томонидан {sum} сўм ёрдам пули ажратилди. Рўйхатдан ўтиш: {bad}"),
        ("job", "Уйда ўтириб кунига {sum} сўм ишланг! Батафсил: {tg}"),
        ("apk", "Бу расмда сизмисиз? Кўриб қўйинг {apk}"),
        ("money", "Салом, зудлик билан {sum} сўм керак, шу картага ташлаб юбор: {card}"),
    ],
    "ru": [
        ("prize", "Поздравляем! Вы выиграли {sum} сум. Для получения приза отправьте номер карты и код из SMS: {phone}"),
        ("bank", "{bank}: ваша карта заблокирована. Для разблокировки позвоните по номеру {phone} и назовите код из SMS."),
        ("bank", "С вашей карты списано {sum} сум. Если это были не вы, отмените операцию по ссылке: {bad}"),
        ("state", "Государство выплачивает компенсацию {sum} сум каждой семье. Оформить выплату: {bad}"),
        ("job", "Работа на дому! Доход {sum} сум в день, опыт не нужен. Пишите: {tg}"),
        ("apk", "Это ты на фото? Посмотри {apk}"),
        ("vote", "Привет, проголосуй пожалуйста за мою племянницу в конкурсе: {bad}"),
        ("money", "Привет, срочно нужны деньги, скинь {sum} сум на карту {card}, завтра верну."),
        ("other", "Ваш аккаунт будет удалён. Подтвердите номер по ссылке: {bad}"),
    ],
}

# Normal messages. About a third are "hard": real codes, notices and adverts.
_NORMAL = {
    "uz": [
        "{bank}: tasdiqlash kodi {code}. Kodni hech kimga aytmang.",
        "Karta {hidden}: to'lov {sum} so'm, do'kon. Qoldiq {sum2} so'm.",
        "{bank}: kartangiz vaqtincha bloklandi. Filialga pasport bilan murojaat qiling.",
        "{operator}: hisobingiz {sum} so'mga to'ldirildi. Rahmat!",
        "{operator}: internet paketingiz tugashiga oz qoldi. Yangi paket ulash: *111#",
        "{operator}: yangi tarif! Oyiga {sum} so'mga 30 GB internet. Batafsil: {ok}",
        "Xaridingiz uchun rahmat! Aksiya g'oliblari {date} kuni e'lon qilinadi: {ok}",
        "Vakansiya: do'konga sotuvchi kerak. Maosh {sum} so'm, ish vaqti 9:00 dan 18:00 gacha. Murojaat: {phone}",
        "Kompaniyaga dasturchi kerak. Rezyumeni hr@namuna.uz manziliga yuboring.",
        "Salom, bugun soat {time} da darsga kelasanmi?",
        "Oyi, non olib kelaymi? Yana nima kerak?",
        "Ertaga soat {time} da uchrashamiz, kechikma.",
        "Dars jadvali o'zgardi, ertangi ma'ruza {time} ga ko'chirildi.",
        "Rahmat, pulni oldim. Ertaga qaytaraman deganding, shoshilma.",
        "Buyurtmangiz yo'lda. Kuryer soat {time} gacha yetkazadi. Kuzatish: {ok}",
        "Buyurtmangiz topshirish punktiga yetib keldi. Kod: {code}",
        "Tug'ilgan kuning bilan! Sog' bo'l, omad tilayman 🎉",
        "Hurmatli talabalar, yakuniy imtihon {date} kuni soat {time} da bo'lib o'tadi.",
        "Elektr energiyasi uchun {sum} so'm to'lov qabul qilindi. Rahmat.",
        "Mana bu videoni ko'r, zo'r ekan {ok}",
        "Kecha qarzga olgan {sum} so'mni kartangga tashladim, tekshirib ko'r.",
        "Haydovchi yetib keldi. Oq mashina, sizni kutyapti.",
        "Shifokor qabuliga yozildingiz: {date}, soat {time}. Bekor qilish uchun qo'ng'iroq qiling: {phone}",
        "Kirish kodi: {code}. Bu kodni hech kimga bermang, hatto xodim so'rasa ham.",
    ],
    "uz_cyrl": [
        "Салом, бугун соат {time} да дарсга келасанми?",
        "{bank}: тасдиқлаш коди {code}. Кодни ҳеч кимга айтманг.",
        "Эртага соат {time} да учрашамиз, кечикма.",
        "Ҳурматли талабалар, имтиҳон {date} куни соат {time} да бўлади.",
        "Буюртмангиз йўлда. Курьер соат {time} гача етказади.",
        "Ойи, нон олиб келайми? Яна нима керак?",
        "{operator}: ҳисобингиз {sum} сўмга тўлдирилди. Раҳмат!",
        "Туғилган кунинг билан! Соғ бўл 🎉",
    ],
    "ru": [
        "{bank}: код подтверждения {code}. Никому не сообщайте код.",
        "Покупка {sum} сум, магазин. Карта {hidden}. Баланс {sum2} сум.",
        "Привет, ты сегодня придёшь на пару в {time}?",
        "Ваш заказ в пути. Курьер приедет до {time}. Отследить: {ok}",
        "Вакансия: требуется продавец. Зарплата {sum} сум, график с 9:00 до 18:00. Тел: {phone}",
        "{operator}: на ваш счёт зачислено {sum} сум. Спасибо!",
        "Мам, купить хлеб? Что ещё нужно?",
        "Уважаемые студенты, экзамен состоится {date} в {time}.",
        "С днём рождения! Желаю здоровья и удачи 🎉",
        "Завтра встречаемся в {time}, не опаздывай.",
        "Код для входа: {code}. Никому не давайте этот код.",
    ],
}

_SUMS = ("5 000 000", "2 500 000", "150 000", "12 000 000", "300 000", "1 000 000", "750 000", "50 000", "89 000", "24 500")
_PHONE_STARTS = ("90", "91", "93", "94", "97", "99", "88", "33")
_BAD_NAMES = ("yutuq-uz", "bonus-kapital", "tolov-pay", "karta-himoya", "davlat-yordam", "ovoz-ber", "tasdiq-tg", "sovga-bonus")
_BAD_ENDINGS = ("top", "xyz", "click", "site", "online", "icu", "cfd")
_BAD_PATHS = ("claim", "bonus", "pay", "vote", "login", "a1")
_APK_NAMES = ("Rasm", "Taklifnoma", "Chek", "Foto_2026")
_GOOD_LINKS = ("https://namuna-market.uz/track", "https://misol-bank.uz/aksiya", "https://dars.namuna.uz/jadval", "https://video.misol.uz/watch")
_TG_LINKS = ("https://t.me/+AbCdEf123", "t.me/ishonchli_daromad", "https://t.me/+ZyXwVu987")
_BANKS = ("Namuna Bank", "Misol Bank", "Ishonch Bank")
_OPERATORS = ("Namuna Mobile", "Misol Telecom")


def _fill(template: str, rng: random.Random) -> str:
    return template.format(
        sum=rng.choice(_SUMS),
        sum2=rng.choice(_SUMS),
        phone=f"+998 {rng.choice(_PHONE_STARTS)} {rng.randint(100, 999)} {rng.randint(10, 99)} {rng.randint(10, 99)}",
        card=f"{rng.choice(('8600', '9860'))} {rng.randint(1000, 9999)} {rng.randint(1000, 9999)} {rng.randint(1000, 9999)}",
        hidden=f"{rng.choice(('8600', '9860'))} **** **** {rng.randint(1000, 9999)}",
        bad=f"https://{rng.choice(_BAD_NAMES)}.{rng.choice(_BAD_ENDINGS)}/{rng.choice(_BAD_PATHS)}",
        apk=f"https://{rng.choice(_BAD_NAMES)}.{rng.choice(_BAD_ENDINGS)}/{rng.choice(_APK_NAMES)}.apk",
        ok=rng.choice(_GOOD_LINKS),
        tg=rng.choice(_TG_LINKS),
        bank=rng.choice(_BANKS),
        operator=rng.choice(_OPERATORS),
        code=str(rng.randint(10000, 999999)),
        time=f"{rng.randint(8, 20)}:{rng.choice(('00', '15', '30', '45'))}",
        date=f"{rng.randint(1, 28)}.{rng.randint(1, 12):02d}.2026",
    )


def make_sample(seed: int = 7, copies: int = 4) -> list[dict]:
    """Rows shaped like the bot's export: text (masked), label, scam_type.

    Each row also carries its language and the number of its template.
    """
    rng = random.Random(seed)
    rows, template_id = [], 0
    for lang, templates in _SCAM.items():
        for scam_type, template in templates:
            template_id += 1
            for _ in range(copies):
                rows.append({
                    "text": mask_text(_fill(template, rng)), "label": "scam",
                    "scam_type": scam_type, "lang": lang, "template": template_id,
                })
    for lang, templates in _NORMAL.items():
        for template in templates:
            template_id += 1
            for _ in range(copies):
                rows.append({
                    "text": mask_text(_fill(template, rng)), "label": "normal",
                    "scam_type": "", "lang": lang, "template": template_id,
                })
    rng.shuffle(rows)
    return rows


# Six raw messages for before-and-after examples of the cleaning steps.
CLEANING_EXAMPLES = (
    "Tabriklaymiz! SIZ 5 000 000 so‘m yutdingiz. Kartangizni yuboring: +998 90 123 45 67 https://yutuq-uz.top/claim?id=77",
    "Ҳурматли мижоз, картангиз 8600 1234 5678 9012 блокланди. Ҳаволага киринг: karta-himoya.xyz",
    "Это ты на фото? Посмотри https://bonus-kapital.click/Foto_2026.apk",
    "Uyda o`tirib kuniga 500 000 so'm ishlang! Yozing: @ishonchli_daromad yoki t.me/+AbCdEf123",
    "Namuna Bank: tasdiqlash kodi 482910. Kodni hech kimga aytmang.",
    # hiding tricks: a Latin "p" inside "карта", a Latin "o" in "заблокирована", letters apart, a digit
    "СРОЧНО!!! Ваша ка\u0070та забл\u006fкирована, п о д т в е р д и т е: karta-himoya.xyz b0nus",
)
