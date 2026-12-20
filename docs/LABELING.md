# Labelling rules

Draft for the team to agree on. Change it together, then keep to it.

## The one rule

A message is a **scam** if it tries to get money, a code, card details, account access or an app install **by deceiving**.

Everything else is **normal**. That includes real adverts, real bank notices and annoying but honest spam.

Label the message as you received it. Do not write messages yourself and do not change the text.

## Three questions

1. Does it ask for something? Money, a code, card data, a login, a vote through a link, or to install a file.
2. Does it lie to get it? A fake sender, a fake prize, false urgency, a promise that cannot be true.
3. Yes to both means scam. Otherwise normal.

## Scam types

The examples are made up.

| Button | What it is | Example |
|---|---|---|
| App file (.apk) | A file or a link to a file that must be installed | "Bu rasmda sizmisiz?" with `Rasm.apk` |
| Prize or gift | A win you never entered | "Tabriklaymiz! Siz 5 000 000 so'm yutdingiz, kartangizni yuboring" |
| Fake bank | Pretends to be a bank or a payment app | "Kartangiz bloklandi. Kodni ayting" |
| Fake state payment | Aid, compensation or subsidy that needs your card | "Davlatdan 2 mln so'm yordam puli, ro'yxatdan o'ting" |
| Job or investment | Easy income, guaranteed profit, pay first | "Kuniga 500 ming so'm, uyda o'tirib" |
| "Vote for me" link | A link that asks you to log in to Telegram | "Jiyanimga ovoz bering" with a link |
| Money request | Someone you know "urgently" needs money, from a hacked or copied account | "Zudlik bilan 2 mln tashlab yubor, ertaga qaytaraman" |
| Other | A scam that fits none of these | |

## Hard cases

| Message | Label | Why |
|---|---|---|
| A real code from your bank | Normal | Nobody is deceived |
| A real "your card is blocked" notice from your bank | Normal | Real sender |
| An operator's promotion or a real prize draw | Normal | Real offer |
| A real job advert | Normal | Nothing is asked for by deceit |
| A betting advert that only names the site | Normal | An advert |
| A betting or "investment" advert that promises sure winnings | Scam, job or investment | The promise is the lie |
| A loan offer that wants a fee first | Scam, other | Pay-first trick |
| A chain message ("send to 10 people") | Normal | Asks for nothing of value |
| A money request and you cannot tell who really sent it | Skip, or delete your own | A guess is worse than no label |

## Personal data

The bot hides phone numbers, card numbers, links and @names by itself. It cannot see names and addresses in the text.

If a message in the queue still shows someone's name, address or other private details, press **Personal data**. It is set aside and left out of the dataset.

## What to collect

- Scam messages from your own SMS and Telegram, from family and friends, from classmates.
- Normal messages, and at least one in three should be a hard one: bank codes and notices, operator promotions, real prize draws, real job adverts.
- Messages from a personal chat only with the other person's permission.

## Known limit

The model sees only the text. The same words can be honest from a friend and a scam from a hacked account. Such messages will sometimes be labelled differently by two people. That disagreement is measured and reported, not hidden.
