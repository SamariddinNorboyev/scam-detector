# Results

**STAND-IN DATA. The team collected none of these messages: about half are made up and half come from public sets made by other people. The numbers compare the approaches on that data. They say nothing about real messages.**

Made by `python -m scamdet.train --stand-in` on 2026-12-12 09:28. Seed 0.

## Comparison

| # | Approach | What changed | Check F1 | Test F1 | Test precision | Test recall | Test accuracy | 5-fold F1 | Selected |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Always "normal" | – | 0.00 | 0.00 | 0.00 | 0.00 | 0.52 | – |  |
| 2 | Keyword rules | Hand-written list of 23 signs | 0.49 | 0.41 | 0.98 | 0.26 | 0.64 | – |  |
| 3 | Naive Bayes (own) | Words | 0.96 | 0.96 | 0.93 | 0.99 | 0.96 | 0.93 ± 0.02 |  |
| 4 | Logistic regression (own) | Words | 0.97 | 0.96 | 0.93 | 0.99 | 0.96 | 0.95 ± 0.02 |  |
| 5 | Logistic regression (own) | Letter pieces, 3 to 5 letters | 0.97 | 0.96 | 0.97 | 0.95 | 0.96 | 0.93 ± 0.03 |  |
| 6 | Logistic regression (own) | As 5, without the Cyrillic-to-Latin step | 0.95 | 0.96 | 0.96 | 0.96 | 0.96 | – |  |
| 7 | Logistic regression (own) | As 5, trained only on the rest of the public sets | 0.80 | 0.80 | 0.72 | 0.91 | 0.78 | – |  |
| 8 | Logistic regression (own) | As 5, the rest of the public sets added | 0.93 | 0.92 | 0.92 | 0.91 | 0.92 | – |  |
| 9a | Neural network (own) | Letter pieces, 32 hidden units | 0.98 | 0.95 | 0.97 | 0.92 | 0.95 | 0.96 ± 0.02 | ✔ |
| 9b | Neural network (own) | Letter pieces, 64 hidden units | 0.98 | 0.97 | 1.00 | 0.94 | 0.97 | – |  |
| 9c | Neural network (own) | Letter pieces, 128 hidden units | 0.97 | 0.96 | 0.99 | 0.94 | 0.97 | – |  |
| 10 | Logistic regression (scikit-learn) | Same features as 5, library code | 0.98 | 0.96 | 0.97 | 0.94 | 0.96 | – |  |
| 11 | Logistic regression (own) | Words (as 4) and letter pieces (as 5) weighted equally, plus style signs | 0.98 | 0.97 | 0.97 | 0.97 | 0.98 | 0.96 ± 0.02 |  |
| 12 | Three own models voting | Naive Bayes, logistic regression and network on the features of 11, answers averaged | 0.98 | 0.98 | 0.98 | 0.99 | 0.98 | 0.95 ± 0.01 |  |

- F1, precision and recall are for the scam class, at the 0.5 line.
- Every row is measured on the same 324 test messages (156 scam). The check set has 324 messages.
- The winner is chosen on the check set only. The test set decides nothing.
- 5-fold F1: the same approach trained five times, each time measured on a fifth of the training and check messages it did not see. Mean ± spread.
- Row 10: comparison only, never selected.

## Why this one

Row 9a (Neural network (own), letter pieces, 32 hidden units) is the final model. Its F1 on the check set is 0.98. Row 12 scored 0.98, which is within one point, so the simpler approach was kept: it holds 387,713 numbers against 456,415. The hand-written keyword rules reach 0.49 on the same messages, which is what a model has to beat to be worth having.

## The final model in the app

- Row 9a: Neural network (own), letter pieces, 32 hidden units.
- It learnt from 500 made-up sample messages and 468 messages from public sets made by other people (uzbek_spam 458, uz_ru_phishing 10).
- Settings: `{"hidden": 32, "step": 1.0, "rounds": 60, "batch": 32, "l2": 1e-05, "patience": 6, "seed": 0, "vocabulary": 12114}`. It holds 387,713 numbers.
- The app says "scam" from 0.50, "not sure" from 0.30, and the group guard speaks from 0.80. These lines were chosen on the check set.
- On the test set at the app's scam line: precision 0.97, recall 0.92, F1 0.95 (4 false alarms, 12 missed).
- The same on the made-up messages alone (148 of the test messages): precision 0.93, recall 0.82, F1 0.87.
- The same on the public-set messages alone (176 of the test messages): precision 1.00, recall 0.99, F1 0.99.
- Gradient check of the network's backpropagation: largest gap 4.4e-09.

## What kind of scam

After the first model says "scam", a second model of our own (softmax regression, `scamdet/models/softmax.py`) names the kind, so the bot can give advice that fits. It learnt from the 233 scam messages of the training set that carry a kind.

On the 131 scam messages of the check and test sets it named the right kind for 98 (75%). Always naming the most common kind would be right for 21 (16%).

| Kind | Messages | Named right |
|---|---|---|
| apk | 20 | 18 |
| bank | 21 | 19 |
| job | 23 | 9 |
| money | 7 | 6 |
| other | 23 | 15 |
| prize | 9 | 9 |
| state | 20 | 14 |
| vote | 8 | 8 |

## Hidden words

Scammers change how a word is written so that a filter no longer knows it: `b0nus`, `k a r t a`, a Cyrillic "о" inside a Latin word. `scamdet/attack.py` rewrites the 156 scam messages of the test set that way: once about half of the longer words in each, once every longer word. The final model is trained twice: with and without the cleaning step that undoes the tricks.

| The model reads the text | Caught as sent | Half of the words disguised | Every word disguised |
|---|---|---|---|
| without the step that undoes the tricks | 144 of 156 | 142 of 156 | 139 of 156 |
| with it (the final model) | 144 of 156 | 144 of 156 | 144 of 156 |

The disguise is our own and the step was written against these four tricks. The table shows that the step does its job, not that every trick of a real scammer is covered.

## Charts

![f1_by_experiment.png](f1_by_experiment.png)
![learning_curve.png](learning_curve.png)
![recall_by_type.png](recall_by_type.png)
