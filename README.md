# Scam message detector

A Telegram bot that tells whether a message in Uzbek or Russian looks like a scam, how sure the model is, what kind of scam it is and which words decided it. The team collects and labels the messages with the same bot, the models are written from scratch in NumPy, and the best one is saved to a file that the bot loads.

IUT, Artificial Intelligence (SOC4040), Fall 2026, team project.

**Status, 12 Dec 2026:** working prototype. Every part runs end to end: on 12 Dec the whole path was walked in a clean copy with made-up messages and a fake Telegram, from installing through collecting with the bot, exporting and training to answering. The team has collected no messages of its own yet. The model in the bot is a stand-in (`python -m scamdet.train --stand-in`): it learnt from 808 made-up messages and 808 messages from two public sets. Its numbers, in `results/stand-in/`, compare the approaches on that data and say nothing about real messages; the bot says so under every answer. Real results need the messages the team collects.

## Try it in three minutes

Needs Python 3.11 or newer. No Telegram account and no token are needed for this part.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-train.txt
python -m scamdet.train --sample
python -m scamdet.check --how "Tabriklaymiz! Siz 5 000 000 so'm yutdingiz. Kartangiz raqamini yuboring: https://yutuq-uz.top/a"
```

The last command prints what the bot would answer, and how the model read the message. `python -m scamdet.check` with no text lets you type messages one after another. It works with Wi-Fi off.

## The real path

| Step | Command | What it does |
|---|---|---|
| 1 | `python -m scamdet.setup` | Creates `.env` with fresh secrets. Paste the bot token from @BotFather into it. If `.env` already exists, for example as a copy of `.env.example`, it adds the team code and the secret that are missing and changes nothing else |
| 2 | `python -m scamdet.bot` | Runs the bot. There is no trained model yet, so it collects: people agree, send messages and label them |
| 3 | `python -m scamdet.collect.export` | Writes `data/raw/messages.csv` and `data/raw/labels.csv` |
| 4 | `python -m scamdet.public --download` | Optional, once per laptop. Fetches two public message sets (about 10.5 MB, not committed) for experiments 7 and 8 |
| 5 | `python -m scamdet.train` | Runs every experiment, picks the best model, saves `models/model.npz` and writes `results/` |
| 6 | `python -m scamdet.bot` | Stop the bot and start it again: now it answers |

`.env` is hidden in Finder and Explorer. Open it from the terminal: `open -e .env` on macOS, `notepad .env` on Windows. It is never committed.

Telegram keeps messages for a switched-off bot for 24 hours, so run the bot at least once a day while collecting.

## One bot, two stages

There is one bot and one token. What it does follows from whether `models/model.npz` exists.

| Stage | When | What the bot does |
|---|---|---|
| Collecting | No trained model yet | Asks for consent, saves each masked message and asks its label. It judges nothing, so no model answer can colour a label |
| Answering | A trained model exists | Answers with a verdict and reasons, guards groups, and still saves what a person confirms |

- `python -m scamdet.bot --sample` answers with the sample model, to try the bot before real data exists. Every answer says it is a test model.
- `python -m scamdet.bot --collect` collects only, even though a model exists.
- The team's commands, `/til` and `/unut` work in both stages, and buttons left from the collecting stage keep working after the switch.

## How a message is judged

1. **Mask.** Phone numbers, card numbers, e-mails and @names become tags. Of a link only the site name is kept (`scamdet/masking.py`).
2. **Clean.** Links keep only their ending, apostrophes are unified, letters become small, tricks that hide a word are undone (`b0nus`, `k a r t a`, a Cyrillic "о" inside a Latin word), Cyrillic becomes Latin, every digit becomes 0 (`scamdet/text.py`). The same message in Latin and in Cyrillic gives the same text.
3. **Features.** Words, letter pieces of 3 to 5 letters, or both weighted equally, with signs of how the message is written (capitals, "!!", mixed alphabets). Weighted by TF-IDF, stored as sparse rows (`scamdet/features.py`).
4. **Model.** Naive Bayes, logistic regression, a one-hidden-layer network with its own backpropagation, or the three voting together (`scamdet/models/`). Nothing ready-made judges a message.
5. **Answer.** Scam, not sure or normal, by two lines chosen on the check set. The reasons are found by taking each word out and judging again (`scamdet/predict.py`).
6. **Kind of scam.** After "scam", a second own model (softmax regression) names the kind: prize, bank, state payment, job, vote link, money request. The advice in the answer fits the kind.
7. **Rules, said to be rules.** Where a link really leads, a warning for app files, and what an `.apk` asks permission for (`scamdet/apk.py`).

## What the bot does when it answers

- **Private chat.** Forward or paste a message and get the answer, in the language of the message. Nothing is stored. Only team members get two buttons under the answer that ask what the message really is (`/team CODE` asks for consent first); the masked message then joins the dataset.
- **How did you decide?** The third button, or `/qanday` (`/how`) written as a reply, shows every cleaning step that changed the message, the words that decided, and the chance against the model's lines.
- **Model card.** `/model` shows what the model is, what it learnt from (reused public sets are named) and how it scored on messages it never saw.
- **Group.** As an admin it replies only when it is very sure, or when a message carries an app file. Reply to any message with `/tekshir` (`/check`) to have it judged. Nothing is stored from groups.
- **Any chat (Guest Mode).** Reply to a message and mention the bot. Guest Mode has to be switched on in @BotFather.
- **App files.** An `.apk` sent in private chat is opened in memory and the bot names the dangerous permissions it asks for. The file is never run or saved.
- **Voice messages.** Optional, and off until a speech model is installed. A reused model writes down what is said and our own model judges the words. Russian speech is judged. Uzbek speech is judged too, but the reused model hears it badly, so that answer is a rough one and says so: see [Voice messages](#voice-messages-optional).
- **Screenshots.** Optional, on macOS only. A reused tool that is part of the system reads the text in a picture and our own model judges it: see [Screenshots](#screenshots-optional-macos).
- **Odd input.** Voice messages and pictures while those are off, very short or very long text, other languages, unknown words and unknown commands each get a clear answer. If a handler fails, the person gets an apology and the bot keeps running.

| Command | Who | What it does |
|---|---|---|
| `/start`, `/yordam` (`/help`) | everyone | What the bot does and how to use it |
| `/tekshir` (`/check`), as a reply | everyone, also in groups | Judges the message that was replied to |
| `/qanday` (`/how`), as a reply | everyone, also in groups | Shows how the model read that message |
| `/model` | everyone | The model card |
| `/til` (`/lang`) | everyone | Uzbek or Russian for the bot's own texts |
| `/unut` (`/forget`) | everyone | Deletes everything the person sent and withdraws consent |
| `/team CODE` | team | Joins the team. The code is in `.env` |
| `/belgilash` (`/label`) | team | Brings other people's messages one by one, so every message gets two labels |
| `/hisobot` (`/stats`) | team | Counts of collected and labelled messages |
| `/shu_yer` (`/here`), in the team group | team | The daily count is posted in that group |

## Voice messages (optional)

Off until the speech model is installed. When it is on, a voice message, an audio file or a round video sent to the bot is written down, and the words are judged like a typed message. The answer shows what was heard, with personal data masked, and says that a reused model did the hearing.

**Russian is judged; Uzbek is judged too, roughly.** The reused model got 94% of the words wrong on 100 Uzbek recordings (below). Until 12 Dec 2026 the bot therefore gave no verdict on Uzbek speech. The team chose to answer all the same: the words that were heard are shown and judged, and the last line of the answer says that the model writes Uzbek words down with many mistakes, so the answer is a rough one, and asks for the text. A verdict on mis-heard words can be wrong in either direction. `/start`, `/yordam` and `/model` say the same. A speech model for Uzbek in `models/voice/uzbek` switches the verdict on for Uzbek.

- **What is reused.** The speech-to-text model, Whisper large-v3-turbo (OpenAI, MIT licence), run on the laptop with the `faster-whisper` package. It only turns sound into words. Whether the words are a scam is decided by the team's own model. `/model` names it, and so does [docs/DISCLOSURE.md](docs/DISCLOSURE.md).
- **Free to run.** Everything runs on the laptop: no subscription, no key, and the sound never leaves the computer.
- **Limits.** Up to 120 seconds, one message at a time. In a group it listens only when someone replies with `/tekshir`. The sound and the words are not stored, so a voice answer has the "how did you decide" button but no label buttons.
- **Sound without our words.** Silence or noise gets "I heard no words". Speech is taken for Russian only when the speech model is sure of it, as it was on every Russian recording tried. Whatever it is unsure about is treated like Uzbek, which it takes for Kazakh, Turkish or a spread of other languages. Only when it is sure of some other language (English, for one) is the speech written down with an answer that the bot knows only Uzbek and Russian.

```bash
pip install -r requirements-voice.txt     # about 55 MB of packages
python -m scamdet.voice --install         # the model: 1.6 GB, checked against a known checksum
python -m scamdet.voice                   # says ON, or what is missing
python -m scamdet.bot                     # start it again: /start and /yordam now mention voice
```

`python -m scamdet.voice message.ogg` writes one recording down in the terminal and prints the bot's answer.

**What it needs.** Measured on a MacBook Air M2 with 8 GB, 12 Dec 2026: the model loads in about 3 seconds and takes up to 1.7 GB of memory. Writing down a Russian message of up to half a minute takes 5 to 6 seconds, a one-minute message 21 seconds, and one close to two minutes 37 seconds. Uzbek recordings of up to half a minute took 7 to 8 seconds. It runs on the processor. When the model loads, the package prints a tip that Apple's graphics chip is faster. We tried that: about twice as fast, but it failed now and then, so it is not used.

**Tried so far.** Only with a computer voice, so this shows that it works, not how well it hears people. Twelve made-up Russian phrases were read by the Mac's own voice and packed the way Telegram packs a voice message. Russian was found in all 12, and 9 of 150 words came out different: five numbers written as digits ("в пять" became "в 5"), "сум" heard as "сумм" twice, "её" written "ее", and one real slip ("опаздывайте" became "опоздывайте"). Silence, noise, a broken file, a file over the limit, an .m4a file, a long pause, a one-word message, and English, Turkish and Kazakh speech were tried as well. Nothing crashed: each ended in a written-down text or in a plain refusal (no words, too long, could not read the file). The bot's own handlers were then run with the real model against the fake Telegram on six of these recordings.

**Uzbek, measured.** 100 Uzbek recordings of the public FLEURS set (clear read speech, 19 minutes) were written down on 12 Dec 2026, and 94% of the words came out wrong. The model never took the speech for Uzbek: its first guess was Kazakh 60 times, Tibetan 18 and Azerbaijani 17, and it wrote in those languages' letters. Where it stayed in Latin letters, 28.5% of the letters were wrong, which agrees with the number published for Whisper large-v3. The full table is in [results/voice-fleurs-uz.md](results/voice-fleurs-uz.md). People on a phone are harder to hear than these recordings.

**Measuring it.** Put recordings and a `texts.tsv` into `data/voice/` (one line per recording: file name, the text that is said, `uz` or `ru`, separated by tabs) and run `python -m scamdet.voice --measure data/voice --out results/voice.md`. It reports the wrong words by language and how often a recording gets the same verdict as its typed text. The recordings are people's voices, so `data/voice/` is not committed.

**Known weakness.** Uzbek, as measured above. A model fine-tuned for Uzbek goes into `models/voice/uzbek`, and then Uzbek speech is judged too. That step is not done: the candidate named in [docs/ROADMAP.md](docs/ROADMAP.md) is a 3 GB download that has to be converted once.

## Screenshots (optional, macOS)

On a Mac the bot reads the text in a picture: a photo, or a picture sent as a file. Our own model then judges that text like a typed message. The answer shows what was read and says that a reused tool did the reading.

The reading is not our work. It is done by the text recognition that is part of macOS (Apple's Vision framework), started through the system's own script runner (`scamdet/picture.py`, `picture_macos.js`). Nothing is downloaded or installed for it, and the picture stays on the laptop: it is written to a private temporary folder, read and deleted. On another system the bot asks for the text instead. `python -m scamdet.picture` says whether the reader is there, and the bot's start lines say "Pictures: ON" or "OFF".

In a group a picture is read only when someone replies to it with `/tekshir`. A picture and its text are never stored, and the team is not asked to label one.

**Tried so far.** Only on screenshots drawn by a script: `python -m scamdet.picture_trial` sets 48 made-up messages as a chat bubble and saves them as JPEG ([results/picture-trial.md](results/picture-trial.md)). 46 got the same answer as the typed message: all 16 in Latin Uzbek, all 16 in Russian, 14 of 16 in Uzbek Cyrillic. No screenshot that a person took, and none sent through Telegram itself, has been tried.

**Known weakness.** The tool has no Uzbek among its languages. In Uzbek Cyrillic it reads ў қ ғ ҳ as у к г х, so the words reach the model changed; with those four letters lost, 5 of the 16 trial messages are no longer recognised as Uzbek, and the answer then comes in Russian. Labels of the chat app around a message ("SMS", "Message") can move the answer: a few known ones are dropped, a real app has more.

## How collecting works

1. A person sends `/start`, reads what is saved and agrees.
2. They forward or paste a message. The bot hides personal data, saves the text and asks: scam or normal? For a scam it asks the kind.
3. Team members send `/team CODE` once. Then `/belgilash` brings other people's messages one by one.
4. `/hisobot` shows the counts. Add the bot to the team group and send `/shu_yer` there, and it posts the counts in that group every evening. If it does not answer in the group, add its name to the command: `/shu_yer@name_of_your_bot`.
5. `/unut` deletes everything a person sent.

Rules for the labels: [docs/LABELING.md](docs/LABELING.md).

## What is stored

- The text of the message with phone numbers, card numbers, e-mails and @names replaced by tags. Of a link only the site name is kept.
- The label, the date, and whether the message was forwarded.
- About the person: a code made from their Telegram id with a secret key, their language and the time they agreed. Not the id, not the name. Team members also store the first name shown in reports.
- Nothing is stored before a person agrees, except the language chosen with `/til`. Nothing is collected in groups or in Guest Mode.

## What training writes

| File | What is in it |
|---|---|
| `results/table.md` | The comparison table, why the winner won, the app's lines, the kind-of-scam model, the hidden-words test |
| `results/log.csv` | Every training run with its settings and check-set score |
| `results/data_summary.md` | Counts by set, language and scam kind; agreement between labellers |
| `results/cleaning_examples.md` | Messages before and after every cleaning step |
| `results/errors.md` | Every wrong answer on the test set, for the error analysis |
| `results/*.png` | F1 by experiment, score against the amount of data, recall by scam kind |
| `models/model.npz` | The chosen model: vocabulary, weights, lines, the kind-of-scam model, facts about the training |

With `--sample` everything goes to `results/sample/` and `models/sample_model.npz`, which are not committed. Add `--public` to try experiments 7 and 8 on the sample as well.

**No messages of your own yet: `--stand-in`.** `python -m scamdet.train --stand-in` learns from the made-up messages (`sample.py` and `sample_more.py`) and the same number of messages from the public sets, taken as whole groups of near-copies. Mixed in whole, the public sets drown the rest and the score on the made-up messages falls, so they get equal weight. The public messages left over train rows 7 and 8. Results go to `results/stand-in/` and the model to `models/model.npz`, so the bot answers with it; every answer, `/model` and the terminal say that it is a test model. A model trained on your own messages is never replaced by it. On 12 Dec 2026: 1,616 messages, row 9a chosen (the network with 32 hidden units), F1 0.95 on 324 test messages; on the made-up half alone precision 0.93 and recall 0.82.

The experiments: 1 always "normal", 2 keyword rules, 3 Naive Bayes, 4 and 5 logistic regression on words and on letter pieces, 6 without the Cyrillic-to-Latin step, 7 and 8 with public sets, 9a to 9c the network, 10 scikit-learn for comparison only, 11 words and pieces weighted equally plus signs, 12 the three own models voting.

The winner is the best F1 for the scam class on the check set; within one point the simpler model wins. The test set is used only for the numbers in the table. Near-identical messages are grouped first, and a group never sits in two sets.

**Hidden words.** `scamdet/attack.py` rewrites the scam messages of the test set the way scammers hide words, and the table shows how many are still caught with and without the cleaning step that undoes the tricks. `python -m scamdet.attack "text"` shows one disguised copy.

## Tests

```bash
python -m unittest discover -s tests -t .
```

327 tests. They run without a token and without the network, against a fake Telegram and stand-ins for the speech model and the text reader. One test calls the Mac's real text reader on a blank picture and is skipped on other systems. GitHub runs them on every push.

## Big files: where to get them

The repository holds only the code, our own small model (`models/model.npz`, 3 MB), the results and the docs. Everything below is left out of git and can be downloaded again. The bot answers text messages without any of it.

| What | Size | Source | How to get it |
|---|---|---|---|
| Speech-to-text model, Whisper large-v3-turbo | 1.6 GB | [mobiuslabsgmbh/faster-whisper-large-v3-turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) (MIT) | `python -m scamdet.voice --install` |
| Public message sets, two of them | 10.5 MB | [sukhrobnurali/uzbek_spam_dataset](https://huggingface.co/datasets/sukhrobnurali/uzbek_spam_dataset) (MIT), [Bektemir96az96/Uzbek_and_Russian_Phishing_dataset](https://huggingface.co/datasets/Bektemir96az96/Uzbek_and_Russian_Phishing_dataset) (Apache-2.0) | `python -m scamdet.public --download` |
| Uzbek recordings for measuring speech, FLEURS dev part | 212 MB | [google/fleurs](https://huggingface.co/datasets/google/fleurs) (CC-BY-4.0) | By hand into `data/voice/`, only to repeat the measurement |
| Python packages | about 0.5 GB | `requirements.txt`, `requirements-train.txt`, `requirements-voice.txt` | `pip install -r ...` |

What each one is used for: [docs/DISCLOSURE.md](docs/DISCLOSURE.md).

## Folders

| Path | What is in it |
|---|---|
| `scamdet/bot.py` | Starts the bot and picks the stage |
| `scamdet/check.py` | The model in the terminal |
| `scamdet/collect/` | The collecting stage, the team's commands, storage, export |
| `scamdet/app/` | The answering stage: handlers, the text of an answer, every phrase in three scripts |
| `scamdet/masking.py`, `text.py` | Hiding personal data, cleaning, language detection |
| `scamdet/data.py`, `sample.py`, `sample_more.py`, `public.py` | Loading, grouping and splitting; made-up messages; public sets |
| `scamdet/features.py`, `metrics.py` | Features and measures, by hand |
| `scamdet/models/` | Baselines, three models, their vote, the kind-of-scam model, gradient check |
| `scamdet/train.py`, `charts.py`, `attack.py` | The experiments, the results files, the charts, the hidden-words test |
| `scamdet/predict.py`, `apk.py` | The saved model, one answer, the rules |
| `scamdet/voice.py` | Optional: a reused speech-to-text model writes a voice message down; installing and measuring it |
| `scamdet/picture.py`, `picture_macos.js`, `picture_trial.py` | Optional, macOS: the system's text recognition reads a screenshot; the trial on drawn screenshots |
| `tests/` | Tests with made-up messages |
| `docs/` | Labelling rules, brief, reused work, report draft, slides and demo, next steps, the bot's profile picture |

## Not verified yet

- The bot has run against the real Telegram on one account only (12 Dec 2026).
- No message a real person received has been judged in a measured way: every number so far is on made-up and public messages.
- One public set calls plain adverts "spam", so the stand-in model calls an ordinary discount advert a scam (93% on one try).
- Screenshots: tried only on pictures drawn by a script. No screenshot that a person took and none sent through Telegram itself was tried. Sound sent as a plain file was tried only against the fake Telegram.
- Guest Mode was written from Telegram's documentation and tested only against a fake Telegram.
- The app file reader was tested on a file made for the test, not on a real `.apk`.
- The Uzbek and Russian wording, including the advice for each kind of scam, was not read by a native speaker.
- Experiments 7, 8, 11 and 12, the kind-of-scam model and the hidden-words test have run only against the made-up sample and the stand-in data.
- Voice messages: Russian was tried only with a computer voice, and Uzbek only on clearly read public recordings, where the speech model failed. No recording of a real person on a phone was tried. Nobody has sent the bot a voice message through Telegram itself yet. The voice part has run on one laptop (macOS, Apple M2); Windows and Linux are untried.

## Reused work and next steps

- Everything reused, including the AI assistance: [docs/DISCLOSURE.md](docs/DISCLOSURE.md).
- Ideas judged and the order of the next steps, including voice messages: [docs/ROADMAP.md](docs/ROADMAP.md).
- The slides, a speaking part for each of the four members, the demo and the questions: [docs/PRESENTATION.md](docs/PRESENTATION.md).
- Report draft: [docs/REPORT_DRAFT.md](docs/REPORT_DRAFT.md). Slides, demo and questions: [docs/PRESENTATION.md](docs/PRESENTATION.md).
