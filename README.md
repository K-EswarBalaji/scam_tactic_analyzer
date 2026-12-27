# Scam Tactic Analyzer for Code-Mixed Messages

Scam messages in India often mix languages, such as Hindi or Tamil written in English letters. Most spam filters
only say "spam" or "not spam". This project also shows **how** the message is trying to trick you.

Paste a message or upload a screenshot, and the website shows:

- A verdict: **Likely a scam**, **Be careful** or **Looks safe** ("Cannot tell" when the message is too short to judge)
- Which of 10 manipulation tactics it uses, such as urgency, fake authority, threats, or asking for an OTP or payment
- The exact words that give each tactic away
- A warning for fake bank links, and advice on what to do next

**Example:** "Your SBI account will be blocked today. Share your OTP."
"SBI" is fake authority, "will be blocked" is a threat, "today" is urgency, and "Share your OTP" asks for private details.

![The demo page](docs/demo_screenshot.png)

The answer is advice and can be wrong. If you have lost money to a scam in India, call the cyber fraud helpline **1930**.

## Why this project

- **Mixed languages are hard for filters.** People write "Aapka account block ho jayega" or "OTP share pannunga" in English letters. Many tools are built mainly for plain English.
- **"Spam" is not a useful answer.** If people see *which trick* is used, they can spot the next scam on their own.
- **Real alerts look like scams.** A true bank message also says "OTP" and "account". A useful tool must not shout "scam" at every one of them.

## The ten tactics

| Tactic | What it does | Example words |
|---|---|---|
| Urgency | Pushes you to act fast | "abhi", "udane", "within 24 hours" |
| Fake authority | Claims to be a bank or office | "SBI", "RBI", "CBI" |
| Reward | Says you won something | "25 lakh lottery" |
| Threat | Warns that you will lose out | "account will be blocked" |
| Asks for details | Wants your OTP, PIN or KYC | "share the OTP" |
| Asks for money | Wants you to pay or transfer | "5000 processing fee" |
| Link, call or app | Wants a click, call or install | "click here", "install this app" |
| Too-good offer | Promises far too much | "earn 5000 daily from home" |
| Secrecy | Tells you to keep it to yourself | "kisi ko mat batana" (Hindi: do not tell anyone) |
| Emotional pressure | Plays on love or worry | "Amma, nenu hospital lo unna" (Telugu: Mom, I am in hospital) |

One tactic alone does not make a message a scam. A real bank alert can contain one too, so the scam score is a separate answer.

## How it works

1. **Clean the text.** Scammers write `0TP` or `b l o c k e d`, or hide invisible characters inside words. The program undoes this first.
2. **Read it with the model.** XLM-RoBERTa is a language model that already knows about 100 languages. It was trained further on 1,446 labelled messages. It gives two kinds of answers:
   - for the whole message: which tactics are present, and how likely it is a scam
   - for each word: which tactic that word belongs to, which makes the coloured highlights
3. **Check the links with fixed rules.** For example, `sbi-kyc-update.in` uses the bank's name but is not the bank's website. The program never opens a link.
4. **Show the result.** A score of 90% or more is "Likely a scam", 50 to 90% is "Be careful", and below 50% is "Looks safe". A strong link warning raises "Looks safe" to "Be careful".

Long messages are read in overlapping parts, so a scam hidden after a friendly opening can still be found.

## Results

Tested on 200 messages that were not used in training: 80 Hinglish, 70 English, 25 Tamil-English and 25 Telugu-English.
Scores are out of 100.

| System | Naming the right tactics (F1) | Spotting scams (F1) | Genuine messages wrongly called scam |
|---|---|---|---|
| **This model (XLM-RoBERTa, mean of 3 training runs)** | **84.9** | **93.7** | **5.2%** |
| Gemini 2.5 Flash, given no examples | 73.4 | 83.9 | 35.7% |
| TF-IDF, a simple word-counting model | 75.3 | 90.6 | 7.1% |
| Plain spam filter (scam or not only) | 35.7 | 80.8 | 39.3% |

**F1** is one number that drops both when the system misses something and when it raises a false alarm. 100 is perfect.
For marking the exact evidence words, this model scores 73.2 and Gemini 64.9.

- **Changed messages:** with typos, capital letters, emoji, SMS short forms or short links added, the tactic score drops by 1.1 points at most.
- **More detail:** scores for each language, false alarms and an analysis of the mistakes are in [results/results.md](results/results.md).

## Limits

- Most of the Tamil-English and Telugu-English messages were written by AI, because no free set of real ones was found. There are only 25 of each in the test set, so those scores are uncertain.
- The labels were drafted by an AI. One person checked all the test labels and part of the training labels. There was no second checker.
- Long messages are harder: in a separate check, 10 of 100 long genuine messages were called scams, and 13 of 50 real long scams were missed.
- Messages in Hindi, Tamil or Telugu script are not reliable. The model was tested on English letters.
- It reads only the message. It does not know who sent it, and it does not handle voice calls.

## What is not in this repository

- **The trained model**, because it is too big for GitHub (556 MB). The demo needs it in `results/model_xlmr-all/` and tells you if it is missing. With it, the demo runs offline.
- **The messages and their labels**, because some sources do not allow their text to be shared.

So you can read all the code and results here, but to run the demo you first need to train the model on your own labelled messages.
Step 7 in the Pipeline table shows how.

## Setup

```
python -m pip install -r requirements.txt
```

## Pipeline

| Step | Command | Output |
|---|---|---|
| 1. Download public sources | `python scripts/download_sources.py` | `data/raw/*` + `data/raw/MANIFEST.json` (URL, sha256, licence) |
| 2. Merge into one pool | `python scripts/build_pool.py` | `data/interim/pool.parquet`, `pool.csv`, `pool_report.md` |
| 3. Draw the test set | `python scripts/sample_pilot.py` | `annotation/pilot/*` (200 messages; labels drafted by an AI, checked by the author: `test200_gold.jsonl`) |
| 4. Build training labels | `python scripts/build_ai_labels.py`, then `python scripts/build_train_checked.py` | `annotation/train/train_checked.jsonl` (1,446) and `train_checked_no_tate.jsonl` (1,074, no Tamil/Telugu) |
| 5. Baselines | `python scripts/run_baselines.py` | keyword, binary, TF-IDF: `results/baselines.md` |
| 6. LLM comparison | `python scripts/run_llm_baseline.py` (needs `GEMINI_API_KEY` in `.env`) | `results/gemini-2.5-flash.json` |
| 7. Main model (GPU) | `python scripts/make_kaggle_bundle.py`, then run `kaggle/train_on_kaggle.ipynb` on Kaggle | `results/model_*`, `results/xlmr-*.json` |
| 8. Robustness | `python scripts/run_robustness.py` | `results/robustness.md` |
| 9. Demo | `python demo/app.py` (add `--phone` for a phone on the same Wi-Fi) | http://127.0.0.1:5000 |
| Long messages | `python scripts/build_long_sets.py`, then `kaggle/train_long_messages.ipynb` (prepared, not run yet) | `annotation/train/long_train.jsonl`, `annotation/pilot/long_eval.jsonl` (100 genuine, 100 with a hidden scam, 50 long scams) |
| Second labeller (optional, not done) | `python scripts/friend_check.py make`, later `compare` | agreement on 50 test messages |
| Tests | `python tests/test_text.py`, `python tests/test_evaluate.py`, `python tests/test_links.py`, `python tests/test_demo.py` (needs the trained model) | |

Scores (`src/sta/evaluate.py`): per-tactic macro-F1 (main), scam F1, word-level evidence-phrase F1,
and the false-alarm rate on genuine messages. The demo also runs a rule-based link check
(`src/sta/links.py`: fake bank/brand domains, short links, `.apk` files, `*401*` call-forwarding codes); it never opens a link.
Before the model reads a message, `undisguise` in `src/sta/text.py` undoes hidden characters, look-alike letters, `0TP`-style digits and spaced-out words.
The page loads nothing from other websites. Its fonts (IBM Plex, SIL Open Font License) are in `demo/fonts/`.
Screenshots are read in the browser by Tesseract.js 6.0.1 (`demo/ocr/`, Apache-2.0), so pictures are not uploaded.

Sources and their licences are listed in `src/sta/sources.py`. Sources with no licence are
used for research only; their text must not be published in our dataset.

### Pool columns

| Column | Meaning |
|---|---|
| `text` | the message |
| `label` | scam / spam (promotional or unclear spam) / benign / unclear, from the source |
| `language` | en, hinglish, ta_en, te_en, hi, roman_urdu (romanized ones are a lexicon guess) |
| `origin`, `is_synthetic` | real / synthetic / template / translated / unknown |
| `india_context` | Indian source, Indian network, code-mixed, or Indian brand/currency mentioned |
| `weak_tactics` | first-guess tactics mapped from the source's own labels: **not gold** |
| `role` | eval_candidate (real) or train_candidate |
| `dup_group` | same message after removing links/numbers: keep a group in one split |
| `licence`, `redistributable`, `source`, `source_id`, `also_in` | provenance |

## Future plan

Put the demo online so anyone can open it with a link. The model (556 MB, about 1.9 GB of memory when running) is too big
for the free hosts we checked, so the first step is an 8-bit ONNX version, tested again on the same 200 messages. Not started yet.

## Layout

```
src/sta/        sources.py (registry), text.py (language/de-dup), tactics.py (taxonomy), evaluate.py (scores), links.py (link check)
scripts/        data, labelling, baselines, training, robustness
annotation/     Label Studio setup; test set (pilot/) and training labels (train/, ai_labels/) are not committed
kaggle/         training notebook + bundle
demo/           Flask app + one-page interface
results/        scores (predictions and trained models not committed)
tests/          unit tests
data/           raw and merged sources (not committed)
docs/           demo screenshot
```
