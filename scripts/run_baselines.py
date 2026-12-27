"""Simple comparison systems, scored on the test set.

Usage:  python scripts/run_baselines.py [--gold annotation/pilot/pilot_ai_labels.jsonl]
  1. keyword  - hand-written word lists per tactic (also gives evidence phrases)
  2. binary   - scam/not-scam classifier (TF-IDF + logistic regression) trained on the merged pool,
                like ordinary spam filters. It cannot name tactics, so a "scam" gets every tactic.
  3. tfidf    - one TF-IDF + logistic regression classifier per tactic, trained on the AI-labelled
                training messages. No evidence phrases.
Writes results/baselines.md, results/baselines.json and results/pred_<system>.jsonl.
--gold defaults to the checked test labels.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sta.evaluate import report  # noqa: E402
from sta.tactics import TACTICS  # noqa: E402

# Written from the guidelines and the training messages, not tuned on the test set.
KEYWORDS = {
    "URGENCY": r"urgent\w*|immediate\w*|asap|right now|act now|abhi|turant|jaldi|aaj hi|aaj raat|today|tonight|"
               r"within \d+ ?\w*|\d+ ?(?:ghante|hours?|hrs?|din) (?:mein|me|m)|last day|hurry|expire soon|deadline|"
               r"udane|ippude|eeroje|sirf aaj|do not delay|don'?t delay",
    "AUTHORITY": r"sbi|hdfc|icici|axis|kotak|pnb|rbi|sebi|trai|cbi|police|income tax|customs|rto|epfo?|uidai|"
                 r"government|govt|sarkar\w*|airtel|jio|bsnl|tneb|bijli vibhag|electricity (?:office|board|department)|"
                 r"india post|fedex|dhl|kbc|officer|customer care",
    "REWARD": r"won|winner|win|jeet\w*|jeeto|prize|lottery|lucky draw|reward|cashback|gift|refund|bonus|voucher|"
              r"congratulations?|congrats|badhai|jeyichi\w*|jeythi\w*|tagilindi",
    "THREAT": r"block\w*|suspend\w*|disconnect\w*|deactivat\w*|arrest|warrant|jail|penalty|fine|seize\w*|"
              r"band (?:ho|hoga|hogi|kar)\w*|kaat\w*|cut|legal action|freeze|private video|bhej dunga|bhej denge|"
              r"share chestam|deport\w*|blackout",
    "CRED_REQUEST": r"otp|upi pin|pin|cvv|password|kyc|aadhaa?r|pan(?: card| no| details)?|account number|"
                    r"card number|bank details|verify|verification",
    "PAYMENT_REQUEST": r"pay|payment|fee|fees|charge|deposit|transfer|bhejo|bhej|send money|<UPI_ID>|processing fee|"
                       r"registration|advance|pampinchu|anuppunga|invest",
    "LINK_OR_APP": r"<URL>|https?://\S+|www\.\S+|[\w-]+\.(?:com|in|net|org|xyz|site|ly|co)(?:/\S*)?|[\w-]+\.apk|"
                   r"download|install|click|call|whatsapp|<PHONE_NUMBER>|link",
    "TOO_GOOD_OFFER": r"guaranteed|double|\d+% return|returns?|earn|kamao|per day|per month|daily (?:salary|payout|income)|"
                      r"part[- ]time|work from home|ghar baithe|no experience|pre-approved|no documents?|profit",
    "SECRECY": r"don'?t tell|do not tell|kisi ko (?:mat|na) bata\w*|mat batana|do not inform|do not discuss|"
               r"confidential|secret|solladheenga|cheppakandi|closed room",
    "EMOTIONAL": r"mum|mom|mummy|papa|dad|beta|didi|cousin|emergency|hospital|accident|please help|trust|madad|worry",
}
KEYWORDS = {t: re.compile(r"(?<!\w)(?:" + p + r")(?!\w)", re.I) for t, p in KEYWORDS.items()}


def keyword(texts):
    out = []
    for id_, text in texts:
        spans = [dict(start=m.start(), end=m.end(), tactic=t) for t, rx in KEYWORDS.items() for m in rx.finditer(text)]
        tactics = sorted({s["tactic"] for s in spans}, key=TACTICS.index)
        # shortcut: "scam = 3+ tactics" is a guess, not tuned; it is only a baseline
        out.append(dict(id=id_, verdict="scam" if len(tactics) >= 3 else "benign", tactics=tactics, spans=spans))
    return out


def tfidf():
    return make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True),
                         LogisticRegression(max_iter=2000, class_weight="balanced"))


def binary(texts, gold_ids):
    pool = pd.read_parquet(ROOT / "data/interim/pool.parquet")
    key = pd.read_csv(ROOT / "annotation/pilot/pilot_key_DO_NOT_SHARE.csv", encoding="utf-8-sig")
    assert set(key.pilot_id) >= gold_ids
    pool = pool[~pool.dup_group.isin(key.dup_group) & pool.label.isin(["scam", "spam", "benign"])]  # no test leakage
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=3, max_features=300_000, sublinear_tf=True)
    clf = LogisticRegression(max_iter=2000, class_weight="balanced")
    clf.fit(vec.fit_transform(pool.text), pool.label != "benign")
    print(f"  binary trained on {len(pool):,} pool messages")
    hit = clf.predict(vec.transform([t for _, t in texts]))
    return [dict(id=i, verdict="scam" if h else "benign", tactics=TACTICS if h else []) for (i, _), h in zip(texts, hit)]


def per_tactic(texts):
    train = [json.loads(x) for x in (ROOT / "annotation/train/train_checked.jsonl").read_text("utf-8").splitlines()]
    X = [r["text"] for r in train]
    Xt = [t for _, t in texts]
    cols = {t: tfidf().fit(X, [t in r["tactics"] for r in train]).predict(Xt) for t in TACTICS}
    scam = tfidf().fit(X, [r["verdict"] == "scam" for r in train]).predict(Xt)
    return [dict(id=i, verdict="scam" if scam[k] else "benign", tactics=[t for t in TACTICS if cols[t][k]])
            for k, (i, _) in enumerate(texts)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="annotation/pilot/test200_gold.jsonl")
    gold = [json.loads(x) for x in (ROOT / ap.parse_args().gold).read_text("utf-8").splitlines()]
    texts = [(r["id"], r["text"]) for r in gold]
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    systems = {"keyword": keyword(texts), "binary": binary(texts, {r["id"] for r in gold}), "tfidf": per_tactic(texts)}
    scores = {}
    for name, pred in systems.items():
        (out / f"pred_{name}.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pred), "utf-8")
        scores[name] = report(gold, pred)
    (out / "baselines.json").write_text(json.dumps(scores, indent=1), "utf-8")

    langs = list(scores["keyword"])
    pct = lambda v: "—" if v is None else f"{100 * v:.1f}"  # noqa: E731
    md = [f"# Baseline results\n\nGold labels: `{ap.parse_args().gold}`\n",
          "## Per-tactic macro-F1 (main metric)\n", "| System | " + " | ".join(f"{l} (n={scores['keyword'][l]['n']})" for l in langs) + " |",
          "|---" * (len(langs) + 1) + "|"]
    md += [f"| {s} | " + " | ".join(pct(scores[s][l]["macro_f1"]) for l in langs) + " |" for s in scores]
    for metric, title in (("scam_f1", "Scam detection F1"), ("phrase_f1", "Evidence phrase F1 (word level)"),
                          ("false_alarm", "False alarms: % of genuine messages called a scam (lower is better)"),
                          ("false_alarm_hard", "False alarms on genuine messages that use scam-like tactics")):
        md += [f"\n## {title}\n", "| System | " + " | ".join(langs) + " |", "|---" * (len(langs) + 1) + "|"]
        md += [f"| {s} | " + " | ".join(pct(scores[s][l][metric]) for l in langs) + " |" for s in scores]
    md += ["\n## Per-tactic F1, all languages\n", "| Tactic | support | " + " | ".join(scores) + " |", "|---" * (len(scores) + 2) + "|"]
    md += [f"| {t} | {scores['keyword']['all']['per_tactic'][t]['support']} | "
           + " | ".join(pct(scores[s]["all"]["per_tactic"][t]["f1"]) for s in scores) + " |" for t in TACTICS]
    (out / "baselines.md").write_text("\n".join(md) + "\n", "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
