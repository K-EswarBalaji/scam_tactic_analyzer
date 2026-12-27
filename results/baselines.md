# Baseline results

Gold labels: `annotation/pilot/test200_gold.jsonl`

## Per-tactic macro-F1 (main metric)

| System | all (n=200) | en (n=70) | hinglish (n=80) | ta_en (n=25) | te_en (n=25) |
|---|---|---|---|---|---|
| keyword | 75.7 | 70.0 | 77.5 | 82.9 | 61.3 |
| binary | 35.7 | 34.2 | 37.5 | 41.3 | 38.0 |
| tfidf | 75.3 | 74.9 | 73.8 | 67.9 | 66.4 |

## Scam detection F1

| System | all | en | hinglish | ta_en | te_en |
|---|---|---|---|---|---|
| keyword | 74.6 | 70.0 | 76.3 | 75.0 | 80.0 |
| binary | 80.8 | 76.2 | 83.2 | 82.4 | 83.9 |
| tfidf | 90.6 | 86.6 | 92.0 | 86.7 | 100.0 |

## Evidence phrase F1 (word level)

| System | all | en | hinglish | ta_en | te_en |
|---|---|---|---|---|---|
| keyword | 47.1 | 41.2 | 50.5 | 47.0 | 50.8 |
| binary | — | — | — | — | — |
| tfidf | — | — | — | — | — |

## False alarms: % of genuine messages called a scam (lower is better)

| System | all | en | hinglish | ta_en | te_en |
|---|---|---|---|---|---|
| keyword | 9.5 | 13.3 | 6.1 | 10.0 | 9.1 |
| binary | 39.3 | 40.0 | 36.4 | 50.0 | 36.4 |
| tfidf | 7.1 | 6.7 | 6.1 | 20.0 | 0.0 |

## False alarms on genuine messages that use scam-like tactics

| System | all | en | hinglish | ta_en | te_en |
|---|---|---|---|---|---|
| keyword | 11.1 | 10.0 | 16.7 | 0.0 | 0.0 |
| binary | 72.2 | 80.0 | 66.7 | 0.0 | 100.0 |
| tfidf | 11.1 | 10.0 | 16.7 | 0.0 | 0.0 |

## Per-tactic F1, all languages

| Tactic | support | keyword | binary | tfidf |
|---|---|---|---|---|
| URGENCY | 48 | 80.0 | 47.4 | 72.2 |
| AUTHORITY | 47 | 66.7 | 48.7 | 61.0 |
| REWARD | 22 | 62.7 | 26.2 | 80.0 |
| THREAT | 48 | 78.7 | 47.4 | 89.1 |
| CRED_REQUEST | 26 | 61.5 | 30.2 | 73.7 |
| PAYMENT_REQUEST | 30 | 72.7 | 34.1 | 66.7 |
| LINK_OR_APP | 103 | 88.3 | 77.1 | 90.6 |
| TOO_GOOD_OFFER | 22 | 76.2 | 26.2 | 78.3 |
| SECRECY | 8 | 87.5 | 9.1 | 77.8 |
| EMOTIONAL | 9 | 82.4 | 10.3 | 63.6 |
