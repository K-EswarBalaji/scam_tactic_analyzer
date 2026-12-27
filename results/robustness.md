# Robustness: scores on changed test messages (200 messages)

Tactic macro-F1, with the change from the clean score in brackets. Scam F1 is in robustness.json.

| Change | XLM-R | TF-IDF | keyword |
|---|---|---|---|
| clean | 83.8 | 75.3 | 75.7 |
| lowercase | 82.7 (-1.1) | 75.3 (+0.0) | 75.7 (+0.0) |
| UPPERCASE | 82.7 (-1.1) | 75.3 (+0.0) | 75.7 (+0.0) |
| typos (15% of words) | 83.3 (-0.5) | 73.5 (-1.8) | 73.1 (-2.5) |
| no punctuation | 83.5 (-0.3) | 74.7 (-0.6) | 74.9 (-0.7) |
| SMS short forms | 84.0 (+0.2) | 74.1 (-1.2) | 74.7 (-1.0) |
| emoji added | 84.2 (+0.4) | 75.3 (+0.0) | 74.5 (-1.2) |
| link -> bit.ly | 84.0 (+0.2) | 74.1 (-1.2) | 75.5 (-0.1) |

The keyword lists were written after seeing the test set, so their clean score is too high.

XLM-R is the demo model (results/model_xlmr-all, seed 1). Mostly-capital messages are read in lower case (unshout); before that fix, the run 2 model scored 59.5 on UPPERCASE.
