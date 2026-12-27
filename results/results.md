# Results: all systems on the 200 checked test messages

Scores are F1 out of 100. "Tactic F1" means macro-F1 across the 10 tactics.
"Zero-shot" = no Tamil-English (ta_en) or Telugu-English (te_en) messages in training. The final model also trains on 372 of them.

| System | Tactic F1 (all) | English | Hinglish | Tamil-Eng | Telugu-Eng | Scam F1 | Phrase F1 |
|---|---|---|---|---|---|---|---|
| Keyword rules* | 75.7 | 70.0 | 77.5 | 82.9 | 61.3 | 74.6 | 47.1 |
| Binary scam classifier | 35.7 | 34.2 | 37.5 | 41.3 | 38.0 | 80.8 | - |
| TF-IDF per tactic | 74.4 | 75.9 | 73.8 | 66.7 | 60.2 | 90.2 | - |
| MuRIL (failed to learn) | 14.5 | 14.5 | 14.4 | 18.1 | 12.5 | 73.1 | 0.0 |
| XLM-R, run 2 (zero-shot, 938 messages) | 84.4 ± 1.1 | 85.5 | 78.1 | 82.7 | 78.5 | 91.9 | 72.4 |
| XLM-R, run 3 zero-shot (1,074 messages) | 83.4 ± 0.7 | **86.3** | 77.0 | 77.1 | 74.8 | 92.2 | 70.2 |
| **XLM-R, run 3 all languages (1,446 messages, final)** | **84.9 ± 1.0** | 84.1 | **79.6** | 82.7 | **79.5** | **93.7** | **73.2** |
| LLM (Gemini 2.5 Flash, zero-shot) | 73.4 | 71.2 | 69.5 | 75.8 | 62.5 | 83.9 | 64.9 |

Each XLM-R row is the mean of 3 seeds, 20 epochs, learning rate 3e-5. Seeds: run 2 83.6, 83.7, 85.9; run 3 zero-shot 84.2, 83.6, 82.4; run 3 all languages 83.8, 84.7, 86.3.

What run 3 shows (same training code and settings, only the training data differs):
- Adding Tamil-English and Telugu-English messages raised Tamil-English from 77.1 to 82.7 and Telugu-English from 74.8 to 79.5. Each group has only 25 test messages, so these gains are uncertain.
- Overall the gain is small (83.4 to 84.9), about the size of the spread between seeds. English dropped by about 2 points.
- The final model is not clearly better than run 2 on tactic F1 (84.9 vs 84.4). Its scam F1 is higher (93.7 vs 91.9) and its false alarms are lower (5.2 vs 8.3 %).

\* The keyword lists were written after seeing the test set, so their scores are too high.

TF-IDF retrained on 2026-12-26 on all 1,446 training messages (Tamil-English and Telugu-English included): tactic F1 75.3 (en 74.9, hi 73.8, ta 67.9, te 66.4), scam F1 90.6. The row above is the zero-shot version (1,074 messages). Full table: baselines.md.

Notes:
- MuRIL collapsed in both Kaggle runs, at learning rates 5e-5 and 2e-5: it predicts almost no tactics. XLM-R is used for the demo.
- Run 1 trained XLM-R for 10 epochs and scored 71.1. Run 2 trained for 20 epochs and scored 84.4. Phrase F1 rose from 41 to 72.
- Gemini was given the 10 tactic definitions and each message (no training examples). Answers are cached in results/llm_raw/. Claude was not used, because Claude drafted the labels.
- Demo rule (scripts/train_tactic_model.py predict): AUTHORITY is dropped when the model says "not scam", as the guidelines say. For the run 2 model this changed the test score from 83.7 to 83.9.
- Threshold tuning for false alarms (done with the run 2 model): raising the scam threshold to 0.7 cuts false alarms from 15 to 10 but misses 7 scams instead of 1, and per-tactic thresholds tuned on dev lowered test from 83.7 to 82.8. So the 0.5 threshold is kept, and the demo shows scores between 0.5 and 0.9 as "Be careful" instead of "Likely a scam". Only 3 of the 15 false alarms are genuine messages; the other 12 are marked unsure or promotional.

## False alarms on genuine messages

Share of the 84 genuine test messages (benign or promotional; "unsure" left out) that each system calls a scam.
"Hard" = the 18 genuine messages that still use scam-like tactics (real OTP alerts, offers, bank notices).
Idea taken from the hard-benign tests in Scamantics and ScamBench.

| System | False alarms, all genuine | False alarms, hard genuine |
|---|---|---|
| XLM-R run 2 (3 seeds) | 9.5 / 6.0 / 9.5 % | 11.1 / 5.6 / 11.1 % |
| XLM-R run 3 zero-shot (3 seeds) | 6.0 / 4.8 / 11.9 % | 11.1 / 11.1 / 22.2 % |
| **XLM-R run 3 all languages (3 seeds, final)** | **4.8 / 6.0 / 4.8 %** | 5.6 / 16.7 / 0.0 % |
| TF-IDF per tactic (zero-shot / with Tamil-Telugu) | 8.3 / 7.1 % | 5.6 / 11.1 % |
| keyword rules | 9.5 % | 11.1 % |
| binary classifier | 39.3 % | 72.2 % |
| Gemini 2.5 Flash | 35.7 % | 55.6 % |

The general-purpose LLM and the plain spam filter raise many false alarms, mostly on real alerts that
mention OTPs, banks or offers. `report()` writes these two numbers for every system.

## Error analysis of the demo model (xlmr-all, seed 1)

All wrong answers on the 200 test messages were listed and read one by one by the AI assistant (Claude), so the grouping below is its judgement.

- 128 of 200 messages have exactly the right set of tactics. 50 more are off by one tactic, 22 by two or three.
- 40 tactics were missed and 61 were added wrongly (the test set has 363 tactic labels). The model marks too much more often than too little.
- 51 messages are wrong in all 3 seeds, so most errors come from the data or the task, not from chance.
- Scam or not: 2 of 104 scams were missed. 10 non-scams were called scams: 6 "unsure", 2 promotional, 2 benign.

| Error pattern | Example | Likely reason |
|---|---|---|
| AUTHORITY added when no real organisation is named (most of the 14 extra) | "Please contact our OFFICE", "Electricity officer", "lottery" | Our rule counts only named banks, government, police or big brands. The model learned "official-sounding" |
| AUTHORITY missed on a brand or government name (9) | "JIO WiFi TOWER", "EPF account", "Flipkart authorized vendor" | Many names, few training examples of each |
| URGENCY added for any time word (10) | "Loan 1 ghante mein", "Verification 24 hrs mein hogi" | The time describes a service, it does not push the reader |
| PAYMENT_REQUEST mixed up with other money words (8 added, 6 missed) | Added: "50000/ kiraya" (rent offered to the reader). Missed: "Rs. 2,999 invest pannunga" | An amount alone does not say who pays whom |
| Safety advice read as a request | "OTP yarkittaum solladheenga" (Tamil: do not tell anyone the OTP) | The model missed the Tamil "do not" |
| Short scams with few clues missed (2) | "India Post: Address verification required for your parcel. Click here." | Looks like a real delivery notice |

- The two benign false alarms are a Tamil-English SBI alert (score 0.62) and "Meeting reschedule ho gayi hai ... join kar lena link par" (0.67). Both show as "Be careful" in the demo, not "Likely a scam".
- A few "errors" may be label mistakes. In "Pay Rs 10 on this link" the model marks LINK_OR_APP and our label does not. The test labels were not changed after seeing the predictions, because that would make the scores unfair.

What would help most: more training examples of named brands and of official-sounding words with no name, time words that do not push the reader, and Tamil/Telugu "do not share" alerts.

## Long messages (demo only)

The model reads at most 128 tokens. Every test message fits, so the scores above are not affected, but in the demo a scam placed
after a long friendly opening used to score 0.5 % ("Looks safe"). The demo now reads long messages in overlapping 40-token parts and
keeps the highest scam score. Small check: 24 test scams, each hidden among 8 genuine messages, and 24 texts of 9 genuine messages.

| Reading method | Scams found | Tactics found (of 73) | Genuine texts called scam |
|---|---|---|---|
| First 128 tokens only (old) | 9 / 24 | 19 | 2 / 24 |
| 110-token parts | 19 / 24 | 55 | 9 / 24 |
| 80-token parts | 21 / 24 | 61 | 8 / 24 |
| 60-token parts | 22 / 24 | 64 | 9 / 24 |
| **40-token parts (used)** | **23 / 24** | **69** | 9 / 24 |

The cost is more false alarms on long genuine text, so the demo says so. The texts are glued together from test messages and the part size
was picked on them, so treat these numbers as a rough guide, not a test score.

A larger check followed on 27 December 2026 with 250 messages of 400 characters or more (`scripts/build_long_sets.py`, demo model, one seed, `long_before.json`).
The genuine ones are 40 real and 60 AI-written messages, with the labels of their sources.

| Long messages | Called scam (0.5 or more) |
|---|---|
| Genuine | 10 / 100 (real ones: 4 / 40) |
| The same texts with one test scam hidden inside | 88 / 100 |
| Real long scams | 37 / 50 |

So false alarms are fewer than in the first small check, but about a quarter of real long scams are missed. A training run with long messages is
prepared (`kaggle/train_long_messages.ipynb`) but has not been run.

## Real Tamil-English text

The Tamil-English test messages are mostly AI-written, so the demo model was also run on 400 random real Tamil-English YouTube comments
(TamilMixSentiment, Chakravarthi et al. 2020, CC BY 4.0; test split, 5-40 words, "not-Tamil" left out). It called 1 of 400 a scam (score 0.53).
This shows that real Tanglish spelling alone does not set it off. It is an easy test: comments about films do not look like bank alerts,
and it says nothing about how many real Tamil scams are found. Real Tamil and Telugu SMS are still needed for that.

## Real SMS from Indian phones

The demo model was also run on real SMS from RevisedIndianDataset (github.com/shshnk158/Multilingual-SMS-spam-detection-using-RNN, about 2017-2018,
no licence given, so it is used only for this check and is not copied into the project). Random samples, near-identical messages counted once,
messages already in our data left out. The labels are the authors' own, and their "spam" means mostly adverts, not scams.

| Sample | Messages | Called scam (0.5 or more) | "Likely a scam" (0.9 or more) |
|---|---|---|---|
| Genuine, English letters | 200 | 10 (5.0%) | 2 |
| Adverts ("spam"), English letters | 100 | 8 | 1 |
| Telugu script (45 genuine, 5 adverts) | 50 | 8 | 4 |

The 5.0% on real genuine SMS agrees with the 5.2% false alarms on the test set. Several of the 10 are job offers that may really be doubtful.
Telugu script is weaker: the model was not trained for it, and it often flags Jio "data finished" alerts. The website already warns about non-English letters.
The set has almost no Telugu-English and no Tamil-English messages, so it does not test how many real Tamil or Telugu scams are found.

## Disguised words (demo only)

Scammers hide words from filters: `0TP`, `b l o c k e d`, or invisible characters inside a word. The demo now undoes this before the model
reads the message, and shows a danger note. All 200 test messages were disguised in three ways by a script (demo model, one seed).

| Disguise | Tactic F1 before | Tactic F1 after | Scam F1 before | Scam F1 after |
|---|---|---|---|---|
| None | 83.8 | 83.8 | 94.4 | 94.4 |
| Digits for letters (0TP, bl0ck) | 80.3 | 84.4 | 90.3 | 94.4 |
| Letters spaced out (O T P) | 74.3 | 81.1 | 89.0 | 93.5 |
| Invisible characters in words | 33.5 | 83.8 | 43.3 | 94.4 |

The first two tests disguise the same words that the fix knows, so they show the best case: a disguised word outside that list is not repaired.
The danger note appeared on 0 of the 649 genuine labelled messages, and on 0 of 6,658 real genuine messages in the pool.
The normal test scores did not change. With the newer bank addresses and the call-forwarding rule, the strong link warning fires on
0 of 649 genuine messages and 94 of 924 scams (91 before).

## Tried and not kept: averaging for long messages

To lower false alarms on long genuine text, the average of the 40- and 80-token readings was tried. On the first sample false alarms fell
from 6 to 2 of 24, but on a fresh sample there was no gain (4 and 4) and one more scam was missed. The simple 40-token rule was kept.
