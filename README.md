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

## About the project

Multi-label detection and explanation of manipulation tactics (urgency, fake authority, reward bait,
threats, credential/payment requests …) in English and code-mixed Indian scam messages
(Hinglish, Tamil-English and Telugu-English).

**Result on 200 checked test messages** (XLM-R trained on all four languages, mean of 3 seeds):
tactic F1 84.9, scam F1 93.7, evidence-phrase F1 73.2, false alarms on genuine messages 5.2 %.
Gemini 2.5 Flash without examples: 73.4 / 83.9 / 64.9 / 35.7 %. All systems, per-language scores and the
error analysis are in [results/results.md](results/results.md).

The demo needs the trained model in `results/model_xlmr-all/` (unzip `model_xlmr-all.zip` from the Kaggle run there).
It then runs offline. A zip made before 26 December 2026 has no `config` in `info.json`; the demo still works with it, but downloads the base XLM-R once.

The trained model, the messages and their labels are not in this repository: the model is too big, and some
sources do not allow their text to be shared. The test labels were drafted by an AI and then checked by the author.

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
