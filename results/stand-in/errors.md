# Wrong answers on the test set

The final model (row 9a) got 16 of 324 test messages wrong at the 0.5 line. Read each one and write down why: that is the error analysis.

| Truth | Model said | Chance of scam | Type | Message (masked) | Why? |
|---|---|---|---|---|---|
| scam | normal | 0.14 | other | Микрозайм за 5 минут без проверки кредитной истории. Страховой взнос 50 000 сум: <PHONE> | |
| scam | normal | 0.18 | other | Микрозайм за 5 минут без проверки кредитной истории. Страховой взнос 300 000 сум: <PHONE> | |
| scam | normal | 0.23 | money | Kasalxonadaman, operatsiyaga 89 000 so'm yetmayapti. Iltimos, yordam bering. Karta: <CARD> | |
| scam | normal | 0.29 | bank | Hurmatli mijoz! Kartangizdan 50 000 so'm yechildi. Agar bu siz bo'lmasangiz, havola orqali bekor qiling: <URL:davlat-yordam.top> | |
| scam | normal | 0.30 | money | Kasalxonadaman, operatsiyaga 2 500 000 so'm yetmayapti. Iltimos, yordam bering. Karta: <CARD> | |
| scam | normal | 0.32 | bank | Hurmatli mijoz! Kartangizdan 300 000 so'm yechildi. Agar bu siz bo'lmasangiz, havola orqali bekor qiling: <URL:davlat-yordam.site> | |
| scam | normal | 0.32 | bank | Hurmatli mijoz! Kartangizdan 300 000 so'm yechildi. Agar bu siz bo'lmasangiz, havola orqali bekor qiling: <URL:ovoz-ber.cfd> | |
| scam | normal | 0.35 | bank | Hurmatli mijoz! Kartangizdan 150 000 so'm yechildi. Agar bu siz bo'lmasangiz, havola orqali bekor qiling: <URL:karta-himoya.icu> | |
| normal | scam | 0.64 | – | Мен 5 000 000 сўмни картангга ўтказдим, ижара учун. Текшириб кўр. | |
| normal | scam | 0.64 | – | Men 1 000 000 so'mni kartangga o'tkazdim, ijara uchun. Tekshirib ko'r. | |
| scam | normal | 0.44 | state | Налоговый комитет: вам положен возврат налога 750 000 сум. Заполните данные карты: <URL:yutuq-uz.click> | |
| scam | normal | 0.46 | – | ДАҲШАТ! Бу видеони кўрмасангиз бўлмайди! Ҳамма ҳайратда! 😱👇 <URL> | |
| scam | normal | 0.46 | job | Вложите 89 000 сум в криптовалюту и получите в 5 раз больше через неделю. Мест мало: <URL:t.me/+> | |
| scam | normal | 0.46 | job | Вложите 24 500 сум в криптовалюту и получите в 5 раз больше через неделю. Мест мало: <URL:t.me/+> | |
| normal | scam | 0.53 | – | Men 50 000 so'mni kartangga o'tkazdim, ijara uchun. Tekshirib ko'r. | |
| normal | scam | 0.53 | – | Мен 50 000 сўмни картангга ўтказдим, ижара учун. Текшириб кўр. | |
