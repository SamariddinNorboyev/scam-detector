# Project brief (draft)

For the team's space on the course Discord. If the course gives a template, move these points into it.

**Title:** Scam message detector for Uzbek and Russian messages

**Team:** _names and student IDs_

**Problem.** People in Uzbekistan receive scam messages by SMS and Telegram every day: fake prizes, fake bank notices, app files that take over the phone. From January to September 2026 the Central Bank counted more than 39,000 card-fraud cases and 278.3 billion so'm lost. The largest named type was harmful app files sent mostly through Telegram, with 18,830 cases ([Gazeta.uz, 17 Nov 2026](https://www.gazeta.uz/en/2026/11/17/fraud-stat/)). A person who is unsure about a message has nowhere quick to ask.

**Solution.** A Telegram bot. You forward a message, and it answers whether it is a scam, how sure it is, what kind of scam, and which words decided it. It also works inside a chat when you reply to a message with the bot's name, and in a group it can check every message by itself.

**Data.** Collected by us. People send real messages to our bot after agreeing, and the bot hides personal data before saving. Until a model is trained the bot only collects and judges nothing. Every message gets two labels from two people. Goal: about 500 scam and 1,000 normal messages.

**Model.** Built from scratch in NumPy, with no ready-made model: Naive Bayes, logistic regression and a small neural network, alone and voting together, compared with a keyword baseline. A second small model names the kind of scam. The first version of this code was written with an AI assistant; we read, run and explain every part of it. We also compare cleaning choices and training with and without the data we collected. Same test set and same measure (F1 for the scam class) for every row.

**Application.** The Telegram bot, run on our own laptop. The trained model is loaded from a file. A terminal command gives the same answers without internet, as a fallback for the demo. Optional extra: voice messages, where a reused speech-to-text model (Whisper) writes down what is said and our own model judges the words; we disclose it as reused. It works for Russian. Uzbek speech is judged only roughly, and the answer says so: we measured that model on Uzbek and it got most words wrong.

**Reused.** Libraries for the Telegram connection and plots, two public datasets for comparison rows only, and an AI coding assistant (Claude) for the first version of the code, including the model code. All of it is listed in the repository.

---

## Question for the Education Assistant (draft, send it yourselves)

> Hello! Our team is building a scam message detector. We use an AI coding assistant (Claude) for the first version of the code: the Telegram bot, the data pipeline and also the model code (Naive Bayes, logistic regression and a small network in NumPy, no ready-made model). We list this in the README and on the methodology slide, and every member can explain the code. Is that acceptable? Is there any part, such as the model code, that must be written only by us?
