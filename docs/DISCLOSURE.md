# Reused work

The guidelines ask for "honest disclosure of every reused dataset, model, piece of code, or tool". This list is that disclosure. Update it in the same commit that adds anything reused.

## Tools and libraries

| What | Used for | Where |
|---|---|---|
| Python standard library | Storage (sqlite3), text patterns, zip reading, tests | everywhere |
| NumPy 2.4 | Arrays and arithmetic. The features, the models and backpropagation are written on top of it by hand | `features.py`, `metrics.py`, `models/`, `predict.py` |
| aiogram 3.34 | Connection to Telegram | `bot.py`, `collect/`, `app/bot.py` |
| Matplotlib 3.11 | Drawing the three charts | `charts.py` only |
| scikit-learn 1.9 | One comparison row (row 10) that is never selected | `train.py`, `library_row` only |
| certifi (installed with aiogram) | The certificate list for the one download of the public sets | `public.py` |
| GitHub Actions (checkout, setup-python) | Running the tests on every push | `.github/` |
| Inter typeface, weight 800 (Rasmus Andersson, SIL Open Font License 1.1), loaded from Google Fonts when the pictures were drawn | The letters of the name on the bot's profile picture | `docs/bot-avatar-aldanma.png`, `docs/bot-avatar-scam-detector.png` |
| Text recognition that is part of macOS (Apple's Vision framework), started with the system's `osascript` | Optional screenshot reading only: turns a picture into text. Nothing was downloaded or installed for it | `picture.py`, `picture_macos.js` |
| Google Chrome without a window, and `sips` (part of macOS) | Drawing the made-up screenshots of the trial and the pictures of the slides. Not used by the bot | `picture_trial.py`, `docs/scam-detector-slides.pptx` |
| faster-whisper 1.2.1 (MIT), with what it installs: CTranslate2 4.9 (MIT), PyAV 18.1 (BSD-3-Clause), ONNX Runtime 1.32 (MIT), tokenizers 0.23 (Apache-2.0), huggingface-hub 2.7 (Apache-2.0) | Optional voice messages only: runs the speech model, reads the sound file, fetches the model once | `voice.py` only. One class of the package is extended there (`_one_reading`), so that it reads a sound once and not twice |

## Ready-made models

Every model that judges a message is the team's own code. Three ready-made parts are used, and only to turn a voice message or a picture into words. All are optional: without them the bot says that it cannot check voice messages yet, or asks for the text of a picture. None was trained or changed by the team.

| What | Made by | Used for | Status |
|---|---|---|---|
| Whisper large-v3-turbo in CTranslate2 form (MIT). Hugging Face `mobiuslabsgmbh/faster-whisper-large-v3-turbo`, served today as `dropbox-dash/faster-whisper-large-v3-turbo`; version `0a363e9` | OpenAI trained it. Mobius Labs converted it | Writes down what is said in a voice message. `/model` names it and every voice answer says a reused model did the hearing | Installed on the development laptop on 12 Dec 2026 (1.62 GB, checksum checked, not in git). Russian: tried on phrases read by a computer voice. Uzbek: measured on 100 public recordings, 94% of the words wrong. Since 12 Dec 2026 the bot judges Uzbek speech all the same (the team's choice) and says under the answer that it is a rough one ([results/voice-fleurs-uz.md](../results/voice-fleurs-uz.md)) |
| Silero VAD (MIT), the file `silero_vad_v6.onnx` shipped inside faster-whisper | Silero Team | Finds where someone speaks, so that silence is not written down as words | Comes with the package |
| Apple Vision text recognition, part of macOS 27.2.1 (Apple's own, closed) | Apple | Reads the text in a screenshot. `/model` names it and every answer to a picture says that a reused tool did the reading | In use on the development laptop since 12 Dec 2026, macOS only. Tried on 48 screenshots drawn by a script: 46 got the same answer as the typed message ([results/picture-trial.md](../results/picture-trial.md)). Uzbek is not among its languages: in Uzbek Cyrillic it loses the letters ў қ ғ ҳ |

No other ready-made or pre-trained model is used.

## AI assistance

| Date | Tool | What it wrote | Checked by |
|---|---|---|---|
| 11 Dec 2026 | Claude (Anthropic), in Claude Code | First version of `scamdet/masking.py`, `scamdet/config.py`, `scamdet/setup.py`, everything in `scamdet/collect/`, their tests, the README and the drafts in `docs/` | _name, date_ |
| 11 Dec 2026 | Claude (Anthropic), in Claude Code | First version of the pipeline and the application: `text.py`, `data.py`, `sample.py`, `public.py`, `features.py`, `metrics.py`, everything in `models/` (including Naive Bayes, logistic regression, the neural network and the gradient check), `train.py`, `charts.py`, `predict.py`, `apk.py`, everything in `app/`, their tests | _name, date_ |
| 11 Dec 2026 | Claude (Anthropic), in Claude Code | Second pass, the same day: the one-bot start (`bot.py`), the terminal check (`check.py`), `app/answer.py` and the reworked `app/bot.py` and `app/texts.py` ("how did you decide", the model card, advice per kind of scam); the cleaning step against hiding tricks and the style signs in `text.py`; `attack.py` (the hidden-words test); `models/softmax.py` (the kind-of-scam model) and `models/ensemble.py` (the vote); experiments 11 and 12; their tests | _name, date_ |
| 11 Dec 2026 | Claude (Anthropic), with web search | The research behind `docs/ROADMAP.md` and the drafts `docs/REPORT_DRAFT.md` and `docs/PRESENTATION.md` | _name, date_ |
| 11 Dec 2026 | Claude (Anthropic), in Claude Code, with web search | Voice messages: `scamdet/voice.py`, the voice handlers in `app/bot.py`, their texts and tests, and the choice of the speech model | _name, date_ |
| 12 Dec 2026 | Claude (Anthropic), in Claude Code | Installed the speech model and tried it with computer-voice recordings it made itself; from that: the read-once change and the choice to stay on the processor in `voice.py`, the answer for speech in another language, the numbers in README "Voice messages" | _name, date_ |
| 12 Dec 2026 | Claude (Anthropic), in Claude Code | Measured the speech model on 100 public Uzbek recordings (`results/voice-fleurs-uz.md`); from that: Uzbek speech is written down but not judged (`voice.py`, `app/bot.py`, `app/answer.py`, two new bot texts) and the changed language rule, with their tests. Ran the project end to end from a clean copy. Wrote the slide deck draft and the speaking parts in `docs/PRESENTATION.md`. Made setup fill in a settings file that already exists (`setup.py`) and the bot name the settings that are missing, with their tests. Drew the bot's profile picture (`docs/bot-avatar.svg` and the PNG files beside it, two of them with a name under the drawing) | _name, date_ |
| 12 Dec 2026 | Claude (Anthropic), in Claude Code | The stand-in training (`train.py --stand-in`, `data.load_stand_in`) and the choice to give made-up and public messages equal weight. 504 more made-up messages from 287 templates (`scamdet/sample_more.py`). The stand-in model's own warning under answers. Only team members are asked what a message really is, and `/team` asks for consent itself (`app/bot.py`). The PowerPoint file `docs/scam-detector-slides.pptx` with the numbers of `results/stand-in/`. Their tests | _name, date_ |
| 12 Dec 2026 | Claude (Anthropic), in Claude Code | Screenshot reading: the choice of the tool, `scamdet/picture.py`, `picture_macos.js`, the picture handlers in `app/bot.py`, their texts and tests, the trial (`picture_trial.py`, `results/picture-trial.md`). Sound sent as a plain file is heard too | _name, date_ |
| 12 Dec 2026 | Claude (Anthropic), in Claude Code | On the team's word, Uzbek speech gets a verdict again, with a line under the answer that says it is a rough one (`app/answer.py`, `app/bot.py`, the bot texts, `voice.py`, their tests) | _name, date_ |

Fill in "Checked by" when a team member has read and run the code. Add a row for every later piece written with AI.

The model code was written with AI. Say so on the methodology slide, and make sure every member can explain it: the questions are answered individually.

## Datasets

| What | Made by | Used for | Status |
|---|---|---|---|
| Made-up sample messages (`scamdet/sample.py`), 304 messages from 76 templates | Written with Claude from templates | Trying the code and the tests, and part of the stand-in data. Never a result about real messages | In the repository |
| More made-up messages (`scamdet/sample_more.py`), 504 messages from 287 templates | Written with Claude on 12 Dec 2026. Nobody received them | The stand-in data only | In the repository |
| `sukhrobnurali/uzbek_spam_dataset` (Hugging Face, MIT) | Sukhrob Nurali. Its page says it was "synthetically generated using Google Gemini API" | With collected messages: training in experiments 7 and 8 only, never in the check or test set. In the stand-in run: 795 of its messages sit in training, check and test, the rest train rows 7 and 8 | Downloaded 11 Dec 2026 |
| `Bektemir96az96/Uzbek_and_Russian_Phishing_dataset` (Hugging Face, Apache-2.0) | Its author. The page does not say how it was made; the file is a few templates repeated | With collected messages: training in experiments 7 and 8 only, never in the check or test set. In the stand-in run: 13 of its messages sit in training, check and test, the rest train rows 7 and 8 | Downloaded 11 Dec 2026 |
| FLEURS, the Uzbek dev part (`google/fleurs` on Hugging Face, CC-BY-4.0) | Google (the FLEURS paper, Conneau and others, 2022). People reading sentences aloud | Measuring the reused speech model only: 100 of its 363 recordings, picked at random. Never used for training, and no part of any result of the text model | Downloaded 12 Dec 2026 (212 MB, checksum checked, not in git) |

What was found in the public files (`python -m scamdet.public` prints the counts):

- **uzbek_spam:** 2,000 rows, 1,952 different after cleaning (997 spam, 955 normal), Uzbek in Latin and Cyrillic. Its "spam" is wider than our "scam". In 40 random spam rows read by the AI assistant, 17 were plain adverts, channel invitations or clickbait, which our rules call normal, about 11 were scams and 12 were unclear (loan and miracle-product adverts). This is a rough reading, not a label: read a sample yourselves before quoting it.
- **uz_ru_phishing:** 100,000 rows, 27 different after cleaning (7 phishing, 20 legitimate), Uzbek and Russian. Its page does not say which number means phishing. In the file every row with 0 is a phishing text with a link and every row with 1 is an order or reminder text without one, so 0 is read as phishing. The page asks to cite Saydiev, Cui, Zukaib, "UzPhishNet Model for Phishing Detection" (Springer, 2025).
- In both sets only the scam class carries links. A model trained on them alone learns "a link means scam".
- What we changed in them: personal data masked like our own messages, repeats dropped, and the made-up sites (`[link]`, `example.com`, random names) turned into a plain link tag, because a site ending is a real sign in real messages. The labels were not changed.

## The stand-in model

The team has collected no messages yet. The model the bot answers with since 12 Dec 2026 was trained by `python -m scamdet.train --stand-in` on 1,616 messages: 808 made up (the two rows above) and 808 from the two public sets. None was received by a real person as far as we know. The model itself is the team's own code, trained from scratch; the data is not the team's own.

Every number in `results/stand-in/` and on slide 6 is measured on that data. It compares the approaches and says nothing about real messages. The bot says so under every answer, in `/model` and in the terminal. Present the numbers with that sentence.

## Built by the team

Fill in as the work is done: the collected messages, the labels, the labelling rules as agreed, the runs on real data, the error analysis, the report.
