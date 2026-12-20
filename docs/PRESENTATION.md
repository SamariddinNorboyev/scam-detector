# Slides, demo and questions

## The deck

The deck to present from is [scam-detector-slides.pptx](scam-detector-slides.pptx), eight slides, made on 12 Dec 2026. Nothing is left in brackets: the four names and student IDs are on slide 1, the bot's name @Aldanma_bot and a QR code to it on slide 7, and every number on slides 3 and 6 comes from `results/stand-in/`. The slides are pictures, so a change means making the file again.

An older draft with speaker notes is at <https://claude.ai/artifact/Vk4kdxGi6bkqcu2Mqp4jcT> (it opens only for the account that made it). It still has the brackets and the old plan: do not present from it.

**What the numbers are.** The team collected no messages. The model learnt from 808 made-up messages and 808 messages from two public sets, and it is tested on the same kind of messages. Say this on slide 6 before anyone asks. The guidelines give most credit for a dataset collected by the team, and this is not one.

The first draft of the deck was written with an AI assistant, like the first version of the code ([DISCLOSURE.md](DISCLOSURE.md)).

## Four speakers, four parts

Four questions go to each member, and the points are given one by one. "Who did what" is one of the questions. So each line below is a part of the project to own, with the two slides that belong to it. It is a proposal: change it to what each of you really does.

| Speaker | Slides | Time | Owns | Before the day |
|---|---|---|---|---|
| 1 | 1 Title, 2 Problem | 1.5 min | The problem and the data: the numbers and their source, where the 1,616 messages come from and why they are a stand-in, what the bot stores (nothing from ordinary people) | Reads `results/stand-in/data_summary.md` and the dataset rows of DISCLOSURE.md |
| 2 | 3 Solution, 4 Methodology | 3 min | The pipeline and the models: cleaning, TF-IDF on words and letter pieces, Naive Bayes, logistic regression, the network with backpropagation and the gradient check, what is built and what is reused | Reads `scamdet/text.py`, `features.py` and `models/`. Can write the update step of logistic regression on paper |
| 3 | 5 Challenges, 6 Results | 3 min | The experiments: grouping near-copies, the three sets, what each of the twelve rows answers, F1, why the selected row won, the mistakes that are left | Reads `results/stand-in/table.md`, picks one mistake from `results/stand-in/errors.md` to show |
| 4 | 7 Demo, 8 Conclusion | 4 min | The bot: private chat, groups, app files, voice; how the model is connected; the reasons under an answer; the tests; limits and next steps | Runs @Aldanma_bot on the presentation laptop, rehearses the demo, records the screen |

About 11 minutes as drafted. A time limit was not found in the guidelines: ask the Education Assistant.

## Strong points, by what is graded

| Graded | Points | What the audience should hear | Where |
|---|---|---|---|
| Problem | 10 | A current, local problem with Central Bank numbers. A person who is unsure has nowhere quick to ask | Slide 2 |
| Methodology | 25 | The models are written by hand in NumPy and checked two ways: the gradient check, and a library model on the same features (row 10). Built and reused are marked | Slide 4 |
| Dataset, experiments, results | 25 | A stand-in set, said openly: 808 made-up messages and 808 from two public sets. Near-copies never sit in two sets. Twelve rows on one test set, each answering one question. The weak point is the data, so name it yourselves | Slides 5 and 6 |
| Deployment and live demo | 10 | A real Telegram bot that runs free on a laptop, with the terminal as a fallback and over 270 automated tests | Slide 7 |
| Creativity | 10 | Every answer shows its reasons, the real site behind a link and the kind of scam. Four hiding tricks are undone. Limits are measured and said in the answer: the speech model got 94% of Uzbek words wrong, so an answer to Uzbek voice says that it is a rough one | Slides 3 and 8, the demo |
| Q&A | 20 | Each of you answers for a part you own | The questions below |

The numbers compare the twelve approaches on stand-in data. They do not say how the bot does on real messages, and the bot itself says so under every answer.

## Eight slides

| # | Slide | What is on it |
|---|---|---|
| 1 | Title | Project name, the four names and student IDs, one sentence on the problem |
| 2 | Problem | One scam message, made up from a typical one. Two numbers: 39,000+ fraud cases and 18,830 through app files, January to September 2026 |
| 3 | Solution | The bot's answer to that message, as the model prints it: verdict, percent, kind of scam, deciding words, real site |
| 4 | Methodology | One diagram (below). Colour what you built and what you reused. Say that the code was written with an AI assistant |
| 5 | Challenges | Two or three from the list below, each with what you did |
| 6 | Experiments and results | Data summary, the comparison table, the selected row and why |
| 7 | Live demo | Nothing on the slide but the bot's name and a QR code to it |
| 8 | Conclusion | What works, the limits, the next step |

**Diagram for slide 4**

```
made-up + public messages -> mask -> clean -> features -> model -> answer + reasons + kind

the same bot can also collect labelled messages from the team, with consent (not used yet)
```

Built in this project: every box. Reused: NumPy underneath, aiogram for Telegram, Matplotlib for charts, scikit-learn for one comparison row, two public sets (half of the data, and rows 7 and 8), Whisper for the optional voice-to-text. The made-up messages and the first version of the code were written with an AI assistant.

**Challenges that came up while building**

- The same scam arrives many times with another sum and another site. Copies in both training and test would make the score look better than it is. They are grouped first, and a group stays in one set.
- Uzbek is written in two alphabets. One cleaning step turns Cyrillic into Latin; row 6 shows what happens without it.
- Messages carry phone and card numbers. They are hidden before saving, and the tags became useful features.
- The public data did not fit. One set calls plain adverts "spam"; the other is 27 different messages repeated to 100,000 rows. In both, only scams have links. Trained on public messages alone the model scores 0.80, against 0.96 for the same model on the mix (rows 7 and 5), so they are only half of the data. One effect is left: the bot calls a plain discount advert a scam.
- Scammers hide words from filters: `b0nus`, `k a r t a`, a Cyrillic letter inside a Latin word. One cleaning step undoes four such tricks, and the hidden-words test in `results/table.md` counts the disguised scams caught with and without it.
- One word gives a dozen letter pieces, so in a row of both the pieces drowned the words. In row 11 the two halves are weighted equally.
- The reused speech model did not hear Uzbek: 94% of the words wrong on 100 public recordings ([results/voice-fleurs-uz.md](../results/voice-fleurs-uz.md)). The bot now writes Uzbek speech down without judging it.
- There are no real messages yet. Collecting needs consent and time, so the set is a stand-in and every answer of the bot says that it is a test model.
- A plain one-time code and a bank notice about money coming in were first called suspicious. More ordinary messages of that kind were written, and both are now read as normal.
- Add your own.

## Demo, about three minutes

Speaker 4 runs it. The other three send the messages from their phones.

1. Private chat: forward a scam message. Read the answer aloud, point at the kind of scam, the deciding words and the site.
2. The same message typed in Cyrillic. Same answer.
3. A bank code message, then a notice that money came in. "Normal." Do not use a discount advert: the bot calls it a scam.
4. Send an app file. The bot names what it asks for.
5. Group: a member posts a scam, the bot warns by itself. Then `/tekshir` on a normal message.
6. Ask the professor to write a scam of their own and send it.
7. Press "🔍 Qanday aniqladim?" under an answer: every cleaning step, the deciding words and the percent against the lines. Then send the same scam with hidden words (`b0nus`, `k a r t a`).
8. `/model`: what the model learnt from and how it scored.
9. Only if voice is installed on the laptop: a voice message in Russian gets a verdict. One in Uzbek gets one too, with a line that says the answer is rough: the reused speech model hears Uzbek badly, so the words above the verdict can be wrong.
10. A screenshot of a scam message, in Latin Uzbek or Russian: the bot shows the text it read, then the verdict, and says that a reused tool did the reading. Not Uzbek Cyrillic: the reader loses four of its letters.

**Before the day**

- [ ] `models/model.npz` is on the presentation laptop (made by `python -m scamdet.train --stand-in`, 12 Dec 2026)
- [ ] The bot answers on that laptop over a phone hotspot
- [ ] `python -m scamdet.check --how "..."` answers with Wi-Fi off (the fallback if Telegram cannot be reached)
- [ ] `python -m scamdet.bot` prints "ANSWERING with the STAND-IN model (row 9a ...)", not "SAMPLE" and not "COLLECTING"
- [ ] The next two lines say "Voice messages: ON" and "Pictures: ON"
- [ ] The messages for steps 1 to 5 are saved in a chat, ready to forward
- [ ] A screen recording of the whole demo is on the laptop
- [ ] The bot is an admin of the demo group
- [ ] Nobody else is running the bot with the same token
- [ ] Every number on slide 6 matches `results/stand-in/table.md`
- [ ] Each of you has said your part aloud once, with a timer

## Questions, by the part each of you owns

**All four**

| Question | Short answer |
|---|---|
| What did you reuse? | The list in DISCLOSURE.md, including the AI assistant |
| What did the AI assistant do, and what did you do? | The first version of the code and of the slides was written with an AI assistant; DISCLOSURE.md lists it by date. Then say what you did yourself: `[FILL, each member]` |
| What are the limits? | Section 9 of the report |

**Speaker 1: the problem and the data**

| Question | Short answer |
|---|---|
| Where do the numbers on slide 2 come from? | The Central Bank's figures for January to September 2026, as reported by Gazeta.uz on 17 Nov 2026. The link is in the report |
| Where does the data come from? | 808 messages were made up for the project with an AI assistant, from typical scam and ordinary messages (`scamdet/sample.py`, `sample_more.py`). 808 come from two public sets on Hugging Face: uzbek_spam (MIT) and Uzbek_and_Russian_Phishing (Apache-2.0). The larger one says on its page that it was generated with an AI model |
| Why not real messages? | Collecting them needs consent and time, and we did not gather enough. The collecting stage of the bot is ready: consent, masking, two labels per message. So the scores compare the approaches on this set and do not say how the bot does on real messages |
| How were the messages labelled? | The made-up ones carry the label they were written with. The public ones carry their set's label. One set's "spam" includes plain adverts, which is why the bot calls a discount advert a scam |
| What is stored about a person? | Nothing from ordinary people: the message is judged and forgotten. Only a team member, after `/team` with the code and consent, can say what a message really is; then the text with phone numbers, card numbers, e-mails and @names replaced by tags is stored with the label. Nothing from groups |

**Speaker 2: the pipeline and the models**

| Question | Short answer |
|---|---|
| What is TF-IDF? | A word counts more if it is frequent in this message and rare across all messages |
| Why letter pieces? | A new ending or a misspelling still shares most pieces with the known word |
| How does Naive Bayes decide? | For each word it has learnt how much more often it appears in scam than in normal messages. It adds these up for the message |
| How is logistic regression trained? | Start from zero weights, measure the error on all training messages, move every weight a small step against its slope, repeat |
| Which model answers in the bot, and how was it trained? | A neural network written by hand in NumPy: one hidden layer of 32 tanh units, a sigmoid output. Gradient descent on batches of 32 messages with backpropagation, log loss with a small L2 penalty, at most 60 passes. After each pass the loss on the check set is measured; the best weights are kept and training stops after 6 passes without improvement |
| What does the hidden layer add? | Combinations of features, for example "link" together with "card" |
| What is backpropagation? | The chain rule, applied from the output back to every weight, to get all the slopes in one pass |
| What is the gradient check? | Each weight is nudged a little and the change of the loss is measured. It must match what backpropagation says |
| What is softmax? | It turns one score per kind into chances that add up to 1 |
| How does the bot name the kind of scam? | A second model of our own, softmax regression: one column of weights per kind, trained only on scam messages. It speaks only after the first model said "scam", and only when its own chance is at least 50% |
| What is a rule and what is the model? | Link sites, the app file warning and permissions are rules. The percent, the deciding words and the kind of scam come from the models |

**Speaker 3: the experiments**

| Question | Short answer |
|---|---|
| Why F1 and not accuracy? | Most messages are normal, so "always normal" already gets a high accuracy and catches nothing. F1 for the scam class needs both few misses and few false alarms |
| What are precision and recall here? | Precision: of the messages called scam, the share that really are. Recall: of the real scams, the share caught |
| Why three sets? | Training teaches, check chooses the model and its settings, test is looked at only for the final numbers |
| Why group near-copies before splitting? | Otherwise the test would contain messages the model has in effect already seen |
| What is early stopping? | Training of the network stops when the check-set loss has not improved for several passes, and the best weights are kept |
| How are the app's lines chosen? | On the check set: the line with the best F1 for "scam", a band below it for "not sure", a higher line for groups where a false alarm is public |
| Why did row 9 win? | The best check-set F1 is 0.98 (row 12, the vote). The network with 32 units is within one point of it and holds fewer numbers, and the rule keeps the earlier, simpler row. On the test set it scores 0.95 |
| Which mistakes are left? | At the app's line it misses 12 of the 156 scams in the test set and raises 4 false alarms. On the made-up half alone precision is 0.93 and recall 0.82; on the public half both are about 1.00, which shows how easy that half is |
| What is the vote in row 12? | Naive Bayes, logistic regression and the network each give a chance, and the average is used. The table shows whether that beats the best single model |
| Why are words and pieces weighted equally in row 11? | One word gives about a dozen pieces and one whole word, so in a plain row the pieces would drown the words |
| What does the hidden-words test show? | The scams of the test set are rewritten with four hiding tricks, and the table counts how many are still caught with and without the cleaning step. The tricks are our own, so it shows that the step works, not that every real trick is covered |

**Speaker 4: the bot**

| Question | Short answer |
|---|---|
| How is the model connected to the bot? | The bot loads `models/model.npz` once at the start. Each message goes through the same masking, cleaning and features as in training, the model gives a chance, and the lines chosen on the check set turn it into "scam", "not sure" or "normal". Nothing is trained while the bot runs |
| How does the bot find the reasons? | It takes each word out, judges again, and shows the words whose removal lowers the score most |
| What does it do with a message it cannot judge? | Another language, no text, or only words it has never seen: it says so and gives no percent |
| How good is it on Uzbek voice messages? | Weak, and the bot says so. The speech model is reused (Whisper). We measured it on 100 public Uzbek recordings: 94% of the words came out wrong. The bot still shows what it heard and judges those words, and the last line of the answer says that it is a rough one and asks for the text. Russian speech is heard well. A speech model for Uzbek is the next step |
| Does the bot learn from what people send? | No. Nothing is stored from ordinary people and nothing is trained while the bot runs |
| How does the bot read a screenshot? | It does not: a reused tool does. The text recognition that is part of macOS turns the picture into text on the laptop, and our own model judges the text. On 48 screenshots drawn by a script, 46 got the same answer as the typed message; Uzbek Cyrillic is the weak case, the tool has no Uzbek |
| What does it cost to run? | Nothing. The model is a small file that runs on the laptop's processor, and no paid service is called |

Questions on the course lectures: add them here from the lecture list.
