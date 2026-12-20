"""Everything the bot says when it answers: Uzbek (Latin and Cyrillic) and Russian.

An answer about a message is in the language of that message. Commands are
answered in the person's own language (/til changes it). A native speaker on
the team should read these once and fix the wording.
"""

from ..collect.texts import TEXTS as COLLECT

UZ = {
    # --- the answer about one message ---
    "head_scam": "🚨 Firibgarlikka o'xshaydi — {p}%",
    "head_unsure": "🤔 Aniq ayta olmayman — firibgarlik ehtimoli {p}%",
    "head_normal": "✅ Oddiy xabarga o'xshaydi — firibgarlik ehtimoli {p}%",
    "why": "Nega: {words}",
    "links": "Havola olib boradigan sayt: {sites}",
    "mismatch": "⚠️ Havolada yozilgan manzil bilan haqiqiy manzil bir xil emas.",
    "file": (
        "📦 Bu ilova fayli (.{ext}). Banklar va davlat idoralari chat orqali ilova "
        "yubormaydi. Uni o'rnatmang."
    ),
    "perms": "Fayl ichidan o'qildi. Bu ilova quyidagilarga ruxsat so'raydi:",
    "perms_none": "Fayl ichida xavfli ruxsatlar topilmadi. Bu ilova xavfsiz degani emas.",
    "perms_unread": "Faylning ichini o'qib bo'lmadi.",
    "perm_sms_read": "SMS xabarlaringizni o'qish (bank kodlari ham)",
    "perm_sms_send": "sizning nomingizdan SMS yuborish",
    "perm_screen": "ekranni boshqarish va siz uchun tugmalarni bosish",
    "perm_notifications": "bildirishnomalarni o'qish (kodlar ham)",
    "perm_overlay": "boshqa ilovalar ustidan soxta oyna chiqarish",
    "perm_install": "boshqa ilovalarni o'rnatish",
    "perm_contacts": "kontaktlaringizni o'qish",
    "perm_calls": "qo'ng'iroqlarni ko'rish yoki boshqarish",
    "perm_admin": "telefon ustidan to'liq nazorat",
    "advice_scam": (
        "Havolani ochmang, SMS kodini va karta raqamini hech kimga aytmang. Xabar "
        "tanishingizdan kelgan bo'lsa, avval o'ziga qo'ng'iroq qiling."
    ),
    "advice_unsure": "Shoshilmang. Rasmiy ilova yoki rasmiy telefon raqami orqali tekshirib ko'ring.",
    "advice_normal": "Baribir esda tuting: SMS kodini hech kimga aytmang.",
    "group_warn": "⚠️ Ehtiyot bo'ling: bu xabar firibgarlikka o'xshaydi ({p}%).",
    "sample_note": "⚠️ Bu sinov modeli: u o'ylab topilgan xabarlarda o'qitilgan. Javobiga tayanmang.",
    "stand_in_note": (
        "⚠️ Bu sinov modeli: u o'ylab topilgan xabarlar va ochiq to'plamlarda o'qitilgan, haqiqiy "
        "xabarlarda sinalmagan. Javobiga tayanmang."
    ),
    "cut_note": "Xabar juda uzun, faqat boshini tekshirdim.",
    "tag_URL": "havola",
    "tag_PHONE": "telefon raqami",
    "tag_CARD": "karta raqami",
    "tag_ACCOUNT": "hisob raqami",
    "tag_PINFL": "JShShIR",
    "tag_PASSPORT": "pasport raqami",
    "tag_EMAIL": "e-pochta",
    "tag_USER": "@nom",
    "tag_FILE": ".{ext} fayl",
    "tag_LINK_MISMATCH": "yashirin manzil",
    # --- when there is no answer ---
    "only_text": "Hozircha faqat matnni o'qiy olaman. Rasmda bo'lsa, matnini yozib yuboring.",
    "voice_later": "🎙 Ovozli xabarlarni hali tekshira olmayman. Matnini yozib yuboring.",
    # --- voice messages, when a speech-to-text model is installed ---
    "voice_wait": "🎧 Tinglayapman…",
    "voice_heard": "🎙 Eshitganim ({seconds} soniya):",
    "voice_note": (
        "ℹ️ Ovozni matnga tayyor ochiq model aylantirdi, u so'zlarni xato eshitishi mumkin. "
        "Matn noto'g'ri bo'lsa, xabarni yozib yuboring."
    ),
    "voice_long": "🎙 {seconds} soniyadan uzun ovozli xabarni tekshira olmayman. Matnini yozib yuboring.",
    "voice_empty": "🎙 Bu xabarda so'z eshitmadim. Matnini yozib yuboring.",
    "voice_failed": "🎙 Ovozli xabarni o'qib bo'lmadi. Matnini yozib yuboring.",
    # the reused speech model was measured on Uzbek and got most words wrong: the words are judged all
    # the same (the team's choice, 12 Dec 2026), and this line stands under the answer
    "voice_weak": (
        "ℹ️ Ovozni matnga tayyor ochiq model aylantirdi. U o'zbekcha so'zlarni ko'p xato yozadi, "
        "shuning uchun bu javob taxminiy. Aniq javob uchun xabar matnini yozib yuboring."
    ),
    "voice_rough_uz": (
        "O'zbekcha ovozli xabarga javobim taxminiy: tayyor model o'zbek nutqini yomon eshitadi."
    ),
    "voice_busy": "🎙 Hozir boshqa ovozli xabarlarni tinglayapman. Bir daqiqadan so'ng qayta yuboring.",
    "start_voice": "🎙 Ovozli xabarlarni ham tekshiraman ({seconds} soniyagacha).",
    # --- pictures, when the system has a text reader (scamdet/picture.py) ---
    "start_picture": "🖼 Skrinshot yuborsangiz, undagi matnni o'qib tekshiraman.",
    "picture_wait": "🖼 Rasmdagi matnni o'qiyapman…",
    "picture_read": "🖼 Rasmdan o'qiganim:",
    "picture_note": (
        "ℹ️ Rasmdagi matnni tayyor, biz yozmagan vosita o'qidi, u harflarni xato o'qishi mumkin. "
        "Matn noto'g'ri bo'lsa, xabarni yozib yuboring."
    ),
    "picture_empty": "🖼 Bu rasmda matn topmadim. Xabar matnini yozib yuboring.",
    "picture_failed": "🖼 Rasmni o'qib bo'lmadi. Xabar matnini yozib yuboring.",
    "picture_big": "🖼 Rasm juda katta. Uni oddiy rasm qilib yuboring yoki matnini yozib yuboring.",
    "picture_busy": "🖼 Hozir boshqa rasmlarni o'qiyapman. Bir daqiqadan so'ng qayta yuboring.",
    "too_short": "Bu juda qisqa, xulosa chiqarib bo'lmaydi. Xabarni to'liq yuboring.",
    "other_language": "Men faqat o'zbek va rus tilidagi xabarlarni tekshira olaman.",
    "unknown_words": "Bu xabardagi so'zlarni deyarli bilmayman, shuning uchun xulosa bera olmayman.",
    "check_usage": "Tekshirmoqchi bo'lgan xabarga javoban /tekshir deb yozing.",
    # --- the person's own answer ---
    "fb_ask": "Aslida bu qanday xabar? Javobingiz modelni o'rgatishga yordam beradi.",
    "fb_saved": "Rahmat! Saqlandi ✅ {label}",
    "fb_gone": "Asl xabar topilmadi. Uni qayta yuboring.",
    "fb_declined": "Tushunarli, hech narsa saqlanmadi.",
    # --- general ---
    "start": (
        "👋 Assalomu alaykum! Men xabar firibgarlikka o'xshaydimi, shuni tekshiraman.\n\n"
        "📩 Shubhali xabarni shu yerga forward qiling yoki matnini yuboring.\n"
        "👥 Guruhga qo'shsangiz, firibgarlik xabarlari haqida ogohlantiraman.\n"
        "🔒 Xabarlaringizni saqlamayman.\n\n"
        "Men Toshkentdagi Inha universiteti (IUT) talabalarining o'quv loyihasiman va xato "
        "qilishim mumkin.\n/yordam — qanday ishlataman"
    ),
    "help": (
        "Qanday ishlataman?\n"
        "• Shaxsiy chatda: shubhali xabarni forward qiling yoki matnini yuboring. Faylni "
        "(.apk) ham yuborsangiz bo'ladi.\n"
        "• Guruhda: meni admin qiling, shunda shubhali xabarlarga o'zim javob yozaman. "
        "Biror xabarni tekshirish uchun unga javoban /tekshir deb yozing.\n\n"
        "Buyruqlar:\n"
        "/qanday — xabarga javoban yozing: model uni qanday o'qiganini ko'rsataman\n"
        "/model — model haqida: nimada o'qitilgan va qanchalik aniq\n"
        "/til — tilni almashtirish (o'zbekcha / ruscha)\n"
        "/unut — yuborganlarimni o'chirish va rozilikni bekor qilish"
    ),
    "help_reads": "Matn, havola va fayllarni tushunaman. Ovozli xabar va rasmlar — keyingi bosqichda.",
    "help_reads_voice": (
        "Matn, havola, fayl va ovozli xabarlarni ({seconds} soniyagacha) tushunaman. "
        "Rasmlar — keyingi bosqichda."
    ),
    "help_reads_picture": (
        "Matn, havola, fayl va rasmdagi matnni (skrinshot) tushunaman. "
        "Ovozli xabarlar — keyingi bosqichda."
    ),
    "help_reads_all": (
        "Matn, havola, fayl, ovozli xabar ({seconds} soniyagacha) va rasmdagi matnni (skrinshot) "
        "tushunaman."
    ),
    "help_guest": "\n• Istalgan chatda: shubhali xabarga javob yozib, ichida @{bot} deb yozing.",
    "group_intro": (
        "👋 Salom! Men firibgarlik xabarlarini aniqlashga yordam beraman.\n"
        "• Ishonchim juda yuqori bo'lgandagina ogohlantirish yozaman.\n"
        "• Hech narsani saqlamayman.\n"
        "• Barcha xabarlarni ko'rishim uchun meni admin qiling.\n"
        "• Biror xabarni tekshirish uchun unga javoban /tekshir deb yozing."
    ),
    "guest_title": "Xabarni tekshirish natijasi",
    "commands_private": [
        ("start", "Boshlash"),
        ("yordam", "Qanday ishlataman"),
        ("qanday", "Xabarga javoban: model uni qanday o'qidi"),
        ("model", "Model haqida"),
        ("til", "Tilni almashtirish"),
        ("unut", "Yuborganlarimni o'chirish"),
    ],
    "commands_group": [
        ("tekshir", "Javob berilgan xabarni tekshirish"),
        ("qanday", "Javob berilgan xabarni model qanday o'qidi"),
    ],
    # --- the kind of scam: named by the second model, advice that fits ---
    "kind_line": "Turi: {kind}",
    "advice_apk": (
        "Faylni ochmang va o'rnatmang: bunday ilova SMS kodlaringizni o'qib, kartadagi pulni "
        "yechib olishi mumkin. O'rnatib qo'ygan bo'lsangiz — internetni o'chiring, ilovani "
        "o'chirib tashlang va bankingizga qo'ng'iroq qilib kartani bloklating."
    ),
    "advice_prize": (
        "Haqiqiy yutuq uchun karta kodi ham, oldindan to'lov ham so'ralmaydi. Karta raqami, "
        "amal qilish muddati va SMS kodini hech kimga bermang."
    ),
    "advice_bank": (
        "Bank xodimi hech qachon SMS kodi, PIN yoki CVV so'ramaydi. Xabardagi raqamga emas, "
        "kartangiz orqasida yozilgan raqamga o'zingiz qo'ng'iroq qiling."
    ),
    "advice_state": (
        "Davlat to'lovlari Telegram yoki SMS dagi havola orqali berilmaydi. Havolaga karta "
        "ma'lumotlarini kiritmang, faqat rasmiy manbadan tekshiring."
    ),
    "advice_job": (
        "Tez va oson daromad va'dasi, oldindan to'lov yoki «investitsiya» so'rash — "
        "firibgarlik belgisi. Pul o'tkazmang va karta ma'lumotlarini bermang."
    ),
    "advice_vote": (
        "«Ovoz bering» havolasi Telegram akkauntingizni o'g'irlash uchun bo'lishi mumkin. "
        "Telegram yuborgan kodni hech qayerga kiritmang va hech kimga aytmang."
    ),
    "advice_money": (
        "Pul yuborishdan oldin shu odamning o'ziga qo'ng'iroq qiling: uning akkaunti "
        "o'g'irlangan bo'lishi mumkin."
    ),
    # --- "how did you decide?" ---
    "btn_how": "🔍 Qanday aniqladim?",
    "how_title": "🔍 Model bu xabarni qanday o'qidi",
    "how_usage": "Xabarga javoban /qanday deb yozing — model uni qanday o'qiganini ko'rsataman.",
    "step_mask": "Shaxsiy ma'lumot va havolalar yashirildi",
    "step_links": "Havoladan faqat turi va oxiri qoldi",
    "step_apostrophes": "Tutuq belgilari bir xil qilindi",
    "step_lower": "Kichik harflarga o'tkazildi",
    "step_tricks": "So'zni yashirish usullari ochildi",
    "step_latin": "Kirill harflari lotinchaga o'tkazildi",
    "step_digits": "Har bir raqam 0 ga almashtirildi",
    "step_spaces": "Ortiqcha bo'shliqlar olib tashlandi",
    "how_model": (
        "Model oxirgi matndagi so'zlarni (yoki harf bo'laklarini) sanaydi va har biriga "
        "o'qitishda topgan vaznini qo'shadi."
    ),
    "how_votes": (
        "Uch model ovoz berdi: Naive Bayes {nb}%, logistik regressiya {lr}%, neyron tarmoq "
        "{nn}%. Javob — ularning o'rtachasi."
    ),
    "how_words": "Eng ko'p ta'sir qilgan so'zlar: {words}",
    "how_none": "Firibgarlik tomonga tortadigan so'z topilmadi.",
    "how_score": (
        "Natija: firibgarlik ehtimoli {p}%. {scam}% dan boshlab «firibgarlik», {unsure}% dan "
        "boshlab «aniq emas» deyman."
    ),
    # --- the model card ---
    "model_title": "🧠 Model haqida",
    "model_kind": "Turi: {kind}.",
    "model_nb": "Naive Bayes",
    "model_lr": "logistik regressiya",
    "model_nn": "bir yashirin qatlamli neyron tarmoq",
    "model_mix": "uchta modelning ovozi (Naive Bayes, logistik regressiya, neyron tarmoq)",
    "model_own": (
        "Model noldan yozilgan (Python va NumPy): tayyor model ham, tashqi sun'iy intellekt "
        "xizmati ham ishlatilmaydi. Hammasi shu kompyuterning o'zida ishlaydi."
    ),
    # with voice messages on, one ready-made model is used, and the card says so
    "model_own_voice": (
        "Firibgarlikni aniqlaydigan model noldan yozilgan (Python va NumPy). Tashqi sun'iy "
        "intellekt xizmati ishlatilmaydi, hammasi shu kompyuterning o'zida ishlaydi."
    ),
    "model_voice": (
        "🎙 Ovozli xabardagi so'zlarni matnga tayyor, biz yozmagan model aylantiradi: {name}. "
        "Matn firibgarlikmi yoki yo'qmi — buni baribir o'z modelimiz hal qiladi."
    ),
    "model_picture": (
        "🖼 Rasmdagi matnni tayyor, biz yozmagan vosita o'qiydi: {name}. "
        "Matn firibgarlikmi yoki yo'qmi — buni baribir o'z modelimiz hal qiladi."
    ),
    "model_data": "O'qitilgan: {date}. O'quv xabarlari: {own} ta.",
    "model_public": "Bundan tashqari boshqalar tuzgan ochiq to'plamlardan {public} ta xabar.",
    "model_test": (
        "Sinov (model ko'rmagan {n} ta xabar): «firibgarlik» deganlarining {precision}% i "
        "to'g'ri chiqdi, firibgarlik xabarlarining {recall}% ini topdi."
    ),
    "model_kinds": "Firibgarlik turini ikkinchi model aytadi: sinovda {held} tadan {right} tasi to'g'ri.",
    "model_lines": (
        "Chegaralar: {scam}% dan «firibgarlik», {unsure}% dan «aniq emas»; guruhda {group}% "
        "dan boshlab ogohlantiraman."
    ),
    # --- general ---
    "error": "Kechirasiz, xatolik yuz berdi. Birozdan so'ng qayta urinib ko'ring.",
    "join_agreed": (
        "Rahmat, rozilik qabul qilindi ✅ Jamoaga qo'shilish uchun /team buyrug'ini kod bilan "
        "yana bir marta yuboring."
    ),
    "join_declined": "Tushunarli, hech narsa saqlanmaydi.",
    "description": (
        "Shubhali xabarni yuboring — firibgarlikka o'xshaydimi, shuni aytaman va sababini "
        "ko'rsataman. O'zbek va rus tillarida.\n\nToshkentdagi Inha universiteti (IUT) "
        "talabalarining o'quv loyihasi. Xato qilishim mumkin."
    ),
    "short_description": "Xabar firibgarlikka o'xshaydimi — tekshirib beraman. IUT talabalari loyihasi.",
}

UZ_CYRL = {
    "head_scam": "🚨 Фирибгарликка ўхшайди — {p}%",
    "head_unsure": "🤔 Аниқ айта олмайман — фирибгарлик эҳтимоли {p}%",
    "head_normal": "✅ Оддий хабарга ўхшайди — фирибгарлик эҳтимоли {p}%",
    "why": "Нега: {words}",
    "links": "Ҳавола олиб борадиган сайт: {sites}",
    "mismatch": "⚠️ Ҳаволада ёзилган манзил билан ҳақиқий манзил бир хил эмас.",
    "file": (
        "📦 Бу илова файли (.{ext}). Банклар ва давлат идоралари чат орқали илова "
        "юбормайди. Уни ўрнатманг."
    ),
    "perms": "Файл ичидан ўқилди. Бу илова қуйидагиларга рухсат сўрайди:",
    "perms_none": "Файл ичида хавфли рухсатлар топилмади. Бу илова хавфсиз дегани эмас.",
    "perms_unread": "Файлнинг ичини ўқиб бўлмади.",
    "perm_sms_read": "SMS хабарларингизни ўқиш (банк кодлари ҳам)",
    "perm_sms_send": "сизнинг номингиздан SMS юбориш",
    "perm_screen": "экранни бошқариш ва сиз учун тугмаларни босиш",
    "perm_notifications": "билдиришномаларни ўқиш (кодлар ҳам)",
    "perm_overlay": "бошқа иловалар устидан сохта ойна чиқариш",
    "perm_install": "бошқа иловаларни ўрнатиш",
    "perm_contacts": "контактларингизни ўқиш",
    "perm_calls": "қўнғироқларни кўриш ёки бошқариш",
    "perm_admin": "телефон устидан тўлиқ назорат",
    "advice_scam": (
        "Ҳаволани очманг, SMS кодини ва карта рақамини ҳеч кимга айтманг. Хабар "
        "танишингиздан келган бўлса, аввал ўзига қўнғироқ қилинг."
    ),
    "advice_unsure": "Шошилманг. Расмий илова ёки расмий телефон рақами орқали текшириб кўринг.",
    "advice_normal": "Барибир эсда тутинг: SMS кодини ҳеч кимга айтманг.",
    "group_warn": "⚠️ Эҳтиёт бўлинг: бу хабар фирибгарликка ўхшайди ({p}%).",
    "picture_read": "🖼 Расмдан ўқиганим:",
    "picture_note": (
        "ℹ️ Расмдаги матнни тайёр, биз ёзмаган восита ўқиди, у ҳарфларни хато ўқиши мумкин. "
        "Матн нотўғри бўлса, хабарни ёзиб юборинг."
    ),
    "sample_note": "⚠️ Бу синов модели: у ўйлаб топилган хабарларда ўқитилган. Жавобига таянманг.",
    "stand_in_note": (
        "⚠️ Бу синов модели: у ўйлаб топилган хабарлар ва очиқ тўпламларда ўқитилган, ҳақиқий "
        "хабарларда синалмаган. Жавобига таянманг."
    ),
    "cut_note": "Хабар жуда узун, фақат бошини текширдим.",
    "tag_URL": "ҳавола",
    "tag_PHONE": "телефон рақами",
    "tag_CARD": "карта рақами",
    "tag_ACCOUNT": "ҳисоб рақами",
    "tag_PINFL": "ЖШШИР",
    "tag_PASSPORT": "паспорт рақами",
    "tag_EMAIL": "э-почта",
    "tag_USER": "@ном",
    "tag_FILE": ".{ext} файл",
    "tag_LINK_MISMATCH": "яширин манзил",
    "unknown_words": "Бу хабардаги сўзларни деярли билмайман, шунинг учун хулоса бера олмайман.",
    "too_short": "Бу жуда қисқа, хулоса чиқариб бўлмайди. Хабарни тўлиқ юборинг.",
    "kind_line": "Тури: {kind}",
    "type_apk": "📦 Илова файли (.apk)",
    "type_prize": "🎁 Ютуқ ёки совға",
    "type_bank": "🏦 Сохта банк хабари",
    "type_state": "🏛 Сохта давлат тўлови",
    "type_job": "💼 Иш ёки инвестиция",
    "type_vote": "🗳 «Овоз беринг» ҳаволаси",
    "type_money": "🙏 Пул сўраш",
    "type_other": "❓ Бошқа",
    "advice_apk": (
        "Файлни очманг ва ўрнатманг: бундай илова SMS кодларингизни ўқиб, картадаги пулни "
        "ечиб олиши мумкин. Ўрнатиб қўйган бўлсангиз — интернетни ўчиринг, иловани ўчириб "
        "ташланг ва банкингизга қўнғироқ қилиб картани блоклатинг."
    ),
    "advice_prize": (
        "Ҳақиқий ютуқ учун карта коди ҳам, олдиндан тўлов ҳам сўралмайди. Карта рақами, "
        "амал қилиш муддати ва SMS кодини ҳеч кимга берманг."
    ),
    "advice_bank": (
        "Банк ходими ҳеч қачон SMS коди, PIN ёки CVV сўрамайди. Хабардаги рақамга эмас, "
        "картангиз орқасида ёзилган рақамга ўзингиз қўнғироқ қилинг."
    ),
    "advice_state": (
        "Давлат тўловлари Telegram ёки SMS даги ҳавола орқали берилмайди. Ҳаволага карта "
        "маълумотларини киритманг, фақат расмий манбадан текширинг."
    ),
    "advice_job": (
        "Тез ва осон даромад ваъдаси, олдиндан тўлов ёки «инвестиция» сўраш — фирибгарлик "
        "белгиси. Пул ўтказманг ва карта маълумотларини берманг."
    ),
    "advice_vote": (
        "«Овоз беринг» ҳаволаси Telegram аккаунтингизни ўғирлаш учун бўлиши мумкин. "
        "Telegram юборган кодни ҳеч қаерга киритманг ва ҳеч кимга айтманг."
    ),
    "advice_money": (
        "Пул юборишдан олдин шу одамнинг ўзига қўнғироқ қилинг: унинг аккаунти ўғирланган "
        "бўлиши мумкин."
    ),
    "btn_how": "🔍 Қандай аниқладим?",
    "how_title": "🔍 Модель бу хабарни қандай ўқиди",
    "step_mask": "Шахсий маълумот ва ҳаволалар яширилди",
    "step_links": "Ҳаволадан фақат тури ва охири қолди",
    "step_apostrophes": "Тутуқ белгилари бир хил қилинди",
    "step_lower": "Кичик ҳарфларга ўтказилди",
    "step_tricks": "Сўзни яшириш усуллари очилди",
    "step_latin": "Кирилл ҳарфлари лотинчага ўтказилди",
    "step_digits": "Ҳар бир рақам 0 га алмаштирилди",
    "step_spaces": "Ортиқча бўшлиқлар олиб ташланди",
    "how_model": (
        "Модель охирги матндаги сўзларни (ёки ҳарф бўлакларини) санайди ва ҳар бирига "
        "ўқитишда топган вазнини қўшади."
    ),
    "how_votes": (
        "Уч модель овоз берди: Naive Bayes {nb}%, логистик регрессия {lr}%, нейрон тармоқ "
        "{nn}%. Жавоб — уларнинг ўртачаси."
    ),
    "how_words": "Энг кўп таъсир қилган сўзлар: {words}",
    "how_none": "Фирибгарлик томонга тортадиган сўз топилмади.",
    "how_score": (
        "Натижа: фирибгарлик эҳтимоли {p}%. {scam}% дан бошлаб «фирибгарлик», {unsure}% дан "
        "бошлаб «аниқ эмас» дейман."
    ),
}

RU = {
    "head_scam": "🚨 Похоже на мошенничество — {p}%",
    "head_unsure": "🤔 Не уверен — вероятность мошенничества {p}%",
    "head_normal": "✅ Похоже на обычное сообщение — вероятность мошенничества {p}%",
    "why": "Почему: {words}",
    "links": "Ссылка ведёт на сайт: {sites}",
    "mismatch": "⚠️ Адрес, написанный в ссылке, не совпадает с настоящим.",
    "file": (
        "📦 Это файл приложения (.{ext}). Банки и госорганы не присылают приложения "
        "в чате. Не устанавливайте его."
    ),
    "perms": "Прочитано из файла. Это приложение просит разрешения:",
    "perms_none": "Опасных разрешений в файле не найдено. Это не значит, что приложение безопасно.",
    "perms_unread": "Не удалось прочитать содержимое файла.",
    "perm_sms_read": "читать ваши SMS, включая коды банка",
    "perm_sms_send": "отправлять SMS от вашего имени",
    "perm_screen": "управлять экраном и нажимать кнопки за вас",
    "perm_notifications": "читать уведомления, включая коды",
    "perm_overlay": "показывать поддельные окна поверх других приложений",
    "perm_install": "устанавливать другие приложения",
    "perm_contacts": "читать ваши контакты",
    "perm_calls": "видеть звонки или управлять ими",
    "perm_admin": "полный контроль над телефоном",
    "advice_scam": (
        "Не открывайте ссылку, никому не сообщайте код из SMS и номер карты. Если "
        "сообщение пришло от знакомого, сначала позвоните ему."
    ),
    "advice_unsure": "Не спешите. Проверьте через официальное приложение или официальный номер телефона.",
    "advice_normal": "Всё равно помните: никому не сообщайте код из SMS.",
    "group_warn": "⚠️ Осторожно: это сообщение похоже на мошенничество ({p}%).",
    "sample_note": "⚠️ Это тестовая модель: она обучена на придуманных сообщениях. Не полагайтесь на её ответ.",
    "stand_in_note": (
        "⚠️ Это тестовая модель: она обучена на придуманных сообщениях и открытых наборах, а на "
        "настоящих сообщениях не проверена. Не полагайтесь на её ответ."
    ),
    "cut_note": "Сообщение очень длинное, я проверил только начало.",
    "tag_URL": "ссылка",
    "tag_PHONE": "номер телефона",
    "tag_CARD": "номер карты",
    "tag_ACCOUNT": "номер счёта",
    "tag_PINFL": "ПИНФЛ",
    "tag_PASSPORT": "номер паспорта",
    "tag_EMAIL": "e-mail",
    "tag_USER": "@имя",
    "tag_FILE": "файл .{ext}",
    "tag_LINK_MISMATCH": "скрытый адрес",
    "only_text": "Пока я читаю только текст. Если это картинка, пришлите её текст.",
    "voice_later": "🎙 Голосовые сообщения я пока не проверяю. Пришлите текст.",
    "voice_wait": "🎧 Слушаю…",
    "voice_heard": "🎙 Я услышал ({seconds} с):",
    "voice_note": (
        "ℹ️ Речь в текст перевела готовая открытая модель, она может ошибаться в словах. "
        "Если текст неверный, пришлите сообщение текстом."
    ),
    "voice_long": "🎙 Голосовые сообщения длиннее {seconds} секунд я не проверяю. Пришлите текст.",
    "voice_empty": "🎙 В этом сообщении я не услышал слов. Пришлите текст.",
    "voice_failed": "🎙 Не удалось прочитать голосовое сообщение. Пришлите текст.",
    "voice_weak": (
        "ℹ️ Речь в текст перевела готовая открытая модель. Узбекские слова она записывает с большим "
        "числом ошибок, поэтому этот ответ приблизительный. Для точного ответа пришлите текст."
    ),
    "voice_rough_uz": "Ответ на узбекскую речь приблизительный: готовая модель слышит её плохо.",
    "voice_busy": "🎙 Сейчас я слушаю другие голосовые сообщения. Пришлите ещё раз через минуту.",
    "start_voice": "🎙 Голосовые сообщения тоже проверяю (до {seconds} секунд).",
    "start_picture": "🖼 Пришлите скриншот: прочитаю текст на нём и проверю.",
    "picture_wait": "🖼 Читаю текст на картинке…",
    "picture_read": "🖼 Я прочитал на картинке:",
    "picture_note": (
        "ℹ️ Текст на картинке прочитал готовый, не наш инструмент, он может ошибаться в буквах. "
        "Если текст неверный, пришлите сообщение текстом."
    ),
    "picture_empty": "🖼 На этой картинке я не нашёл текста. Пришлите текст сообщения.",
    "picture_failed": "🖼 Не удалось прочитать картинку. Пришлите текст сообщения.",
    "picture_big": "🖼 Картинка слишком большая. Пришлите её как обычное фото или пришлите текст.",
    "picture_busy": "🖼 Сейчас я читаю другие картинки. Пришлите ещё раз через минуту.",
    "too_short": "Слишком коротко, чтобы судить. Пришлите сообщение целиком.",
    "other_language": "Я проверяю только сообщения на узбекском и русском.",
    "unknown_words": "Я почти не знаю слов из этого сообщения, поэтому не могу судить.",
    "check_usage": "Напишите /check в ответ на сообщение, которое нужно проверить.",
    "fb_ask": "Что это за сообщение на самом деле? Ваш ответ поможет обучить модель.",
    "fb_saved": "Спасибо! Сохранено ✅ {label}",
    "fb_gone": "Исходное сообщение не найдено. Пришлите его ещё раз.",
    "fb_declined": "Понятно, ничего не сохранено.",
    "start": (
        "👋 Здравствуйте! Я проверяю, похоже ли сообщение на мошенничество.\n\n"
        "📩 Перешлите сюда подозрительное сообщение или пришлите его текст.\n"
        "👥 Если добавить меня в группу, я буду предупреждать о мошеннических сообщениях.\n"
        "🔒 Я не сохраняю ваши сообщения.\n\n"
        "Я учебный проект студентов Университета Инха в Ташкенте (IUT) и могу ошибаться.\n"
        "/help — как пользоваться"
    ),
    "help": (
        "Как пользоваться?\n"
        "• В личном чате: перешлите подозрительное сообщение или пришлите его текст. Можно "
        "прислать и файл (.apk).\n"
        "• В группе: сделайте меня администратором, и я сам отвечу на подозрительные "
        "сообщения. Чтобы проверить сообщение, напишите /check в ответ на него.\n\n"
        "Команды:\n"
        "/how — напишите в ответ на сообщение: покажу, как модель его прочитала\n"
        "/model — о модели: на чём обучена и насколько точна\n"
        "/lang — сменить язык (узбекский / русский)\n"
        "/forget — удалить всё, что я прислал, и отозвать согласие"
    ),
    "help_reads": "Я понимаю текст, ссылки и файлы. Голосовые сообщения и картинки — на следующем этапе.",
    "help_reads_voice": (
        "Я понимаю текст, ссылки, файлы и голосовые сообщения (до {seconds} секунд). "
        "Картинки — на следующем этапе."
    ),
    "help_reads_picture": (
        "Я понимаю текст, ссылки, файлы и текст на картинке (скриншот). "
        "Голосовые сообщения — на следующем этапе."
    ),
    "help_reads_all": (
        "Я понимаю текст, ссылки, файлы, голосовые сообщения (до {seconds} секунд) и текст на "
        "картинке (скриншот)."
    ),
    "help_guest": "\n• В любом чате: ответьте на подозрительное сообщение и напишите в ответе @{bot}.",
    "group_intro": (
        "👋 Здравствуйте! Я помогаю замечать мошеннические сообщения.\n"
        "• Пишу предупреждение, только когда уверен почти полностью.\n"
        "• Ничего не сохраняю.\n"
        "• Чтобы я видел все сообщения, сделайте меня администратором.\n"
        "• Чтобы проверить сообщение, напишите /check в ответ на него."
    ),
    "guest_title": "Результат проверки",
    "commands_private": [
        ("start", "Начать"),
        ("help", "Как пользоваться"),
        ("how", "В ответ на сообщение: как модель его прочитала"),
        ("model", "О модели"),
        ("lang", "Сменить язык"),
        ("forget", "Удалить всё, что я прислал"),
    ],
    "commands_group": [
        ("check", "Проверить сообщение, на которое вы ответили"),
        ("how", "Как модель прочитала сообщение, на которое вы ответили"),
    ],
    "kind_line": "Вид: {kind}",
    "advice_apk": (
        "Не открывайте и не устанавливайте файл: такое приложение может читать ваши SMS-коды "
        "и списать деньги с карты. Если уже установили — отключите интернет, удалите "
        "приложение и позвоните в свой банк, чтобы заблокировать карту."
    ),
    "advice_prize": (
        "Для настоящего выигрыша не просят ни код карты, ни предоплату. Никому не сообщайте "
        "номер карты, срок её действия и код из SMS."
    ),
    "advice_bank": (
        "Сотрудник банка никогда не спрашивает код из SMS, PIN или CVV. Позвоните сами по "
        "номеру на обороте вашей карты, а не по номеру из сообщения."
    ),
    "advice_state": (
        "Государственные выплаты не оформляют по ссылке из Telegram или SMS. Не вводите "
        "данные карты по ссылке, проверяйте только в официальном источнике."
    ),
    "advice_job": (
        "Обещание быстрого и лёгкого заработка, предоплата или «инвестиция» — признаки "
        "мошенничества. Не переводите деньги и не сообщайте данные карты."
    ),
    "advice_vote": (
        "Ссылка «проголосуйте» может быть нужна, чтобы украсть ваш аккаунт Telegram. Никуда "
        "не вводите и никому не сообщайте код, который прислал Telegram."
    ),
    "advice_money": (
        "Прежде чем отправлять деньги, позвоните этому человеку сами: его аккаунт могли "
        "взломать."
    ),
    "btn_how": "🔍 Как я это определил?",
    "how_title": "🔍 Как модель прочитала это сообщение",
    "how_usage": "Напишите /how в ответ на сообщение — покажу, как модель его прочитала.",
    "step_mask": "Личные данные и ссылки скрыты",
    "step_links": "От ссылки остались только тип и окончание",
    "step_apostrophes": "Апострофы приведены к одному виду",
    "step_lower": "Все буквы стали строчными",
    "step_tricks": "Раскрыты уловки, которыми прячут слова",
    "step_latin": "Кириллица переведена в латиницу",
    "step_digits": "Каждая цифра заменена на 0",
    "step_spaces": "Убраны лишние пробелы",
    "how_model": (
        "Модель считает слова (или буквенные кусочки) последнего текста и складывает веса, "
        "которые нашла для них при обучении."
    ),
    "how_votes": (
        "Голосовали три модели: Naive Bayes {nb}%, логистическая регрессия {lr}%, нейросеть "
        "{nn}%. Ответ — их среднее."
    ),
    "how_words": "Сильнее всего повлияли слова: {words}",
    "how_none": "Слов, которые тянут в сторону мошенничества, не найдено.",
    "how_score": (
        "Итог: вероятность мошенничества {p}%. От {scam}% я говорю «мошенничество», от "
        "{unsure}% — «не уверен»."
    ),
    "model_title": "🧠 О модели",
    "model_kind": "Вид: {kind}.",
    "model_nb": "Naive Bayes",
    "model_lr": "логистическая регрессия",
    "model_nn": "нейронная сеть с одним скрытым слоем",
    "model_mix": "голосование трёх моделей (Naive Bayes, логистическая регрессия, нейросеть)",
    "model_own": (
        "Модель написана с нуля (Python и NumPy): без готовых моделей и без внешних "
        "ИИ-сервисов. Всё работает на этом же компьютере."
    ),
    "model_own_voice": (
        "Модель, которая распознаёт мошенничество, написана с нуля (Python и NumPy). Внешние "
        "ИИ-сервисы не используются, всё работает на этом же компьютере."
    ),
    "model_voice": (
        "🎙 Слова голосового сообщения в текст переводит готовая, не наша модель: {name}. "
        "Мошенничество это или нет, по-прежнему решает наша собственная модель."
    ),
    "model_picture": (
        "🖼 Текст на картинке читает готовый, не наш инструмент: {name}. "
        "Мошенничество это или нет, по-прежнему решает наша собственная модель."
    ),
    "model_data": "Обучена: {date}. Обучающих сообщений: {own}.",
    "model_public": "Кроме того, {public} сообщений из открытых наборов, собранных другими людьми.",
    "model_test": (
        "Проверка ({n} сообщений, которых модель не видела): из названных «мошенничеством» "
        "верны {precision}%, найдено {recall}% мошеннических сообщений."
    ),
    "model_kinds": "Вид мошенничества называет вторая модель: на проверке верно {right} из {held}.",
    "model_lines": (
        "Пороги: от {scam}% — «мошенничество», от {unsure}% — «не уверен»; в группе "
        "предупреждаю от {group}%."
    ),
    "error": "Извините, произошла ошибка. Попробуйте ещё раз чуть позже.",
    "join_agreed": (
        "Спасибо, согласие принято ✅ Чтобы войти в команду, отправьте /team с кодом ещё раз."
    ),
    "join_declined": "Понятно, ничего не сохраняется.",
    "description": (
        "Пришлите подозрительное сообщение — скажу, похоже ли оно на мошенничество, и покажу "
        "почему. На узбекском и русском.\n\nУчебный проект студентов Университета Инха в "
        "Ташкенте (IUT). Я могу ошибаться."
    ),
    "short_description": "Проверяю, похоже ли сообщение на мошенничество. Проект студентов IUT.",
}


def _with_collect(own: dict, lang: str) -> dict:
    """The consent text, the label buttons, the scam types and the team's commands come from collecting."""
    return {**COLLECT[lang], **own}


TEXTS = {
    "uz": _with_collect(UZ, "uz"),
    "uz_cyrl": _with_collect({**UZ, **UZ_CYRL}, "uz"),
    "ru": _with_collect(RU, "ru"),
}
