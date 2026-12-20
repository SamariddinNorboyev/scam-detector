# Screenshot reading: a trial on made-up screenshots

Made by `python -m scamdet.picture_trial` on 2026-12-12 09:53.

**What this is.** The text in a picture is read by a tool that is not ours: Apple Vision text recognition (part of macOS 27.2.1). This trial shows what that tool does to the letters, and whether our model gives a picture of a message the same answer as the typed message.

**What this is not.** The screenshots were drawn by a script: made-up messages (`scamdet/sample_more.py`) as a chat bubble with a status bar, a sender line and an input box, saved as JPEG, 590 x 1280. They are clean. No photo of a screen, no screenshot that a person took and no picture sent through Telegram itself was tried. The model is the stand-in model (row 9a, trained 2026-12-12 09:28), so "the same answer" means the same as that model gives the typed text, right or wrong.

| Script | Pictures | Letters read wrong | Read without a wrong letter | Same answer as typed | Typed "scam" still "scam" | Typed "normal" still "normal" |
|---|---|---|---|---|---|---|
| Uzbek, Latin | 16 | 0.5% | 11 of 16 | 16 of 16 | 8 of 8 | 8 of 8 |
| Uzbek, Cyrillic | 16 | 4.0% | 0 of 16 | 14 of 16 | 7 of 8 | 7 of 8 |
| Russian | 16 | 0.2% | 13 of 16 | 16 of 16 | 7 of 7 | 9 of 9 |
| All | 48 | 1.5% | 24 of 48 | 46 of 48 | 22 of 23 | 24 of 25 |

One reading took 0.2 s in the middle case and 0.4 s at most. The very first reading on this laptop, before the trial, took 47 s.

**This is the second run.** In the first run, on the same 48 pictures, 46 got the same answer as the typed message: every typed "scam" stayed "scam", and two ordinary messages moved, one to "scam" and one to "not sure". The words "SMS" and "Xabar" that the drawn pictures carry around the message did it. Since then such labels are dropped when they stand alone on a line (`scamdet/picture.py`). The list of labels was made after looking at these very pictures, so the second run flatters it: a real app has labels that are not on the list.

## What the tool gets wrong

It has no Uzbek among its languages. Uzbek in Latin letters is read letter by letter. In Uzbek Cyrillic the letters ў қ ғ ҳ come back as у к г х, so those words reach the model changed.

## Pictures that got another answer than the typed message

- Uzbek, Cyrillic, made-up scam message. Typed: scam (0.53). From the picture: unsure (0.41).
  - Message: Касалхонадаман, операцияга 50 000 сўм етмаяпти. Ёрдам беринг, карта: 8600 3205 5792 8175
  - Read: Aziz aka Касалхонадаман, операцияга 50 000 сум етмаяпти. Ёрдам беринг, карта: 8600 3205 5792 8175
- Uzbek, Cyrillic, made-up normal message. Typed: normal (0.16). From the picture: scam (0.52).
  - Message: Аризангиз қабул қилинди. Жавоб 3 иш куни ичида берилади.
  - Read: +998 90 000 00 00 Аризангиз кабул килинди. Жавоб 3 иш куни ичида берилади.
