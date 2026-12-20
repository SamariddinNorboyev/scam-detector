# Next steps and ideas

Written 11 Dec 2026. The facts below were collected that day by an AI research pass. Open each link before you quote it in the report.

## What works today

| Part | State |
|---|---|
| One bot, two stages (`python -m scamdet.bot`). Collecting: consent, masking, two labels per message, daily report. Answering: private chat, group guard, `/tekshir`, Guest Mode, own-label buttons for the team only, with consent | Tested against a fake Telegram |
| "How did you decide?" (button and `/qanday`), the model card (`/model`), the same answers in the terminal (`python -m scamdet.check`) | Tested |
| Cleaning, with a step that undoes four word-hiding tricks; grouping of near-copies; 60/20/20 split | Tested |
| Three models, their vote and two baselines, written by hand; gradient check | Tested |
| A second own model that names the kind of scam, with advice per kind | Tested. On the made-up sample it is right for 21 of 52, so it needs real data |
| Fourteen experiment rows, table, log, charts, error list, hidden-words test, saved model | Runs on the made-up sample, rows 7 and 8 with the real public sets |
| Reading the permissions of an `.apk` | Tested on a file made for the test |

Missing: real messages. Every number so far comes from made-up ones.

## Where the money is lost

Central Bank complaints, 1 January to 1 October 2026 ([Kun.uz, 16 Nov 2026](https://kun.uz/en/news/2026/11/16/malware-scams-cost-uzbekistanis-uzs-79-billion-since-january-60854)):

| How | Cases | Lost |
|---|---|---|
| App files (`.apk`) | 18,830 | 79.3 bn so'm |
| Telegram account taken over | 2,808 | 21.9 bn so'm |
| Victim followed instructions on the phone | 611 | 27.7 bn so'm |

The article does not mention voice or AI. No confirmed case of a cloned voice message in Uzbekistan was found. The State Security Service warned in April 2026 that recorded calls can be used to fake a voice ([UzDaily](https://www.uzdaily.uz/en/uzbek-security-warns-of-surge-in-scam-calls/)). In Russia, hacked Telegram accounts sent voice messages cloned from the owner's own old recordings in late 2023 ([Anti-Malware.ru, 10 Jan 2024](https://www.anti-malware.ru/news/2024-01-10-114534/42590)).

So "scammers usually use text-to-speech tools" is not supported by what was found. The reported pattern is a clone of a known person's voice, sent from that person's hacked account.

## Ideas, judged

| Idea | Helps people? | Can we build it? | Is it needed? | Verdict |
|---|---|---|---|---|
| Look inside `.apk` files and name what they ask for | Yes. A concrete reason not to install | Done as a rule. Needs a try on real files | Yes. The largest loss | In the prototype |
| "A friend asks for money" check with the advice to phone them | Yes | The second model and the advice are built. Needs collected examples: the made-up sample is too small to learn it | Yes. 2,808 takeovers | In the prototype, not yet reliable |
| Age of the site in a link ("registered 3 days ago") | Yes | Yes. Free registry lookup (RDAP), no account, works for .uz, .top, .xyz | Likely. New sites are typical for scams; not measured here | Next |
| Voice message to text, then the same model | Partly | Built and running on the development laptop with a reused speech model. Russian works in a first trial. Uzbek does not: 94% of the words wrong on 100 public recordings. Uzbek speech is judged too since 12 Dec 2026 (the team's choice), and the answer says that it is a rough one | Unknown. No numbers on scam voice messages | Built for Russian. Uzbek needs its own speech model |
| "Does this voice sound computer-made?" | Risky if it reassures | As an experiment, yes. As a reliable check, no | Unknown | Experiment only |
| Name the tool that made the voice | No practical use for a victim | Only among tools we generate ourselves | No | Table in the report, not a feature |
| Read text from screenshots | Yes | Built on 12 Dec 2026 with the text recognition that is part of macOS (reused). Uzbek is not among its languages: Latin reads well, Cyrillic loses ў қ ғ ҳ | Trial on 48 drawn screenshots: 46 the same answer as typed (results/picture-trial.md). Real screenshots not tried | Built, macOS only |
| One tap to ask a trusted relative | Maybe | Yes, needs stored links between people with consent | Not checked | Later |

## The voice idea, honestly

Three levels. Promise only the first two, and the second only as an experiment.

**Level 1. Voice to text, then the text model.** Needs a speech-to-text model, which is reused and must be disclosed. Uzbek models exist with self-reported word error rates of 12 to 26% ([BuzzASR](https://huggingface.co/BuzzASR/uzbek), [rubaiSTT](https://huggingface.co/islomov/rubaistt_v2_medium)). Run it on the laptop so that nobody's voice leaves it. New experiment row: the test messages read aloud, transcribed, then judged, against the same messages typed. About 1 to 2 days. Speed and memory on the presentation laptop: not checked.

Status, 12 Dec 2026: built (`scamdet/voice.py`, README "Voice messages"). The model is Whisper large-v3-turbo through faster-whisper, free and on the laptop; it is installed on the development laptop and the bot answers voice messages with it. What was tried and how long it takes is in the README. Two things were learned on the way. The package reads the first half minute of a sound twice, so our code keeps the first reading; with that and eight processor threads instead of four, a short message went from about 13 seconds to about 5. And Apple's graphics chip was about twice as fast again, but the package calls that way experimental and it failed now and then with the package's own code, so the bot stays on the processor. Uzbek was then measured on 100 recordings of the public FLEURS set ([results/voice-fleurs-uz.md](../results/voice-fleurs-uz.md)): 94% of the words wrong, and the model's first guess of the language was never Uzbek. In the half it wrote in Latin letters, 28.5% of the letters were wrong, which agrees with the 28.4% published for Whisper large-v3 ([BuzzASR's card](https://huggingface.co/BuzzASR/uzbek)). So the bot first wrote Uzbek speech down without judging it. Uzbek speech is judged too since 12 Dec 2026 (the team's choice), and the answer says that it is a rough one. Left to do: a speech model for Uzbek. The candidate is rubaiSTT v2 medium (Apache-2.0): a 3 GB download that has to be converted to CTranslate2 once and then measured on the same 100 recordings. Also left: recordings of real people on a phone, in both languages.

**Level 2. Computer voice or human voice.** This can be the team's own second model, which fits the course well:

- Data made by the team: members and friends read about 100 messages aloud, and the same texts are generated with 5 or 6 tools that speak Uzbek or Russian (for example Microsoft Edge voices, Yandex SpeechKit, Meta MMS, Silero, Aisha).
- Features by hand in NumPy (sound cut into short frames, spectrum, MFCC), then the logistic regression and network that are already written.
- Four test rows, all reported: tools seen in training; one tool never seen; clips sent through Telegram first; speakers never seen.

Expect a high score on the first row and a poor one on the second. Published detectors go from 1 to 22% error on known generators to 37 to 80% on real-world audio ([In-the-Wild](https://arxiv.org/html/2203.16263v4)), and some learned the length of the silence instead of the voice ([study](https://arxiv.org/pdf/2106.12914.pdf)). No public set of synthetic Uzbek speech was found. About 4 to 6 days with the recording.

In the app it may only say "signs of a computer voice were found". It must never say "this is a real person": a cloned voice from a tool it has not seen will pass.

**Level 3. Which tool made it.** Among known tools a large network reaches about 94% ([source tracing, 2025](https://arxiv.org/html/2507.06470v1)); unknown tools are the open problem. On real scam audio the tool is unknown, the audio is compressed and the voice is cloned. Show a table of "which of our own tools" in the report. Do not put it in the app.

## What would make the project memorable

1. Let the audience attack it. Anyone writes a scam of their own, the bot judges it live and shows which words decided. Then they hide the words (`b0nus`, `k a r t a`) and the "how" button shows the bot reading them anyway.
2. Forward an app file and get "this app asks to read your SMS".
3. One slide of an honest failure with numbers, for example the voice detector on a tool it never heard. Graders give points for limitations.

## Order of work

| # | Step | Done when | Rough effort |
|---|---|---|---|
| 1 | Create the bot in @BotFather, run setup, start `python -m scamdet.bot` and collect | 500 scam and 1,000 normal messages, two labels each | The whole period, everyone |
| 2 | Proofread the bot texts in Uzbek and Russian | A native speaker has read `collect/texts.py` and `app/texts.py` | 1 hour |
| 3 | Train on real data, then restart the bot: it now answers. The public sets are fetched once per laptop (`python -m scamdet.public --download`) | `results/table.md` has all fourteen rows | 1 day |
| 4 | Error analysis | Every row of `results/errors.md` has a reason | Half a day |
| 5 | Try the app file reader on real `.apk` files from collected scams | Permissions are named correctly for 5 files | Half a day |
| 6 | Keep the test set fixed between trainings | New messages never move old ones between sets, so the numbers stay comparable | Half a day |
| 7 | Check the kind-of-scam model on real data | The report says for which kinds it is right, and "phone them first" appears for real money requests | Half a day |
| 8 | Site age for links | The answer shows the registration date, and skips it silently when the lookup fails | 1 day |
| 9 | Voice level 1: install a speech model for Uzbek and measure it on the same 100 public recordings; record 20 to 40 phrases of real people in Uzbek and Russian and measure those. Done so far: Russian with a computer voice, and Uzbek with the current model, which failed | `results/voice.md` has the wrong-word share by language and the share of same verdicts, and Uzbek speech is judged | 1 to 2 days |
| 10 | Voice level 2 as an experiment | Four test rows in the report | 4 to 6 days |
| 11 | Report, slides, demo rehearsal on the presentation laptop, screen recording | [PRESENTATION.md](PRESENTATION.md) checklist is ticked | 2 days |

Steps 1 to 4 and 11 are the project. Steps 5 to 8 make it stronger. Do 9 and 10 only if 1 to 4 are on track.

## Open questions

- Presentation date. The team has four members.
- The Education Assistant's answer on AI-written code (draft question in [PROJECT_BRIEF.md](PROJECT_BRIEF.md)).
- The course's lecture topics, for the question sheets.
