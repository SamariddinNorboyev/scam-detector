# Cleaning, step by step

Each table shows one message after every step that changed it. The six messages below are made up, because real ones are stored only after masking.

| Step | What it does | Text |
|---|---|---|
| original | As it was sent | Tabriklaymiz! SIZ 5 000 000 so‘m yutdingiz. Kartangizni yuboring: +998 90 123 45 67 https://yutuq-uz.top/claim?id=77 |
| mask | Personal data and links become tags | Tabriklaymiz! SIZ 5 000 000 so‘m yutdingiz. Kartangizni yuboring: <PHONE> <URL:yutuq-uz.top> |
| links | A link keeps only its ending | Tabriklaymiz! SIZ 5 000 000 so‘m yutdingiz. Kartangizni yuboring: <PHONE> <URL> <TLD:top> |
| apostrophes | All apostrophe signs become one | Tabriklaymiz! SIZ 5 000 000 so'm yutdingiz. Kartangizni yuboring: <PHONE> <URL> <TLD:top> |
| lower | Small letters | tabriklaymiz! siz 5 000 000 so'm yutdingiz. kartangizni yuboring: <PHONE> <URL> <TLD:top> |
| digits | Every digit becomes 0 | tabriklaymiz! siz 0 000 000 so'm yutdingiz. kartangizni yuboring: <PHONE> <URL> <TLD:top> |

| Step | What it does | Text |
|---|---|---|
| original | As it was sent | Ҳурматли мижоз, картангиз 8600 1234 5678 9012 блокланди. Ҳаволага киринг: karta-himoya.xyz |
| mask | Personal data and links become tags | Ҳурматли мижоз, картангиз <CARD> блокланди. Ҳаволага киринг: <URL:karta-himoya.xyz> |
| links | A link keeps only its ending | Ҳурматли мижоз, картангиз <CARD> блокланди. Ҳаволага киринг: <URL> <TLD:xyz> |
| lower | Small letters | ҳурматли мижоз, картангиз <CARD> блокланди. ҳаволага киринг: <URL> <TLD:xyz> |
| latin | Cyrillic letters become Latin | hurmatli mijoz, kartangiz <CARD> bloklandi. havolaga kiring: <URL> <TLD:xyz> |

| Step | What it does | Text |
|---|---|---|
| original | As it was sent | Это ты на фото? Посмотри https://bonus-kapital.click/Foto_2026.apk |
| mask | Personal data and links become tags | Это ты на фото? Посмотри <URL:bonus-kapital.click/*.apk> |
| links | A link keeps only its ending | Это ты на фото? Посмотри <URL> <TLD:click> <FILE:apk> |
| lower | Small letters | это ты на фото? посмотри <URL> <TLD:click> <FILE:apk> |
| latin | Cyrillic letters become Latin | eto ti na foto? posmotri <URL> <TLD:click> <FILE:apk> |

| Step | What it does | Text |
|---|---|---|
| original | As it was sent | Uyda o`tirib kuniga 500 000 so'm ishlang! Yozing: @ishonchli_daromad yoki t.me/+AbCdEf123 |
| mask | Personal data and links become tags | Uyda o`tirib kuniga 500 000 so'm ishlang! Yozing: <USER> yoki <URL:t.me/+> |
| links | A link keeps only its ending | Uyda o`tirib kuniga 500 000 so'm ishlang! Yozing: <USER> yoki <URL> <TG_INVITE> |
| apostrophes | All apostrophe signs become one | Uyda o'tirib kuniga 500 000 so'm ishlang! Yozing: <USER> yoki <URL> <TG_INVITE> |
| lower | Small letters | uyda o'tirib kuniga 500 000 so'm ishlang! yozing: <USER> yoki <URL> <TG_INVITE> |
| digits | Every digit becomes 0 | uyda o'tirib kuniga 000 000 so'm ishlang! yozing: <USER> yoki <URL> <TG_INVITE> |

| Step | What it does | Text |
|---|---|---|
| original | As it was sent | Namuna Bank: tasdiqlash kodi 482910. Kodni hech kimga aytmang. |
| lower | Small letters | namuna bank: tasdiqlash kodi 482910. kodni hech kimga aytmang. |
| digits | Every digit becomes 0 | namuna bank: tasdiqlash kodi 000000. kodni hech kimga aytmang. |

| Step | What it does | Text |
|---|---|---|
| original | As it was sent | СРОЧНО!!! Ваша каpта заблoкирована, п о д т в е р д и т е: karta-himoya.xyz b0nus |
| mask | Personal data and links become tags | СРОЧНО!!! Ваша каpта заблoкирована, п о д т в е р д и т е: <URL:karta-himoya.xyz> b0nus |
| links | A link keeps only its ending | СРОЧНО!!! Ваша каpта заблoкирована, п о д т в е р д и т е: <URL> <TLD:xyz> b0nus |
| lower | Small letters | срочно!!! ваша каpта заблoкирована, п о д т в е р д и т е: <URL> <TLD:xyz> b0nus |
| tricks | Tricks that hide a word are undone | срочно!!! ваша карта заблокирована, подтвердите: <URL> <TLD:xyz> bonus |
| latin | Cyrillic letters become Latin | srochno!!! vasha karta zablokirovana, podtverdite: <URL> <TLD:xyz> bonus |
