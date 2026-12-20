"""Everything the bot says while it collects, in Uzbek and Russian.

A native speaker on the team should read these once and fix the wording.
If the meaning of "consent" changes, raise CONSENT_VERSION.
"""

CONSENT_VERSION = 1

UZ = {
    "consent": (
        "👋 Assalomu alaykum!\n\n"
        "Bu bot Toshkentdagi Inha universiteti (IUT) talabalarining o'quv loyihasi uchun "
        "xabarlar yig'adi. Maqsad — firibgarlik xabarlarini aniqlaydigan dasturni o'rgatish.\n\n"
        "📥 Saqlanadi: siz yuborgan xabar matni, uning turi (firibgarlik yoki oddiy) va sanasi.\n"
        "🙈 Saqlanmaydi: ismingiz, akkauntingiz va xabarni kim yozgani. Keyin o'chira "
        "olishingiz uchun faqat shifrlangan kod saqlanadi.\n"
        "🔒 Telefon va karta raqamlari hamda @nomlar avtomatik yashiriladi, havolalardan "
        "faqat sayt nomi qoladi.\n"
        "🗑 Istalgan payt /unut buyrug'i bilan yuborganlaringizni o'chirib, roziligingizni "
        "bekor qila olasiz.\n\n"
        "Ichida birovning shaxsiy ma'lumoti bor xabarlarni yubormang.\n\n"
        "Xabarlaringiz shu maqsadda saqlanishiga rozimisiz?"
    ),
    "btn_agree": "✅ Ha, roziman",
    "btn_decline": "❌ Yo'q",
    "agreed": (
        "Rahmat! ✅\n\n"
        "Endi xabarni shu yerga forward qiling yoki matnini nusxalab yuboring:\n"
        "• firibgarlik xabarlari — SMS, Telegram va boshqa joylardan;\n"
        "• oddiy xabarlar ham kerak, ayniqsa bank, aloqa operatori va do'konlardan kelganlari.\n\n"
        "Har bir xabardan keyin uning turini so'rayman.\n"
        "/yordam — buyruqlar ro'yxati."
    ),
    "ready": "Tayyorman. Xabarni forward qiling yoki matnini yuboring. /yordam — buyruqlar.",
    "declined": "Tushunarli, hech narsa saqlanmaydi. Fikringiz o'zgarsa, /start ni bosing.",
    "need_consent": "Avval rozilik kerak. /start ni bosing.",
    "ask_label": "Bu qanday xabar?",
    "ask_label_dup": "Bu xabar bizda bor ekan. Baribir turini belgilang:",
    "btn_scam": "🚨 Firibgarlik",
    "btn_normal": "✅ Oddiy xabar",
    "btn_delete": "🗑 O'chirish",
    "btn_back": "⬅️ Orqaga",
    "btn_change": "✏️ O'zgartirish",
    "ask_type": "Qaysi turdagi firibgarlik?",
    "type_apk": "📦 Ilova fayli (.apk)",
    "type_prize": "🎁 Yutuq yoki sovg'a",
    "type_bank": "🏦 Soxta bank xabari",
    "type_state": "🏛 Soxta davlat to'lovi",
    "type_job": "💼 Ish yoki investitsiya",
    "type_vote": "🗳 «Ovoz bering» havolasi",
    "type_money": "🙏 Pul so'rash",
    "type_other": "❓ Boshqa",
    "label_scam": "Firibgarlik",
    "label_normal": "Oddiy xabar",
    "saved": "Saqlandi ✅ {label}.\nRahmat! Siz yuborgan xabarlar: {count} ta.",
    "deleted": "O'chirildi 🗑",
    "unsupported": (
        "Hozircha faqat matnni o'qiy olaman. Rasm yoki ovozli xabar bo'lsa, "
        "matnini nusxalab yuboring."
    ),
    "limit": "Bugun juda ko'p xabar yubordingiz. Ertaga davom etamiz, rahmat!",
    "too_short": "Bu xabar juda qisqa. Kamida uch so'zli xabar yuboring.",
    "not_yours": "Bu tugma siz uchun emas.",
    "gone": "Bu xabar topilmadi.",
    "help": (
        "Xabarni forward qiling yoki matnini yuboring — men turini so'rayman.\n\n"
        "/start — boshlash va rozilik\n"
        "/unut — yuborganlarimni o'chirish va rozilikni bekor qilish\n"
        "/til — tilni almashtirish (o'zbekcha / ruscha)\n"
        "/yordam — shu ro'yxat"
    ),
    "help_team": (
        "\n\nJamoa uchun:\n"
        "/belgilash — boshqalar yuborgan xabarlarni belgilash\n"
        "/hisobot — hisobot\n"
        "/shu_yer — guruhda yuborilsa, kunlik hisobot o'sha guruhga keladi"
    ),
    "forget_confirm": (
        "Siz yuborgan barcha xabarlar va belgilar o'chiriladi, rozilik bekor qilinadi. "
        "Davom etaymi?"
    ),
    "btn_forget": "Ha, o'chirilsin",
    "btn_cancel": "Bekor qilish",
    "forgot": "Hammasi o'chirildi, rozilik bekor qilindi. Qaytmoqchi bo'lsangiz, /start ni bosing.",
    "forget_cancelled": "Bekor qilindi, hech narsa o'chirilmadi.",
    "nothing_stored": "Sizdan hech narsa saqlanmagan.",
    "lang_set": "Til: o'zbekcha ✅",
    "team_ok": (
        "Jamoaga qo'shildingiz ✅\n"
        "Hisobotlarda ismingiz «{name}» deb ko'rinadi.\n\n"
        "/belgilash — xabarlarni belgilash\n"
        "/hisobot — hisobot\n"
        "Jamoa guruhida /shu_yer yuborsangiz, kunlik hisobot o'sha yerga keladi."
    ),
    "team_bad": "Kod noto'g'ri.",
    "team_usage": "Bunday yozing: /team KOD",
    "team_only": "Bu buyruq faqat jamoa a'zolari uchun.",
    "queue_item": "📝 Belgilash — navbatda {left} ta\n\n{text}",
    "queue_empty": "Hozircha belgilanadigan xabar yo'q 🎉",
    "btn_skip": "⏭ O'tkazib yuborish",
    "btn_personal": "⚠️ Shaxsiy ma'lumot bor",
    "queue_skipped": "⏭ O'tkazib yuborildi",
    "queue_flagged": "⚠️ Ko'rib chiqishga qoldirildi",
    "here_ok": "Kunlik hisobot har kuni soat {hour}:00 da shu guruhga keladi ✅",
    "here_private": "Bu buyruqni jamoa guruhida yuboring.",
    "stats": (
        "📊 Hisobot — {date}\n"
        "Noyob xabarlar: {total} (bugun +{today})\n"
        "🚨 Firibgarlik: {scam} / {scam_target}\n"
        "✅ Oddiy: {normal} / {normal_target}\n"
        "❔ Belgilanmagan: {unlabelled}\n"
        "⚖️ Bahsli: {disputed}\n"
        "👥 Ikki va undan ko'p belgi: {double} ta, mos kelishi {agreement}\n"
        "⚠️ Ko'rib chiqish kerak: {review}"
    ),
    "stats_member": "• {name}: yubordi {sent}, belgiladi {labelled}",
    "commands": [
        ("start", "Boshlash"),
        ("yordam", "Buyruqlar ro'yxati"),
        ("til", "Tilni almashtirish"),
        ("unut", "Yuborganlarimni o'chirish"),
    ],
    # the bot's profile while it collects: read before pressing Start (Telegram: 512 and 120 characters)
    "description": (
        "Toshkentdagi Inha universiteti (IUT) talabalarining o'quv loyihasi.\n\n"
        "Firibgarlik xabarlarini aniqlaydigan dasturni o'rgatish uchun xabarlar yig'amiz: "
        "firibgarlik xabarlari ham, oddiy xabarlar ham kerak. Telefon va karta raqamlari "
        "avtomatik yashiriladi, ismingiz saqlanmaydi."
    ),
    "short_description": "Firibgarlikni aniqlaydigan dastur uchun xabarlar yig'amiz. IUT talabalari loyihasi.",
}

RU = {
    "consent": (
        "👋 Здравствуйте!\n\n"
        "Этот бот собирает сообщения для учебного проекта студентов Университета Инха "
        "в Ташкенте (IUT). Цель — обучить программу, которая распознаёт мошеннические "
        "сообщения.\n\n"
        "📥 Сохраняется: текст присланного сообщения, его тип (мошенничество или обычное) "
        "и дата.\n"
        "🙈 Не сохраняется: ваше имя, ваш аккаунт и автор сообщения. Чтобы вы могли потом "
        "удалить присланное, хранится только зашифрованный код.\n"
        "🔒 Номера телефонов и карт, а также @имена скрываются автоматически, от ссылок "
        "остаётся только название сайта.\n"
        "🗑 В любой момент командой /forget можно удалить всё присланное и отозвать согласие.\n\n"
        "Не присылайте сообщения с чужими личными данными.\n\n"
        "Вы согласны, чтобы ваши сообщения сохранялись для этой цели?"
    ),
    "btn_agree": "✅ Да, согласие даю",
    "btn_decline": "❌ Нет",
    "agreed": (
        "Спасибо! ✅\n\n"
        "Теперь перешлите сюда сообщение или скопируйте его текст:\n"
        "• мошеннические сообщения — из SMS, Telegram и других мест;\n"
        "• обычные тоже нужны, особенно от банков, операторов связи и магазинов.\n\n"
        "После каждого сообщения я спрошу его тип.\n"
        "/help — список команд."
    ),
    "ready": "Готов. Перешлите сообщение или пришлите его текст. /help — команды.",
    "declined": "Понятно, ничего не сохраняется. Если передумаете, нажмите /start.",
    "need_consent": "Сначала нужно согласие. Нажмите /start.",
    "ask_label": "Что это за сообщение?",
    "ask_label_dup": "Такое сообщение у нас уже есть. Всё равно отметьте его тип:",
    "btn_scam": "🚨 Мошенничество",
    "btn_normal": "✅ Обычное",
    "btn_delete": "🗑 Удалить",
    "btn_back": "⬅️ Назад",
    "btn_change": "✏️ Изменить",
    "ask_type": "Какой это вид мошенничества?",
    "type_apk": "📦 Файл приложения (.apk)",
    "type_prize": "🎁 Выигрыш или подарок",
    "type_bank": "🏦 Поддельное сообщение банка",
    "type_state": "🏛 Поддельная выплата от государства",
    "type_job": "💼 Работа или инвестиции",
    "type_vote": "🗳 Ссылка «проголосуйте»",
    "type_money": "🙏 Просьба о деньгах",
    "type_other": "❓ Другое",
    "label_scam": "Мошенничество",
    "label_normal": "Обычное сообщение",
    "saved": "Сохранено ✅ {label}.\nСпасибо! Вы прислали сообщений: {count}.",
    "deleted": "Удалено 🗑",
    "unsupported": (
        "Пока я читаю только текст. Если это картинка или голосовое сообщение, "
        "пришлите его текст."
    ),
    "limit": "Сегодня вы прислали очень много сообщений. Продолжим завтра, спасибо!",
    "too_short": "Сообщение слишком короткое. Пришлите сообщение хотя бы из трёх слов.",
    "not_yours": "Эта кнопка не для вас.",
    "gone": "Сообщение не найдено.",
    "help": (
        "Перешлите сообщение или пришлите его текст — я спрошу его тип.\n\n"
        "/start — начало и согласие\n"
        "/forget — удалить присланное и отозвать согласие\n"
        "/lang — сменить язык (узбекский / русский)\n"
        "/help — этот список"
    ),
    "help_team": (
        "\n\nДля команды:\n"
        "/label — размечать сообщения, присланные другими\n"
        "/stats — отчёт\n"
        "/here — если отправить в группе, ежедневный отчёт будет приходить туда"
    ),
    "forget_confirm": (
        "Все присланные вами сообщения и отметки будут удалены, согласие отозвано. "
        "Продолжить?"
    ),
    "btn_forget": "Да, удалить",
    "btn_cancel": "Отмена",
    "forgot": "Всё удалено, согласие отозвано. Чтобы вернуться, нажмите /start.",
    "forget_cancelled": "Отменено, ничего не удалено.",
    "nothing_stored": "О вас ничего не сохранено.",
    "lang_set": "Язык: русский ✅",
    "team_ok": (
        "Вы в команде ✅\n"
        "В отчётах ваше имя будет показано как «{name}».\n\n"
        "/label — размечать сообщения\n"
        "/stats — отчёт\n"
        "Отправьте /here в группе команды, и ежедневный отчёт будет приходить туда."
    ),
    "team_bad": "Неверный код.",
    "team_usage": "Напишите так: /team КОД",
    "team_only": "Эта команда только для участников команды.",
    "queue_item": "📝 Разметка — в очереди {left}\n\n{text}",
    "queue_empty": "Пока размечать нечего 🎉",
    "btn_skip": "⏭ Пропустить",
    "btn_personal": "⚠️ Есть личные данные",
    "queue_skipped": "⏭ Пропущено",
    "queue_flagged": "⚠️ Отложено на проверку",
    "here_ok": "Ежедневный отчёт будет приходить в эту группу в {hour}:00 ✅",
    "here_private": "Отправьте эту команду в группе команды.",
    "stats": (
        "📊 Отчёт — {date}\n"
        "Уникальных сообщений: {total} (сегодня +{today})\n"
        "🚨 Мошенничество: {scam} / {scam_target}\n"
        "✅ Обычные: {normal} / {normal_target}\n"
        "❔ Без отметки: {unlabelled}\n"
        "⚖️ Спорные: {disputed}\n"
        "👥 Две и более отметки: {double}, совпадение {agreement}\n"
        "⚠️ Нужна проверка: {review}"
    ),
    "stats_member": "• {name}: прислал(а) {sent}, разметил(а) {labelled}",
    "commands": [
        ("start", "Начать"),
        ("help", "Список команд"),
        ("lang", "Сменить язык"),
        ("forget", "Удалить присланное"),
    ],
    "description": (
        "Учебный проект студентов Университета Инха в Ташкенте (IUT).\n\n"
        "Собираем сообщения, чтобы обучить программу распознавать мошенничество: нужны и "
        "мошеннические, и обычные сообщения. Номера телефонов и карт скрываются "
        "автоматически, ваше имя не сохраняется."
    ),
    "short_description": "Собираем сообщения для программы, которая распознаёт мошенничество. Проект студентов IUT.",
}

TEXTS = {"uz": UZ, "ru": RU}
