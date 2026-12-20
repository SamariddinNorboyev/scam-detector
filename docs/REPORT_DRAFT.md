# Report (draft)

A skeleton that follows the grading criteria. Every `[FILL]` needs a number or a sentence from your own run on collected messages. Nothing from `results/sample/` may be copied here: those numbers come from made-up messages.

## 1. Problem

People in Uzbekistan get scam messages by SMS and Telegram every day: fake prizes, fake bank notices, app files that take over the phone. From January to September 2026 the Central Bank counted more than 39,000 card-fraud cases and 278.3 billion so'm lost; the largest named type was app files sent mostly through Telegram, with 18,830 cases ([Gazeta.uz, 17 Nov 2026](https://www.gazeta.uz/en/2026/11/17/fraud-stat/)). A person who is unsure about a message has nowhere quick to ask.

Who it helps: anyone who uses Telegram, and most of all people who are not used to judging links and files.

## 2. Solution

A Telegram bot. Forward a message and it answers: scam, not sure or normal, how sure, which words decided, and where the link really leads. For a scam it names the kind (prize, bank, app file and so on) and gives advice that fits. A button shows how the model read the message, step by step. In a group it warns by itself when it is very sure.

## 3. Dataset

- **Collected by us** with our own bot. Before it had a model it only collected: it asked for consent, saved the masked message and asked its label, and judged nothing. `[FILL: how many people, over which dates]`
- **Personal data** is hidden before saving: phone, card, account, e-mail, @name; of a link only the site name is kept.
- **Labels.** Rules in [LABELING.md](LABELING.md). Every message got two labels from two people. Agreement: `[FILL: share agreed and Cohen's kappa, from results/data_summary.md]`. Disputed messages were left out: `[FILL: count]`.
- **Size.** `[FILL: the table from results/data_summary.md: messages, scam, normal, groups per set; languages; scam types]`
- **Public sets** were used for training in experiments 7 and 8 only, never for checking or testing. Both are generated, not collected: one has 1,952 different messages and a wider meaning of "spam" than our "scam", the other is 27 different messages repeated to 100,000 rows. In both, only the scam class has links. Details in [DISCLOSURE.md](DISCLOSURE.md). `[FILL: read 40 random "spam" rows of the first set and count how many are scam by our rules]`

## 4. Pipeline

| Step | What it does | Why |
|---|---|---|
| Mask | Personal data and links become tags | Privacy, and the model should learn "a phone number", not one number |
| Links | A link keeps only its ending | A site name is new every day; the ending (.top, .xyz) repeats |
| Apostrophes, small letters | One spelling for o' and g' | Otherwise one word becomes several |
| Tricks | `b0nus`, `k a r t a`, a Cyrillic "о" inside a Latin word and stretched letters are written back | Scammers hide words from filters; the hidden-words test in section 6 shows the effect |
| Cyrillic to Latin | One alphabet | Uzbek is written in both; experiment 6 shows the effect |
| Digits to 0 | "5 000 000" becomes "0 000 000" | The model should learn "a sum", not one sum |

Before-and-after examples: `[FILL: two or three tables from results/cleaning_examples.md]`.

**Split.** Near-identical messages are grouped first (the same scam is sent many times with another sum and another site). A group never sits in two sets. Training 60%, check 20%, test 20%.

## 5. Models

All written by hand on NumPy, with no ready-made model:

- features: words, letter pieces of 3 to 5 letters, or both weighted equally, with TF-IDF weights; in experiment 11 also signs of how a message is written (capitals, "!!", mixed alphabets);
- Naive Bayes; logistic regression trained by gradient descent; a network with one hidden layer and its own backpropagation; the three voting together (the average of their answers);
- a second model, softmax regression, that names the kind of scam after the first model said "scam";
- a gradient check that compares backpropagation with measured slopes: largest gap `[FILL: from results/table.md]`.

The first version of this code was written with an AI assistant and read, run and explained by us. See section 10.

## 6. Experiments

One measure for every row: F1 for the scam class, with precision and recall, on the same test messages. Accuracy is shown too, but a model that always says "normal" already reaches `[FILL]` accuracy, which is why it is not the main measure.

`[FILL: the comparison table from results/table.md]`

- **Models compared:** rows 1 to 5, 9 and 12.
- **Features compared:** row 11 against rows 4 and 5.
- **Data preparation compared:** row 6 against row 5.
- **Data versions compared:** rows 7 and 8 against row 5. `[FILL: did the public sets help? Look at precision: a model that learnt "a link means scam" raises false alarms on real bank and shop messages]`
- **Settings compared:** every run is in `results/log.csv`. `[FILL: which settings were tried and which won]`
- **Own code against a library:** row 10 against row 5.

**Why this one.** `[FILL: the "Why this one" paragraph from results/table.md: the result that decided it and the trade-off accepted]`

**Does more data help?** `[FILL: learning_curve.png and one sentence]`

**Which scam types are caught?** `[FILL: recall_by_type.png and one sentence]`

**Is the kind of scam named right?** `[FILL: from "What kind of scam" in results/table.md: how many held-out scam messages got the right kind, against always naming the most common kind, and the kinds it gets wrong]`

**Hidden words.** `[FILL: the table from "Hidden words" in results/table.md]` The disguise is our own and the cleaning step was written against these four tricks. So the table shows that the step does its job, not that every trick of a real scammer is covered.

## 7. Error analysis

`[FILL: read every row of results/errors.md, write the reason, then group the reasons here: for example short messages, new wording, messages from real banks that look like scam]`

## 8. Application

- One Telegram bot, run on our laptop with `python -m scamdet.bot`. It loads `models/model.npz` once at the start. Nothing is trained in the app.
- The button under an answer (or `/qanday`) shows the cleaning steps, the deciding words and the percent against the lines. `/model` shows what the model learnt from and how it scored.
- `python -m scamdet.check` gives the same answers in the terminal with no internet. It is the fallback for the demo.
- The app says "scam" from `[FILL]`, "not sure" from `[FILL]`, and the group guard speaks from `[FILL]`. The lines were chosen on the check set.
- Rules, shown as rules: where a link leads, the warning for app files, the permissions an `.apk` asks for.
- Unexpected input gets a clear answer: voice, pictures, very short or long text, other languages, unknown words, unknown commands. If a handler fails, the person gets an apology and the bot keeps running.
- Optional: voice messages. A reused speech-to-text model (Whisper large-v3-turbo, on the laptop) writes down what is said, and our own model judges the words. The answer shows what was heard and says that a reused model heard it. Measured so far: Russian, 12 phrases read by a computer voice, 9 of 150 words different; Uzbek, 100 public recordings (FLEURS), 94% of the words wrong ([results/voice-fleurs-uz.md](../results/voice-fleurs-uz.md)). So Russian speech is judged. Uzbek speech is judged too, and the answer says that it is a rough one. `[FILL from results/voice.md, if you record real people: wrong words by language, and how often a recording gets the same verdict as its typed text. Leave this point out if voice was not installed.]`

## 9. Limits and what comes next

- The model knows only wording close to what was collected. New scams need new data.
- Once the bot answers, a person labels after seeing its answer, so those labels can lean towards it. A second label from the team corrects this.
- The kind-of-scam model learns only from scam messages, far fewer than the first model has. Rare kinds are named badly. `[FILL: which ones, from the table]`
- The cleaning step knows four hiding tricks. A new trick passes until it is added.
- Voice: the reused speech model does not hear Uzbek (94% of the words wrong on public recordings), so only Russian voice messages are judged.
- `[FILL: limits you found yourselves]`
- Next steps: [ROADMAP.md](ROADMAP.md).

## 10. What we built and what we reused

`[FILL: copy the tables from DISCLOSURE.md, with the "Checked by" column filled in]`

## 11. Who did what

| Member | Work | Commits |
|---|---|---|
| `[FILL]` | | |
