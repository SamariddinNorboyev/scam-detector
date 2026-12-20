# Voice messages: how the reused speech model hears Uzbek

Measured on 12 Dec 2026 on a MacBook Air M2, with `scamdet.voice.measure`. This is a measurement of a reused model, not of the team's own model.

- **Speech model:** Whisper large-v3-turbo through faster-whisper, as the bot uses it (see [docs/DISCLOSURE.md](../docs/DISCLOSURE.md)).
- **Recordings:** 100 of the 363 Uzbek recordings in the dev part of Google's FLEURS set (CC-BY-4.0), picked at random with a fixed seed. 19.2 minutes, 79 different sentences, all read by women.
- **What they are:** sentences from an encyclopedia, read aloud clearly. They are not scam messages and not phone recordings, so this is the easy case.

## Result

| What | Result |
|---|---|
| Wrong words, after the project's own cleaning | 1,594 of 1,691 (94%) |
| Wrong words, plain comparison (small letters, no punctuation) | 1,688 of 1,691 (100%) |
| Wrong letters, plain comparison | 8,036 of 13,524 (59%) |
| Uzbek as the model's first guess of the language | 0 of 100 |
| Its first guess instead | Kazakh 60, Tibetan 18, Azerbaijani 17, Haitian Creole 2, Persian 1, Turkish 1, Macedonian 1 |
| The letters it wrote in | Latin 49, Cyrillic 47, Tibetan 4 |
| Wrong letters in the 49 written in Latin | 1,929 of 6,776 (28.5%) |
| Wrong letters in the 47 written in Cyrillic, against the Latin text | 5,612 of 6,194 (91%) |
| Time to write one recording | 7.4 s in the middle, 9.4 s on average, 43 s at most |

One example, the first recording of the sample:

- said: `Taqdim etilgan qarashlar ko'p hollarda boshqa joylarda mavjud bo'lgan batafsil ma'lumotlarga nisbatan yuzaki, umumiy va nihoyatda sodda bo'ladi.`
- heard: `Taqdim etilgan qaraşlar qup hallarda, boşqa joylarda mavcud bolgani ba tafsili malumatlargi nizbadan yuza ki, umumi vana xoayyatda, sodda bolad.`

## What it means

- Whisper as it comes does not hear Uzbek. It takes Uzbek for Kazakh, Azerbaijani or Tibetan and writes it with those languages' letters. Even where it stays in Latin, almost every word has a wrong letter.
- The 28.5% of wrong letters in the Latin half agrees with the 28.4% published for Whisper large-v3 on the same set ([BuzzASR's model card](https://huggingface.co/BuzzASR/uzbek)), so this is the model and not a fault in our code.
- The bot therefore writes Uzbek speech down and shows it, but gives no verdict on it. Russian speech is judged.
- The language rule in `scamdet/voice.py` was changed after this run. Speech is taken for Russian only when the model is sure of Russian (it gave Russian 0.98 to 1.00 on the 16 Russian recordings tried, all with a computer voice), for another language only when it is sure of one, and for Uzbek otherwise. By the guesses saved in this run, all 100 recordings would now be taken for Uzbek. Under the old rule 29 were called another language and 6 were written as Russian.
- The fix is a speech model trained for Uzbek in `models/voice/uzbek`. None is installed: [docs/ROADMAP.md](../docs/ROADMAP.md) names the candidate.

## Not covered

- Real people on a phone, background noise, men's voices.
- Whether the text model still reaches the same verdict on words heard this badly. These sentences are not messages, so that comparison says nothing here.
- Russian on recordings of people: only a computer voice was tried (README, "Voice messages").

## How to repeat it

The recordings are not in the repository. With `dev.tar.gz` and `dev.tsv` of `google/fleurs` (folder `data/uz_uz`) unpacked into `data/voice/fleurs-uz/`, write a `texts.tsv` there (file, text, `uz`) and run:

```bash
python -m scamdet.voice --measure data/voice/fleurs-uz --out results/voice.md
```
